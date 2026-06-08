import os
import sys
import json
import subprocess
from datetime import timedelta
from typing import Optional

from vidfetch.i18n import detect_system_language


APP_NAME = "VidFetch"
APP_ID = "vidfetch"
APP_VERSION = "2.0.0"
DATA_DIR = os.path.join(os.path.expanduser("~"), f".{APP_ID}")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")


def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def load_json(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path: str, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def human_size(num_bytes: Optional[float]) -> str:
    if num_bytes is None:
        return "?"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    n = float(num_bytes)
    while n >= 1024 and i < len(units) - 1:
        n /= 1024.0
        i += 1
    return f"{n:.1f} {units[i]}"


def human_timedelta(seconds: Optional[float]) -> str:
    if seconds is None:
        return "?"
    try:
        return str(timedelta(seconds=int(max(0, seconds))))
    except Exception:
        return "?"


def check_ytdlp_update():
    # If the app is frozen, do a web request check instead of pip command line
    if getattr(sys, 'frozen', False):
        try:
            import yt_dlp
            import requests
            current_ver = getattr(yt_dlp, "__version__", "")
            if not current_ver:
                return False
            r = requests.get("https://pypi.org/pypi/yt-dlp/json", timeout=6)
            if r.status_code == 200:
                latest_ver = r.json()["info"]["version"]
                return latest_ver > current_ver
        except Exception:
            pass
        return False

    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-U", "yt-dlp", "--dry-run"],
            capture_output=True, text=True, timeout=15
        )
        if "Would install" in result.stdout or "Would install" in result.stderr:
            return True
        return False
    except Exception:
        return False


def get_ytdlp_version():
    try:
        import yt_dlp
        return getattr(yt_dlp, "__version__", "?")
    except Exception:
        return None


def _cookies_have_entries(path: str) -> bool:
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read(4096)
        for line in content.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "\t" in line:
                return True
        return False
    except Exception:
        return False


def extract_cookies_from_browser(browser: str = "chrome",
                                  output_path: Optional[str] = None) -> tuple[bool, str]:
    if output_path is None:
        output_path = os.path.join(DATA_DIR, "cookies.txt")
    ensure_data_dir()

    try:
        import yt_dlp
        ydl_opts = {
            'cookiesfrombrowser': (browser,),
            'quiet': True,
            'no_warnings': True,
        }
        ydl = yt_dlp.YoutubeDL(ydl_opts)
        ydl.cookiejar.save(output_path, ignore_discard=True, ignore_expires=True)
        if os.path.exists(output_path) and os.path.getsize(output_path) > 100 \
           and _cookies_have_entries(output_path):
            return True, output_path
        return False, "No valid cookies"
    except Exception as e:
        return False, str(e)


def auto_extract_cookies(output_path: Optional[str] = None) -> tuple[bool, str]:
    browsers = ["brave", "firefox", "firefox-esr", "chrome", "chromium", "edge", "opera"]
    for browser in browsers:
        ok, val = extract_cookies_from_browser(browser, output_path)
        if ok:
            return True, val
    return False, "No browser with YouTube cookies found"


DEFAULT_SETTINGS = {
    "theme": "System",
    "output_dir": os.path.join(os.path.expanduser("~"), "Downloads"),
    "last_format": "MP4",
    "last_quality": "Best",
    "language": detect_system_language(),
    "use_cookies": False,
    "cookies_file": "",
    "custom_user_agent": "",
    "enable_playlist": False,
    "max_concurrent": 1,
}
