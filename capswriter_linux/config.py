import copy
import os
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - Python 3.10
    import tomli as tomllib

from .errors import ConfigError


APP_NAME = "capswriter-linux"

DATA_DIR = (
    Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    / APP_NAME
)
DEFAULT_MODEL_DIR = DATA_DIR / "models" / "SenseVoiceSmall"

CONFIG_DIR = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / APP_NAME
)
CONFIG_PATH = CONFIG_DIR / "config.toml"

RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
SOCKET_PATH = RUNTIME_DIR / f"{APP_NAME}.sock"

# SenseVoice 模型要求 16 kHz，不建议修改。
SAMPLE_RATE = 16000

DEFAULT_CONFIG = {
    "hotkey": {
        "key": "F8",
        "hold_seconds": 0.35,
    },
    "recording": {
        "min_seconds": 0.35,
    },
    "output": {
        # paste/auto：uinput 优先，wtype 回退；也可固定为 uinput、wtype 或 type。
        "method": "paste",
    },
    "model": {
        # 自定义模型目录；默认位于 XDG_DATA_HOME。也可写 dir = "~/models/SenseVoiceSmall"。
        "dir": None,
        "idle_seconds": 300,
        "num_threads": 8,
        "language": "auto",
    },
}

DEFAULT_CONFIG_TEXT = """# CapsWriter Linux 用户配置
# 修改后需要重启 capswriter-linux.service 或 daemon。

[hotkey]
# 仅 evdev 长按模式使用；桌面快捷键命令不需要读取此项。
key = "F8"
hold_seconds = 0.35

[recording]
# 短于该时长的录音直接丢弃，避免误触。
min_seconds = 0.35

[output]
# paste 或 auto：优先 uinput Ctrl+V，失败时回退 wtype。
# 可选："uinput"、"wtype"、"type"。
method = "paste"

[model]
# 自定义 SenseVoiceSmall 目录；默认在 ~/.local/share/capswriter-linux/models/。
# dir = "~/models/SenseVoiceSmall"
idle_seconds = 300
num_threads = 8
language = "auto"
"""


def _ensure_config_file():
    if CONFIG_PATH.exists():
        return
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with CONFIG_PATH.open("x", encoding="utf-8") as file:
            file.write(DEFAULT_CONFIG_TEXT)
    except FileExistsError:
        pass
    except OSError as exc:
        # 只读配置目录不应阻止使用内置默认值运行。
        print(f"警告：无法创建示例配置 {CONFIG_PATH}：{exc}", file=sys.stderr)


def _load_user_config():
    _ensure_config_file()
    if not CONFIG_PATH.exists():
        return {}
    try:
        with CONFIG_PATH.open("rb") as file:
            return tomllib.load(file)
    except OSError as exc:
        raise ConfigError(f"无法读取 {CONFIG_PATH}：{exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"配置文件 {CONFIG_PATH} 不是有效的 TOML：{exc}") from exc


def _number(value, path, *, minimum, strictly_positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{path} 必须是数字。")
    if strictly_positive and value <= 0:
        raise ConfigError(f"{path} 必须大于 0。")
    if not strictly_positive and value < minimum:
        raise ConfigError(f"{path} 不能小于 {minimum}。")


def _validated_config(user):
    if not isinstance(user, dict):
        raise ConfigError("配置顶层必须是 TOML 表。")

    config = copy.deepcopy(DEFAULT_CONFIG)
    for section, values in user.items():
        if section not in config:
            raise ConfigError(f"未知配置段 [{section}]。")
        if not isinstance(values, dict):
            raise ConfigError(f"{section} 必须是一个配置表。")
        for key, value in values.items():
            if key not in config[section]:
                raise ConfigError(f"未知配置项 {section}.{key}。")
            config[section][key] = value

    hotkey = config["hotkey"]
    if not isinstance(hotkey["key"], str) or not hotkey["key"].strip():
        raise ConfigError("hotkey.key 必须是非空按键名，例如 F8 或 RIGHTCTRL。")
    _number(hotkey["hold_seconds"], "hotkey.hold_seconds", minimum=0, strictly_positive=True)

    _number(config["recording"]["min_seconds"], "recording.min_seconds", minimum=0)

    method = config["output"]["method"]
    if method not in {"paste", "auto", "uinput", "wtype", "type"}:
        raise ConfigError(
            "output.method 必须是 paste、auto、uinput、wtype 或 type。"
        )

    model = config["model"]
    _number(model["idle_seconds"], "model.idle_seconds", minimum=0, strictly_positive=True)
    if (
        isinstance(model["num_threads"], bool)
        or not isinstance(model["num_threads"], int)
        or model["num_threads"] < 1
    ):
        raise ConfigError("model.num_threads 必须是大于等于 1 的整数。")
    if not isinstance(model["language"], str) or not model["language"].strip():
        raise ConfigError("model.language 必须是非空字符串，例如 auto、zh 或 en。")
    if model["dir"] is not None and (
        not isinstance(model["dir"], str) or not model["dir"].strip()
    ):
        raise ConfigError("model.dir 必须是非空目录路径，或保持未设置。")

    return config


_USER_CONFIG = _validated_config(_load_user_config())

HOTKEY = _USER_CONFIG["hotkey"]["key"].strip()
HOTKEY_HOLD_SECONDS = float(_USER_CONFIG["hotkey"]["hold_seconds"])

MIN_RECORD_SECONDS = float(_USER_CONFIG["recording"]["min_seconds"])

INJECT_METHOD = _USER_CONFIG["output"]["method"]

MODEL_IDLE_SECONDS = float(_USER_CONFIG["model"]["idle_seconds"])
NUM_THREADS = int(_USER_CONFIG["model"]["num_threads"])
LANGUAGE = _USER_CONFIG["model"]["language"].strip()

_model_dir = _USER_CONFIG["model"]["dir"]
if _model_dir is None:
    MODEL_DIR = DEFAULT_MODEL_DIR
else:
    MODEL_DIR = Path(_model_dir).expanduser()
    if not MODEL_DIR.is_absolute():
        MODEL_DIR = CONFIG_DIR / MODEL_DIR
