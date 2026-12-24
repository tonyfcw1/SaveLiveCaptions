"""Per-user destination and append-only transcripts."""
import ctypes
import os
from pathlib import Path
import time

import aiofiles


def settings_file():
    return Path(os.environ["LOCALAPPDATA"]) / "SaveLiveCaptions" / "directory.txt"


def get_default_save_dir():
    # CSIDL_PERSONAL follows Windows Documents redirection (including OneDrive).
    path = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, path) != 0:
        raise OSError("无法定位文档目录，请手动选择保存目录")
    return Path(path.value) / "会议转录"


def get_save_dir():
    try:
        directory = Path(settings_file().read_text(encoding="utf-8").strip())
    except FileNotFoundError:
        return get_default_save_dir()
    if not directory.is_absolute():
        raise ValueError("保存目录配置无效，请重新选择目录")
    return directory


def remember_directory(directory):
    config = settings_file()
    config.parent.mkdir(parents=True, exist_ok=True)
    temp = config.with_suffix(".tmp")
    temp.write_text(str(directory), encoding="utf-8")
    temp.replace(config)


def prepare_output_file():
    directory = get_save_dir()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
    index = 1
    while True:
        suffix = "" if index == 1 else f"_{index}"
        filename = directory / f"{stamp}_captions{suffix}.txt"
        try:
            filename.touch(exist_ok=False)
            return filename
        except FileExistsError:
            index += 1


async def save_txt(filename, sentence):
    stamp = time.strftime("%H:%M:%S")
    async with aiofiles.open(filename, "a", encoding="utf-8") as output:
        await output.write(f"[{stamp}] {sentence}\n")
