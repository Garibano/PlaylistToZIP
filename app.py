"""Playlist to ZIP - YouTube / YT Music / Spotify listesi -> MP3 veya MP4, klasor veya ZIP."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading, urllib.request, webbrowser, zipfile
from pathlib import Path
import webview, yt_dlp

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
APPDIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else BASE
VERSION = (BASE / "version.txt").read_text().strip() if (BASE / "version.txt").exists() else "2.0.0"
REPO = "Garibano/PlaylistToZIP"
UA = {"User-Agent": "Mozilla/5.0 PlaylistToZIP"}

CONF = Path(os.environ.get("APPDATA") or Path.home()) / "PlaylistToZIP"

def load_settings():
    s = {}
    try: s = json.loads((CONF / "settings.json").read_text("utf-8"))
    except Exception: pass
    # ses dili ayrı dosyada: kurulum sihirbazı da buraya yazar
    try: s["lang"] = (CONF / "lang.txt").read_text("utf-8-sig").strip()
    except Exception: s["lang"] = ""
    return s

class Cancelled(Exception): pass

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return r.read().decode("utf-8", "replace")

def safe(name):
    return re.sub(r'[\\/:*?"<>|]+', "_", name or "").strip(" .")[:120] or "playlist"

def find_key(o, key):
    if isinstance(o, dict):
        if o.get(key): return o[key]
        o = list(o.values())
    if isinstance(o, list):
        for v in o:
            r = find_key(v, key)
            if r: return r

def spotify(kind, sid):
    html = get(f"https://open.spotify.com/embed/{kind}/{sid}")
    m = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m: raise RuntimeError("Spotify listesi okunamadı. Liste herkese açık mı?")
    ent = find_key(json.loads(m[1]), "entity") or {}
    tracks = ent.get("trackList") or [ent]
    qs = [f"{t.get('subtitle') or find_key(t.get('artists'), 'name') or ''} - {t.get('title') or t.get('name')}" for t in tracks]
    return ent.get("name") or ent.get("title") or "Spotify", qs

class Api:
    def __init__(self):
        self._cancel = threading.Event()
        self._busy = False
        self._win = None
        self._open = None

    def _emit(self, kind, data):
        self._win.evaluate_js(f"onEvent({json.dumps(kind)},{json.dumps(data)})")

    def info(self):
        return {"version": VERSION, "dir": str(Path.home() / "Downloads"), "settings": load_settings()}

    def save_settings(self, s):
        CONF.mkdir(parents=True, exist_ok=True)
        (CONF / "lang.txt").write_text(s.pop("lang", ""), "utf-8")
        (CONF / "settings.json").write_text(json.dumps(s), "utf-8")

    def tracks(self, url, browser=""):
        """Linkteki ilk videonun ses dillerini döndürür."""
        url = url.strip()
        if not url.startswith("http") or "spotify" in url: return []
        opts = {"quiet": True, "no_warnings": True, "ignoreerrors": True, "playlist_items": "1",
                "js_runtimes": {"deno": {"path": str(APPDIR / "bin" / "deno.exe")}}}
        if browser: opts["cookiesfrombrowser"] = (browser,)
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                i = y.extract_info(url, download=False) or {}
            if "entries" in i: i = next((e for e in i["entries"] if e), {})
            return sorted({f["language"] for f in i.get("formats", [])
                           if f.get("language") and f.get("acodec") != "none"})
        except Exception:
            return []

    def pick_dir(self):
        r = self._win.create_file_dialog(webview.FOLDER_DIALOG)
        return r[0] if r else None

    def auto_update(self):
        """Yeni surum varsa kurulumu indirip sessizce calistirir. Hata olursa uygulama normal acilir."""
        if not getattr(sys, "frozen", False): return
        try:
            d = json.loads(get(f"https://api.github.com/repos/{REPO}/releases/latest"))
            ver = lambda v: tuple(int(x) for x in re.findall(r"\d+", v)[:3])
            if ver(d["tag_name"]) <= ver(VERSION): return
            asset = next(a for a in d["assets"] if a["name"] == "PlaylistToZIP-Setup.exe")
            self._emit("status", f"{d['tag_name']} indiriliyor, uygulama yeniden açılacak…")
            path = Path(tempfile.mkdtemp()) / asset["name"]
            req = urllib.request.Request(asset["browser_download_url"], headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
                shutil.copyfileobj(r, f)
            digest = asset.get("digest")
            if digest and digest != "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest():
                raise RuntimeError("dosya bozuk")
            subprocess.Popen([str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS", "/NORESTART"])
            threading.Timer(0.5, self._win.destroy).start()
            return True
        except Exception:
            self._emit("status", "Güncelleme yapılamadı, mevcut sürümle devam ediliyor.")

    def open_folder(self):
        if self._open: os.startfile(self._open)

    def cancel(self):
        self._cancel.set()

    def start(self, o):
        if self._busy: return
        self._busy = True
        self._cancel.clear()
        threading.Thread(target=self._run, args=(o,), daemon=True).start()

    def _run(self, o):
        try:
            self._download(o)
        except Exception as e:
            cancelled = self._cancel.is_set()
            self._emit("error", "İptal edildi." if cancelled else str(e))
        finally:
            self._busy = False

    def _download(self, o):
        url, mp4, q = o["url"].strip(), o["format"] == "mp4", int(o["quality"])
        if not url.lower().startswith(("http://", "https://", "spotify:")):
            raise ValueError("Geçerli bir link yapıştır.")
        out = Path(o["dir"]); out.mkdir(parents=True, exist_ok=True)

        def hook(d):
            if self._cancel.is_set(): raise yt_dlp.utils.DownloadCancelled()
            if d["status"] == "downloading":
                i = d.get("info_dict", {})
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                frac = d.get("downloaded_bytes", 0) / total if total else 0
                self._emit("progress", {"title": i.get("title", ""), "frac": frac,
                    "index": i.get("playlist_index"), "count": i.get("n_entries")})

        with tempfile.TemporaryDirectory(prefix="ytmp3zip_") as tmp:
            opts = {"quiet": True, "no_warnings": True, "noprogress": True, "ignoreerrors": True,
                    "windowsfilenames": True, "retries": 5, "fragment_retries": 5,
                    "progress_hooks": [hook], "ffmpeg_location": str(APPDIR / "bin"),
                    "js_runtimes": {"deno": {"path": str(APPDIR / "bin" / "deno.exe")}}}
            if o.get("browser"): opts["cookiesfrombrowser"] = (o["browser"],)
            if mp4:
                opts.update(format="bv*+ba/b", merge_output_format="mp4",
                            format_sort=[f"res:{q}", "vcodec:h264", "acodec:m4a"],
                            postprocessors=[{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"},
                                            {"key": "FFmpegMetadata"}])
            else:
                opts.update(format="bestaudio/best", writethumbnail=True, postprocessors=[
                    {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": str(q)},
                    {"key": "FFmpegMetadata"}, {"key": "EmbedThumbnail"}])

            lang = re.sub(r"[^A-Za-z-]", "", o.get("lang", ""))
            if lang:  # seçilen dil yoksa orijinal sese düşer
                pick = f"[language^={lang}]"
                opts["format"] = (f"bv+ba{pick}/b{pick}/bv*+ba/b" if mp4
                                  else f"ba{pick}/b{pick}/ba/b")

            sp = re.search(r"(?:open\.spotify\.com/(?:intl-[\w-]+/)?|spotify:)(playlist|album|track)[/:](\w+)", url)
            title = "playlist"
            if sp:
                title, queries = spotify(*sp.groups())
                for n, query in enumerate(queries, 1):
                    if self._cancel.is_set(): raise Cancelled()
                    self._emit("progress", {"title": query, "frac": 0, "index": n, "count": len(queries)})
                    opts["outtmpl"] = os.path.join(tmp, f"{n:03d} - %(title)s.%(ext)s")
                    with yt_dlp.YoutubeDL({**opts, "progress_hooks": [lambda d: self._check()]}) as y:
                        y.download([f"ytsearch1:{query} audio"])
            else:
                opts["outtmpl"] = os.path.join(tmp, "%(autonumber)03d - %(title)s.%(ext)s")
                with yt_dlp.YoutubeDL(opts) as y:
                    info = y.extract_info(url, download=True)
                    title = (info or {}).get("title") or title

            files = sorted(Path(tmp).glob("*.mp4" if mp4 else "*.mp3"))
            if self._cancel.is_set(): raise Cancelled()
            if not files: raise RuntimeError("Hiçbir dosya indirilemedi. Linki ve internetini kontrol et.")
            as_zip = o["output"] == "zip"
            ext = ".zip" if as_zip else ""
            dest, n = out / f"{safe(title)}{ext}", 2
            while dest.exists():
                dest = out / f"{safe(title)} ({n}){ext}"; n += 1
            if as_zip:
                self._emit("status", "ZIP oluşturuluyor…")
                with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
                    for f in files: z.write(f, f.name)
            else:
                dest.mkdir()
                for f in files: shutil.move(str(f), str(dest / f.name))
            self._open = out if as_zip else dest
            self._emit("done", f"{len(files)} dosya hazır: {dest.name}")

    def _check(self):
        if self._cancel.is_set(): raise yt_dlp.utils.DownloadCancelled()

if __name__ == "__main__":
    api = Api()
    api._win = webview.create_window("Playlist to ZIP", str(BASE / "ui.html"), js_api=api,
                                     width=760, height=640, min_size=(560, 560))
    webview.start()
