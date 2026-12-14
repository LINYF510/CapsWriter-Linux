import shutil
import subprocess
import time

from evdev import UInput, ecodes


class TextInjector:
    def inject(self, text: str):
        if not text:
            return
        if shutil.which("wl-copy") is None:
            raise RuntimeError("缺少 wl-copy，请先安装 wl-clipboard。")

        subprocess.run(
            ["wl-copy"],
            input=text.encode("utf-8"),
            check=True,
            timeout=10,
        )
        self._send_ctrl_v()

    @staticmethod
    def _send_ctrl_v():
        ui = UInput(
            events={ecodes.EV_KEY: [ecodes.KEY_LEFTCTRL, ecodes.KEY_V]},
            name="capswriter-linux-output",
        )
        try:
            time.sleep(0.1)
            ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
            ui.write(ecodes.EV_KEY, ecodes.KEY_V, 1)
            ui.syn()
            time.sleep(0.03)
            ui.write(ecodes.EV_KEY, ecodes.KEY_V, 0)
            ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
            ui.syn()
            time.sleep(0.05)
        finally:
            ui.close()
