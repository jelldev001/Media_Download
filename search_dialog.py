from PyQt6.QtCore import Qt, QSize, QUrl
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QComboBox, QCheckBox,
    QWidget, QFrame
)

from downloader import SearchWorker, PreviewWorker


_ACTIVE_PREVIEW_WORKERS = set()


def _release_preview_worker(worker):
    _ACTIVE_PREVIEW_WORKERS.discard(worker)
    worker.deleteLater()


class SearchDialog(QDialog):
    """Search results with in-dialog audio preview and source URLs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Discover media")
        self.resize(860, 640)
        self.setMinimumSize(700, 500)

        self.results = []
        self.selected = []
        self.result_rows = []
        self.current_preview_index = None
        self.preview_request_id = 0
        self.preview_loading = False
        self.preview_worker = None
        self.search_worker = None

        self.preview_player = QMediaPlayer(self)
        self.preview_audio = QAudioOutput(self)
        self.preview_audio.setVolume(0.7)
        self.preview_player.setAudioOutput(self.preview_audio)
        self.preview_player.playbackStateChanged.connect(self._sync_preview_state)
        self.preview_player.mediaStatusChanged.connect(self._on_preview_status)
        self.preview_player.errorOccurred.connect(self._on_preview_error)

        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("""
            QDialog { background:#111514; color:#e8eee6; }
            QLabel { color:#e8eee6; }
            QLabel#heading { font-size:20px; font-weight:750; }
            QLabel#muted { color:#929c94; font-size:11px; }
            QLabel#resultTitle { color:#edf2e9; font-size:12px; font-weight:700; }
            QLabel#resultMeta { color:#929c94; font-size:10px; }
            QLabel#resultUrl { color:#a6c77a; font-size:10px; }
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
            QPushButton:disabled { color:#657066; background:#1b211e; }
            QPushButton#primary {
                background:#c4fb59; color:#18200e; border:0; font-weight:800;
            }
            QPushButton#previewButton {
                min-width:112px; background:#252d28; border:1px solid #465149;
            }
            QPushButton#previewButton:checked {
                background:#c4fb59; color:#18200e; border:0;
            }
            QCheckBox { spacing:5px; }
            QCheckBox::indicator {
                width:16px; height:16px; border:1px solid #64715f;
                border-radius:4px; background:#1b211e;
            }
            QCheckBox::indicator:checked {
                background:#c4fb59; border-color:#c4fb59;
            }
            QListWidget {
                background:#171d1a; color:#e7ece4; border:1px solid #303a33;
                border-radius:10px; padding:7px; outline:0;
            }
            QListWidget::item { border-bottom:1px solid #2b332e; }
            QListWidget::item:selected { background:#293625; }
            QFrame#resultCard {
                background:#1a211d; border:1px solid #2e3931; border-radius:8px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(13)

        heading = QLabel("Find media")
        heading.setObjectName("heading")
        layout.addWidget(heading)

        hint = QLabel(
            "Preview a result before adding it to Downloads. Preview streams audio only; "
            "it does not save the media file."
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
        format_row.addWidget(QLabel("Download format"))
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems(["mp4", "mp3"])
        format_row.addWidget(self.fmt_combo)
        format_row.addWidget(QLabel("Quality"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["best", "1080", "720", "480", "360"])
        format_row.addWidget(self.quality_combo)
        format_row.addStretch()
        layout.addLayout(format_row)

        self.list = QListWidget()
        self.list.setSpacing(6)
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

    # ------------------------------------------------------------------
    # Search results
    # ------------------------------------------------------------------
    def do_search(self):
        query = self.query.text().strip()
        if not query:
            return
        if self.search_worker and self.search_worker.isRunning():
            return

        self._stop_preview(update_status=False)
        self.status.setText("Searching…")
        self.btn_search.setEnabled(False)
        self.list.clear()
        self.results = []
        self.result_rows = []

        self.search_worker = SearchWorker(query)
        self.search_worker.finished.connect(self._on_results)
        self.search_worker.error.connect(self._on_error)
        self.search_worker.start()

    def _on_results(self, results):
        self.results = results or []
        self.list.clear()
        self.result_rows = []

        for index, result in enumerate(self.results):
            url = result.get("url") or ""
            title = result.get("title") or "Untitled media"
            uploader = result.get("uploader") or "Unknown creator"

            duration = ""
            if result.get("duration"):
                seconds = int(result["duration"])
                duration = f"{seconds // 60}:{seconds % 60:02d}"

            item = QListWidgetItem()
            item.setSizeHint(QSize(100, 88))
            self.list.addItem(item)

            card = QFrame()
            card.setObjectName("resultCard")
            card_layout = QHBoxLayout(card)
            card_layout.setContentsMargins(12, 9, 12, 9)
            card_layout.setSpacing(12)

            checkbox = QCheckBox()
            checkbox.setToolTip("Select this result for download")
            card_layout.addWidget(checkbox, 0, Qt.AlignmentFlag.AlignVCenter)

            detail_layout = QVBoxLayout()
            detail_layout.setSpacing(4)

            title_label = QLabel(title)
            title_label.setObjectName("resultTitle")
            title_label.setWordWrap(True)
            detail_layout.addWidget(title_label)

            meta_text = uploader
            if duration:
                meta_text += f"  ·  {duration}"
            meta_label = QLabel(meta_text)
            meta_label.setObjectName("resultMeta")
            detail_layout.addWidget(meta_label)

            url_label = QLabel(f"URL: {url}")
            url_label.setObjectName("resultUrl")
            url_label.setWordWrap(True)
            url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            url_label.setToolTip(url)
            detail_layout.addWidget(url_label)

            card_layout.addLayout(detail_layout, 1)

            preview_button = QPushButton("▶  Preview")
            preview_button.setObjectName("previewButton")
            preview_button.setCheckable(True)
            preview_button.clicked.connect(
                lambda checked=False, result_index=index: self._toggle_preview(result_index)
            )
            card_layout.addWidget(preview_button, 0, Qt.AlignmentFlag.AlignVCenter)

            self.list.setItemWidget(item, card)
            self.result_rows.append({
                "result": result,
                "checkbox": checkbox,
                "preview_button": preview_button,
            })

        self.status.setText(
            f"{len(self.results)} results found · preview any result before downloading"
        )
        self.btn_search.setEnabled(True)

    def _on_error(self, error):
        self.status.setText(f"Search failed: {error}")
        self.btn_search.setEnabled(True)

    # ------------------------------------------------------------------
    # Audio preview
    # ------------------------------------------------------------------
    def _toggle_preview(self, index):
        if not (0 <= index < len(self.result_rows)):
            return

        if self.current_preview_index == index:
            state = self.preview_player.playbackState()
            if state == QMediaPlayer.PlaybackState.PlayingState:
                self.preview_player.pause()
            elif self.preview_loading:
                self.status.setText("Preparing preview…")
            else:
                self.preview_player.play()
            return

        if self.preview_worker and self.preview_worker.isRunning():
            self.status.setText("Please wait for the current preview request to finish.")
            return

        self._stop_preview(update_status=False)
        self.preview_request_id += 1
        request_id = self.preview_request_id
        self.current_preview_index = index
        self.preview_loading = True

        for row in self.result_rows:
            row["preview_button"].setEnabled(False)
        button = self.result_rows[index]["preview_button"]
        button.setText("Preparing…")
        button.setEnabled(False)

        result = self.result_rows[index]["result"]
        self.status.setText(f"Preparing audio preview: {result.get('title') or 'Selected media'}")

        worker = PreviewWorker(result["url"])
        self.preview_worker = worker
        _ACTIVE_PREVIEW_WORKERS.add(worker)
        worker.resolved.connect(
            lambda payload, rid=request_id: self._on_preview_resolved(rid, payload)
        )
        worker.error.connect(
            lambda error, rid=request_id: self._on_preview_failed(rid, error)
        )
        worker.finished.connect(
            lambda active_worker=worker: _release_preview_worker(active_worker)
        )
        worker.finished.connect(
            lambda active_worker=worker: self._clear_preview_worker(active_worker)
        )
        worker.start()

    def _on_preview_resolved(self, request_id, payload):
        if request_id != self.preview_request_id or self.current_preview_index is None:
            return

        self.preview_loading = False
        self.preview_player.setSource(QUrl(payload["url"]))
        self.preview_player.play()
        self.status.setText(
            f"Previewing: {payload.get('title') or 'Selected media'}"
        )
        self._enable_preview_buttons()

    def _on_preview_failed(self, request_id, error):
        if request_id != self.preview_request_id:
            return
        failed_index = self.current_preview_index
        self.preview_loading = False
        self.current_preview_index = None
        self._reset_preview_button(failed_index, text="↻  Try again")
        self._enable_preview_buttons()
        self.status.setText(f"Preview unavailable: {error}")

    def _clear_preview_worker(self, worker):
        if self.preview_worker is worker:
            self.preview_worker = None

    def _sync_preview_state(self, state):
        if self.current_preview_index is None or self.preview_loading:
            return

        button = self.result_rows[self.current_preview_index]["preview_button"]
        if state == QMediaPlayer.PlaybackState.PlayingState:
            button.setText("Ⅱ  Pause")
            button.setChecked(True)
            button.setEnabled(True)
        elif state == QMediaPlayer.PlaybackState.PausedState:
            button.setText("▶  Resume")
            button.setChecked(False)
            button.setEnabled(True)
        else:
            button.setText("▶  Preview")
            button.setChecked(False)
            button.setEnabled(True)

    def _on_preview_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.preview_player.setPosition(0)
            self.preview_player.stop()
            self.status.setText("Preview finished. You can replay it before adding it to Downloads.")
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.status.setText(
                "This source could not be played by the media backend. Try another result."
            )

    def _on_preview_error(self, error, error_string):
        if self.current_preview_index is None:
            return
        failed_index = self.current_preview_index
        self.preview_loading = False
        self.current_preview_index = None
        self._reset_preview_button(failed_index, text="↻  Try again")
        self._enable_preview_buttons()
        self.status.setText(f"Preview playback failed: {error_string or error}")

    def _stop_preview(self, update_status=True):
        self.preview_request_id += 1
        self.preview_loading = False
        if self.current_preview_index is not None:
            self._reset_preview_button(self.current_preview_index)
        self.preview_player.stop()
        self.preview_player.setSource(QUrl())
        self.current_preview_index = None
        self._enable_preview_buttons()
        if update_status:
            self.status.setText("Preview stopped.")

    def _reset_preview_button(self, index, text="▶  Preview"):
        if index is None or not (0 <= index < len(self.result_rows)):
            return
        button = self.result_rows[index]["preview_button"]
        button.setText(text)
        button.setChecked(False)
        button.setEnabled(True)

    def _enable_preview_buttons(self):
        for index, row in enumerate(self.result_rows):
            row["preview_button"].setEnabled(
                not self.preview_loading or index == self.current_preview_index
            )

    # ------------------------------------------------------------------
    # Selection and dialog lifecycle
    # ------------------------------------------------------------------
    def _select_all(self):
        for row in self.result_rows:
            row["checkbox"].setChecked(True)

    def _add_selected(self):
        fmt = self.fmt_combo.currentText()
        quality = self.quality_combo.currentText()
        self.selected = []

        for row in self.result_rows:
            if row["checkbox"].isChecked():
                data = dict(row["result"])
                data["fmt"] = fmt
                data["quality"] = quality
                self.selected.append(data)

        if self.selected:
            self._stop_preview(update_status=False)
            self.accept()
        else:
            self.status.setText("Select at least one result to add to Downloads.")

    def closeEvent(self, event):
        self._stop_preview(update_status=False)
        super().closeEvent(event)

    def reject(self):
        self._stop_preview(update_status=False)
        super().reject()
