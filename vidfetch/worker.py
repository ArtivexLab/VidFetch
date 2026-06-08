import os
import threading
import queue
from typing import Optional, Dict, Any

_yt_dlp = None


def import_yt_dlp():
    global _yt_dlp
    if _yt_dlp is None:
        try:
            import yt_dlp as ytdlp
        except Exception as e:
            raise RuntimeError("yt-dlp is not installed. Run: pip install yt-dlp") from e
        _yt_dlp = ytdlp
    return _yt_dlp


class YTDLPWorker(threading.Thread):
    def __init__(
        self, url: str, out_dir: str, format_selector: str, quality: str,
        only_audio: bool, ui_events: "queue.Queue[dict]", stop_event: threading.Event,
        cookies_file: str = "", custom_ua: str = "", enable_playlist: bool = False
    ):
        super().__init__(daemon=True)
        self.url = url
        self.out_dir = out_dir
        self.format_selector = format_selector
        self.quality = quality
        self.only_audio = only_audio
        self.ui_events = ui_events
        self.stop_event = stop_event
        self.cookies_file = cookies_file
        self.custom_ua = custom_ua
        self.enable_playlist = enable_playlist

    def _build_format(self) -> str:
        if self.only_audio or self.format_selector == "MP3":
            return "bestaudio/best"
        if self.quality == "Best":
            return "bestvideo+bestaudio/best"
        res_map = {
            "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
            "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
            "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
        }
        return res_map.get(self.quality, "bestvideo+bestaudio/best")

    def run(self):
        ytdlp = import_yt_dlp()
        ydl_opts: Dict[str, Any] = {
            "outtmpl": os.path.join(self.out_dir, "%(title)s.%(ext)s"),
            "noplaylist": not self.enable_playlist,
            "progress_hooks": [self._progress_hook],
            "quiet": True,
            "no_warnings": True,
            "retries": 5,
            "concurrent_fragment_downloads": 5,
            "ignoreerrors": True,
        }

        if self.cookies_file and os.path.isfile(self.cookies_file):
            ydl_opts["cookiefile"] = self.cookies_file

        if self.custom_ua:
            ydl_opts["http_headers"] = {"User-Agent": self.custom_ua}
        else:
            ydl_opts["http_headers"] = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }

        fmt = self._build_format()
        ydl_opts["format"] = fmt

        postprocessors = []
        if self.only_audio or self.format_selector == "MP3":
            postprocessors.append({
                "key": "FFmpegAudioConvertor",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            })
        elif self.format_selector == "MP4":
            postprocessors.append({
                "key": "FFmpegVideoConvertor",
                "preferedformat": "mp4",
            })
        elif self.format_selector == "WebM":
            postprocessors.append({
                "key": "FFmpegVideoConvertor",
                "preferedformat": "webm",
            })
        if postprocessors:
            ydl_opts["postprocessors"] = postprocessors

        ydl_opts["merge_output_format"] = (
            self.format_selector.lower()
            if self.format_selector in ("MP4", "WebM")
            else None
        )

        try:
            with ytdlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
            self.ui_events.put({"type": "done", "success": True})
        except Exception as e:
            self.ui_events.put({"type": "done", "success": False, "error": str(e)})

    def _progress_hook(self, d: Dict[str, Any]):
        if self.stop_event.is_set():
            raise KeyboardInterrupt("Cancelled by user")

        status = d.get("status")
        if status in ("downloading", "finished"):
            total_bytes = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes")
            speed = d.get("speed")
            eta = d.get("eta")
            percent = 0.0
            if total_bytes and downloaded:
                try:
                    percent = float(downloaded) / float(total_bytes) * 100.0
                except Exception:
                    percent = 0.0
            if status == "finished":
                percent = 100.0
                speed = None
                eta = 0
            self.ui_events.put({
                "type": "progress",
                "percent": percent,
                "downloaded": downloaded,
                "total": total_bytes,
                "speed": speed,
                "eta": eta,
                "phase": status,
            })


class DownloadManager:
    def __init__(self, max_concurrent: int = 1):
        self.max_concurrent = max_concurrent
        self.active: list[YTDLPWorker] = []
        self.queue_list: list[dict] = []
        self.lock = threading.Lock()

    def add(self, params: dict):
        with self.lock:
            if len(self.active) < self.max_concurrent:
                worker = YTDLPWorker(**params)
                worker.start()
                self.active.append(worker)
            else:
                self.queue_list.append(params)

    def check_queue(self):
        with self.lock:
            self.active = [w for w in self.active if w.is_alive()]
            while self.queue_list and len(self.active) < self.max_concurrent:
                params = self.queue_list.pop(0)
                worker = YTDLPWorker(**params)
                worker.start()
                self.active.append(worker)

    def cancel_all(self):
        with self.lock:
            for w in self.active:
                if w.is_alive():
                    w.stop_event.set()
            self.queue_list.clear()

    @property
    def queue_size(self):
        with self.lock:
            return len(self.queue_list)

    @property
    def active_count(self):
        with self.lock:
            self.active = [w for w in self.active if w.is_alive()]
            return len(self.active)
