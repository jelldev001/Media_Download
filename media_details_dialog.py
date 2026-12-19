# โมดูลหน้าต่างแสดงรายละเอียด Metadata และภาพตัวอย่างของสื่อ
import os
from urllib.parse import urlparse

from PyQt6.QtCore import Qt, QThreadPool
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextBrowser, QFrame, QApplication
)

from thumbnail_loader import ThumbnailTask


# แปลงระยะเวลาสื่อจากวินาทีให้อยู่ในรูปแบบนาทีและวินาที
def _format_duration(value):
    try:
        seconds = max(0, int(value or 0))
    except (TypeError, ValueError):
        return "Unknown"
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


# หน้าต่างแสดงรายละเอียดและภาพตัวอย่างของสื่อก่อนเริ่มดาวน์โหลด
class MediaDetailsDialog(QDialog):
    """Analyze popup with source metadata and an asynchronously loaded preview."""

    # รับ Metadata ของสื่อและเตรียมหน้าต่างรายละเอียด
    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.info = info if isinstance(info, dict) else {}
        self._thumbnail = None
        self._thumbnail_task = None

        self.setWindowTitle("Analyze media")
        self.resize(760, 650)
        self.setMinimumSize(540, 500)
        self.setModal(True)
        self._build_ui()
        self._load_thumbnail()

    # สร้างองค์ประกอบหน้าต่างสำหรับแสดงชื่อ รายละเอียด และภาพตัวอย่าง
    def _build_ui(self):
        self.setStyleSheet("""
            QDialog { background:#101513; color:#e8eee6; }
            QLabel { color:#e8eee6; }
            QLabel#eyebrow { color:#9fba77; font-size:10px; font-weight:800; letter-spacing:1.3px; }
            QLabel#title { color:#f2f5ef; font-size:21px; font-weight:750; }
            QLabel#muted { color:#9aa59c; font-size:11px; }
            QLabel#preview {
                background:#202824; border:1px solid #354139; border-radius:12px;
                color:#839087; font-size:12px;
            }
            QFrame#details { background:#171e1a; border:1px solid #2e3931; border-radius:11px; }
            QLabel#key { color:#839087; font-size:10px; font-weight:700; }
            QLabel#value { color:#e2e9df; font-size:12px; }
            QTextBrowser {
                background:#141a17; color:#b9c4b9; border:1px solid #2e3931;
                border-radius:8px; padding:8px; font-size:11px;
            }
            QPushButton {
                background:#242d27; color:#e1e8df; border:1px solid #39443c;
                border-radius:8px; padding:9px 14px; font-weight:600;
            }
            QPushButton#primary { background:#c4fb59; color:#18200e; border:0; font-weight:800; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        eyebrow = QLabel("MEDIA ANALYSIS")
        eyebrow.setObjectName("eyebrow")
        root.addWidget(eyebrow)

        self.preview = QLabel("Loading preview image…")
        self.preview.setObjectName("preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(170)
        self.preview.setMaximumHeight(250)
        root.addWidget(self.preview)

        self.title_label = QLabel(self.info.get("title") or "Untitled media")
        self.title_label.setObjectName("title")
        self.title_label.setWordWrap(True)
        root.addWidget(self.title_label)

        details = QFrame()
        details.setObjectName("details")
        grid = QVBoxLayout(details)
        grid.setContentsMargins(14, 12, 14, 12)
        grid.setSpacing(9)

        webpage_url = self.info.get("webpage_url") or self.info.get("original_url") or ""
        source = urlparse(webpage_url).netloc or self.info.get("extractor_key") or self.info.get("extractor") or "Unknown source"
        uploader = self.info.get("uploader") or self.info.get("channel") or self.info.get("creator") or "Unknown"
        duration = _format_duration(self.info.get("duration"))
        view_count = self.info.get("view_count")
        views_text = f"{view_count:,}" if isinstance(view_count, int) else "Not provided"
        upload_date = self.info.get("upload_date") or "Not provided"

        rows = [
            ("SOURCE", source),
            ("CREATOR", uploader),
            ("DURATION", duration),
            ("UPLOADED", upload_date),
            ("VIEWS", views_text),
            ("AVAILABLE FORMATS", str(len(self.info.get("formats") or []))),
        ]
        for key, value in rows:
            row = QHBoxLayout()
            key_label = QLabel(key)
            key_label.setObjectName("key")
            key_label.setFixedWidth(135)
            value_label = QLabel(str(value))
            value_label.setObjectName("value")
            value_label.setWordWrap(True)
            row.addWidget(key_label)
            row.addWidget(value_label, 1)
            grid.addLayout(row)
        root.addWidget(details)

        description = (self.info.get("description") or "").strip()
        if description:
            desc_label = QLabel("DESCRIPTION")
            desc_label.setObjectName("eyebrow")
            root.addWidget(desc_label)
            self.description = QTextBrowser()
            self.description.setOpenExternalLinks(False)
            self.description.setMaximumHeight(105)
            self.description.setPlainText(description[:1800])
            root.addWidget(self.description)

        footer = QHBoxLayout()
        self.source_label = QLabel(webpage_url or "Source URL unavailable")
        self.source_label.setObjectName("muted")
        self.source_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.source_label.setWordWrap(True)
        footer.addWidget(self.source_label, 1)

        copy_button = QPushButton("Copy URL")
        copy_button.clicked.connect(self._copy_url)
        footer.addWidget(copy_button)

        close_button = QPushButton("Close")
        close_button.setObjectName("primary")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        root.addLayout(footer)

    # เริ่มโหลดภาพตัวอย่างผ่าน Thread Pool เพื่อไม่บล็อก UI
    def _load_thumbnail(self):
        thumbnails = self.info.get("thumbnails") or []
        thumbnail = self.info.get("thumbnail")
        if not thumbnail and thumbnails:
            thumbnail = next(
                (item.get("url") for item in reversed(thumbnails)
                 if isinstance(item, dict) and item.get("url")),
                None,
            )
        if not thumbnail:
            self.preview.setText("No preview image provided by this source")
            return

        self._thumbnail_task = ThumbnailTask(thumbnail)
        self._thumbnail_task.signals.loaded.connect(self._set_thumbnail)
        self._thumbnail_task.signals.failed.connect(self._thumbnail_failed)
        QThreadPool.globalInstance().start(self._thumbnail_task)

    # รับข้อมูลภาพที่โหลดสำเร็จและแสดงผลในหน้าต่าง
    def _set_thumbnail(self, url, data):
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            self._thumbnail_failed(url, "Unsupported image data")
            return
        self._thumbnail = pixmap
        self._scale_thumbnail()

    # จัดการกรณีโหลดภาพตัวอย่างไม่สำเร็จโดยไม่ทำให้หน้าต่างปิดตัว
    def _thumbnail_failed(self, _url, _error):
        self.preview.setText("Preview image unavailable")

    # ปรับขนาดภาพตัวอย่างให้พอดีกับพื้นที่ที่กำหนด
    def _scale_thumbnail(self):
        if self._thumbnail and not self._thumbnail.isNull():
            self.preview.setPixmap(
                self._thumbnail.scaled(
                    self.preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    # ปรับภาพตัวอย่างใหม่เมื่อขนาดหน้าต่างเปลี่ยน
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._scale_thumbnail()

    # คัดลอก URL ของสื่อไปยัง Clipboard
    def _copy_url(self):
        url = self.info.get("webpage_url") or self.info.get("original_url") or ""
        if url:
            QApplication.clipboard().setText(url)
