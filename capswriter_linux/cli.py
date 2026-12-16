import argparse
import sys

from .errors import ConfigError


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="capswriter-linux",
        description="Linux/Wayland 本地离线语音输入工具",
    )
    subparsers = parser.add_subparsers(dest="command")

    daemon_parser = subparsers.add_parser("daemon", help="启动常驻识别守护进程（默认命令）")
    daemon_parser.add_argument(
        "--evdev-hotkey",
        action="store_true",
        help="同时启用 evdev 长按快捷键（需要输入设备读取权限）",
    )

    for name, help_text in (
        ("toggle", "开始录音；录音中则停止并识别（绑定桌面快捷键使用）"),
        ("start", "开始录音"),
        ("stop", "停止录音并识别"),
    ):
        subparsers.add_parser(name, help=help_text)

    subparsers.add_parser("download-model", help="预先下载识别模型")

    args = parser.parse_args()

    try:
        if args.command in (None, "daemon"):
            from .daemon import run_daemon

            return run_daemon(evdev_hotkey=getattr(args, "evdev_hotkey", False))
        if args.command == "download-model":
            from .model_fetch import main as download_main

            return download_main()

        from .client import send

        return send(args.command)
    except Exception as exc:
        # 配置错误应给出具体文件和字段，而不是完整 Traceback。
        if isinstance(exc, ConfigError):
            print(f"配置错误：{exc}", file=sys.stderr, flush=True)
            return 2
        raise


if __name__ == "__main__":
    raise SystemExit(main())
