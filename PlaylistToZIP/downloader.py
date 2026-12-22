"""YT Music / YouTube / Spotify playlistini MP3 olarak indirip ZIP'ler."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import threading
import zipfile
from pathlib import Path
from typing import Callable, Optional, Tuple

import spotify


class Cancelled(Exception):
    """Kullanici iptal etti."""


def safe_name(text: str) -> str:
    """Dosya adinda sorun cikaracak karakterleri temizler."""
    cleaned = re.sub(r'[\\/:*?"<>|]+', "_", text).strip().rstrip(".")
    return cleaned or "playlist"


def unique_path(path: Path) -> Path:
    """Dosya zaten varsa 'ad (2).zip' gibi yeni bir ad uretir."""
    if not path.exists():
        return path
    i = 2
    while True:
        candidate = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not candidate.exists():
            return candidate
        i += 1


class _GuiLogger:
    """yt-dlp mesajlarini arayuze yonlendirir (konsol olmayan exe icin sart)."""

    def __init__(self, log: Callable[[str], None]):
        self._log = log

    def debug(self, msg: str) -> None:
        # yt-dlp normal bilgi mesajlarini da debug'a yollar; sadece ise yarayanlari goster
        if msg.startswith("[download] Downloading item"):
            self._log(msg.replace("[download] ", ""))

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        self._log(f"UYARI: {msg}")

    def error(self, msg: str) -> None:
        self._log(f"HATA: {msg}")


def _retag(ffmpeg_path: Optional[str], mp3: Path, title: str, artist: str) -> None:
    """MP3'in baslik/sanatci etiketlerini Spotify'daki bilgiyle degistirir (kapak korunur)."""
    exe = ffmpeg_path or "ffmpeg"
    if os.path.isdir(exe):
        exe = os.path.join(exe, "ffmpeg")
    tmp_out = mp3.with_name(mp3.stem + ".tag.mp3")
    cmd = [
        exe, "-y", "-loglevel", "error", "-i", str(mp3),
        "-map", "0", "-c", "copy",
        "-metadata", f"title={title}", "-metadata", f"artist={artist}",
        "-id3v2_version", "3", str(tmp_out),
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            timeout=120,
            creationflags=0x08000000 if os.name == "nt" else 0,  # konsol penceresi acma
        )
        if result.returncode == 0 and tmp_out.exists():
            os.replace(tmp_out, mp3)
    except Exception:  # noqa: BLE001 - etiket olmazsa da sarki kalsin
        pass
    finally:
        try:
            tmp_out.unlink()
        except OSError:
            pass


def download_playlist_zip(
    url: str,
    out_dir: Path,
    quality: str = "192",
    ffmpeg_path: Optional[str] = None,
    cookies_browser: Optional[str] = None,
    on_log: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[float], None]] = None,
    on_status: Optional[Callable[[str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Tuple[Path, int]:
    """Playlisti indirir, MP3'e cevirir, ZIP'ler. (zip_yolu, sarki_sayisi) dondurur."""
    import yt_dlp
    from yt_dlp.utils import DownloadCancelled

    log = on_log or (lambda _m: None)
    progress = on_progress or (lambda _f: None)
    status = on_status or (lambda _m: None)
    cancel = cancel_event or threading.Event()

    url = url.strip()
    spotify_mode = spotify.is_spotify_url(url)

    # Spotify modunda sira/toplam bilgisini biz tutariz (her sarki ayri aramadir)
    state = {"idx": None, "n": None, "label": None}
    seen: set = set()

    def position(info: dict) -> Tuple[int, int]:
        idx = state["idx"] or info.get("playlist_index") or 1
        total_items = state["n"] or info.get("n_entries") or info.get("playlist_count") or 1
        return idx, total_items

    def hook(d: dict) -> None:
        if cancel.is_set():
            raise DownloadCancelled()
        info = d.get("info_dict") or {}
        idx, total_items = position(info)
        title = state["label"] or info.get("title") or ""

        if idx not in seen:
            seen.add(idx)
            log(f"[{idx}/{total_items}] {title}")

        if d.get("status") == "downloading":
            size = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            frac = (d.get("downloaded_bytes") or 0) / size if size else 0.0
            progress(min(((idx - 1) + frac * 0.9) / total_items, 1.0))
            status(f"[{idx}/{total_items}] İndiriliyor: {title}")
        elif d.get("status") == "finished":
            progress(min(((idx - 1) + 0.9) / total_items, 1.0))
            status(f"[{idx}/{total_items}] MP3'e dönüştürülüyor: {title}")

    def pp_hook(d: dict) -> None:
        if d.get("postprocessor") == "MoveFiles" and d.get("status") == "finished":
            idx, total_items = position(d.get("info_dict") or {})
            progress(min(idx / total_items, 1.0))

    with tempfile.TemporaryDirectory(prefix="ytmp3zip_") as tmp:
        tmp_dir = Path(tmp)

        def make_opts(outtmpl: str, ignore_errors: bool) -> dict:
            opts = {
                "format": "bestaudio/best",
                "outtmpl": outtmpl,
                "windowsfilenames": True,
                "ignoreerrors": ignore_errors,
                "noplaylist": False,
                "quiet": True,
                "no_warnings": False,
                "noprogress": True,
                "logger": _GuiLogger(log),
                "progress_hooks": [hook],
                "postprocessor_hooks": [pp_hook],
                "retries": 5,
                "fragment_retries": 5,
                "writethumbnail": True,
                "postprocessors": [
                    {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": quality,
                    },
                    {"key": "FFmpegMetadata", "add_metadata": True},
                    {"key": "EmbedThumbnail"},
                ],
            }
            if ffmpeg_path:
                opts["ffmpeg_location"] = ffmpeg_path
            if cookies_browser and not spotify_mode:
                opts["cookiesfrombrowser"] = (cookies_browser,)
            return opts

        if spotify_mode:
            status("Spotify listesi okunuyor…")
            list_title, tracks = spotify.fetch_tracks(url)
            total = len(tracks)
            log(f"Spotify: \"{list_title}\" — {total} şarkı bulundu.")
            if total >= 100:
                log("Not: Bu yöntemle Spotify genelde yalnızca ilk 100 şarkıyı veriyor.")
            log("Şarkılar YouTube'da aranıp indirilecek (eşleşme birebir olmayabilir).")

            title = list_title
            failed = []
            for i, (artist, song) in enumerate(tracks, 1):
                if cancel.is_set():
                    raise Cancelled()
                label = f"{artist} - {song}" if artist else song
                state.update(idx=i, n=total, label=label)
                status(f"[{i}/{total}] YouTube'da aranıyor: {label}")

                prefix = f"{i:03d} - {safe_name(label)}"
                opts = make_opts(str(tmp_dir / f"{prefix}.%(ext)s"), ignore_errors=False)
                try:
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        ydl.extract_info(f"ytsearch1:{label} audio", download=True)
                except DownloadCancelled:
                    raise Cancelled() from None
                except Exception as exc:  # noqa: BLE001 - bu sarkiyi atla, devam et
                    failed.append(label)
                    log(f"ATLANDI: {label} ({exc})")
                    continue

                if cancel.is_set():
                    raise Cancelled()

                produced = sorted(tmp_dir.glob(f"{i:03d} - *.mp3"))
                if not produced:
                    failed.append(label)
                    log(f"ATLANDI: {label} (YouTube'da sonuç bulunamadı)")
                    continue
                _retag(ffmpeg_path, produced[0], song, artist)
                progress(min(i / total, 1.0))

            if failed:
                log(f"{len(failed)} şarkı indirilemedi: " + "; ".join(failed))
        else:
            # music.youtube.com linklerini normal YouTube linkine cevir (daha sorunsuz calisir)
            yt_url = url.replace("music.youtube.com", "www.youtube.com")
            opts = make_opts(
                str(tmp_dir / "%(autonumber)03d - %(title)s.%(ext)s"), ignore_errors=True
            )
            status("Liste okunuyor…")
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(yt_url, download=True)
            except DownloadCancelled:
                raise Cancelled() from None
            title = (info or {}).get("title") or "playlist"

        if cancel.is_set():
            raise Cancelled()

        mp3_files = sorted(tmp_dir.glob("*.mp3"))
        if not mp3_files:
            if spotify_mode:
                raise RuntimeError(
                    "Hiç şarkı indirilemedi. İnternet bağlantını kontrol edip tekrar dene."
                )
            raise RuntimeError(
                "Hiç şarkı indirilemedi. Link doğru mu, liste herkese açık mı kontrol et. "
                "Kendi hesabına özel listeler (Recap, Mix vb.) için 'Tarayıcı oturumu' "
                "seçeneğini kullan."
            )

        out_dir.mkdir(parents=True, exist_ok=True)
        zip_path = unique_path(out_dir / f"{safe_name(title)}.zip")
        part_path = zip_path.with_name(zip_path.name + ".part")

        status("ZIP oluşturuluyor…")
        # MP3 zaten sikisik oldugu icin STORED (sikistirmasiz) daha hizli
        with zipfile.ZipFile(part_path, "w", zipfile.ZIP_STORED) as zf:
            for f in mp3_files:
                if cancel.is_set():
                    break
                zf.write(f, arcname=f.name)

        if cancel.is_set():
            part_path.unlink(missing_ok=True)
            raise Cancelled()

        os.replace(part_path, zip_path)
        progress(1.0)
        return zip_path, len(mp3_files)
