import hashlib
import os
from pathlib import Path
import shutil
import tarfile
import urllib.request

from .config import MODEL_DIR
from .output import notify

ARCHIVE_URL = "https://blob.handy.computer/sense-voice-int8.tar.gz"
ARCHIVE_SIZE = 160307845
ARCHIVE_SHA256 = "171d611fe5d353a50bbb741b6f3ef42559b1565685684e9aa888ef563ba3e8a4"
FILES = {
    "model.int8.onnx": {
        "size": 239233841,
        "sha256": "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
    },
    "tokens.txt": {
        "size": 315894,
        "sha256": "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def valid_file(path: Path, size: int, expected_sha256: str) -> bool:
    return (
        path.exists()
        and path.stat().st_size == size
        and sha256(path) == expected_sha256
    )


def model_ready(model_dir: Path) -> bool:
    return all(
        valid_file(model_dir / name, metadata["size"], metadata["sha256"])
        for name, metadata in FILES.items()
    )


def download_archive(destination: Path):
    if valid_file(destination, ARCHIVE_SIZE, ARCHIVE_SHA256):
        print("模型压缩包已下载，校验通过。", flush=True)
        return

    offset = destination.stat().st_size if destination.exists() else 0
    if offset > ARCHIVE_SIZE:
        destination.unlink()
        offset = 0

    headers = {"User-Agent": "CapsWriter-Linux/1.0"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    request = urllib.request.Request(ARCHIVE_URL, headers=headers)
    print(f"下载 SenseVoice INT8 模型（{ARCHIVE_SIZE / 1024 / 1024:.1f} MiB）……", flush=True)

    with urllib.request.urlopen(request, timeout=60) as response:
        append = bool(offset and response.status == 206)
        if not append:
            offset = 0
        downloaded = offset
        next_report = offset + 10 * 1024 * 1024
        with destination.open("ab" if append else "wb") as file:
            while True:
                chunk = response.read(4 * 1024 * 1024)
                if not chunk:
                    break
                file.write(chunk)
                downloaded += len(chunk)
                if downloaded >= next_report:
                    print(f"  已下载 {downloaded / ARCHIVE_SIZE:.0%}", flush=True)
                    next_report = downloaded + 10 * 1024 * 1024

    if not valid_file(destination, ARCHIVE_SIZE, ARCHIVE_SHA256):
        raise RuntimeError("模型压缩包下载不完整或校验失败；重试可续传。")


def extract_models(archive_path: Path, model_dir: Path):
    with tarfile.open(archive_path, "r:gz") as archive:
        for name, metadata in FILES.items():
            destination = model_dir / name
            if valid_file(destination, metadata["size"], metadata["sha256"]):
                print(f"{name} 已存在，校验通过。", flush=True)
                continue

            member = archive.getmember(f"sense-voice-int8/{name}")
            if not member.isfile():
                raise RuntimeError(f"模型包中的 {name} 不是普通文件。")
            source = archive.extractfile(member)
            if source is None:
                raise RuntimeError(f"无法读取模型包中的 {name}。")

            temporary = destination.with_suffix(destination.suffix + ".tmp")
            with source, temporary.open("wb") as target:
                shutil.copyfileobj(source, target, length=8 * 1024 * 1024)
            if not valid_file(temporary, metadata["size"], metadata["sha256"]):
                raise RuntimeError(f"{name} 校验失败。")
            os.replace(temporary, destination)
            print(f"{name} 已就绪。", flush=True)


def ensure_model(model_dir: Path):
    if model_ready(model_dir):
        return

    model_dir.mkdir(parents=True, exist_ok=True)
    notify("首次运行正在下载语音识别模型（约 153 MiB），下载完成后自动识别。", 8000)
    archive = model_dir / "sense-voice-int8.tar.gz.part"
    download_archive(archive)
    extract_models(archive, model_dir)
    archive.unlink()
    print(f"模型已就绪：{model_dir}", flush=True)


def main() -> int:
    ensure_model(MODEL_DIR)
    print(f"模型已就绪：{MODEL_DIR}", flush=True)
    return 0
