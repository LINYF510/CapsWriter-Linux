import socket
import sys

from .config import SOCKET_PATH
from .output import notify


def send(command: str = "toggle") -> int:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(5)
            client.connect(str(SOCKET_PATH))
            client.sendall(command.encode("utf-8") + b"\n")
            response = client.recv(64).decode("utf-8").strip()
    except OSError as exc:
        notify("守护进程未运行，请先启动 capswriter-linux daemon。", 4000)
        print(f"无法连接守护进程：{exc}", file=sys.stderr, flush=True)
        return 1

    if response != "ok":
        print(f"守护进程返回异常：{response}", file=sys.stderr, flush=True)
        return 1
    return 0
