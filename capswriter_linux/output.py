import shutil
import subprocess
import time

from evdev import UInput, ecodes
from evdev.uinput import UInputError

from .config import INJECT_METHOD


def notify(message: str, timeout: int = 2000):
    if shutil.which("notify-send") is None:
        return
    try:
        subprocess.run(
            ["notify-send", "-t", str(timeout), "CapsWriter", message],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    except OSError:
        pass


class TextInjector:
    def __init__(self):
        self._uinput = None
        self._uinput_unavailable = False
        self._reported_backend = None

    def inject(self, text: str) -> bool:
        """复制到剪贴板并模拟粘贴，返回是否发出了粘贴按键。"""
        if not text:
            return False
        if shutil.which("wl-copy") is None:
            raise RuntimeError("缺少 wl-copy，请先安装 wl-clipboard。")

        subprocess.run(
            ["wl-copy"],
            input=text.encode("utf-8"),
            check=True,
            timeout=10,
        )

        method = "auto" if INJECT_METHOD == "paste" else INJECT_METHOD
        if method == "type":
            return self._type(text)
        if method not in {"auto", "uinput", "wtype"}:
            print(f"未知 INJECT_METHOD={INJECT_METHOD!r}，改用 auto。", flush=True)
            method = "auto"

        if method in {"auto", "uinput"} and self._paste_uinput():
            return True
        if method == "uinput":
            return False
        return self._paste_wtype()

    def _ensure_uinput(self):
        if self._uinput is not None:
            return self._uinput
        if self._uinput_unavailable:
            return None
        try:
            device = UInput(
                events={
                    ecodes.EV_KEY: [ecodes.KEY_LEFTCTRL, ecodes.KEY_V],
                },
                name="CapsWriter Virtual Keyboard",
            )
        except (OSError, UInputError) as exc:
            self._uinput_unavailable = True
            print(
                f"uinput 不可用（{exc}），回退到 wtype。"
                "若要让 Electron/Chromium 应用也能接收粘贴，"
                "请安装 readme 中的 uinput uaccess 规则并重新登录。",
                flush=True,
            )
            return None

        # 新虚拟键盘需要一点时间被合成器识别，立即发送事件可能丢失。
        time.sleep(0.4)
        self._uinput = device
        return device

    def _paste_uinput(self) -> bool:
        """通过内核虚拟键盘发送 Ctrl+V，Chromium/Electron 也能接收。"""
        device = self._ensure_uinput()
        if device is None:
            return False

        ctrl_down = False
        v_down = False
        try:
            device.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
            ctrl_down = True
            device.syn()
            time.sleep(0.15)

            device.write(ecodes.EV_KEY, ecodes.KEY_V, 1)
            v_down = True
            device.syn()
            time.sleep(0.06)

            device.write(ecodes.EV_KEY, ecodes.KEY_V, 0)
            v_down = False
            device.syn()
            time.sleep(0.06)

            device.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
            ctrl_down = False
            device.syn()
        except (OSError, UInputError) as exc:
            print(f"uinput 粘贴失败（{exc}），尝试回退到 wtype。", flush=True)
            self.close()
            return False
        finally:
            # 异常时也不能让 Ctrl 保持按下，否则后续物理按键会变成组合键。
            if v_down or ctrl_down:
                try:
                    if v_down:
                        device.write(ecodes.EV_KEY, ecodes.KEY_V, 0)
                    if ctrl_down:
                        device.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
                    device.syn()
                except (OSError, UInputError):
                    pass

        if self._reported_backend != "uinput":
            print("上屏通道：uinput（内核虚拟键盘）", flush=True)
            self._reported_backend = "uinput"
        return True

    @staticmethod
    def _type(text: str) -> bool:
        if shutil.which("wtype") is None:
            return False
        # wtype 会把换行解释为回车，识别结果统一为单行，避免误触发提交
        single_line = text.replace("\r", " ").replace("\n", " ").strip()
        if not single_line:
            return False
        try:
            subprocess.run(
                ["wtype", "-d", "10", "--", single_line],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return True

    def _paste_wtype(self) -> bool:
        if shutil.which("wtype") is None:
            return False
        try:
            subprocess.run(
                # 同时发送 Control_L 键码事件（-P/-p）和修饰键状态（-M/-m）：
                # GTK/kitty 只认修饰键状态，部分 Chromium 版本需要键码事件；
                # Ctrl 按下后留 150ms 再按 V，避免 V 被当成普通字符。
                [
                    "wtype", "-P", "Control_L", "-M", "ctrl",
                    "-s", "150", "-k", "v",
                    "-m", "ctrl", "-p", "Control_L",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return False

        if self._reported_backend != "wtype":
            print("上屏通道：wtype（Wayland 虚拟键盘协议）", flush=True)
            self._reported_backend = "wtype"
        return True

    def close(self):
        if self._uinput is not None:
            self._uinput.close()
            self._uinput = None
