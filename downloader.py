import os
import re
from urllib.parse import urlsplit

import yt_dlp

from app_support import get_ffmpeg_location
from PyQt6.QtCore import QThread, pyqtSignal


class InfoFetcher(QThread):
    """Fetch URL metadata without downloading media."""

    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "noplaylist": True,
                "socket_timeout": 20,
                "retries": 2,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)
            if not isinstance(info, dict):
                raise RuntimeError("The source did not return media information.")
            self.finished.emit(info)
        except Exception as exc:
            self.error.emit(str(exc))


class Downloader(QThread):
    """Download one source URL and report extraction, transfer and processing stages."""

    progress = pyqtSignal(str, int, float)       # url, percent (-1 = unknown), bytes/sec
    status_changed = pyqtSignal(str, str)        # url, human-readable stage
    finished_ok = pyqtSignal(str, str, str, dict)  # url, path, title, metadata
    failed = pyqtSignal(str, str)                # url, error

    def __init__(self, url, output_dir, fmt="mp4", quality="best", cookies=None):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.fmt = fmt
        self.quality = quality
        self.cookies = cookies
        self._title = ""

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
            f"best[height<={q}][ext=mp4]/best[height<={q}]/best"
        )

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

    @staticmethod
    def _metadata_from(info):
        keys = (
            "title", "thumbnail", "thumbnails", "duration", "uploader",
            "channel", "extractor", "extractor_key", "webpage_url",
            "upload_date", "view_count",
        )
        return {key: info.get(key) for key in keys if info.get(key) is not None}

    def run(self):
        try:
            os.makedirs(self.output_dir, exist_ok=True)
            outtmpl = os.path.join(self.output_dir, "%(title)s.%(ext)s")

            self.status_changed.emit(self.url, "Connecting to source…")
            opts = {
                "outtmpl": outtmpl,
                "format": self._build_format(),
                "progress_hooks": [self._progress_hook],
                "postprocessor_hooks": [self._postprocessor_hook],
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
                "socket_timeout": 20,
                "retries": 3,
                "fragment_retries": 3,
                "continuedl": True,
                "windowsfilenames": os.name == "nt",
                "ffmpeg_location": get_ffmpeg_location(),
            }

            if self.cookies:
                opts["cookiefile"] = self.cookies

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

            self.status_changed.emit(self.url, "Extracting media information…")
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                if not isinstance(info, dict):
                    raise RuntimeError("The source returned no downloadable media.")

                filename = ydl.prepare_filename(info)
                if self.fmt == "mp3":
                    filename = os.path.splitext(filename)[0] + ".mp3"
                elif not os.path.isfile(filename):
                    # A postprocessor may change the final container extension.
                    base, _extension = os.path.splitext(filename)
                    for extension in (".mp4", ".m4v", ".mkv", ".webm"):
                        candidate = base + extension
                        if os.path.isfile(candidate):
                            filename = candidate
                            break

                if not os.path.isfile(filename):
                    raise RuntimeError(
                        "Download finished, but the final file could not be found. "
                        "Check whether the source is a playlist or requires FFmpeg."
                    )

                title = info.get("title") or os.path.basename(filename)
                metadata = self._metadata_from(info)
                self.status_changed.emit(self.url, "Completed · file saved")
                self.progress.emit(self.url, 100, 0)
                self.finished_ok.emit(self.url, filename, title, metadata)
        except Exception as exc:
            self.failed.emit(self.url, str(exc))


class SearchWorker(QThread):
    """Search YouTube and return video metadata including thumbnail URLs."""

    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, query, max_results=20):
        super().__init__()
        self.query = query
        self.max_results = max_results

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


def validate_single_url(value):
    """Validate one HTTP(S) media URL; reject pasted URL batches."""
    url = str(value or "").strip()
    if not url:
        raise ValueError("Paste one media URL first.")
    if url.count("://") != 1 or any(character.isspace() for character in url) or re.search(
        r",\s*https?://", url, flags=re.IGNORECASE
    ):
        raise ValueError(
            "Please enter one URL at a time. Finish this download, then paste the next URL."
        )
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Enter a complete media URL beginning with http:// or https://.")
    return url
