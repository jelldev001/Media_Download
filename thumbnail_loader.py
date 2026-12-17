from urllib.parse import urlparse

import requests
from PyQt6.QtCore import QObject, QRunnable, pyqtSignal


MAX_THUMBNAIL_BYTES = 5 * 1024 * 1024


class ThumbnailSignals(QObject):
    loaded = pyqtSignal(str, bytes)
    failed = pyqtSignal(str, str)


class ThumbnailTask(QRunnable):
    """Fetch one remote preview image without blocking the Qt UI thread."""

    def __init__(self, url):
        super().__init__()
        self.url = str(url or "").strip()
        self.signals = ThumbnailSignals()
        self.setAutoDelete(True)

    def run(self):
        try:
            parsed = urlparse(self.url)
            if parsed.scheme not in {"https", "http"} or not parsed.netloc:
                raise ValueError("Invalid thumbnail URL")

            headers = {
                "User-Agent": "Velo Media Downloader/1.0",
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            }
            response = requests.get(
                self.url,
                headers=headers,
                timeout=(5, 12),
                stream=True,
            )
            response.raise_for_status()

            content_type = response.headers.get("content-type", "").lower()
            if content_type and not content_type.startswith("image/"):
                raise ValueError("The preview URL did not return an image")

            chunks = []
            size = 0
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                size += len(chunk)
                if size > MAX_THUMBNAIL_BYTES:
                    raise ValueError("Thumbnail is larger than the 5 MB limit")
                chunks.append(chunk)

            data = b"".join(chunks)
            if not data:
                raise ValueError("Empty thumbnail response")
            self._emit_signal("loaded", self.url, data)
        except Exception as exc:
            self._emit_signal("failed", self.url, str(exc))

    def _emit_signal(self, signal_name, *args):
        try:
            getattr(self.signals, signal_name).emit(*args)
        except RuntimeError:
            # Qt may tear down QObject receivers/signals during app shutdown.
            pass
