import os
from pathlib import Path

DATA_DIR = (
    Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    / "capswriter-linux"
)
MODEL_DIR = DATA_DIR / "models" / "SenseVoiceSmall"

RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SOCKET_PATH = RUNTIME_DIR / "capswriter-linux.sock"

# 可选 evdev 长按模式使用的快捷键，默认模式无需任何输入设备权限
HOTKEY = "F8"
HOTKEY_HOLD_SECONDS = 0.35

# 上屏方式：
# "paste"（或 "auto"）：优先用 uinput 内核虚拟键盘发送 Ctrl+V，
#   无 /dev/uinput 权限时回退到 wtype。粘贴不经过输入法预编辑，
#   不会与用户按键逐字交错；Chromium/Electron 应用需要 uinput 通道。
# "uinput"：只用内核虚拟键盘，失败则仅保留剪贴板。
# "wtype"：只用 Wayland 虚拟键盘协议，不需要 uinput 权限，
#   但部分 Chromium/Electron 应用（如 Trae）不接收它的按键。
# "type"：wtype 逐字键入（终端也可用，但字符会经过输入法预编辑，
#   且注入期间可能与用户按键交错，仅建议在无输入法的场景使用）。
# 终端、nvim 等 Ctrl+V 语义不同的应用请手动 Ctrl+Shift+V 粘贴。
INJECT_METHOD = "paste"

# 短于该时长的录音直接丢弃，避免误触快捷键产生无效识别
MIN_RECORD_SECONDS = 0.35

MODEL_IDLE_SECONDS = 300
SAMPLE_RATE = 16000
NUM_THREADS = 8
LANGUAGE = "auto"
