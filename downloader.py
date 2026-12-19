# โมดูลวิเคราะห์ ค้นหา และดาวน์โหลดสื่อด้วย yt-dlp ผ่าน QThread
import html
import http.cookiejar
import os
import re
from urllib.parse import urljoin, urlsplit

import requests
import yt_dlp

from app_support import get_ffmpeg_location
from PyQt6.QtCore import QThread, pyqtSignal


# กำหนด HTTP Header เริ่มต้นสำหรับการเรียกหน้าเว็บ
DEFAULT_HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


# แปลงการตั้งค่า Cookies ของผู้ใช้เป็นตัวเลือกที่ yt-dlp เข้าใจ
def _apply_cookie_option(ydl_opts, cookies):
    """Apply either a cookies.txt path or a browser cookie profile to yt-dlp."""
    if not cookies:
        return
    if isinstance(cookies, (tuple, list)):
        if cookies and cookies[0]:
            ydl_opts["cookiesfrombrowser"] = tuple(cookies)
        return
    value = str(cookies).strip()
    if not value:
        return
    if value.startswith("browser:"):
        browser = value.split(":", 1)[1].strip().lower()
        if browser:
            ydl_opts["cookiesfrombrowser"] = (browser,)
        return
    if os.path.isfile(value):
        ydl_opts["cookiefile"] = value


# สร้างตัวเลือกพื้นฐานของ yt-dlp ที่ใช้ร่วมกันระหว่างงานต่าง ๆ
def _build_base_ydl_opts(cookies=None):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "playlist_items": "1",
        "socket_timeout": 25,
        "retries": 3,
        "http_headers": dict(DEFAULT_HTTP_HEADERS),
        "trim_file_name": 120,
        "ffmpeg_location": get_ffmpeg_location(),
    }
    _apply_cookie_option(opts, cookies)
    return opts


# เลือกข้อมูลรายการสื่อแรกจากผลลัพธ์ที่อาจเป็น Playlist หรือรายการซ้อนกัน
def _first_media_entry(info):
    """Unwrap playlist/carousel containers from extractors like X, IG, or generic embeds."""
    current = info
    while isinstance(current, dict) and current.get("entries"):
        entries = [item for item in (current.get("entries") or []) if isinstance(item, dict)]
        if not entries:
            break
        current = entries[0]
    return current


# กำหนดโดเมน Embed ที่ไม่ควรนำมาใช้เป็นแหล่งสื่อโดยตรง
IGNORED_EMBED_HOSTS = (
    "doubleclick.net",
    "googlesyndication.com",
    "googletagmanager.com",
    "google-analytics.com",
    "recaptcha.net",
    "accounts.google.com",
    "pagead2.",
    "adservice.",
    "facebook.com/plugins",
    "platform.twitter.com",
    "platform.x.com",
    "disqus.com",
)
# จำกัดขนาด HTML ที่จะอ่านในกระบวนการค้นหาลิงก์สำรอง
MAX_FALLBACK_HTML_BYTES = 2 * 1024 * 1024
# รวบรวมโดเมน X หรือ Twitter ที่ใช้ตรวจสอบและเลือกวิธีดึงข้อมูล
TWITTER_HOSTS = {
    "x.com", "www.x.com", "twitter.com", "www.twitter.com",
    "mobile.twitter.com", "fxtwitter.com", "vxtwitter.com",
}


# ตรวจสอบว่า URL เป็นโดเมนของ X หรือ Twitter หรือไม่
def _is_twitter_url(url):
    host = urlsplit(str(url or "")).netloc.lower().split(":", 1)[0]
    return host in TWITTER_HOSTS


# ปรับ URL ที่ดึงได้จากหน้าเว็บให้เป็นลิงก์สมบูรณ์
def _clean_extracted_url(page_url, raw_url):
    text = html.unescape(str(raw_url or "").strip()).replace("\\/", "/")
    if not text or text.startswith(("data:", "javascript:", "about:", "#")):
        return None
    resolved = urljoin(page_url, text)
    parsed = urlsplit(resolved)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    lowered = resolved.lower()
    if any(ignored in lowered for ignored in IGNORED_EMBED_HOSTS):
        return None
    return resolved


# ดึงชื่อเรื่องจาก HTML เพื่อใช้เป็นชื่อสำรองของรายการสื่อ
def _extract_html_title(html_text):
    meta_match = re.search(
        r'<meta\b[^>]+(?:property|name)\s*=\s*["\']og:title["\'][^>]+content\s*=\s*["\']([^"\']+)["\']',
        html_text,
        flags=re.IGNORECASE,
    )
    if meta_match:
        return html.unescape(meta_match.group(1)).strip()
    title_match = re.search(r"<title\b[^>]*>(.*?)</title>", html_text, flags=re.IGNORECASE | re.DOTALL)
    if title_match:
        return html.unescape(re.sub(r"\s+", " ", title_match.group(1))).strip()
    return ""


# ค้นหาลิงก์สื่อที่อาจฝังอยู่ใน HTML ของหน้าเว็บ
def _extract_html_candidates(page_url, html_text):
    """Discover direct media streams and embed iframe URLs inside a webpage."""
    normalized_html = str(html_text or "").replace("\\/", "/")
    direct_patterns = (
        r'<(?:video|source)\b[^>]+(?:src|data-src|data-lazy-src)\s*=\s*["\']([^"\']+)["\']',
        r'<meta\b[^>]+(?:property|name)\s*=\s*["\'](?:og:video(?::url|:secure_url)?|twitter:player:stream)["\'][^>]+content\s*=\s*["\']([^"\']+)["\']',
        r'(https?://[^\s"\'<>)]+?\.(?:mp4|m3u8|mpd|webm|mov|m4v|mp3|m4a)(?:\?[^\s"\'<>)]*)?)',
    )
    embed_patterns = (
        r'(https?://(?:www\.)?blogger\.com/video\.g\?token=[^\s"\'<>)]+)',
        r'<meta\b[^>]+(?:property|name)\s*=\s*["\']twitter:player["\'][^>]+content\s*=\s*["\']([^"\']+)["\']',
        r'<iframe\b[^>]+(?:src|data-src|data-lazy-src)\s*=\s*["\']([^"\']+)["\']',
    )
    candidates = []
    seen = {page_url}
    for pattern in (*direct_patterns, *embed_patterns):
        for match in re.findall(pattern, normalized_html, flags=re.IGNORECASE):
            cleaned = _clean_extracted_url(page_url, match)
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                candidates.append(cleaned)
    return candidates


# ตรวจสอบว่าหน้า HTML มีสัญญาณการบล็อกหรือระบบป้องกันบอตหรือไม่
def _is_anti_bot_html(html_text, status_code=200):
    lowered = str(html_text or "").lower()
    markers = (
        "cf-turnstile",
        "cf-browser-verification",
        "challenge-platform",
        "/cdn-cgi/challenge-platform",
        "just a moment...",
        "attention required! | cloudflare",
        "verify you are human",
    )
    if any(marker in lowered for marker in markers):
        return True
    return status_code in (403, 429, 503) and "cloudflare" in lowered


# เรียกหน้าเว็บพร้อม Header และ Cookies เพื่ออ่าน HTML สำหรับการดึงข้อมูลสำรอง
def _fetch_webpage_html(url, cookiefile=None):
    headers = dict(DEFAULT_HTTP_HEADERS)
    headers["Referer"] = url
    session = requests.Session()
    if cookiefile and os.path.isfile(cookiefile):
        jar = http.cookiejar.MozillaCookieJar()
        try:
            jar.load(cookiefile, ignore_discard=True, ignore_expires=True)
            session.cookies = jar
        except Exception:
            pass
    response = session.get(url, headers=headers, timeout=(8, 15), stream=True)
    content_type = response.headers.get("content-type", "").lower()
    if content_type and "html" not in content_type and "text/" not in content_type:
        if not response.ok:
            raise RuntimeError(f"Could not access this webpage (HTTP {response.status_code}).")
        return ""
    chunks = []
    total = 0
    for chunk in response.iter_content(chunk_size=64 * 1024):
        if not chunk:
            continue
        total += len(chunk)
        chunks.append(chunk)
        if total >= MAX_FALLBACK_HTML_BYTES:
            break
    encoding = response.encoding or "utf-8"
    body = b"".join(chunks).decode(encoding, errors="replace")
    if _is_anti_bot_html(body, response.status_code):
        raise RuntimeError(
            f"This website is gated by an anti-bot / Cloudflare verification challenge (HTTP {response.status_code}), "
            "so automated extraction cannot access it."
        )
    if not response.ok:
        raise RuntimeError(f"Could not access this webpage (HTTP {response.status_code}).")
    return body


# ลองวิธีดึงข้อมูลหลายแบบตามลำดับเมื่อวิธีหลักไม่สำเร็จ
def _extract_with_fallbacks(
    build_opts,
    url,
    download=False,
    fmt="mp4",
    status_cb=None,
    depth=0,
    visited=None,
    referer=None,
):
    """Run yt-dlp extraction with automatic X syndication and webpage embed fallbacks."""
    if visited is None:
        visited = set()
    visited.add(url)

    # เรียก yt-dlp หนึ่งรอบด้วย URL และตัวเลือกเฉพาะของวิธีดึงข้อมูลนั้น
    def run_once(target_url, extra_opts=None, req_referer=None):
        opts = build_opts()
        if req_referer:
            headers = dict(opts.get("http_headers") or {})
            headers["Referer"] = req_referer
            opts["http_headers"] = headers
        if extra_opts:
            opts.update(extra_opts)
        with yt_dlp.YoutubeDL(opts) as ydl:
            root_info = ydl.extract_info(target_url, download=download)
            entry_info = _first_media_entry(root_info)
            if not isinstance(entry_info, dict):
                raise RuntimeError("The source returned no downloadable media.")
            filename = (
                Downloader._resolve_downloaded_file(ydl, root_info, entry_info, fmt)
                if download else None
            )
            return root_info, entry_info, filename

    try:
        return run_once(url, req_referer=referer)
    except Exception as exc:
        lowered = str(exc).lower()

        if _is_twitter_url(url) and "no video could be found" in lowered:
            if status_cb:
                status_cb("Trying alternate X/Twitter endpoint…")
            try:
                return run_once(
                    url,
                    extra_opts={"extractor_args": {"twitter": {"api": ["syndication"]}}},
                    req_referer=referer,
                )
            except Exception as twitter_exc:
                if "no video could be found" in str(twitter_exc).lower():
                    raise RuntimeError(
                        "No video could be found in this X/Twitter post. "
                        "The post may contain only images/text, be age-restricted "
                        "(try Browser cookies), or have deleted/protected media."
                    ) from twitter_exc
                raise

        if "unsupported url" in lowered and depth < 2:
            if status_cb:
                status_cb("Scanning webpage for embedded video…")
            cookiefile = (build_opts() or {}).get("cookiefile")
            try:
                webpage_html = _fetch_webpage_html(url, cookiefile=cookiefile)
            except RuntimeError:
                raise
            except requests.RequestException as net_exc:
                raise RuntimeError(
                    f"Unsupported URL and webpage scan failed ({net_exc})."
                ) from net_exc
            if webpage_html:
                page_title = _extract_html_title(webpage_html)
                candidates = _extract_html_candidates(url, webpage_html)
                for candidate in candidates[:8]:
                    if candidate in visited:
                        continue
                    try:
                        root_info, entry_info, filename = _extract_with_fallbacks(
                            build_opts,
                            candidate,
                            download=download,
                            fmt=fmt,
                            status_cb=status_cb,
                            depth=depth + 1,
                            visited=visited,
                            referer=url,
                        )
                        if page_title and not entry_info.get("title"):
                            entry_info["title"] = page_title
                        return root_info, entry_info, filename
                    except Exception:
                        continue
            raise RuntimeError(
                "Unsupported URL: no downloadable video or supported embed was found on this webpage."
            ) from exc

        raise


# แปลงข้อผิดพลาดจาก yt-dlp ให้เป็นข้อความที่ผู้ใช้เข้าใจได้ง่ายขึ้น
def _format_yt_dlp_error(exc):
    message = str(exc or "").strip() or "Download failed."
    lowered = message.lower()
    if "cookies.binarycookies" in lowered or (
        "operation not permitted" in lowered and "safari" in lowered
    ):
        return (
            "macOS blocked access to Safari's cookie file (Operation not permitted). "
            "Either grant Full Disk Access to this app/Terminal in System Settings → "
            "Privacy & Security → Full Disk Access, or choose Chrome/Firefox or a "
            "cookies.txt file instead."
        )
    if any(token in lowered for token in ("login", "sign in", "cookies", "401", "403", "private", "age")):
        if "cookie" not in lowered:
            message += " (Tip: some X, Facebook, Instagram, or Snapchat links require selecting Browser cookies or a cookies.txt file.)"
    elif "js challenge" in lowered or "n challenge" in lowered or "signature solving" in lowered:
        message += " (Tip: install Deno for YouTube JS challenge support.)"
    return message


# Worker สำหรับดึง Metadata ของ URL แยกจาก UI เพื่อให้หน้าต่างยังตอบสนองได้
class InfoFetcher(QThread):
    """Fetch URL metadata without downloading media."""

    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    # เก็บ URL และการตั้งค่าเริ่มต้น พร้อมเตรียมสัญญาณส่งผลลัพธ์จาก Worker
    def __init__(self, url, cookies=None):
        super().__init__()
        self.url = url
        self.cookies = cookies

    # ทำงานเบื้องหลังและส่งผลลัพธ์หรือข้อผิดพลาดกลับผ่าน Qt Signal
    def run(self):
        try:
            # สร้างตัวเลือก yt-dlp สำหรับงานปัจจุบัน รวมถึง Cookies และ FFmpeg
            def build_opts():
                opts = _build_base_ydl_opts(self.cookies)
                opts["skip_download"] = True
                return opts

            _root_info, entry_info, _filename = _extract_with_fallbacks(
                build_opts, self.url, download=False
            )
            self.finished.emit(entry_info)
        except Exception as exc:
            self.error.emit(_format_yt_dlp_error(exc))


# Worker สำหรับดาวน์โหลดสื่อ ติดตามความคืบหน้า และส่งผลลัพธ์กลับไปยังหน้าต่างหลัก
class Downloader(QThread):
    """Download one source URL and report extraction, transfer and processing stages."""

    progress = pyqtSignal(str, int, float)       # url, percent (-1 = unknown), bytes/sec
    status_changed = pyqtSignal(str, str)        # url, human-readable stage
    finished_ok = pyqtSignal(str, str, str, dict)  # url, path, title, metadata
    failed = pyqtSignal(str, str)                # url, error

    # เก็บ URL และการตั้งค่าเริ่มต้น พร้อมเตรียมสัญญาณส่งผลลัพธ์จาก Worker
    def __init__(self, url, output_dir, fmt="mp4", quality="best", cookies=None):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.fmt = fmt
        self.quality = quality
        self.cookies = cookies
        self._title = ""

    # สร้างตัวเลือกรูปแบบและคุณภาพไฟล์ที่ต้องการดาวน์โหลด
    def _build_format(self, _info=None):
        """Choose a format string that matches the requested output type."""
        if self.fmt == "mp3":
            return "bestaudio/best"

        # MP4 is a container; H.264/AVC1 is requested for broad Qt/macOS playback.
        q = self.quality
        if q == "best":
            return (
                "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
                "best[ext=mp4][vcodec^=avc1]/"
                "best[ext=mp4]/bestvideo+bestaudio/best"
            )
        return (
            f"bestvideo[height<={q}][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
            f"best[height<={q}][ext=mp4][vcodec^=avc1]/"
            f"bestvideo[height<={q}]+bestaudio/"
            f"best[height<={q}][ext=mp4]/best[height<={q}]/best"
        )

    # รับข้อมูลความคืบหน้าจาก yt-dlp แล้วส่งสถานะไปยังหน้าจอ
    def _progress_hook(self, data):
        state = data.get("status")
        if state == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            downloaded = data.get("downloaded_bytes", 0) or 0
            speed = data.get("speed") or 0
            fragment_count = data.get("fragment_count") or 0
            fragment_index = data.get("fragment_index") or 0

            if total:
                percent = int(min(100, downloaded / total * 100))
            elif fragment_count:
                percent = int(min(100, fragment_index / fragment_count * 100))
            else:
                percent = -1

            self.progress.emit(self.url, percent, speed)
            if percent >= 0:
                self.status_changed.emit(self.url, f"Downloading · {percent}%")
            elif speed:
                rate = (
                    f"{speed / 1024:.0f} KB/s"
                    if speed < 1024 * 1024
                    else f"{speed / 1024 / 1024:.1f} MB/s"
                )
                self.status_changed.emit(self.url, f"Downloading · {rate}")
            else:
                self.status_changed.emit(self.url, "Downloading · size unknown")
        elif state == "finished":
            self._title = data.get("filename", "") or self._title
            self.status_changed.emit(self.url, "Download received · preparing file…")
        elif state == "error":
            self.status_changed.emit(self.url, "Download error · stopping…")

    # ติดตามขั้นตอนหลังดาวน์โหลด เช่น การรวมไฟล์หรือแปลงเสียง
    def _postprocessor_hook(self, data):
        status = data.get("status")
        processor = str(data.get("postprocessor") or "").lower()
        if status == "started":
            if "ffmpeg" in processor or "extractaudio" in processor:
                message = "Converting media…"
            elif "merger" in processor:
                message = "Merging video and audio…"
            else:
                message = "Processing media…"
            self.status_changed.emit(self.url, message)
        elif status == "finished":
            self.status_changed.emit(self.url, "Finalizing file…")

    # เลือก Metadata ที่จำเป็นสำหรับบันทึกและแสดงรายละเอียดสื่อ
    @staticmethod
    def _metadata_from(info):
        keys = (
            "title", "thumbnail", "thumbnails", "duration", "uploader",
            "channel", "extractor", "extractor_key", "webpage_url",
            "upload_date", "view_count",
        )
        return {key: info.get(key) for key in keys if info.get(key) is not None}

    # ค้นหาไฟล์ผลลัพธ์จริงหลัง yt-dlp ดาวน์โหลดหรือประมวลผลเสร็จ
    @staticmethod
    def _resolve_downloaded_file(ydl, root_info, entry_info, fmt):
        for container in (entry_info, root_info):
            if not isinstance(container, dict):
                continue
            for item in (container.get("requested_downloads") or []):
                if isinstance(item, dict):
                    filepath = item.get("filepath") or item.get("_filename")
                    if filepath and os.path.isfile(filepath):
                        return filepath
            for key in ("filepath", "_filename"):
                filepath = container.get(key)
                if filepath and os.path.isfile(filepath):
                    return filepath

        filename = ydl.prepare_filename(entry_info)
        base, _extension = os.path.splitext(filename)
        if fmt == "mp3":
            candidate = base + ".mp3"
            return candidate
        if os.path.isfile(filename):
            return filename
        for extension in (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".ts", ".flv", ".avi", ".3gp"):
            candidate = base + extension
            if os.path.isfile(candidate):
                return candidate
        return filename

    # ทำงานเบื้องหลังและส่งผลลัพธ์หรือข้อผิดพลาดกลับผ่าน Qt Signal
    def run(self):
        try:
            os.makedirs(self.output_dir, exist_ok=True)
            outtmpl = os.path.join(self.output_dir, "%(title,id)s.%(ext)s")

            self.status_changed.emit(self.url, "Connecting to source…")
            # สร้างตัวเลือก yt-dlp สำหรับงานปัจจุบัน รวมถึง Cookies และ FFmpeg
            def build_opts():
                opts = _build_base_ydl_opts(self.cookies)
                opts.update({
                    "outtmpl": outtmpl,
                    "format": self._build_format(),
                    "progress_hooks": [self._progress_hook],
                    "postprocessor_hooks": [self._postprocessor_hook],
                    "fragment_retries": 3,
                    "continuedl": True,
                    "windowsfilenames": os.name == "nt",
                })
                if self.fmt == "mp3":
                    opts.update({
                        "format": "bestaudio/best",
                        "postprocessors": [{
                            "key": "FFmpegExtractAudio",
                            "preferredcodec": "mp3",
                            "preferredquality": "192",
                        }],
                    })
                else:
                    opts["format"] = self._build_format()
                    opts["merge_output_format"] = "mp4"
                return opts

            self.status_changed.emit(self.url, "Extracting media information…")
            root_info, entry_info, filename = _extract_with_fallbacks(
                build_opts,
                self.url,
                download=True,
                fmt=self.fmt,
                status_cb=lambda msg: self.status_changed.emit(self.url, msg),
            )
            if not filename or not os.path.isfile(filename):
                raise RuntimeError(
                    "Download finished, but the final file could not be found. "
                    "Check whether the source is a playlist or requires FFmpeg."
                )

            title = entry_info.get("title") or root_info.get("title") or os.path.basename(filename)
            metadata = self._metadata_from(entry_info)
            self.status_changed.emit(self.url, "Completed · file saved")
            self.progress.emit(self.url, 100, 0)
            self.finished_ok.emit(self.url, filename, title, metadata)
        except Exception as exc:
            self.failed.emit(self.url, _format_yt_dlp_error(exc))


# Worker สำหรับค้นหาสื่อและส่งรายการผลลัพธ์กลับไปแสดงในหน้าค้นหา
class SearchWorker(QThread):
    """Search YouTube and return video metadata including thumbnail URLs."""

    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    # เก็บ URL และการตั้งค่าเริ่มต้น พร้อมเตรียมสัญญาณส่งผลลัพธ์จาก Worker
    def __init__(self, query, max_results=20):
        super().__init__()
        self.query = query
        self.max_results = max_results

    # ทำงานเบื้องหลังและส่งผลลัพธ์หรือข้อผิดพลาดกลับผ่าน Qt Signal
    def run(self):
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": True,
                "playlistend": self.max_results,
                "socket_timeout": 20,
                "retries": 2,
            }
            search_query = f"ytsearch{self.max_results}:{self.query}"
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_query, download=False)

            results = []
            for entry in (info.get("entries") or []):
                if not entry:
                    continue
                candidate_url = (
                    entry.get("webpage_url")
                    or entry.get("original_url")
                    or entry.get("url")
                )
                media_id = entry.get("id")
                if (
                    not isinstance(candidate_url, str)
                    or not candidate_url.startswith(("http://", "https://"))
                ):
                    if not media_id:
                        continue
                    candidate_url = f"https://www.youtube.com/watch?v={media_id}"

                thumbnail = entry.get("thumbnail")
                if not thumbnail:
                    thumbnails = entry.get("thumbnails") or []
                    thumbnail = next(
                        (item.get("url") for item in reversed(thumbnails)
                         if isinstance(item, dict) and item.get("url")),
                        None,
                    )

                results.append({
                    "url": candidate_url,
                    "title": entry.get("title") or "Untitled media",
                    "duration": entry.get("duration"),
                    "thumbnail": thumbnail,
                    "uploader": entry.get("uploader") or entry.get("channel"),
                    "channel": entry.get("channel"),
                    "view_count": entry.get("view_count"),
                    "upload_date": entry.get("upload_date"),
                })
            self.finished.emit(results)
        except Exception as exc:
            self.error.emit(str(exc))


# ตรวจสอบ URL ที่ป้อนว่าเป็นลิงก์เดี่ยวที่มีรูปแบบถูกต้องก่อนเริ่มงาน
def validate_single_url(value):
    """Validate one HTTP(S) media URL; reject pasted URL batches."""
    url = str(value or "").strip()
    if not url:
        raise ValueError("Paste one media URL first.")
    base_url = url.split("?", 1)[0].split("#", 1)[0]
    if base_url.count("://") != 1 or any(character.isspace() for character in url) or re.search(
        r",\s*https?://", url, flags=re.IGNORECASE
    ):
        raise ValueError(
            "Please enter one URL at a time. Finish this download, then paste the next URL."
        )
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Enter a complete media URL beginning with http:// or https://.")
    return url
