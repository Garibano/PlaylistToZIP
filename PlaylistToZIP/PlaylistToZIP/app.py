#!/usr/bin/env python3
"""YT Music -> MP3 ZIP: masaüstü uygulaması (Tkinter)."""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import downloader
import ffmpeg_setup

APP_TITLE = "YT Music → MP3 ZIP"
VERSION = "1.0.0"

QUALITIES = ["128 kbps", "192 kbps", "256 kbps", "320 kbps"]
BROWSERS = ["Kullanma", "Chrome", "Edge", "Firefox", "Brave"]


class App:
    def __init__(self) -> None:
        self._enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.title(f"{APP_TITLE}  v{VERSION}")
        self.root.minsize(660, 560)

        self.events: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self.cancel = threading.Event()
        self.worker: threading.Thread | None = None
        self.ffmpeg_path: str | None = None
        self.last_zip: Path | None = None

        self._setup_style()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(100, self._poll)
        self._start_ffmpeg_check()

    # ------------------------------------------------------------------ UI
    @staticmethod
    def _enable_dpi_awareness() -> None:
        if os.name != "nt":
            return
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass

    def _setup_style(self) -> None:
        style = ttk.Style()
        for theme in ("vista", "clam"):
            if theme in style.theme_names():
                style.theme_use(theme)
                break
        if os.name == "nt":
            tkfont.nametofont("TkDefaultFont").configure(family="Segoe UI", size=10)
            tkfont.nametofont("TkTextFont").configure(family="Segoe UI", size=10)
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
        style.configure("Hint.TLabel", foreground="#666666")
        style.configure("Start.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 6))

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(6, weight=1)

        ttk.Label(main, text=APP_TITLE, style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            main,
            text="YouTube Music, YouTube ve Spotify listelerini MP3 olarak indirip tek bir ZIP'e koyar.",
            style="Hint.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 12))

        # --- Link
        link_box = ttk.LabelFrame(
            main, text="Oynatma listesi linki (YouTube Music, YouTube veya Spotify)", padding=10
        )
        link_box.grid(row=2, column=0, sticky="ew")
        link_box.columnconfigure(0, weight=1)
        self.url_var = tk.StringVar()
        self.url_entry = ttk.Entry(link_box, textvariable=self.url_var)
        self.url_entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(link_box, text="Yapıştır", command=self._paste).grid(
            row=0, column=1, padx=(8, 0)
        )
        self.url_entry.bind("<Return>", lambda _e: self._start())

        # --- Ayarlar
        opt_box = ttk.LabelFrame(main, text="Ayarlar", padding=10)
        opt_box.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        opt_box.columnconfigure(1, weight=1)

        ttk.Label(opt_box, text="MP3 kalitesi").grid(row=0, column=0, sticky="w", pady=3)
        self.quality_var = tk.StringVar(value="192 kbps")
        ttk.Combobox(
            opt_box, textvariable=self.quality_var, values=QUALITIES, state="readonly", width=14
        ).grid(row=0, column=1, sticky="w", padx=(10, 0))

        ttk.Label(opt_box, text="Tarayıcı oturumu").grid(row=1, column=0, sticky="w", pady=3)
        self.browser_var = tk.StringVar(value="Kullanma")
        ttk.Combobox(
            opt_box, textvariable=self.browser_var, values=BROWSERS, state="readonly", width=14
        ).grid(row=1, column=1, sticky="w", padx=(10, 0))
        ttk.Label(
            opt_box,
            text="YouTube'daki özel listeler için (Spotify'da gerekmez). Tarayıcıyı kapatman gerekebilir.",
            style="Hint.TLabel",
        ).grid(row=2, column=1, sticky="w", padx=(10, 0))

        ttk.Label(opt_box, text="Kayıt klasörü").grid(row=3, column=0, sticky="w", pady=(8, 3))
        dir_row = ttk.Frame(opt_box)
        dir_row.grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=(8, 3))
        dir_row.columnconfigure(0, weight=1)
        default_dir = Path.home() / "Downloads"
        if not default_dir.is_dir():
            default_dir = Path.home()
        self.dir_var = tk.StringVar(value=str(default_dir))
        ttk.Entry(dir_row, textvariable=self.dir_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(dir_row, text="Seç…", command=self._choose_dir).grid(
            row=0, column=1, padx=(8, 0)
        )

        # --- Butonlar
        btn_row = ttk.Frame(main)
        btn_row.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        self.start_btn = ttk.Button(
            btn_row, text="İndir ve ZIP'le", style="Start.TButton", command=self._start
        )
        self.start_btn.pack(side="left")
        self.cancel_btn = ttk.Button(btn_row, text="İptal", command=self._cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=(8, 0))
        self.open_btn = ttk.Button(
            btn_row, text="ZIP'i klasörde göster", command=self._open_zip, state="disabled"
        )
        self.open_btn.pack(side="right")

        # --- Ilerleme
        prog = ttk.Frame(main)
        prog.grid(row=5, column=0, sticky="ew", pady=(12, 0))
        prog.columnconfigure(0, weight=1)
        self.progress = ttk.Progressbar(prog, maximum=100, mode="determinate")
        self.progress.grid(row=0, column=0, sticky="ew")
        self.status_var = tk.StringVar(value="Hazırlanıyor…")
        ttk.Label(prog, textvariable=self.status_var).grid(row=1, column=0, sticky="w", pady=(4, 0))

        # --- Log
        log_box = ttk.LabelFrame(main, text="Kayıt", padding=6)
        log_box.grid(row=6, column=0, sticky="nsew", pady=(10, 0))
        log_box.columnconfigure(0, weight=1)
        log_box.rowconfigure(0, weight=1)
        self.log_text = tk.Text(
            log_box, height=9, wrap="word", state="disabled", relief="flat", borderwidth=0
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(log_box, command=self.log_text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scroll.set)

        self.url_entry.focus_set()

    # ------------------------------------------------------------- helpers
    def _post(self, kind: str, value: object = None) -> None:
        self.events.put((kind, value))

    def _log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_busy(self, busy: bool) -> None:
        self.start_btn.configure(state="disabled" if busy else "normal")
        self.cancel_btn.configure(state="normal" if busy else "disabled")

    def _paste(self) -> None:
        try:
            self.url_var.set(self.root.clipboard_get().strip())
        except tk.TclError:
            pass

    def _choose_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.dir_var.get() or str(Path.home()))
        if chosen:
            self.dir_var.set(chosen)

    def _open_zip(self) -> None:
        if not self.last_zip or not self.last_zip.exists():
            return
        try:
            if os.name == "nt":
                subprocess.Popen(["explorer", "/select,", str(self.last_zip)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(self.last_zip)])
            else:
                subprocess.Popen(["xdg-open", str(self.last_zip.parent)])
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Klasör açılamadı: {exc}")

    # -------------------------------------------------------------- ffmpeg
    def _start_ffmpeg_check(self) -> None:
        self._set_busy(True)
        self.cancel_btn.configure(state="disabled")
        self.progress.configure(value=0)
        self.status_var.set("ffmpeg kontrol ediliyor…")

        def work() -> None:
            try:
                path = ffmpeg_setup.find_ffmpeg()
                if path:
                    self._post("log", f"ffmpeg bulundu: {path}")
                else:
                    self._post("status", "ffmpeg bulunamadı, indiriliyor (yalnızca ilk seferde)…")
                    self._post("log", "ffmpeg bulunamadı, otomatik indiriliyor…")
                    path = ffmpeg_setup.ensure_ffmpeg(
                        progress=lambda f: self._post("progress", f),
                        log=lambda m: self._post("log", m),
                    )
                    self._post("log", "ffmpeg kuruldu.")
                self._post("ffmpeg_ready", path)
            except Exception as exc:  # noqa: BLE001
                self._post("ffmpeg_failed", str(exc))

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ download
    def _start(self) -> None:
        if str(self.start_btn.cget("state")) == "disabled":
            return

        url = self.url_var.get().strip()
        if not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning(APP_TITLE, "Lütfen geçerli bir oynatma listesi linki gir.")
            return

        if not self.ffmpeg_path:
            self._start_ffmpeg_check()
            return

        out_dir = Path(self.dir_var.get()).expanduser()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Kayıt klasörü oluşturulamadı:\n{exc}")
            return

        quality = self.quality_var.get().split()[0]
        browser = self.browser_var.get()
        cookies = None if browser == "Kullanma" else browser.lower()

        self.cancel.clear()
        self.last_zip = None
        self.open_btn.configure(state="disabled")
        self.progress.configure(value=0)
        self._set_busy(True)
        self._log(f"Başlıyor: {url}")

        def work() -> None:
            try:
                result = downloader.download_playlist_zip(
                    url=url,
                    out_dir=out_dir,
                    quality=quality,
                    ffmpeg_path=self.ffmpeg_path,
                    cookies_browser=cookies,
                    on_log=lambda m: self._post("log", m),
                    on_progress=lambda f: self._post("progress", f),
                    on_status=lambda m: self._post("status", m),
                    cancel_event=self.cancel,
                )
                self._post("done", result)
            except downloader.Cancelled:
                self._post("cancelled")
            except Exception as exc:  # noqa: BLE001
                self._post("error", str(exc))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def _cancel(self) -> None:
        self.cancel.set()
        self.cancel_btn.configure(state="disabled")
        self.status_var.set("İptal ediliyor…")

    # ----------------------------------------------------------- event loop
    def _poll(self) -> None:
        try:
            while True:
                kind, value = self.events.get_nowait()
                self._handle(kind, value)
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _handle(self, kind: str, value: object) -> None:
        if kind == "log":
            self._log(str(value))
        elif kind == "progress":
            self.progress.configure(value=float(value) * 100)  # type: ignore[arg-type]
        elif kind == "status":
            self.status_var.set(str(value))
        elif kind == "ffmpeg_ready":
            self.ffmpeg_path = str(value)
            self.progress.configure(value=0)
            self.status_var.set("Hazır. Linki yapıştırıp 'İndir ve ZIP'le'ye bas.")
            self._log("Hazır.")
            self._set_busy(False)
        elif kind == "ffmpeg_failed":
            self.ffmpeg_path = None
            self.progress.configure(value=0)
            self.status_var.set("ffmpeg kurulamadı. İnternetini kontrol edip tekrar dene.")
            self._log(f"HATA: {value}")
            self._set_busy(False)
        elif kind == "done":
            zip_path, count = value  # type: ignore[misc]
            self.last_zip = zip_path
            self.progress.configure(value=100)
            self.status_var.set(f"Tamam! {count} şarkı → {zip_path.name}")
            self._log(f"Tamam! {count} şarkı → {zip_path}")
            self.open_btn.configure(state="normal")
            self._set_busy(False)
            messagebox.showinfo(APP_TITLE, f"{count} şarkı indirildi.\n\n{zip_path}")
        elif kind == "cancelled":
            self.progress.configure(value=0)
            self.status_var.set("İptal edildi.")
            self._log("İptal edildi.")
            self._set_busy(False)
        elif kind == "error":
            self.progress.configure(value=0)
            self.status_var.set("Bir hata oluştu.")
            self._log(f"HATA: {value}")
            self._set_busy(False)
            messagebox.showerror(APP_TITLE, str(value))

    def _on_close(self) -> None:
        self.cancel.set()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> int:
    # Kurulum sihirbazi bunu cagirir: ffmpeg yoksa indirir, varsa hicbir sey yapmaz.
    if "--install-ffmpeg" in sys.argv:
        try:
            ffmpeg_setup.ensure_ffmpeg()
            return 0
        except Exception:  # noqa: BLE001
            return 1

    App().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
