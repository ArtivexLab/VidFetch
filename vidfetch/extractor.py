import re
import threading
import io
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, urljoin

import customtkinter as ctk
from tkinter import filedialog
from PIL import Image, ImageTk
import requests
from bs4 import BeautifulSoup


class ThumbnailPanel(ctk.CTkFrame):
    def __init__(self, master, app_ref):
        super().__init__(master, corner_radius=16, border_width=1,
                         border_color=("#D0D5DC", "#2A2D35"),
                         fg_color=("#F0F2F5", "#161A22"))
        self.app = app_ref
        self._ = app_ref._
        self.current_thumbnail_url = None
        self.video_title = ""
        self.thumbnails_list = []
        self.batch_results = []
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.current_image_ref = None

        self.platform_patterns = {
            'youtube': r'youtube\.com/watch\?v=|youtu\.be/',
            'tiktok': r'tiktok\.com/',
            'instagram': r'instagram\.com/(reel|p)/',
            'vimeo': r'vimeo\.com/',
            'twitter': r'twitter\.com.*status|twitter\.com.*video',
            'facebook': r'facebook\.com.*video',
        }

        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(
            self, text=self._("extract_title"),
            font=ctk.CTkFont(size=18, weight="bold")
        ).pack(anchor="w", padx=20, pady=(16, 4))

        ctk.CTkLabel(
            self, text=self._("extract_subtitle"),
            font=ctk.CTkFont(size=12), text_color=("#667380", "#97A3AF")
        ).pack(anchor="w", padx=20, pady=(0, 12))

        url_frame = ctk.CTkFrame(self, fg_color="transparent")
        url_frame.pack(fill="x", padx=20, pady=(0, 12))

        self.url_entry = ctk.CTkEntry(
            url_frame, placeholder_text=self._("extract_placeholder"),
            height=40, font=ctk.CTkFont(size=13)
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.extract_btn = ctk.CTkButton(
            url_frame, text=self._("extract_btn"), command=self.start_extraction,
            height=40, font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#059669", hover_color="#047857",
            text_color="#FFFFFF"
        )
        self.extract_btn.pack(side="left")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        left = ctk.CTkScrollableFrame(content, corner_radius=12,
                                       border_width=1, border_color=("#D0D5DC", "#2A2D35"))
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        ctk.CTkLabel(left, text=self._("extract_preview"),
                     font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(pady=(12, 8))

        self.image_container = ctk.CTkFrame(left, height=280, corner_radius=12,
                                             border_width=1, border_color=("#D0D5DC", "#2A2D35"))
        self.image_container.pack(fill="x", padx=12, pady=(0, 8))
        self.image_container.pack_propagate(False)

        self.image_label = ctk.CTkLabel(
            self.image_container, text=self._("extract_empty"),
            font=ctk.CTkFont(size=14)
        )
        self.image_label.pack(expand=True, fill="both")

        card_actions = ctk.CTkFrame(left, fg_color="transparent")
        card_actions.pack(fill="x", padx=12, pady=(0, 12))

        self.save_btn = ctk.CTkButton(
            card_actions, text=self._("extract_save_btn"), command=self.save_thumbnail,
            height=38, fg_color="#059669", hover_color="#047857",
            text_color="#FFFFFF", state="disabled"
        )
        self.save_btn.pack(side="left", padx=(0, 8), expand=True, fill="x")

        self.copy_btn = ctk.CTkButton(
            card_actions, text=self._("extract_copy_btn"), command=self.copy_url,
            height=38, fg_color="#6366F1", hover_color="#4F46E5",
            text_color="#FFFFFF", state="disabled"
        )
        self.copy_btn.pack(side="left", expand=True, fill="x")

        right = ctk.CTkFrame(content, width=300, border_width=1,
                              border_color=("#D0D5DC", "#2A2D35"), corner_radius=12)
        right.pack(side="left", fill="y", padx=(8, 0))
        right.pack_propagate(False)

        ctk.CTkLabel(right, text=self._("extract_list_title"),
                     font=ctk.CTkFont(size=14, weight="bold")
                     ).pack(pady=(12, 8))

        self.thumbs_listbox = ctk.CTkTextbox(right, font=ctk.CTkFont(size=12))
        self.thumbs_listbox.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        ctk.CTkLabel(right, text=self._("extract_hint"),
                     font=ctk.CTkFont(size=11), text_color=("#667380", "#97A3AF")
                     ).pack(pady=(0, 12))

    def detect_platform(self, url):
        for platform, pattern in self.platform_patterns.items():
            if re.search(pattern, url, re.IGNORECASE):
                return platform.title()
        return "Unknown"

    def get_best_thumbnail(self, thumbnails):
        if not thumbnails:
            return None
        scored = []
        priority = {'maxresdefault': 5, 'hqdefault': 4, 'sddefault': 3, 'mqdefault': 2, 'default': 1}
        for thumb in thumbnails:
            score = 0
            url = thumb.get('url', '')
            for kw, prio in priority.items():
                if kw in url.lower():
                    score += prio * 10
                    break
            h = thumb.get('height', 0) or 0
            w = thumb.get('width', 0) or 0
            score += (h * w) / 100000 + h / 100
            scored.append((score, thumb))
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1].get('url') if scored else None

    def extract_with_ytdlp(self, urls):
        try:
            from yt_dlp import YoutubeDL
        except ImportError:
            return [{'url': u, 'title': 'Error', 'platform': self.detect_platform(u),
                     'error': 'yt-dlp not installed', 'thumbnails': []} for u in urls]

        results = []
        opts = {'quiet': True, 'no_warnings': True, 'extract_flat': False, 'ignoreerrors': True}
        import os
        if self.app.settings.get("use_cookies") and os.path.isfile(
            self.app.settings.get("cookies_file", "")
        ):
            opts["cookiefile"] = self.app.settings["cookies_file"]

        for url in urls:
            try:
                with YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                    if info:
                        thumbnails = info.get('thumbnails', [])
                        if not thumbnails and info.get('thumbnail'):
                            thumbnails = [{'url': info['thumbnail']}]
                        results.append({
                            'url': url, 'title': info.get('title', 'Unknown'),
                            'platform': self.detect_platform(url),
                            'thumbnails': thumbnails, 'thumbnail': info.get('thumbnail'),
                        })
            except Exception as e:
                results.append({
                    'url': url, 'title': 'Error', 'platform': self.detect_platform(url),
                    'error': str(e), 'thumbnails': [],
                })
        return results

    def fallback_extraction(self, url):
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            resp = requests.get(url, headers=headers, timeout=12)
            soup = BeautifulSoup(resp.text, 'html.parser')
            selectors = [
                'meta[property="og:image"]', 'meta[name="twitter:image"]',
                'meta[property="og:image:secure_url"]', 'meta[itemprop="image"]',
                'meta[name="image"]',
            ]
            for sel in selectors:
                el = soup.select_one(sel)
                if el:
                    img_url = el.get('content') or el.get('href')
                    if img_url:
                        if not img_url.startswith('http'):
                            img_url = urljoin(url, img_url)
                        if self._is_valid_image_url(img_url):
                            return img_url
        except Exception:
            pass
        return None

    def _is_valid_image_url(self, url):
        valid_ext = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp'}
        ext = Path(urlparse(url).path).suffix.lower()
        return ext in valid_ext

    def start_extraction(self):
        urls_text = self.url_entry.get().strip()
        if not urls_text:
            return
        urls = [u.strip() for u in urls_text.split('\n') if u.strip()]
        if not urls:
            return
        self.extract_btn.configure(state="disabled", text=self._("extract_loading"))
        self.save_btn.configure(state="disabled")
        self.copy_btn.configure(state="disabled")
        self.image_label.configure(text=self._("extract_loading"))
        self.current_image_ref = None

        thread = threading.Thread(target=self._run_extraction, args=(urls,))
        thread.daemon = True
        thread.start()

    def _run_extraction(self, urls):
        try:
            results = self.executor.submit(self.extract_with_ytdlp, urls).result()
            final = []
            for result in results:
                if not result.get('thumbnails') and not result.get('thumbnail'):
                    fb = self.fallback_extraction(result['url'])
                    if fb:
                        result['thumbnails'] = [{'url': fb}]
                best = self.get_best_thumbnail(result['thumbnails']) or result.get('thumbnail')
                result['best_thumbnail'] = best
                final.append(result)
            self.app.after(0, lambda: self._on_complete(final))
        except Exception as e:
            self.app.after(0, lambda: self._on_error(str(e)))

    def _on_complete(self, results):
        self.thumbnails_list = []
        self.thumbs_listbox.configure(state="normal")
        self.thumbs_listbox.delete("1.0", "end")
        self.batch_results = results

        if len(results) == 1:
            self._display_single(results[0])
        else:
            for idx, res in enumerate(results):
                title = (res.get('title', 'Unknown')[:60] + '...') if len(res.get('title', '')) > 60 else res.get('title', 'Unknown')
                self.thumbs_listbox.insert("end", f"{idx+1}. [{res['platform']}] {title}\n")

        self.extract_btn.configure(state="normal", text=self._("extract_btn"))
        self.app.snackbar.show(
            self._("snackbar_extract_done") if len(results) > 0
            else self._("extract_no_thumbs")
        )

    def _on_error(self, error_msg):
        self.extract_btn.configure(state="normal", text=self._("extract_btn"))
        self.image_label.configure(text=f"\u274c {error_msg[:60]}")
        self.app.snackbar.show(self._("snackbar_extract_fail"), success=False)

    def _display_single(self, result):
        self.video_title = result['title']
        self.current_thumbnail_url = result['best_thumbnail']
        self.thumbnails_list = result['thumbnails']

        self.thumbs_listbox.delete("1.0", "end")
        if self.thumbnails_list:
            for i, thumb in enumerate(self.thumbnails_list[:10]):
                url = thumb.get('url', '')
                w = thumb.get('width', '?')
                h = thumb.get('height', '?')
                self.thumbs_listbox.insert("end", f"{i+1}. {w}x{h} - {url[-40:]}\n")

        if self.current_thumbnail_url:
            self._load_preview(self.current_thumbnail_url)

    def _load_preview(self, url):
        self.image_label.configure(text=self._("preview_loading"))
        self.save_btn.configure(state="disabled")
        self.copy_btn.configure(state="disabled")

        def load():
            try:
                r = requests.get(url, stream=True, timeout=15)
                if r.status_code == 200:
                    img = Image.open(io.BytesIO(r.content))
                    img.thumbnail((420, 280), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    self.app.after(0, lambda: self._show_image(photo, img))
                else:
                    raise Exception(f"HTTP {r.status_code}")
            except Exception as e:
                self.app.after(0, lambda: self._show_error(str(e)))
        threading.Thread(target=load, daemon=True).start()

    def _show_image(self, photo, img):
        self.image_label.configure(image=photo, text="")
        self.current_image_ref = photo
        self._cached_img = img
        self.save_btn.configure(state="normal")
        self.copy_btn.configure(state="normal")

    def _show_error(self, msg):
        self.image_label.configure(text=f"\u274c {msg}")
        self.save_btn.configure(state="disabled")
        self.copy_btn.configure(state="disabled")

    def save_thumbnail(self):
        if not self.current_thumbnail_url:
            return
        safe_title = re.sub(r'[\\/*?:"<>|]', "", self.video_title)[:40] or "thumbnail"
        filename = filedialog.asksaveasfilename(
            defaultextension=".png",
            initialfile=f"{safe_title}.png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("WebP", "*.webp")]
        )
        if filename:
            try:
                r = requests.get(self.current_thumbnail_url, stream=True, timeout=15)
                img = Image.open(io.BytesIO(r.content))
                ext = Path(filename).suffix.lower()
                if ext == '.webp':
                    img.save(filename, 'WEBP', quality=95)
                elif ext in ('.jpg', '.jpeg'):
                    img.convert('RGB').save(filename, 'JPEG', quality=95)
                else:
                    img.save(filename, 'PNG')
                self.app.snackbar.show(
                    self._("snackbar_saved", name=Path(filename).name))
            except Exception as e:
                self.app.snackbar.show(
                    self._("snackbar_save_fail", error=str(e)[:30]), success=False)

    def copy_url(self):
        if not self.current_thumbnail_url:
            return
        try:
            self.app.clipboard_clear()
            self.app.clipboard_append(self.current_thumbnail_url)
            self.app.snackbar.show(self._("snackbar_url_copied"))
        except Exception:
            pass
