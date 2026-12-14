from PyQt6.QtCore import Qt, QSize, QThreadPool
from PyQt6.QtGui import QIcon, QPixmap, QColor
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QComboBox
)

from downloader import SearchWorker
from thumbnail_loader import ThumbnailTask


class SearchDialog(QDialog):
    """Search YouTube and display thumbnail previews with source URLs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Discover media")
        self.resize(820, 600)
        self.setMinimumSize(520, 420)
        self.results = []
        self.selected = []
        self._thumbnail_tasks = {}
        self._items_by_thumbnail = {}
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("""
            QDialog { background:#111514; color:#e8eee6; }
            QLabel { color:#e8eee6; }
            QLabel#heading { font-size:20px; font-weight:750; }
            QLabel#muted { color:#929c94; font-size:11px; }
            QLineEdit, QComboBox {
                background:#1b211e; color:#edf1e9; border:1px solid #354039;
                border-radius:8px; padding:10px;
            }
            QLineEdit:focus, QComboBox:focus { border-color:#91b651; }
            QPushButton {
                background:#252d28; color:#e1e8df; border:1px solid #39433c;
                border-radius:8px; padding:9px 14px; font-weight:600;
            }
            QPushButton:hover { background:#303a33; }
            QPushButton#primary {
                background:#c4fb59; color:#18200e; border:0; font-weight:800;
            }
            QListWidget {
                background:#171d1a; color:#e7ece4; border:1px solid #303a33;
                border-radius:10px; padding:7px; outline:0;
            }
            QListWidget::item { padding:10px; border-bottom:1px solid #2b332e; }
            QListWidget::item:selected { background:#293625; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(11)

        heading = QLabel("Find media")
        heading.setObjectName("heading")
        layout.addWidget(heading)

        hint = QLabel(
            "Search YouTube, preview each result, then choose what to add to Downloads."
        )
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        search_row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search songs, videos, channels...")
        self.query.returnPressed.connect(self.do_search)
        self.btn_search = QPushButton("⌕  Search")
        self.btn_search.clicked.connect(self.do_search)
        search_row.addWidget(self.query, 1)
        search_row.addWidget(self.btn_search)
        layout.addLayout(search_row)

        format_row = QHBoxLayout()
        format_row.addWidget(QLabel("Format"))
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems(["mp4", "mp3"])
        self.fmt_combo.setMaximumWidth(100)
        format_row.addWidget(self.fmt_combo)
        format_row.addWidget(QLabel("Quality"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["best", "1080", "720", "480", "360"])
        self.quality_combo.setMaximumWidth(110)
        format_row.addWidget(self.quality_combo)
        format_row.addStretch()
        layout.addLayout(format_row)

        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setIconSize(QSize(148, 84))
        layout.addWidget(self.list, 1)

        self.status = QLabel("Ready to search")
        self.status.setObjectName("muted")
        layout.addWidget(self.status)

        actions = QHBoxLayout()
        self.btn_select_all = QPushButton("Select all")
        self.btn_select_all.clicked.connect(self._select_all)
        actions.addWidget(self.btn_select_all)
        actions.addStretch()

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        actions.addWidget(self.btn_cancel)

        self.btn_add = QPushButton("Add selected to Downloads")
        self.btn_add.setObjectName("primary")
        self.btn_add.clicked.connect(self._add_selected)
        actions.addWidget(self.btn_add)
        layout.addLayout(actions)

    def do_search(self):
        query = self.query.text().strip()
        if not query:
            return

        self.status.setText("Searching YouTube…")
        self.btn_search.setEnabled(False)
        self.list.clear()
        self.results = []
        self._items_by_thumbnail.clear()

        self.worker = SearchWorker(query)
        self.worker.finished.connect(self._on_results)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _on_results(self, results):
        self.results = results
        self.list.clear()
        self._items_by_thumbnail.clear()

        for result in results:
            url = result.get("url") or ""
            title = result.get("title") or "Untitled media"
            uploader = result.get("uploader") or "Unknown creator"
            duration = ""
            if result.get("duration"):
                seconds = int(result["duration"])
                duration = f"  ·  {seconds // 60}:{seconds % 60:02d}"

            item = QListWidgetItem()
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setText(f"{title}{duration}  ·  {uploader}\nURL: {url}")
            item.setToolTip(url)
            item.setSizeHint(QSize(100, 106))
            item.setData(Qt.ItemDataRole.UserRole, result)

            thumbnail_url = result.get("thumbnail")
            if thumbnail_url:
                placeholder = QPixmap(148, 84)
                placeholder.fill(QColor("#252d28"))
                item.setIcon(QIcon(placeholder))
                self._items_by_thumbnail.setdefault(thumbnail_url, []).append(item)
                self._load_thumbnail(thumbnail_url)

            self.list.addItem(item)

        if results:
            self.status.setText(
                f"{len(results)} results found · preview images and source URLs are shown"
            )
        else:
            self.status.setText("No results found. Try another search phrase.")
        self.btn_search.setEnabled(True)

    def _load_thumbnail(self, url):
        if url in self._thumbnail_tasks:
            return
        task = ThumbnailTask(url)
        task.signals.loaded.connect(self._on_thumbnail_loaded)
        task.signals.failed.connect(self._on_thumbnail_failed)
        self._thumbnail_tasks[url] = task
        QThreadPool.globalInstance().start(task)

    def _on_thumbnail_loaded(self, url, image_data):
        pixmap = QPixmap()
        if not pixmap.loadFromData(image_data):
            self._on_thumbnail_failed(url, "Unsupported image data")
            return
        icon = QIcon(pixmap.scaled(
            self.list.iconSize(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))
        for item in self._items_by_thumbnail.get(url, []):
            item.setIcon(icon)
        self._thumbnail_tasks.pop(url, None)

    def _on_thumbnail_failed(self, url, _error):
        self._thumbnail_tasks.pop(url, None)
        self._items_by_thumbnail.pop(url, None)

    def _on_error(self, error):
        self.status.setText(f"Search failed: {error}")
        self.btn_search.setEnabled(True)

    def _select_all(self):
        for index in range(self.list.count()):
            self.list.item(index).setCheckState(Qt.CheckState.Checked)

    def _add_selected(self):
        fmt = self.fmt_combo.currentText()
        quality = self.quality_combo.currentText()
        self.selected = []

        for index in range(self.list.count()):
            item = self.list.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                data = dict(item.data(Qt.ItemDataRole.UserRole) or {})
                data["fmt"] = fmt
                data["quality"] = quality
                self.selected.append(data)

        if self.selected:
            self.accept()
        else:
            self.status.setText("Select at least one search result first.")
