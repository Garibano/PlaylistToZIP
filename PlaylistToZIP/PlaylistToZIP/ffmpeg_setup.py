"""ffmpeg'i bulur; yoksa otomatik indirip kurar (sadece Windows)."""
from __future__ import annotations

import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

APP_NAME = "YTMusicMP3Zip"

# Sirayla denenir; ilki olmazsa ikincisi.
FFMPEG_URLS = [
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
]

_IS_WINDOWS = os.name == "nt"
_EXE = "ffmpeg.exe" if _IS_WINDOWS else "ffmpeg"
_WANTED = ("ffmpeg.exe", "ffprobe.exe")


def app_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


def local_ffmpeg_dir() -> Path:
    return app_data_dir() / "ffmpeg"


def find_ffmpeg() -> Optional[str]:
    """Kurulu ffmpeg'in yolunu dondurur, yoksa None.

    Sira: PATH -> winget kisayolu -> uygulamanin kendi indirdigi kopya.
    (Terminal PATH'i yenilenmemis olsa bile winget kurulumunu bulur.)
    """
    found = shutil.which("ffmpeg")
    if found:
        return found

    candidates = []
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        candidates.append(Path(local_appdata) / "Microsoft" / "WinGet" / "Links" / _EXE)
    candidates.append(local_ffmpeg_dir() / _EXE)

    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def ensure_ffmpeg(
    progress: Optional[Callable[[float], None]] = None,
    log: Optional[Callable[[str], None]] = None,
) -> str:
    """ffmpeg yuklu ise yolunu dondurur (indirme atlanir), degilse indirir."""
    existing = find_ffmpeg()
    if existing:
        return existing

    if not _IS_WINDOWS:
        raise RuntimeError(
            "ffmpeg bulunamadı. Paket yöneticinle kur (ör. 'sudo apt install ffmpeg' "
            "ya da 'brew install ffmpeg')."
        )

    dest = local_ffmpeg_dir()
    dest.mkdir(parents=True, exist_ok=True)
    say = log or (lambda _m: None)

    last_error: Optional[Exception] = None
    for url in FFMPEG_URLS:
        try:
            say(f"İndiriliyor: {url}")
            _download_and_extract(url, dest, progress)
            found = find_ffmpeg()
            if found:
                return found
            last_error = RuntimeError("Arşivde ffmpeg.exe bulunamadı.")
        except Exception as exc:  # noqa: BLE001 - bir sonraki adresi dene
            last_error = exc
            say(f"Bu adres olmadı ({exc}), sıradakini deniyorum…")

    raise RuntimeError(f"ffmpeg indirilemedi: {last_error}")


def _download_and_extract(
    url: str,
    dest: Path,
    progress: Optional[Callable[[float], None]],
) -> None:
    fd, tmp_name = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    tmp_zip = Path(tmp_name)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_zip, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress and total:
                    # %90'i indirme, kalani cikarma
                    progress(min(done / total, 1.0) * 0.9)

        with zipfile.ZipFile(tmp_zip) as zf:
            extracted = 0
            for name in zf.namelist():
                low = name.lower().replace("\\", "/")
                base = low.rsplit("/", 1)[-1]
                if base in _WANTED and "/bin/" in "/" + low:
                    target = dest / base
                    part = target.with_suffix(target.suffix + ".part")
                    with zf.open(name) as src, open(part, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.replace(part, target)
                    extracted += 1
            if extracted == 0:
                raise RuntimeError("zip içinde bin/ffmpeg.exe yok")
        if progress:
            progress(1.0)
    finally:
        try:
            tmp_zip.unlink()
        except OSError:
            pass
