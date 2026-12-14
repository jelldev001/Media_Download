import os
import re
import json
import yt_dlp
from PyQt6.QtCore import QThread, pyqtSignal

class InfoFetcher(QThread):
    """ดึงข้อมูลของ URL (title, formats) โดยไม่ดาวน์โหลด"""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            ydl_opts = {'quiet': True, 'no_warnings': True, 'skip_download': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
                self.finished.emit(info)
        except Exception as e:
            self.error.emit(str(e))


class Downloader(QThread):
    """ดาวน์โหลดไฟล์จริง พร้อมส่ง progress"""
    progress = pyqtSignal(str, int, float)   # (url, percent, speed)
    finished_ok = pyqtSignal(str, str, str)  # (url, file_path, title)
    failed = pyqtSignal(str, str)            # (url, error)

    def __init__(self, url, output_dir, fmt="mp4", quality="best", cookies=None):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.fmt = fmt
        self.quality = quality
        self.cookies = cookies
        self._title = ""

    def _build_format(self, info):
        """เลือก format string ตามที่ผู้ใช้เลือก"""
        if self.fmt == "mp3":
            return "bestaudio/best"
        # MP4: prefer H.264/AVC1 video for broad compatibility with Qt and macOS.
        # MP4 is only a container; do not fall back to arbitrary codecs such as AV1.
        q = self.quality
        if q == "best":
            return (
                "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
                "best[ext=mp4][vcodec^=avc1]"
            )
        # q เช่น "1080", "720", "480", "360"
        return (
            f"bestvideo[height<={q}][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
            f"best[height<={q}][ext=mp4][vcodec^=avc1]"
        )

    def _progress_hook(self, d):
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            downloaded = d.get('downloaded_bytes', 0)
            speed = d.get('speed') or 0
            pct = (downloaded / total * 100) if total else 0
            self.progress.emit(self.url, int(pct), speed)
        elif d['status'] == 'finished':
            self._title = d.get('filename', '')

    def run(self):
        try:
            os.makedirs(self.output_dir, exist_ok=True)
            outtmpl = os.path.join(self.output_dir, '%(title)s.%(ext)s')

            opts = {
                'outtmpl': outtmpl,
                'format': self._build_format(None),
                'progress_hooks': [self._progress_hook],
                'quiet': True,
                'no_warnings': True,
                'noplaylist': False,
            }

            if self.fmt == "mp3":
                opts.update({
                    'format': 'bestaudio/best',
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '192',
                    }],
                })
            else:
                opts['format'] = self._build_format(None)
                opts['merge_output_format'] = 'mp4'

            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                # หา path ของไฟล์จริง
                if info is None:
                    self.failed.emit(self.url, "No info")
                    return
                filename = ydl.prepare_filename(info)
                if self.fmt == "mp3":
                    filename = os.path.splitext(filename)[0] + ".mp3"
                title = info.get('title', os.path.basename(filename))
                self.finished_ok.emit(self.url, filename, title)
        except Exception as e:
            self.failed.emit(self.url, str(e))


class SearchWorker(QThread):
    """ค้นหาจาก YouTube"""
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, query, max_results=20):
        super().__init__()
        self.query = query
        self.max_results = max_results

    def run(self):
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                'playlistend': self.max_results,
            }
            search_query = f"ytsearch{self.max_results}:{self.query}"
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_query, download=False)
                results = []
                for e in (info.get('entries') or []):
                    candidate_url = e.get('webpage_url') or e.get('original_url') or e.get('url')
                    if not isinstance(candidate_url, str) or not candidate_url.startswith(("http://", "https://")):
                        candidate_url = f"https://www.youtube.com/watch?v={e.get('id')}"
                    results.append({
                        'url': candidate_url,
                        'title': e.get('title', ''),
                        'duration': e.get('duration'),
                        'thumbnail': e.get('thumbnail'),
                        'uploader': e.get('uploader'),
                    })
                self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))


class PreviewWorker(QThread):
    """Resolve a playable audio stream URL without downloading the media file."""

    resolved = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            options = {
                'quiet': True,
                'no_warnings': True,
                'skip_download': True,
                'noplaylist': True,
                'format': 'bestaudio[ext=m4a]/bestaudio/best',
                'socket_timeout': 10,
                'retries': 1,
                'extractor_retries': 1,
            }
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(self.url, download=False)

            if not info:
                raise RuntimeError("No media information was returned.")

            if info.get('entries'):
                info = next((entry for entry in info['entries'] if entry), None)
            if not info:
                raise RuntimeError("No playable media was found.")

            audio_format = None
            requested_formats = info.get('requested_formats') or []
            for media_format in requested_formats:
                if media_format.get('acodec') not in (None, 'none'):
                    audio_format = media_format
                    break

            if audio_format is None and info.get('acodec') not in (None, 'none'):
                audio_format = info

            if audio_format is None:
                formats = info.get('formats') or []
                audio_format = next(
                    (
                        media_format for media_format in reversed(formats)
                        if media_format.get('url')
                        and media_format.get('acodec') not in (None, 'none')
                    ),
                    None
                )

            stream_url = audio_format.get('url') if audio_format else None
            if not stream_url:
                raise RuntimeError("The source did not provide a playable audio stream.")

            self.resolved.emit({
                'url': stream_url,
                'title': info.get('title') or 'Media preview',
                'webpage_url': info.get('webpage_url') or self.url,
                'ext': audio_format.get('ext') or '',
                'http_headers': audio_format.get('http_headers') or info.get('http_headers') or {},
            })
        except Exception as exc:
            self.error.emit(str(exc))


def parse_multi_urls(text):
    """แยก URL หลายอันที่คั่นด้วย , หรือ newline"""
    parts = re.split(r'[\n,]+', text)
    urls = []
    for p in parts:
        p = p.strip()
        if p:
            urls.append(p)
    return urls