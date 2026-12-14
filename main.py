import os
import shutil
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QTextEdit, QPushButton, QLabel, QComboBox, QTableWidget,
    QTableWidgetItem, QFileDialog, QListWidget, QListWidgetItem,
    QInputDialog, QMessageBox, QHeaderView, QProgressBar, QFrame,
    QStackedWidget, QAbstractItemView
)

from downloader import Downloader, InfoFetcher, parse_multi_urls
from database import Database
from player import PlayerWidget, VideoPlayerPage
from search_dialog import SearchDialog


class MainWindow(QMainWindow):
    """Velo desktop UI. Download, history, playlist and playback services stay in their modules."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Velo — Media Downloader")
        self.resize(1360, 860)
        self.setMinimumSize(1060, 680)

        self.db = Database()
        self.settings = QSettings("Jelly", "Velo")
        self.output_dir = self.settings.value(
            "output_dir", str(Path.home() / "Downloads" / "Velo")
        )
        self.active_downloaders = {}
        self.current_playlist_id = None
        self.queue_states = {}
        self.queue_status_labels = {}
        self.queue_progress_bars = {}
        self.queue_filter = "all"
        self.nav_buttons = {}
        self.filter_buttons = {}
        self._last_content_page = 0

        self._init_ui()
        self._load_history()
        self._load_playlists()
        self._update_storage_card()

    # ------------------------------------------------------------------
    # Application shell
    # ------------------------------------------------------------------
    def _init_ui(self):
        central = QWidget()
        central.setObjectName("appRoot")
        self.setCentralWidget(central)

        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        shell.addWidget(self._build_sidebar())

        content = QVBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)

        header = QFrame()
        header.setObjectName("topbar")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(30, 16, 30, 16)
        header_layout.setSpacing(14)

        self.global_search = QLineEdit()
        self.global_search.setObjectName("globalSearch")
        self.global_search.setPlaceholderText("⌕   Search your media...")
        self.global_search.setClearButtonEnabled(True)
        self.global_search.textChanged.connect(self._filter_media_views)
        header_layout.addWidget(self.global_search, 1)

        self.local_chip = QLabel("●  Local files available")
        self.local_chip.setObjectName("localChip")
        header_layout.addWidget(self.local_chip)

        avatar = QLabel("JJ")
        avatar.setObjectName("avatar")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(avatar)

        content.addWidget(header)

        # One shared QMediaPlayer powers both the compact bar and video page.
        self.player = PlayerWidget()
        self.video_page = VideoPlayerPage(self.player.player)
        self.video_page.backRequested.connect(self._return_to_previous_page)
        self.player.mediaChanged.connect(self._on_media_changed)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")
        self.pages.addWidget(self._build_download_tab())   # 0 Downloads
        self.pages.addWidget(self._build_library_tab())    # 1 My library
        self.pages.addWidget(self._build_history_tab())    # 2 History
        self.pages.addWidget(self._build_discover_tab())   # 3 Discover
        self.pages.addWidget(self._build_playlist_tab())   # 4 Playlists
        self.pages.addWidget(self.video_page)               # 5 Video Player
        content.addWidget(self.pages, 1)

        content.addWidget(self.player)

        content_widget = QWidget()
        content_widget.setLayout(content)
        shell.addWidget(content_widget, 1)

        self._apply_theme()
        self._navigate(0)
        # Restore the correct page when the previous session ended on a video.
        if self.player.current_file:
            self.video_page.set_media(
                self.player.current_file,
                self.player.current_title,
                self.player.is_video,
            )
            if self.player.is_video:
                self._navigate(5)

    def _build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(238)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(20, 22, 18, 18)
        layout.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_icon = QLabel("↓")
        brand_icon.setObjectName("brandIcon")
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_icon.setFixedSize(38, 38)
        brand_row.addWidget(brand_icon)

        brand_name = QLabel("velo")
        brand_name.setObjectName("brandName")
        brand_row.addWidget(brand_name)

        beta = QLabel("BETA")
        beta.setObjectName("betaTag")
        brand_row.addWidget(beta)
        brand_row.addStretch()
        layout.addLayout(brand_row)

        eyebrow = QLabel("YOUR MEDIA, UNRESTRICTED")
        eyebrow.setObjectName("eyebrow")
        layout.addSpacing(24)
        layout.addWidget(eyebrow)

        nav_items = [
            ("↓", "Downloads", 0),
            ("▱", "My library", 1),
            ("◷", "History", 2),
            ("⌕", "Discover", 3),
            ("♫", "Playlists", 4),
            ("▣", "Video Player", 5),
        ]
        for icon, label, index in nav_items:
            button = QPushButton(f"{icon}    {label}")
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, i=index: self._navigate(i))
            layout.addWidget(button)
            self.nav_buttons[index] = button

        layout.addSpacing(18)
        playlist_header = QHBoxLayout()
        playlist_label = QLabel("PLAYLISTS")
        playlist_label.setObjectName("eyebrow")
        playlist_header.addWidget(playlist_label)
        playlist_header.addStretch()

        add_playlist = QPushButton("+")
        add_playlist.setObjectName("sidebarAdd")
        add_playlist.setFixedSize(26, 26)
        add_playlist.setCursor(Qt.CursorShape.PointingHandCursor)
        add_playlist.clicked.connect(self._new_playlist)
        playlist_header.addWidget(add_playlist)
        layout.addLayout(playlist_header)

        self.playlist_list = QListWidget()
        self.playlist_list.setObjectName("sidebarPlaylists")
        self.playlist_list.setMaximumHeight(170)
        self.playlist_list.currentRowChanged.connect(self._on_playlist_selected)
        layout.addWidget(self.playlist_list)

        layout.addStretch()

        storage = QFrame()
        storage.setObjectName("storageCard")
        storage_layout = QVBoxLayout(storage)
        storage_layout.setContentsMargins(14, 14, 14, 14)
        storage_layout.setSpacing(8)

        storage_title = QLabel("◉   Always within reach")
        storage_title.setObjectName("storageTitle")
        storage_layout.addWidget(storage_title)

        self.storage_detail = QLabel("Your saved media. No connection needed.")
        self.storage_detail.setObjectName("storageDetail")
        self.storage_detail.setWordWrap(True)
        storage_layout.addWidget(self.storage_detail)

        self.storage_bar = QProgressBar()
        self.storage_bar.setObjectName("storageBar")
        self.storage_bar.setRange(0, 100)
        self.storage_bar.setTextVisible(False)
        self.storage_bar.setFixedHeight(5)
        storage_layout.addWidget(self.storage_bar)

        self.storage_usage = QLabel("Checking local storage…")
        self.storage_usage.setObjectName("storageUsage")
        storage_layout.addWidget(self.storage_usage)
        layout.addWidget(storage)

        settings_button = QPushButton("⚙   Storage settings")
        settings_button.setObjectName("settingsButton")
        settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_button.clicked.connect(self.browse_dir)
        layout.addWidget(settings_button)

        return sidebar

    def _navigate(self, index):
        if index != 5:
            self._last_content_page = index
        self.pages.setCurrentIndex(index)
        for item_index, button in self.nav_buttons.items():
            button.setChecked(item_index == index)

    def _return_to_previous_page(self):
        self._navigate(self._last_content_page)

    def _on_media_changed(self, path, title, is_video):
        self.video_page.set_media(path, title, is_video)
        if is_video:
            self._navigate(5)
        elif self.pages.currentIndex() == 5:
            self._navigate(self._last_content_page)

    def _apply_theme(self):
        self.setStyleSheet("""
            QWidget {
                background: #101212;
                color: #e8eae7;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                font-size: 13px;
            }
            QMainWindow, #appRoot, #pageStack { background: #101212; }
            #sidebar {
                background: #171a1a;
                border-right: 1px solid #292e2d;
            }
            #topbar {
                background: #111414;
                border-bottom: 1px solid #282d2c;
            }
            #brandIcon {
                background: #c4fb59;
                color: #18200d;
                border-radius: 11px;
                font-size: 24px;
                font-weight: 800;
            }
            #brandName { font-size: 25px; font-weight: 750; letter-spacing: -1px; }
            #betaTag {
                color: #9da39d; background: #252a29; border-radius: 7px;
                padding: 5px 7px; font-size: 9px; font-weight: 700;
            }
            #eyebrow {
                color: #7d8580; font-size: 9px; font-weight: 700;
                letter-spacing: 1.2px;
            }
            QPushButton#navButton {
                background: transparent; border: 0; border-radius: 9px;
                color: #a3aaa4; text-align: left; padding: 12px 12px;
                font-size: 13px; font-weight: 600;
            }
            QPushButton#navButton:hover { background: #222725; color: #eef2e9; }
            QPushButton#navButton:checked {
                background: #26311b; color: #c7ff62; font-weight: 700;
            }
            #sidebarAdd {
                background: transparent; border: 0; color: #9ba29c;
                font-size: 20px; border-radius: 7px;
            }
            #sidebarAdd:hover { color: #c7ff62; background: #252a27; }
            #sidebarPlaylists {
                background: transparent; border: 0; color: #a9b0aa;
                outline: 0; padding: 2px 0;
            }
            #sidebarPlaylists::item {
                border-radius: 7px; padding: 9px 8px;
            }
            #sidebarPlaylists::item:hover { background: #222725; }
            #sidebarPlaylists::item:selected {
                background: #222725; color: #d7f6a2;
            }
            #storageCard {
                background: #202524; border: 1px solid #2b3230; border-radius: 12px;
            }
            #storageTitle { color: #f0f3ed; font-weight: 700; }
            #storageDetail { color: #929b94; font-size: 11px; }
            #storageUsage { color: #a0a89f; font-size: 10px; }
            QProgressBar#storageBar {
                background: #343b38; border: 0; border-radius: 3px;
            }
            QProgressBar#storageBar::chunk { background: #c4fb59; border-radius: 3px; }
            #settingsButton {
                background: transparent; color: #9da59f; text-align: left;
                border: 0; padding: 10px 4px; border-radius: 7px;
            }
            #settingsButton:hover { color: #e7eee3; background: #222725; }
            #globalSearch {
                background: #1b201f; border: 1px solid #272e2b; border-radius: 9px;
                padding: 11px 14px; color: #edf0ea; selection-background-color: #405329;
            }
            #globalSearch:focus { border: 1px solid #8cae51; }
            #localChip {
                background: #202523; color: #aeb6af; border: 1px solid #2d3531;
                border-radius: 9px; padding: 9px 12px; font-size: 11px;
            }
            #avatar {
                background: #2b302e; border: 1px solid #3a413d; color: #eef1e9;
                border-radius: 18px; min-width: 34px; min-height: 34px;
                font-size: 11px; font-weight: 700;
            }
            QLabel#pageTitle { font-size: 28px; font-weight: 750; color: #f2f4ef; }
            QLabel#pageSubtitle { color: #8f9891; font-size: 12px; }
            QLabel#muted { color: #8e9790; }
            QFrame#panel {
                background: #171c1b; border: 1px solid #2b3230; border-radius: 13px;
            }
            QLabel#panelTitle { font-size: 15px; font-weight: 700; color: #edf0e9; }
            QLabel#fieldLabel { color: #9da69f; font-size: 11px; font-weight: 600; }
            QTextEdit, QLineEdit, QComboBox {
                background: #101413; color: #edf1e9; border: 1px solid #303936;
                border-radius: 8px; padding: 9px 11px; selection-background-color: #526b31;
            }
            QTextEdit:focus, QLineEdit:focus, QComboBox:focus { border: 1px solid #89a94c; }
            QComboBox::drop-down { border: 0; width: 24px; }
            QComboBox QAbstractItemView {
                background: #202624; color: #eef1e9; border: 1px solid #3a443e;
                selection-background-color: #36482a;
            }
            QPushButton {
                background: #242a28; color: #dce2da; border: 1px solid #303936;
                border-radius: 8px; padding: 9px 13px; font-weight: 600;
            }
            QPushButton:hover { background: #2d3531; border-color: #465149; }
            QPushButton:disabled { color: #68716b; background: #1a1f1d; }
            QPushButton#primaryButton {
                background: #c4fb59; color: #18200e; border: 0;
                padding: 11px 17px; font-weight: 800;
            }
            QPushButton#primaryButton:hover { background: #d5ff82; }
            QPushButton#quietButton {
                background: transparent; border: 0; color: #a8b1a9;
            }
            QPushButton#quietButton:hover { background: #232a27; color: #f1f4ed; }
            QPushButton#filterButton {
                background: #202624; color: #a2aaa3; border: 0;
                border-radius: 8px; padding: 8px 12px; font-size: 11px;
            }
            QPushButton#filterButton:checked {
                background: #c4fb59; color: #19210d; font-weight: 800;
            }
            QTableWidget {
                background: #171c1b; alternate-background-color: #191f1d;
                border: 1px solid #2b3230; border-radius: 12px;
                gridline-color: transparent; outline: 0;
            }
            QHeaderView::section {
                background: #171c1b; color: #858e88; border: 0;
                border-bottom: 1px solid #303735; padding: 12px 10px;
                font-size: 10px; font-weight: 700;
            }
            QTableWidget::item {
                border-bottom: 1px solid #282f2c; padding: 8px;
                color: #e6eae3;
            }
            QTableWidget::item:selected { background: #293326; }
            QListWidget {
                background: #171c1b; border: 1px solid #2b3230;
                border-radius: 10px; padding: 5px;
            }
            QListWidget::item { padding: 11px; border-radius: 7px; }
            QListWidget::item:selected { background: #293326; color: #d6f5a1; }
            QProgressBar {
                background: #303735; border: 0; border-radius: 2px; min-height: 5px;
                max-height: 5px; text-visible: false;
            }
            QProgressBar::chunk { background: #c4fb59; border-radius: 2px; }
        """)

    # ------------------------------------------------------------------
    # Downloads
    # ------------------------------------------------------------------
    def _build_download_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(17)

        title_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel("Downloads")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Good things are worth keeping. Save your next favorite.")
        subtitle.setObjectName("pageSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        title_row.addLayout(title_col)
        title_row.addStretch()

        self.queue_count_badge = QLabel("0 items in queue")
        self.queue_count_badge.setStyleSheet(
            "background:#202624;color:#aeb6af;border-radius:8px;padding:9px 12px;font-size:11px;"
        )
        title_row.addWidget(self.queue_count_badge)
        layout.addLayout(title_row)

        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(18, 17, 18, 16)
        panel_layout.setSpacing(12)

        panel_header = QHBoxLayout()
        link_icon = QLabel("↗")
        link_icon.setStyleSheet("color:#c4fb59;font-size:21px;font-weight:700;")
        panel_header.addWidget(link_icon)
        panel_title = QLabel("Drop a link. Keep the moment.")
        panel_title.setObjectName("panelTitle")
        panel_header.addWidget(panel_title)
        panel_header.addStretch()
        self.batch_hint = QLabel("Paste multiple URLs")
        self.batch_hint.setObjectName("muted")
        panel_header.addWidget(self.batch_hint)
        panel_layout.addLayout(panel_header)

        self.url_input = QTextEdit()
        self.url_input.setObjectName("urlInput")
        self.url_input.setPlaceholderText(
            "Paste your URLs here, separated by commas or new lines..."
        )
        self.url_input.setFixedHeight(72)
        panel_layout.addWidget(self.url_input)

        options_row = QHBoxLayout()
        default_label = QLabel("Default format")
        default_label.setObjectName("fieldLabel")
        options_row.addWidget(default_label)

        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems(["MP4", "MP3"])
        self.fmt_combo.setCurrentText("MP4")
        self.fmt_combo.currentTextChanged.connect(self._on_fmt_changed)
        self.fmt_combo.setFixedWidth(92)
        options_row.addWidget(self.fmt_combo)

        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["Best", "1080p", "720p", "480p", "360p"])
        self.quality_combo.setFixedWidth(105)
        options_row.addWidget(self.quality_combo)

        options_row.addStretch()

        self.btn_search_media = QPushButton("⌕  Search")
        self.btn_search_media.setObjectName("quietButton")
        self.btn_search_media.clicked.connect(self.open_search)
        options_row.addWidget(self.btn_search_media)

        self.btn_fetch_info = QPushButton("Analyze links")
        self.btn_fetch_info.setObjectName("quietButton")
        self.btn_fetch_info.clicked.connect(self.fetch_info)
        options_row.addWidget(self.btn_fetch_info)

        self.btn_download = QPushButton("＋  Batch download")
        self.btn_download.setObjectName("primaryButton")
        self.btn_download.clicked.connect(self.start_download)
        options_row.addWidget(self.btn_download)
        panel_layout.addLayout(options_row)

        layout.addWidget(panel)

        filter_row = QHBoxLayout()
        for key, label in [
            ("all", "All downloads"),
            ("downloading", "In progress"),
            ("completed", "Completed"),
            ("queued", "Queued"),
        ]:
            button = QPushButton(label + "  0")
            button.setObjectName("filterButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, k=key: self._set_queue_filter(k))
            filter_row.addWidget(button)
            self.filter_buttons[key] = button
        self.filter_buttons["all"].setChecked(True)
        filter_row.addStretch()
        layout.addLayout(filter_row)

        self.queue_table = QTableWidget(0, 6)
        self.queue_table.setObjectName("queueTable")
        self.queue_table.setHorizontalHeaderLabels([
            "URL", "FILE", "FORMAT / QUALITY", "SIZE", "STATUS", ""
        ])
        self.queue_table.setColumnHidden(0, True)
        header = self.queue_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.queue_table.setColumnWidth(2, 170)
        self.queue_table.setColumnWidth(3, 92)
        self.queue_table.setColumnWidth(4, 185)
        self.queue_table.setColumnWidth(5, 72)
        self.queue_table.verticalHeader().setVisible(False)
        self.queue_table.setShowGrid(False)
        self.queue_table.setAlternatingRowColors(False)
        self.queue_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.queue_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.queue_table, 1)

        destination_row = QHBoxLayout()
        folder_icon = QLabel("▱")
        folder_icon.setStyleSheet("color:#9ba59d;font-size:18px;")
        destination_row.addWidget(folder_icon)

        save_label = QLabel("Save to")
        save_label.setObjectName("muted")
        destination_row.addWidget(save_label)

        self.output_path_label = QLabel(self.output_dir)
        self.output_path_label.setStyleSheet("color:#e4e9e1;font-weight:600;")
        destination_row.addWidget(self.output_path_label)
        destination_row.addStretch()

        self.btn_browse = QPushButton("Change folder")
        self.btn_browse.setObjectName("quietButton")
        self.btn_browse.clicked.connect(self.browse_dir)
        destination_row.addWidget(self.btn_browse)
        layout.addLayout(destination_row)

        footer = QLabel("LOCAL MEDIA WORKSPACE   •   Downloads and playback are managed on this device.")
        footer.setStyleSheet("color:#69736c;font-size:9px;letter-spacing:0.8px;")
        layout.addWidget(footer)

        return page

    def _on_fmt_changed(self, fmt):
        is_audio = fmt.lower() == "mp3"
        self.quality_combo.setEnabled(not is_audio)
        if is_audio:
            self.quality_combo.setCurrentText("Best")

    def _url_text(self):
        return self.url_input.toPlainText().strip()

    def browse_dir(self):
        directory = QFileDialog.getExistingDirectory(
            self, "Choose download folder", self.output_dir
        )
        if directory:
            self.output_dir = directory
            self.settings.setValue("output_dir", directory)
            self.output_path_label.setText(directory)
            self._update_storage_card()

    def open_search(self):
        dialog = SearchDialog(self)
        if dialog.exec() and dialog.selected:
            self._apply_search_selection(dialog.selected)

    def _run_discover_search(self):
        dialog = SearchDialog(self)
        if self.discover_query.text().strip():
            dialog.query.setText(self.discover_query.text().strip())
        if dialog.exec() and dialog.selected:
            self._apply_search_selection(dialog.selected)

    def _apply_search_selection(self, selected):
        self._search_selection = selected
        self.url_input.setPlainText("\n".join(item["url"] for item in selected))
        first = selected[0]
        self.fmt_combo.setCurrentText(first.get("fmt", "mp4").upper())
        selected_quality = str(first.get("quality", "best")).lower().replace("p", "")
        self.quality_combo.setCurrentText("Best" if selected_quality == "best" else f"{selected_quality}p")
        self._navigate(0)

    def fetch_info(self):
        urls = parse_multi_urls(self._url_text())
        if not urls:
            QMessageBox.information(self, "Analyze links", "Paste at least one URL first.")
            return
        self.fetcher = InfoFetcher(urls[0])
        self.fetcher.finished.connect(self._show_info)
        self.fetcher.error.connect(
            lambda error: QMessageBox.warning(self, "Unable to analyze link", error)
        )
        self.fetcher.start()

    def _show_info(self, info):
        title = info.get("title", "")
        duration = info.get("duration", 0) or 0
        uploader = info.get("uploader", "")
        formats = info.get("formats", []) or []
        mp4_formats = [
            item for item in formats
            if item.get("vcodec") != "none" and item.get("ext") == "mp4"
        ]
        audio_formats = [item for item in formats if item.get("acodec") != "none"]
        message = (
            f"Title: {title}\n"
            f"Creator: {uploader}\n"
            f"Duration: {duration} seconds\n"
            f"Available MP4 formats: {len(mp4_formats)}\n"
            f"Available audio formats: {len(audio_formats)}"
        )
        QMessageBox.information(self, "Media details", message)

    def start_download(self):
        text = self._url_text()
        if not text:
            QMessageBox.warning(self, "No links added", "Paste one or more media URLs first.")
            return

        urls = parse_multi_urls(text)
        fmt = self.fmt_combo.currentText().lower()
        quality = self.quality_combo.currentText().lower().replace("p", "")
        if quality == "best":
            quality = "best"
        output_dir = self.output_dir

        for url in urls:
            if url in self.active_downloaders:
                continue

            row = self.queue_table.rowCount()
            self.queue_table.insertRow(row)
            self.queue_table.setRowHeight(row, 76)

            key_item = QTableWidgetItem(url)
            key_item.setData(Qt.ItemDataRole.UserRole, {"fmt": fmt, "quality": quality})
            self.queue_table.setItem(row, 0, key_item)

            title_item = QTableWidgetItem("Getting media details…")
            title_item.setData(Qt.ItemDataRole.UserRole, url)
            self.queue_table.setItem(row, 1, title_item)

            format_label = QLabel(f"{fmt.upper()}   ·   {quality.upper() if quality != 'best' else 'BEST'}")
            format_label.setStyleSheet(
                "background:#252c29;color:#cbd5c9;border-radius:7px;"
                "padding:7px 9px;font-size:10px;font-weight:700;"
            )
            format_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.queue_table.setCellWidget(row, 2, format_label)

            size_label = QLabel("Estimating…")
            size_label.setStyleSheet("color:#a1aaa2;font-size:11px;")
            size_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.queue_table.setCellWidget(row, 3, size_label)

            status_widget = QWidget()
            status_layout = QVBoxLayout(status_widget)
            status_layout.setContentsMargins(4, 7, 4, 7)
            status_layout.setSpacing(7)
            status_label = QLabel("In progress")
            status_label.setStyleSheet("color:#c4fb59;font-size:11px;")
            progress = QProgressBar()
            progress.setRange(0, 100)
            progress.setValue(0)
            progress.setTextVisible(False)
            progress.setFixedHeight(5)
            status_layout.addWidget(status_label)
            status_layout.addWidget(progress)
            self.queue_table.setCellWidget(row, 4, status_widget)

            cancel_button = QPushButton("×")
            cancel_button.setObjectName("quietButton")
            cancel_button.setToolTip("Cancel download")
            cancel_button.setFixedWidth(42)
            cancel_button.clicked.connect(lambda checked=False, u=url: self._cancel(u))
            self.queue_table.setCellWidget(row, 5, cancel_button)

            self.queue_states[url] = "downloading"
            self.queue_status_labels[url] = status_label
            self.queue_progress_bars[url] = progress

            downloader = Downloader(url, output_dir, fmt=fmt, quality=quality)
            downloader.progress.connect(self._on_progress)
            downloader.finished_ok.connect(self._on_finished)
            downloader.failed.connect(self._on_failed)
            self.active_downloaders[url] = downloader
            downloader.start()

        self._update_queue_filters()

    def _cancel(self, url):
        downloader = self.active_downloaders.pop(url, None)
        if downloader:
            downloader.requestInterruption()
            downloader.terminate()
            self.queue_states[url] = "cancelled"
            if url in self.queue_status_labels:
                self.queue_status_labels[url].setText("Cancelled")
                self.queue_status_labels[url].setStyleSheet("color:#9aa39c;font-size:11px;")
            self._update_queue_filters()

    def _find_row_by_url(self, url):
        for row in range(self.queue_table.rowCount()):
            item = self.queue_table.item(row, 0)
            if item and item.text() == url:
                return row
        return -1

    def _on_progress(self, url, percent, speed):
        if url not in self.queue_progress_bars:
            return
        bar = self.queue_progress_bars[url]
        bar.setValue(percent)
        rate = f"{speed / 1024 / 1024:.1f} MB/s" if speed else "Downloading"
        label = self.queue_status_labels.get(url)
        if label:
            label.setText(f"{percent}%  ·  {rate}")
        self._update_queue_filters()

    def _on_finished(self, url, file_path, title):
        self.active_downloaders.pop(url, None)
        row = self._find_row_by_url(url)
        if row >= 0:
            self.queue_table.item(row, 1).setText(title)
            key_item = self.queue_table.item(row, 0)
            options = key_item.data(Qt.ItemDataRole.UserRole) or {}
            fmt = options.get("fmt", "mp4")

            size = 0
            try:
                size = os.path.getsize(file_path)
            except OSError:
                pass
            size_label = self.queue_table.cellWidget(row, 3)
            if isinstance(size_label, QLabel):
                size_label.setText(self._human_size(size) if size else "Saved")

            bar = self.queue_progress_bars.get(url)
            if bar:
                bar.setValue(100)
            status = self.queue_status_labels.get(url)
            if status:
                status.setText("Completed")
                status.setStyleSheet("color:#c4fb59;font-size:11px;")

            self.queue_states[url] = "completed"
            download_id = self.db.add_download(
                url, title, fmt, options.get("quality", "best"),
                file_path, "", 0, "completed"
            )
            saved_record = next(
                (record for record in self.db.get_all_downloads()
                 if record[0] == download_id),
                None
            )

            play_button = QPushButton("▶")
            play_button.setObjectName("quietButton")
            play_button.setToolTip("Play this file")
            if saved_record is not None:
                play_button.clicked.connect(
                    lambda checked=False, selected_record=saved_record:
                    self._play_record_from_collection(
                        selected_record, self.db.get_all_downloads()
                    )
                )
            else:
                play_button.clicked.connect(
                    lambda checked=False, path=file_path, media_title=title:
                    self.player.load_file(path, media_title)
                )
            self.queue_table.setCellWidget(row, 5, play_button)

            self._load_history()

        self._update_queue_filters()

    def _on_failed(self, url, error):
        self.active_downloaders.pop(url, None)
        self.queue_states[url] = "failed"
        status = self.queue_status_labels.get(url)
        if status:
            status.setText("Failed  ·  " + error[:34])
            status.setStyleSheet("color:#e28c84;font-size:10px;")
        self._update_queue_filters()

    def _set_queue_filter(self, filter_key):
        self.queue_filter = filter_key
        for key, button in self.filter_buttons.items():
            button.setChecked(key == filter_key)
        self._update_queue_filters()

    def _update_queue_filters(self):
        counts = {
            "all": len(self.queue_states),
            "downloading": sum(value == "downloading" for value in self.queue_states.values()),
            "completed": sum(value == "completed" for value in self.queue_states.values()),
            "queued": sum(value == "queued" for value in self.queue_states.values()),
        }
        labels = {
            "all": "All downloads",
            "downloading": "In progress",
            "completed": "Completed",
            "queued": "Queued",
        }
        for key, button in self.filter_buttons.items():
            button.setText(f"{labels[key]}  {counts[key]}")
        for row in range(self.queue_table.rowCount()):
            item = self.queue_table.item(row, 0)
            url = item.text() if item else ""
            state = self.queue_states.get(url, "queued")
            visible = self.queue_filter == "all"
            if self.queue_filter == "downloading":
                visible = state == "downloading"
            elif self.queue_filter == "completed":
                visible = state == "completed"
            elif self.queue_filter == "queued":
                visible = state == "queued"
            self.queue_table.setRowHidden(row, not visible)
        self.queue_count_badge.setText(
            f"{counts['all']} items in queue"
        )

    # ------------------------------------------------------------------
    # Library and history
    # ------------------------------------------------------------------
    def _build_library_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 27, 30, 24)
        layout.setSpacing(15)

        title = QLabel("My library")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Your saved media, ready to play offline.")
        subtitle.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.library_table = QTableWidget(0, 4)
        self.library_table.setHorizontalHeaderLabels(["FILE", "FORMAT", "SIZE", ""])
        self.library_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.library_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.library_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.library_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.library_table.setColumnWidth(1, 100)
        self.library_table.setColumnWidth(2, 120)
        self.library_table.setColumnWidth(3, 80)
        self._style_table(self.library_table)
        self.library_table.cellDoubleClicked.connect(self._play_library_row)
        layout.addWidget(self.library_table, 1)
        return page

    def _build_history_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 27, 30, 24)
        layout.setSpacing(15)

        title = QLabel("Download history")
        title.setObjectName("pageTitle")
        subtitle = QLabel("A record of the media you have saved.")
        subtitle.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["FILE", "FORMAT", "QUALITY", "DATE", ""])
        self.history_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.history_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.history_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.history_table.setColumnWidth(1, 95)
        self.history_table.setColumnWidth(2, 100)
        self.history_table.setColumnWidth(3, 165)
        self.history_table.setColumnWidth(4, 80)
        self._style_table(self.history_table)
        self.history_table.cellDoubleClicked.connect(self._play_from_history)
        layout.addWidget(self.history_table, 1)

        actions = QHBoxLayout()
        refresh = QPushButton("↻  Refresh")
        refresh.clicked.connect(self._load_history)
        delete = QPushButton("Delete selected")
        delete.clicked.connect(self._delete_history)
        open_folder = QPushButton("Open folder")
        open_folder.clicked.connect(self._open_history_folder)
        actions.addWidget(refresh)
        actions.addWidget(delete)
        actions.addWidget(open_folder)
        actions.addStretch()
        layout.addLayout(actions)
        return page

    def _style_table(self, table):
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setAlternatingRowColors(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def _load_history(self):
        if not hasattr(self, "history_table"):
            return
        self.history_table.setRowCount(0)
        self.library_table.setRowCount(0)

        for record in self.db.get_all_downloads():
            rid, url, title, fmt, quality, file_path, thumb, duration, status, created = record

            row = self.history_table.rowCount()
            self.history_table.insertRow(row)
            self.history_table.setRowHeight(row, 62)
            name_item = QTableWidgetItem(title)
            name_item.setData(Qt.ItemDataRole.UserRole, record)
            self.history_table.setItem(row, 0, name_item)
            self.history_table.setItem(row, 1, QTableWidgetItem(fmt.upper()))
            self.history_table.setItem(row, 2, QTableWidgetItem(quality.upper()))
            self.history_table.setItem(row, 3, QTableWidgetItem(created[:16].replace("T", " ")))
            play_button = QPushButton("▶")
            play_button.setObjectName("quietButton")
            play_button.clicked.connect(
                lambda checked=False, path=file_path, media_title=title:
                self.player.load_file(path, media_title)
            )
            self.history_table.setCellWidget(row, 4, play_button)

            if status == "completed" and file_path and os.path.isfile(file_path):
                library_row = self.library_table.rowCount()
                self.library_table.insertRow(library_row)
                self.library_table.setRowHeight(library_row, 64)
                library_item = QTableWidgetItem(title)
                library_item.setData(Qt.ItemDataRole.UserRole, record)
                self.library_table.setItem(library_row, 0, library_item)
                self.library_table.setItem(library_row, 1, QTableWidgetItem(fmt.upper()))
                try:
                    size = os.path.getsize(file_path)
                except OSError:
                    size = 0
                self.library_table.setItem(library_row, 2, QTableWidgetItem(self._human_size(size)))
                play = QPushButton("▶")
                play.setObjectName("quietButton")
                play.clicked.connect(
                    lambda checked=False, selected_record=record:
                    self._play_record_from_collection(selected_record, self.db.get_all_downloads())
                )
                self.library_table.setCellWidget(library_row, 3, play)

        self._filter_media_views(self.global_search.text() if hasattr(self, "global_search") else "")

    def _play_record_from_collection(self, selected_record, records):
        """Play a selected item and keep the remaining collection as the player queue."""
        playable = [
            record for record in records
            if len(record) > 8
            and record[8] == "completed"
            and record[5]
            and os.path.isfile(record[5])
        ]
        selected_id = selected_record[0]
        selected_index = next(
            (index for index, record in enumerate(playable) if record[0] == selected_id),
            -1
        )
        if selected_index < 0 and selected_record[5] and os.path.isfile(selected_record[5]):
            playable.insert(0, selected_record)
            selected_index = 0

        if selected_index < 0:
            QMessageBox.information(self, "Media unavailable", "This media file is no longer available.")
            return
        self.player.set_queue(playable, selected_index)

    def _play_from_history(self, row, column):
        item = self.history_table.item(row, 0)
        if item:
            record = item.data(Qt.ItemDataRole.UserRole)
            self._play_record_from_collection(record, self.db.get_all_downloads())

    def _play_library_row(self, row, column):
        item = self.library_table.item(row, 0)
        if item:
            record = item.data(Qt.ItemDataRole.UserRole)
            self._play_record_from_collection(record, self.db.get_all_downloads())

    def _delete_history(self):
        rows = sorted(
            {index.row() for index in self.history_table.selectedIndexes()},
            reverse=True
        )
        for row in rows:
            item = self.history_table.item(row, 0)
            if item:
                record = item.data(Qt.ItemDataRole.UserRole)
                self.db.delete_download(record[0])
        self._load_history()

    def _open_history_folder(self):
        rows = {index.row() for index in self.history_table.selectedIndexes()}
        if not rows:
            return
        item = self.history_table.item(sorted(rows)[0], 0)
        if not item:
            return
        record = item.data(Qt.ItemDataRole.UserRole)
        folder = os.path.dirname(record[5])
        if os.path.isdir(folder):
            if sys.platform == "darwin":
                os.system(f'open "{folder}"')
            elif sys.platform == "win32":
                os.startfile(folder)
            else:
                os.system(f'xdg-open "{folder}"')

    # ------------------------------------------------------------------
    # Discover
    # ------------------------------------------------------------------
    def _build_discover_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 27, 30, 24)
        layout.setSpacing(16)

        title = QLabel("Discover")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Find something worth keeping.")
        subtitle.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setObjectName("panel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(24, 24, 24, 24)
        panel_layout.setSpacing(15)

        headline = QLabel("Find your next favorite.")
        headline.setStyleSheet("font-size:22px;font-weight:750;color:#f1f4ed;")
        panel_layout.addWidget(headline)

        detail = QLabel("Search YouTube for music, videos and creators, then add your picks to the download queue.")
        detail.setObjectName("pageSubtitle")
        detail.setWordWrap(True)
        panel_layout.addWidget(detail)

        search_row = QHBoxLayout()
        self.discover_query = QLineEdit()
        self.discover_query.setPlaceholderText("Search songs, videos, channels...")
        self.discover_query.returnPressed.connect(self._run_discover_search)
        search_row.addWidget(self.discover_query, 1)

        search_button = QPushButton("⌕  Search media")
        search_button.setObjectName("primaryButton")
        search_button.clicked.connect(self._run_discover_search)
        search_row.addWidget(search_button)
        panel_layout.addLayout(search_row)

        layout.addWidget(panel)
        layout.addStretch()
        return page

    # ------------------------------------------------------------------
    # Playlists
    # ------------------------------------------------------------------
    def _build_playlist_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 27, 30, 24)
        layout.setSpacing(15)

        title = QLabel("Playlists")
        title.setObjectName("pageTitle")
        self.playlist_page_subtitle = QLabel("Organize your saved media into collections.")
        self.playlist_page_subtitle.setObjectName("pageSubtitle")
        layout.addWidget(title)
        layout.addWidget(self.playlist_page_subtitle)

        self.pl_items = QListWidget()
        self.pl_items.itemDoubleClicked.connect(self._play_playlist_item)
        layout.addWidget(self.pl_items, 1)

        actions = QHBoxLayout()
        add_history = QPushButton("＋  Add from history")
        add_history.clicked.connect(self._add_history_to_playlist)
        play_all = QPushButton("▶  Play first item")
        play_all.clicked.connect(self._play_all_playlist)
        delete = QPushButton("Delete playlist")
        delete.clicked.connect(self._delete_playlist)
        actions.addWidget(add_history)
        actions.addWidget(play_all)
        actions.addStretch()
        actions.addWidget(delete)
        layout.addLayout(actions)
        return page

    def _load_playlists(self):
        if not hasattr(self, "playlist_list"):
            return
        selected_id = self.current_playlist_id
        self.playlist_list.blockSignals(True)
        self.playlist_list.clear()
        selected_row = -1
        for playlist in self.db.get_playlists():
            item = QListWidgetItem("♫   " + playlist[1])
            item.setData(Qt.ItemDataRole.UserRole, playlist[0])
            self.playlist_list.addItem(item)
            if playlist[0] == selected_id:
                selected_row = self.playlist_list.count() - 1
        self.playlist_list.blockSignals(False)

        if self.playlist_list.count() and selected_row < 0:
            selected_row = 0
        if selected_row >= 0:
            self.playlist_list.setCurrentRow(selected_row)
            self._on_playlist_selected(selected_row)
        else:
            self.current_playlist_id = None
            self.pl_items.clear()
            self.playlist_page_subtitle.setText("Create a playlist to organize your saved media.")

    def _new_playlist(self):
        name, accepted = QInputDialog.getText(self, "New playlist", "Playlist name:")
        if accepted and name.strip():
            playlist_id = self.db.create_playlist(name.strip())
            if playlist_id:
                self.current_playlist_id = playlist_id
                self._load_playlists()
                self._navigate(4)
            else:
                QMessageBox.warning(self, "Name already used", "Choose a different playlist name.")

    def _delete_playlist(self):
        item = self.playlist_list.currentItem()
        if not item:
            return
        playlist_id = item.data(Qt.ItemDataRole.UserRole)
        name = item.text().replace("♫   ", "")
        result = QMessageBox.question(
            self, "Delete playlist", f"Delete '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if result == QMessageBox.StandardButton.Yes:
            self.db.delete_playlist(playlist_id)
            self.current_playlist_id = None
            self._load_playlists()

    def _on_playlist_selected(self, row):
        if row < 0:
            self.current_playlist_id = None
            if hasattr(self, "pl_items"):
                self.pl_items.clear()
            return
        item = self.playlist_list.item(row)
        if not item:
            return
        self.current_playlist_id = item.data(Qt.ItemDataRole.UserRole)
        if hasattr(self, "playlist_page_subtitle"):
            self.playlist_page_subtitle.setText(item.text().replace("♫   ", ""))
        self._load_playlist_items()

    def _load_playlist_items(self):
        if not hasattr(self, "pl_items"):
            return
        self.pl_items.clear()
        if not self.current_playlist_id:
            return
        for record in self.db.get_playlist_items(self.current_playlist_id):
            item = QListWidgetItem(f"{record[2]}     ·     {record[3].upper()}")
            item.setData(Qt.ItemDataRole.UserRole, record)
            self.pl_items.addItem(item)

    def _add_history_to_playlist(self):
        if not self.current_playlist_id:
            QMessageBox.warning(self, "No playlist selected", "Create or select a playlist first.")
            return
        value, accepted = QInputDialog.getText(
            self, "Add from history",
            "Enter history row numbers separated by commas (for example 1,3,5),\n"
            "or leave blank to add all history items."
        )
        if not accepted:
            return
        history = self.db.get_all_downloads()
        if not value.strip():
            for record in history:
                self.db.add_to_playlist(self.current_playlist_id, record[0])
        else:
            try:
                indexes = [int(part.strip()) - 1 for part in value.split(",") if part.strip()]
                for index in indexes:
                    if 0 <= index < len(history):
                        self.db.add_to_playlist(self.current_playlist_id, history[index][0])
            except ValueError:
                QMessageBox.warning(self, "Invalid selection", "Use comma-separated row numbers.")
        self._load_playlist_items()

    def _play_playlist_item(self, item):
        selected_record = item.data(Qt.ItemDataRole.UserRole)
        records = self.db.get_playlist_items(self.current_playlist_id) if self.current_playlist_id else []
        self._play_record_from_collection(selected_record, records)

    def _play_all_playlist(self):
        if not self.current_playlist_id:
            return
        records = self.db.get_playlist_items(self.current_playlist_id)
        first_available = next(
            (record for record in records if record[5] and os.path.isfile(record[5])),
            None
        )
        if first_available:
            self._play_record_from_collection(first_available, records)

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------
    def _filter_media_views(self, query):
        value = query.strip().lower()
        for table, title_column in [
            (getattr(self, "library_table", None), 0),
            (getattr(self, "history_table", None), 0),
            (getattr(self, "queue_table", None), 1),
        ]:
            if table is None:
                continue
            for row in range(table.rowCount()):
                item = table.item(row, title_column)
                text = item.text().lower() if item else ""
                table.setRowHidden(row, bool(value) and value not in text)

    def _update_storage_card(self):
        target = self.output_dir
        while target and not os.path.exists(target):
            parent = os.path.dirname(target)
            if parent == target:
                break
            target = parent
        try:
            usage = shutil.disk_usage(target or str(Path.home()))
            percent = int((usage.used / usage.total) * 100) if usage.total else 0
            self.storage_bar.setValue(percent)
            self.storage_usage.setText(
                f"{self._human_size(usage.used)} of {self._human_size(usage.total)} used"
            )
        except OSError:
            self.storage_usage.setText("Local storage information unavailable")

    @staticmethod
    def _human_size(size):
        if not size:
            return "0 B"
        value = float(size)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
            value /= 1024
        return f"{value:.1f} TB"


    def closeEvent(self, event):
        if hasattr(self, "player"):
            self.player.save_state()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
