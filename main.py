# โมดูลหน้าต่างหลักของ Velo: เชื่อมหน้าจอ ดาวน์โหลด คลังสื่อ ประวัติ และเครื่องเล่นเข้าด้วยกัน
import os
import shutil
import sys
from pathlib import Path

# นำคลาสพื้นฐานของ Qt มาใช้กับ Event, ค่าตั้งค่า และตำแหน่งจัดเก็บข้อมูลของแอป
from PyQt6.QtCore import QEvent, Qt, QSettings, QStandardPaths
# นำเครื่องมือด้านไอคอน คีย์ลัด และการจัดการปุ่มลัดมาใช้
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
# นำ Widget และ Layout ที่ใช้ประกอบหน้าต่างและส่วนติดต่อผู้ใช้มาใช้
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QComboBox, QTableWidget,
    QTableWidgetItem, QFileDialog, QMessageBox, QHeaderView, QProgressBar, QFrame,
    QStackedWidget, QAbstractItemView
)

# นำ Worker สำหรับดาวน์โหลด วิเคราะห์ข้อมูล และตรวจสอบ URL มาใช้
from downloader import Downloader, InfoFetcher, validate_single_url
# นำชั้นจัดการฐานข้อมูลสำหรับประวัติ คลังสื่อ และ Playlist มาใช้
from database import Database
# นำส่วนประกอบเครื่องเล่นหลัก เครื่องเล่นย่อ และหน้าเล่นวิดีโอมาใช้
from player import MiniVideoPlayer, PlayerWidget, VideoPlayerPage
from search_dialog import SearchDialog
from media_details_dialog import MediaDetailsDialog
from playlist_dialog import PlaylistDialog
# นำฟังก์ชันค้นหาไฟล์ทรัพยากรและเตรียมเครื่องมือสื่อ เช่น FFmpeg มาใช้
from app_support import resource_path, configure_media_tools
from app_version import APP_NAME, APP_VERSION, ORGANIZATION_NAME
# นำฟังก์ชันตรวจสอบสภาพแวดล้อมของเครื่องสำหรับ Smoke Test มาใช้
from system_info import collect_system_report
# นำฟังก์ชันกำหนดธีมและสไตล์ของแอปมาใช้
from theme import apply_app_theme

# หน้าต่างหลักทำหน้าที่ประสานงาน UI และเรียกใช้โมดูลเฉพาะทาง โดยไม่ย้าย Logic ของแต่ละระบบมารวมกัน
class MainWindow(QMainWindow):
    """Velo desktop UI. Download, history, playlist and playback services stay in their modules."""

    # เริ่มต้นหน้าต่างหลัก เตรียมฐานข้อมูล ค่าตั้งต้น และสถานะของแอป
    def __init__(self):
        super().__init__()
        # กำหนดชื่อ ไอคอน และขนาดเริ่มต้นของหน้าต่างหลัก
        self.setWindowTitle(f"{APP_NAME} — Media Downloader")
        self.setWindowIcon(QIcon(str(resource_path("assets/velo-logo.svg"))))
        self.resize(1360, 860)
        self.setMinimumSize(820, 560)

        # ใช้ตำแหน่ง App Data มาตรฐานของระบบปฏิบัติการเพื่อเก็บข้อมูลส่วนตัวของแอป
        self.app_data_dir = Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation
        ))
        self.app_data_dir.mkdir(parents=True, exist_ok=True)
        # กำหนดตำแหน่งฐานข้อมูลปัจจุบัน และตรวจสอบฐานข้อมูลจากเวอร์ชันเก่าเพื่อย้ายข้อมูล
        database_path = self.app_data_dir / "history.db"
        legacy_database = Path(__file__).resolve().parent / "history.db"
        # ในการพัฒนาและทดสอบผ่าน Container จะไม่คัดลอกฐานข้อมูลเก่าจากโฟลเดอร์ Source
        # เข้าไปยังพื้นที่ข้อมูลแยกของ Container เพื่อไม่ให้ข้อมูลของนักพัฒนาปะปนกัน
        allow_legacy_migration = os.environ.get("VELO_DISABLE_LEGACY_DB_MIGRATION") != "1"
        if allow_legacy_migration and legacy_database.is_file() and not database_path.exists():
            shutil.copy2(legacy_database, database_path)
        self.db = Database(str(database_path))
        # QSettings เก็บค่าที่ผู้ใช้เลือกไว้ เช่น โฟลเดอร์ดาวน์โหลดและแหล่ง Cookies
        self.settings = QSettings("Jelly", "Velo")
        self.output_dir = self.settings.value(
            "output_dir", str(Path.home() / "Downloads" / "Velo")
        )
        self.cookies_source = str(self.settings.value("cookies_source", "") or "")
        self._last_cookies_index = 0
        # เก็บ Worker และ Widget ที่เกี่ยวข้องกับแต่ละ URL เพื่ออัปเดตหรือยกเลิกงานได้
        self.active_downloaders = {}
        self.queue_status_labels = {}
        self.queue_progress_bars = {}
        self.library_filter = "all"
        self.nav_buttons = {}
        self.nav_button_meta = {}
        self.library_filter_buttons = {}
        self.playlist_nav_buttons = []
        self.active_playlist_id = None
        self._video_fullscreen = False
        self._was_maximized_before_fullscreen = False
        self._mini_video_dismissed = False
        self._last_content_page = 0
        self._sidebar_compact = None
        self._content_compact = None

        # สร้าง UI ให้พร้อมก่อนโหลดข้อมูลประวัติและสถานะการเล่น
        self._init_ui()
        self.player.reconcile_downloads(self.db.get_all_downloads())
        self._load_history()
        self._update_storage_card()

    # ------------------------------------------------------------------
    # Application shell
    # ------------------------------------------------------------------
    # ประกอบโครงหน้าต่าง แถบเมนู เครื่องเล่น และหน้าหลักทั้ง 4 หน้า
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

        # ใช้ QMediaPlayer ตัวเดียวร่วมกันระหว่างแถบควบคุมขนาดเล็กและหน้า Video Player
        # ใช้เครื่องเล่นตัวเดียวร่วมกันระหว่างแถบควบคุมด้านล่างและหน้า Video Player
        self.player = PlayerWidget()
        self.video_page = VideoPlayerPage(self.player.player)
        self.video_page.backRequested.connect(self._return_to_previous_page)
        self.video_page.fullscreenRequested.connect(self._set_video_fullscreen)
        self.player.mediaChanged.connect(self._on_media_changed)
        self.player.openPlayerRequested.connect(self._restore_video_player)
        self.escape_fullscreen_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.escape_fullscreen_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self.escape_fullscreen_shortcut.activated.connect(self._exit_video_fullscreen)

        # QStackedWidget ใช้สลับหน้าโดยไม่ต้องสร้างหน้าต่างใหม่ทุกครั้ง
        self.pages = QStackedWidget()
        # กำหนด Object Name เพื่อให้ QSS อ้างอิงหรือค้นหา Widget นี้ได้
        self.pages.setObjectName("pageStack")
        # เพิ่มหน้า Downloads เป็นหน้าลำดับที่ 0
        self.pages.addWidget(self._build_download_tab())   # 0 Downloads
        # เพิ่มหน้า My Library เป็นหน้าลำดับที่ 1
        self.pages.addWidget(self._build_library_tab())    # 1 My library
        # เพิ่มหน้า History เป็นหน้าลำดับที่ 2
        self.pages.addWidget(self._build_history_tab())    # 2 History
        # เพิ่มหน้า Video Player เป็นหน้าลำดับที่ 3
        self.pages.addWidget(self.video_page)               # 3 Video Player
        # สร้าง Mini Player โดยวางทับอยู่ภายในพื้นที่ของ QStackedWidget
        self.mini_video = MiniVideoPlayer(self.pages)
        self.mini_video.hide()
        self.mini_video.expandRequested.connect(self._restore_video_player)
        self.mini_video.closeRequested.connect(self._dismiss_mini_video)
        content.addWidget(self.pages, 1)

        content.addWidget(self.player)

        content_widget = QWidget()
        content_widget.setLayout(content)
        shell.addWidget(content_widget, 1)

        # ใช้ธีมส่วนกลางหลังจากสร้าง Widget ที่ต้องการทั้งหมดแล้ว
        apply_app_theme(self)
        self._navigate(0)
        # คืนค่าหน้าเล่นสื่อแบบรวมสำหรับทั้งไฟล์เสียงและวิดีโอ หากมีไฟล์ที่เล่นค้างอยู่
        # หากมีไฟล์ที่เล่นค้างไว้ ให้คืนข้อมูลสื่อและเปิดหน้าเครื่องเล่นทันที
        if self.player.current_file:
            self.video_page.set_media(
                self.player.current_file,
                self.player.current_title,
                self.player.is_video,
                self.player.current_thumbnail,
            )
            self._navigate(3)

    # สร้างแถบนำทางด้านซ้าย รวมเมนู Playlist และข้อมูลพื้นที่จัดเก็บ
    def _build_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        self.sidebar = sidebar
        sidebar.setFixedWidth(238)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(20, 22, 18, 18)
        layout.setSpacing(8)

        # ส่วนหัว Sidebar แสดงโลโก้และชื่อแอป
        brand_row = QHBoxLayout()
        brand_icon = QLabel("↓")
        brand_icon.setObjectName("brandIcon")
        brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_icon.setFixedSize(38, 38)
        brand_row.addWidget(brand_icon)

        brand_name = QLabel("velo")
        self.sidebar_brand_name = brand_name
        brand_name.setObjectName("brandName")
        brand_row.addWidget(brand_name)
        brand_row.addStretch()
        layout.addLayout(brand_row)

        eyebrow = QLabel("YOUR MEDIA, UNRESTRICTED")
        self.sidebar_eyebrow = eyebrow
        eyebrow.setObjectName("eyebrow")
        layout.addSpacing(24)
        layout.addWidget(eyebrow)

        # กำหนดรายการเมนูหลักและหมายเลขหน้าที่แต่ละปุ่มต้องเปิด
        nav_items = [
            ("↓", "Downloads", 0),
            ("▱", "My library", 1),
            ("◷", "History", 2),
        ]
        for icon, label, index in nav_items:
            button = QPushButton(f"{icon}    {label}")
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, i=index: self._navigate(i))
            layout.addWidget(button)
            self.nav_buttons[index] = button
            self.nav_button_meta[index] = (icon, label)

        # พื้นที่แสดง Playlist ที่สร้างไว้ แยกกลุ่ม Audio และ Video
        self.playlist_nav_frame = QFrame()
        self.playlist_nav_frame.setObjectName("playlistNavFrame")
        self.playlist_nav_layout = QVBoxLayout(self.playlist_nav_frame)
        self.playlist_nav_layout.setContentsMargins(0, 8, 0, 4)
        self.playlist_nav_layout.setSpacing(5)
        layout.addWidget(self.playlist_nav_frame)
        self._refresh_playlist_sidebar()

        layout.addStretch()

        # การ์ดแสดงข้อมูลพื้นที่จัดเก็บของเครื่อง
        storage = QFrame()
        self.sidebar_storage_card = storage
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

        # ปุ่มเปิดหน้าต่างเลือกโฟลเดอร์ดาวน์โหลด
        settings_button = QPushButton("⚙   Storage settings")
        self.sidebar_settings_button = settings_button
        settings_button.setObjectName("settingsButton")
        settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        settings_button.clicked.connect(self.browse_dir)
        layout.addWidget(settings_button)

        return sidebar

    # ปรับขนาด Sidebar ตาราง และพื้นที่เนื้อหาให้เหมาะกับขนาดหน้าต่าง
    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = event.size().width()

        # เมื่อหน้าต่างแคบลง ให้ย่อ Sidebar เหลือเฉพาะไอคอน
        compact_sidebar = width < 1120
        if compact_sidebar != self._sidebar_compact:
            self._sidebar_compact = compact_sidebar
            self.sidebar.setFixedWidth(76 if compact_sidebar else 238)
            self.sidebar.layout().setContentsMargins(
                8 if compact_sidebar else 20,
                18 if compact_sidebar else 22,
                8 if compact_sidebar else 18,
                14 if compact_sidebar else 18,
            )
            for index, button in self.nav_buttons.items():
                icon, label = self.nav_button_meta[index]
                button.setText(icon if compact_sidebar else f"{icon}    {label}")
                button.setToolTip(label if compact_sidebar else "")
                button.setStyleSheet(
                    "text-align:center;padding:12px 2px;" if compact_sidebar else ""
                )
            self.sidebar_brand_name.setVisible(not compact_sidebar)
            self.sidebar_eyebrow.setVisible(not compact_sidebar)
            self.sidebar_storage_card.setVisible(not compact_sidebar)
            self.sidebar_settings_button.setVisible(not compact_sidebar)
            self.playlist_nav_frame.setVisible(not compact_sidebar and bool(self.db.get_playlists()))

        # ปรับระยะขอบของเนื้อหาให้เหมาะกับพื้นที่หน้าจอที่เหลือ
        compact_content = width < 960
        if compact_content != self._content_compact:
            self._content_compact = compact_content
            margin = 14 if compact_content else (22 if width < 1200 else 30)
            for index in range(min(4, self.pages.count())):
                page = self.pages.widget(index)
                if page and page.layout():
                    if page is self.video_page and self._video_fullscreen:
                        continue
                    page.layout().setContentsMargins(margin, 20 if compact_content else 27, margin, 18 if compact_content else 24)
        if hasattr(self, "queue_table"):
            self.queue_table.setColumnHidden(2, width < 860)
            self.queue_table.setColumnHidden(3, width < 1020)
        if hasattr(self, "library_table"):
            self.library_table.setColumnHidden(2, width < 860)
            self.library_table.setColumnHidden(3, width < 1020)
        if hasattr(self, "history_table"):
            self.history_table.setColumnHidden(2, width < 960)
        self._position_mini_video()
        if hasattr(self, "mini_video") and self.mini_video.isVisible():
            self.mini_video.raise_()

    # ติดตามการเปลี่ยนสถานะหน้าต่างเพื่อคืนส่วนควบคุมเมื่อออกจากเต็มจอ
    def changeEvent(self, event):
        super().changeEvent(event)
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self._video_fullscreen
            and not self.isFullScreen()
        ):
            self._video_fullscreen = False
            self.video_page.set_fullscreen_mode(False)
            self.sidebar.show()
            self.player.show()
            self._sync_mini_video_player()

    # สลับหน้าที่แสดงและอัปเดตสถานะปุ่มนำทางให้ตรงกับหน้าปัจจุบัน
    def _navigate(self, index):
        if index in (0, 1, 2):
            self._last_content_page = index
        self.pages.setCurrentIndex(index)
        for item_index, button in self.nav_buttons.items():
            button.setChecked(item_index == index)
        self._sync_mini_video_player()

    # กลับไปยังหน้าทำงานล่าสุดก่อนเปิดหน้า Video Player
    def _return_to_previous_page(self):
        self._navigate(self._last_content_page)

    # เปิดหน้า Video Player อีกครั้งเมื่อมีไฟล์สื่อที่กำลังเล่น
    def _restore_video_player(self):
        if not self.player.current_file:
            return
        self._mini_video_dismissed = False
        self._navigate(3)

    # ซ่อน Mini Player ตามคำสั่งปิดของผู้ใช้
    def _dismiss_mini_video(self):
        self._mini_video_dismissed = True
        self._sync_mini_video_player()

    # คำนวณตำแหน่งและขนาดของ Mini Player ภายในพื้นที่เนื้อหา
    def _position_mini_video(self):
        if not hasattr(self, "mini_video") or not hasattr(self, "pages"):
            return
        area = self.pages.rect()
        width = 272 if area.width() < 780 else 320
        height = int(round(width * 9 / 16)) + 32
        x = max(12, area.width() - width - 18)
        y = max(12, area.height() - height - 16)
        self.mini_video.setGeometry(x, y, width, height)

    # เลือกพื้นที่แสดงภาพของเครื่องเล่นระหว่างหน้า Video Player และ Mini Player
    def _sync_mini_video_player(self):
        if not hasattr(self, "mini_video"):
            return
        should_show_mini = (
            bool(self.player.current_file)
            and bool(self.player.is_video)
            and self.pages.currentIndex() != 3
            and not self._video_fullscreen
            and not self._mini_video_dismissed
        )
        if should_show_mini:
            self.mini_video.set_title(self.player.current_title)
            if self.player.player.videoOutput() is not self.mini_video.video_widget:
                self.player.player.setVideoOutput(self.mini_video.video_widget)
            self._position_mini_video()
            self.mini_video.show()
            self.mini_video.raise_()
            return

        if self.mini_video.isVisible():
            self.mini_video.hide()
        if self.player.player.videoOutput() is not self.video_page.video_widget:
            self.player.player.setVideoOutput(self.video_page.video_widget)

    # เปิดหรือปิดโหมดเต็มจอ พร้อมจัดการการซ่อนและคืนองค์ประกอบหน้าต่าง
    def _set_video_fullscreen(self, enabled):
        enabled = bool(enabled and self.video_page.current_is_video)
        if enabled == self._video_fullscreen:
            return

        if enabled:
            self._was_maximized_before_fullscreen = self.isMaximized()
            self._video_fullscreen = True
            self._sync_mini_video_player()
            self.sidebar.hide()
            self.player.hide()
            self.video_page.set_fullscreen_mode(True)
            self.showFullScreen()
            self.video_page.video_widget.setFocus(Qt.FocusReason.OtherFocusReason)
            return

        self.video_page.set_fullscreen_mode(False)
        self._video_fullscreen = False
        self.showNormal()
        self.sidebar.show()
        self.player.show()
        if self._was_maximized_before_fullscreen:
            self.showMaximized()
        self._sync_mini_video_player()
        self.video_page.video_widget.setFocus(Qt.FocusReason.OtherFocusReason)

    # ออกจากโหมดเต็มจอเมื่อผู้ใช้กดปุ่ม Escape
    def _exit_video_fullscreen(self):
        if self._video_fullscreen:
            self._set_video_fullscreen(False)

    # อัปเดตหน้าเล่นสื่อและการนำทางเมื่อไฟล์ที่กำลังเล่นเปลี่ยนไป
    def _on_media_changed(self, path, title, is_video, thumbnail):
        self.video_page.set_media(path, title, is_video, thumbnail)
        if path:
            if not self.player.is_auto_advancing:
                self._mini_video_dismissed = False
                self._navigate(3)
            else:
                self._sync_mini_video_player()
        elif self.pages.currentIndex() == 3:
            self._mini_video_dismissed = False
            self._navigate(self._last_content_page)
        else:
            self._mini_video_dismissed = False
            self._sync_mini_video_player()


    # สร้างหน้า Downloads สำหรับป้อน URL ตั้งค่ารูปแบบ และติดตามรายการดาวน์โหลด
    def _build_download_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 22)
        layout.setSpacing(17)

        # ส่วนหัวของหน้า Downloads ประกอบด้วยชื่อหน้าและคำอธิบาย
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

        # self.queue_count_badge = QLabel("0 items in queue")
        # self.queue_count_badge.setStyleSheet(
        #     "background:#202624;color:#aeb6af;border-radius:8px;padding:9px 12px;font-size:11px;"
        # )
        # title_row.addWidget(self.queue_count_badge)
        layout.addLayout(title_row)

        # แผงรับ URL และตัวเลือกการดาวน์โหลด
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
        self.batch_hint = QLabel("One URL per download")
        self.batch_hint.setObjectName("muted")
        panel_header.addWidget(self.batch_hint)
        panel_layout.addLayout(panel_header)

        # ช่องป้อน URL ของสื่อที่ต้องการวิเคราะห์หรือดาวน์โหลด
        self.url_input = QLineEdit()
        self.url_input.setObjectName("urlInput")
        self.url_input.setPlaceholderText(
            "Paste one media URL from YouTube, Instagram, Facebook, X, or another supported site"
        )
        self.url_input.setClearButtonEnabled(True)
        self.url_input.setFixedHeight(42)
        panel_layout.addWidget(self.url_input)

        # แถวตัวเลือก Format, Quality, Cookies และปุ่มคำสั่ง
        options_row = QHBoxLayout()
        default_label = QLabel("Format")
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

        cookies_label = QLabel("Cookies")
        cookies_label.setObjectName("fieldLabel")
        options_row.addWidget(cookies_label)

        self.cookies_combo = QComboBox()
        self.cookies_combo.setFixedWidth(140)
        self.cookies_combo.setToolTip(
            "Optional browser or cookies.txt authentication for X, Facebook, Instagram, Snapchat, etc."
        )
        self._populate_cookies_combo()
        self.cookies_combo.currentIndexChanged.connect(self._on_cookies_changed)
        options_row.addWidget(self.cookies_combo)

        options_row.addStretch()

        self.btn_search_media = QPushButton("⌕  Search")
        self.btn_search_media.setObjectName("quietButton")
        self.btn_search_media.clicked.connect(self.open_search)
        options_row.addWidget(self.btn_search_media)

        self.btn_fetch_info = QPushButton("Analyze URL")
        self.btn_fetch_info.setObjectName("quietButton")
        self.btn_fetch_info.clicked.connect(self.fetch_info)
        options_row.addWidget(self.btn_fetch_info)

        self.btn_download = QPushButton("＋  Download")
        self.btn_download.setObjectName("primaryButton")
        self.btn_download.clicked.connect(self.start_download)
        options_row.addWidget(self.btn_download)
        panel_layout.addLayout(options_row)

        layout.addWidget(panel)

        # ตารางติดตามคิวดาวน์โหลด โดยซ่อนคอลัมน์ URL ที่ใช้เป็นข้อมูลอ้างอิงภายใน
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

        # แสดงโฟลเดอร์ปลายทางและปุ่มเปลี่ยนตำแหน่งจัดเก็บ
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

    # ปรับตัวเลือกคุณภาพให้เหมาะกับรูปแบบ MP3 หรือ MP4
    def _on_fmt_changed(self, fmt):
        is_audio = fmt.lower() == "mp3"
        self.quality_combo.setEnabled(not is_audio)
        if is_audio:
            self.quality_combo.setCurrentText("Best")

    # อ่านข้อความจากช่อง URL และตัดช่องว่างหัวท้ายออก
    def _url_text(self):
        return self.url_input.text().strip()

    # ตรวจสอบ URL ก่อนนำไปวิเคราะห์หรือเริ่มดาวน์โหลด
    def _validated_url(self):
        try:
            return validate_single_url(self._url_text())
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid media URL", str(exc))
            return None

    # เปิดหน้าต่างให้เลือกโฟลเดอร์ปลายทางสำหรับบันทึกไฟล์
    def browse_dir(self):
        directory = QFileDialog.getExistingDirectory(
            self, "Choose download folder", self.output_dir
        )
        if directory:
            self.output_dir = directory
            self.settings.setValue("output_dir", directory)
            self.output_path_label.setText(directory)
            self._update_storage_card()

    # เปิดหน้าค้นหาสื่อและรับผลลัพธ์ที่ผู้ใช้เลือกกลับมา
    def open_search(self):
        dialog = SearchDialog(self)
        if dialog.exec() and dialog.selected:
            self._apply_search_selection(dialog.selected)

    # นำ URL รูปแบบไฟล์ และคุณภาพจากผลค้นหามาเติมในฟอร์มดาวน์โหลด
    def _apply_search_selection(self, selected):
        self.url_input.setText(selected["url"])
        self.fmt_combo.setCurrentText(selected.get("fmt", "mp4").upper())
        selected_quality = str(selected.get("quality", "best")).lower().replace("p", "")
        self.quality_combo.setCurrentText("Best" if selected_quality == "best" else f"{selected_quality}p")
        self._navigate(0)

    # เตรียมตัวเลือก Browser Cookies และไฟล์ cookies.txt ในรายการ
    def _populate_cookies_combo(self):
        self.cookies_combo.blockSignals(True)
        self.cookies_combo.clear()
        # รายการ Browser ที่รองรับและตัวเลือกไม่ใช้ Cookies
        presets = [
            ("No cookies", ""),
            ("Chrome", "browser:chrome"),
            ("Firefox", "browser:firefox"),
            ("Edge", "browser:edge"),
            ("Brave", "browser:brave"),
            ("Safari (Full Disk Access)", "browser:safari"),
        ]
        for label, value in presets:
            self.cookies_combo.addItem(label, value)

        if self.cookies_source and not self.cookies_source.startswith("browser:"):
            file_name = Path(self.cookies_source).name
            self.cookies_combo.addItem(f"File: {file_name}", self.cookies_source)

        self.cookies_combo.addItem("cookies.txt…", "__file__")
        index = self.cookies_combo.findData(self.cookies_source)
        if index < 0:
            index = 0
            self.cookies_source = ""
        self.cookies_combo.setCurrentIndex(index)
        self._last_cookies_index = index
        self.cookies_combo.blockSignals(False)

    # จัดการการเปลี่ยนแหล่ง Cookies และบันทึกค่าที่ผู้ใช้เลือก
    def _on_cookies_changed(self, index):
        value = self.cookies_combo.itemData(index)
        if value == "__file__":
            selected_file, _ = QFileDialog.getOpenFileName(
                self,
                "Choose Netscape cookies.txt file",
                str(Path.home()),
                "Cookies files (*.txt);;All files (*)",
            )
            if not selected_file:
                self.cookies_combo.blockSignals(True)
                self.cookies_combo.setCurrentIndex(self._last_cookies_index)
                self.cookies_combo.blockSignals(False)
                return
            self.cookies_source = selected_file
            self.settings.setValue("cookies_source", self.cookies_source)
            self._populate_cookies_combo()
            return

        self.cookies_source = str(value or "")
        self._last_cookies_index = index
        self.settings.setValue("cookies_source", self.cookies_source)

    # คืนค่าแหล่ง Cookies ปัจจุบัน หรือ None เมื่อไม่ได้ใช้งาน
    def _current_cookies(self):
        return self.cookies_source or None

    # เริ่มงานดึงรายละเอียดสื่อใน Worker เพื่อไม่ให้หน้าจอหยุดตอบสนอง
    def fetch_info(self):
        url = self._validated_url()
        if not url:
            return
        self.btn_fetch_info.setEnabled(False)
        self.btn_fetch_info.setText("Analyzing…")
        self.fetcher = InfoFetcher(url, cookies=self._current_cookies())
        self.fetcher.finished.connect(self._show_info)
        self.fetcher.error.connect(self._on_info_error)
        self.fetcher.start()

    # คืนสถานะปุ่มวิเคราะห์และแสดงรายละเอียดสื่อเมื่อดึงข้อมูลสำเร็จ
    def _show_info(self, info):
        self.btn_fetch_info.setEnabled(True)
        self.btn_fetch_info.setText("Analyze URL")
        MediaDetailsDialog(info, self).exec()

    # คืนสถานะปุ่มและแจ้งสาเหตุเมื่อไม่สามารถวิเคราะห์ URL ได้
    def _on_info_error(self, error):
        self.btn_fetch_info.setEnabled(True)
        self.btn_fetch_info.setText("Analyze URL")
        QMessageBox.warning(self, "Unable to analyze link", error)

    # ตรวจสอบข้อมูล สร้างแถวในคิว และเริ่มดาวน์โหลดผ่าน Worker
    def start_download(self):
        url = self._validated_url()
        if not url:
            return
        if self.active_downloaders:
            QMessageBox.information(
                self, "Download in progress",
                "One download is already running. Start the next URL after it finishes.",
            )
            return

        # อ่านรูปแบบและคุณภาพที่ผู้ใช้เลือกก่อนสร้างรายการดาวน์โหลด
        fmt = self.fmt_combo.currentText().lower()
        quality = self.quality_combo.currentText().lower().replace("p", "")
        output_dir = self.output_dir

        # เพิ่มแถวใหม่ในตารางเพื่อแสดงสถานะของ URL นี้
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
        status_label = QLabel("Connecting to source…")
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
        self.queue_status_labels[url] = status_label
        self.queue_progress_bars[url] = progress

        # สร้าง Worker แยกจาก UI เพื่อดาวน์โหลดโดยไม่ทำให้หน้าจอค้าง
        downloader = Downloader(
            url, output_dir, fmt=fmt, quality=quality, cookies=self._current_cookies()
        )
        downloader.status_changed.connect(self._on_status_changed)
        downloader.progress.connect(self._on_progress)
        downloader.finished_ok.connect(self._on_finished)
        downloader.failed.connect(self._on_failed)
        self.active_downloaders[url] = downloader
        self.btn_download.setEnabled(False)
        self.btn_download.setText("Downloading…")
        downloader.start()
        self._update_queue_count()

    # ขอหยุด Worker ของ URL ที่ระบุและอัปเดตสถานะในหน้าจอ
    def _cancel(self, url):
        downloader = self.active_downloaders.pop(url, None)
        if downloader:
            downloader.requestInterruption()
            downloader.terminate()
            if url in self.queue_status_labels:
                self.queue_status_labels[url].setText("Cancelled")
                self.queue_status_labels[url].setStyleSheet("color:#9aa39c;font-size:11px;")
            self.btn_download.setEnabled(True)
            self.btn_download.setText("＋  Download")
            self._update_queue_count()

    # ค้นหาแถวของรายการดาวน์โหลดจาก URL ที่ใช้เป็นรหัสอ้างอิง
    def _find_row_by_url(self, url):
        for row in range(self.queue_table.rowCount() - 1, -1, -1):
            item = self.queue_table.item(row, 0)
            if item and item.text() == url:
                return row
        return -1

    # อัปเดตข้อความสถานะของรายการเมื่อ Downloader ส่งสถานะใหม่
    def _on_status_changed(self, url, message):
        label = self.queue_status_labels.get(url)
        if label:
            label.setText(message)
            label.setToolTip(message)
        self._update_queue_count()

    # อัปเดตเปอร์เซ็นต์ ความเร็ว และแถบความคืบหน้าการดาวน์โหลด
    def _on_progress(self, url, percent, speed):
        if url not in self.queue_progress_bars:
            return
        bar = self.queue_progress_bars[url]
        if percent < 0:
            bar.setRange(0, 0)
        else:
            bar.setRange(0, 100)
            bar.setValue(percent)
        label = self.queue_status_labels.get(url)
        if label and percent >= 0:
            rate = f"{speed / 1024 / 1024:.1f} MB/s" if speed else "Receiving data"
            label.setText(f"Downloading · {percent}% · {rate}")
        self._update_queue_count()

    # บันทึกข้อมูลไฟล์ที่ดาวน์โหลดสำเร็จ สร้างปุ่มเล่น และรีเฟรชข้อมูล
    def _on_finished(self, url, file_path, title, metadata):
        self.active_downloaders.pop(url, None)
        self.btn_download.setEnabled(True)
        self.btn_download.setText("＋  Download")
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

            # เลือกภาพตัวอย่างจาก Metadata เพื่อใช้แสดงในรายการสื่อ
            thumbnails = metadata.get("thumbnails") or []
            thumbnail = metadata.get("thumbnail") or next(
                (item.get("url") for item in reversed(thumbnails)
                 if isinstance(item, dict) and item.get("url")),
                "",
            )
            download_id = self.db.add_download(
                url, title, fmt, options.get("quality", "best"),
                file_path, thumbnail, metadata.get("duration", 0) or 0, "completed"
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
                        selected_record, self.db.get_library_downloads()
                    )
                )
            else:
                play_button.clicked.connect(
                    lambda checked=False, path=file_path, media_title=title:
                    self.player.load_file(path, media_title)
                )
            self.queue_table.setCellWidget(row, 5, play_button)

            self._load_history()
            self._update_storage_card()

        self._update_queue_count()

    # อัปเดตจำนวนรายการในคิวเมื่อมีส่วนแสดงจำนวนคิวเปิดใช้งาน
    def _update_queue_count(self):
        """Keep the queue badge in sync without status-filter controls."""
        if hasattr(self, "queue_count_badge") and hasattr(self, "queue_table"):
            self.queue_count_badge.setText(
                f"{self.queue_table.rowCount()} items in queue"
            )

    # จัดการข้อผิดพลาดจาก Downloader และแสดงทางเลือกให้ดูรายละเอียด
    def _on_failed(self, url, error):
        self.active_downloaders.pop(url, None)
        self.btn_download.setEnabled(True)
        self.btn_download.setText("＋  Download")
        status = self.queue_status_labels.get(url)
        if status:
            status.setText("Failed · click ! for details")
            status.setToolTip(error)
            status.setStyleSheet("color:#e28c84;font-size:10px;")
        bar = self.queue_progress_bars.get(url)
        if bar:
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setStyleSheet("QProgressBar::chunk { background:#d66d65; border-radius:2px; }")
        row = self._find_row_by_url(url)
        if row >= 0:
            details_button = QPushButton("!")
            details_button.setObjectName("quietButton")
            details_button.setToolTip("View download error details")
            details_button.setFixedWidth(42)
            details_button.setStyleSheet("color:#f29a91;font-weight:800;")
            details_button.clicked.connect(
                lambda checked=False, message=error:
                QMessageBox.warning(self, "Download failed", message)
            )
            self.queue_table.setCellWidget(row, 5, details_button)
        self._update_queue_count()

    # ------------------------------------------------------------------
    # Library and history
    # ------------------------------------------------------------------
    # สร้างหน้า My Library พร้อมตัวกรองชนิดสื่อและการจัดการ Playlist
    def _build_library_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 27, 30, 24)
        layout.setSpacing(15)

        self.library_title_label = QLabel("My library")
        self.library_title_label.setObjectName("pageTitle")
        self.library_subtitle_label = QLabel("Your saved media, ready to play offline.")
        self.library_subtitle_label.setObjectName("pageSubtitle")
        layout.addWidget(self.library_title_label)
        layout.addWidget(self.library_subtitle_label)

        filter_row = QHBoxLayout()
        for key, label in (("all", "All media"), ("video", "Videos"), ("audio", "Audio")):
            button = QPushButton(label + "  0")
            button.setObjectName("filterButton")
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked=False, selected=key: self._set_library_filter(selected)
            )
            filter_row.addWidget(button)
            self.library_filter_buttons[key] = button
        self.library_filter_buttons["all"].setChecked(True)
        filter_row.addStretch()

        self.add_to_playlist_button = QPushButton("＋  Add to playlist")
        self.add_to_playlist_button.setObjectName("primaryButton")
        self.add_to_playlist_button.setToolTip("Add the checked media files to an audio or video playlist")
        self.add_to_playlist_button.clicked.connect(self._add_selected_to_playlist)
        filter_row.addWidget(self.add_to_playlist_button)

        self.library_back_button = QPushButton("←  All media")
        self.library_back_button.setObjectName("quietButton")
        self.library_back_button.clicked.connect(self._show_all_library)
        self.library_back_button.hide()
        filter_row.addWidget(self.library_back_button)
        layout.addLayout(filter_row)

        # ตารางคลังสื่อแสดงชื่อ ประเภท รูปแบบ ขนาด และปุ่มเล่น
        self.library_table = QTableWidget(0, 6)
        self.library_table.setHorizontalHeaderLabels(["", "FILE", "TYPE", "FORMAT", "SIZE", ""])
        header = self.library_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column in (2, 3, 4, 5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.library_table.setColumnWidth(0, 44)
        self.library_table.setColumnWidth(2, 82)
        self.library_table.setColumnWidth(3, 82)
        self.library_table.setColumnWidth(4, 112)
        self.library_table.setColumnWidth(5, 78)
        self._style_table(self.library_table)
        self.library_table.cellDoubleClicked.connect(self._play_library_row)
        layout.addWidget(self.library_table, 1)
        return page


    # เปลี่ยนตัวกรองรายการระหว่างสื่อทั้งหมด วิดีโอ และเสียง
    def _set_library_filter(self, filter_key):
        self.library_filter = filter_key
        for key, button in self.library_filter_buttons.items():
            button.setChecked(key == filter_key)
        self._apply_library_filter()

    # ซ่อนรายการที่ไม่ตรงตัวกรองและคำนวณจำนวนรายการแต่ละประเภท
    def _apply_library_filter(self):
        counts = {"all": self.library_table.rowCount(), "video": 0, "audio": 0}
        for row in range(self.library_table.rowCount()):
            type_item = self.library_table.item(row, 2)
            media_type = type_item.text().lower() if type_item else "other"
            counts["video"] += media_type == "video"
            counts["audio"] += media_type == "audio"

            matches_type = self.library_filter == "all" or media_type == self.library_filter
            self.library_table.setRowHidden(row, not matches_type)

        labels = {"all": "All media", "video": "Videos", "audio": "Audio"}
        for key, button in self.library_filter_buttons.items():
            button.setText(f"{labels[key]}  {counts[key]}")

    # สร้างหน้า History พร้อมตารางและปุ่มจัดการประวัติการดาวน์โหลด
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

        # ตารางประวัติแสดงข้อมูลไฟล์ รูปแบบ คุณภาพ วันที่ และคำสั่งจัดการ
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
        self.history_table.setColumnWidth(4, 92)
        self._style_table(self.history_table)
        self.history_table.cellDoubleClicked.connect(self._play_from_history)
        layout.addWidget(self.history_table, 1)

        actions = QHBoxLayout()
        refresh = QPushButton("↻  Refresh")
        refresh.clicked.connect(self._load_history)
        actions.addWidget(refresh)

        clean_orphans = QPushButton("Clean old files")
        clean_orphans.setObjectName("quietButton")
        clean_orphans.setToolTip(
            "Select leftover media files in the download folder that are not in My Library"
        )
        clean_orphans.clicked.connect(self._clean_orphaned_media_files)
        actions.addWidget(clean_orphans)
        actions.addStretch()

        delete_all = QPushButton("Delete all")
        delete_all.setObjectName("historyDeleteAllButton")
        delete_all.setToolTip("Remove all entries from History while keeping My Library and playlists")
        delete_all.setStyleSheet(
            "QPushButton#historyDeleteAllButton { background:#3a2524; color:#f29a91; "
            "border:1px solid #56312f; border-radius:8px; padding:9px 13px; font-weight:700; }"
            "QPushButton#historyDeleteAllButton:hover { background:#56312f; color:#fff; }"
        )
        delete_all.clicked.connect(self._delete_all_history)
        self.history_delete_all_button = delete_all
        actions.addWidget(delete_all)
        layout.addLayout(actions)
        return page

    # กำหนดรูปแบบและพฤติกรรมมาตรฐานให้ตารางของแอป
    def _style_table(self, table):
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setAlternatingRowColors(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    # อ่านประวัติและคลังสื่อจากฐานข้อมูลแล้วแสดงข้อมูลลงในตาราง
    def _load_history(self):
        if not hasattr(self, "history_table"):
            return
        self.history_table.setRowCount(0)
        self.library_table.setRowCount(0)

        # โหลดรายการประวัติที่ยังแสดงอยู่จากฐานข้อมูล
        history_records = self.db.get_history_downloads()
        for record in history_records:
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
            play_button.setToolTip("Play this media")
            play_button.clicked.connect(
                lambda checked=False, selected_record=record:
                self._play_record_from_collection(
                    selected_record, self.db.get_history_downloads()
                )
            )
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(2, 2, 2, 2)
            actions_layout.setSpacing(4)
            play_button.setFixedSize(34, 34)
            actions_layout.addWidget(play_button)

            delete_button = QPushButton("×")
            delete_button.setObjectName("historyDeleteButton")
            delete_button.setToolTip("Remove this entry from Download History; keep the file in My Library")
            delete_button.setFixedSize(34, 34)
            delete_button.setStyleSheet(
                "QPushButton#historyDeleteButton { background:#3a2524; color:#f29a91; "
                "border:1px solid #56312f; border-radius:8px; padding:0; font-size:18px; font-weight:700; }"
                "QPushButton#historyDeleteButton:hover { background:#56312f; color:#fff; }"
            )
            delete_button.clicked.connect(
                lambda checked=False, download_id=rid:
                self._delete_history_item(download_id)
            )
            actions_layout.addWidget(delete_button)
            actions_layout.addStretch()
            self.history_table.setCellWidget(row, 4, actions_widget)

        # เลือกรายการจาก Playlist ที่เปิดอยู่ หรือจากคลังสื่อทั้งหมด
        if self.active_playlist_id is not None:
            library_records = self.db.get_playlist_items(self.active_playlist_id)
        else:
            library_records = self.db.get_library_downloads()

        playable_library_records = [
            record for record in library_records
            if len(record) >= 10
            and record[8] == "completed"
            and record[5]
            and os.path.isfile(record[5])
        ]
        for record in playable_library_records:
            rid, url, title, fmt, quality, file_path, thumb, duration, status, created = record
            library_row = self.library_table.rowCount()
            self.library_table.insertRow(library_row)
            self.library_table.setRowHeight(library_row, 64)

            check_item = QTableWidgetItem("")
            check_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
            )
            check_item.setCheckState(Qt.CheckState.Unchecked)
            self.library_table.setItem(library_row, 0, check_item)

            library_item = QTableWidgetItem(title)
            library_item.setData(Qt.ItemDataRole.UserRole, record)
            self.library_table.setItem(library_row, 1, library_item)
            media_type = self._media_type(file_path, fmt)
            self.library_table.setItem(library_row, 2, QTableWidgetItem(media_type.title()))
            self.library_table.setItem(library_row, 3, QTableWidgetItem(fmt.upper()))
            try:
                size = os.path.getsize(file_path)
            except OSError:
                size = 0
            self.library_table.setItem(
                library_row, 4, QTableWidgetItem(self._human_size(size))
            )

            play = QPushButton("▶")
            play.setObjectName("quietButton")
            play.setToolTip("Play this media")
            play.clicked.connect(
                lambda checked=False, selected_record=record, queue=playable_library_records:
                self._play_record_from_collection(selected_record, queue)
            )
            self.library_table.setCellWidget(library_row, 5, play)

        self._apply_library_filter()
        if hasattr(self, "history_delete_all_button"):
            self.history_delete_all_button.setEnabled(self.history_table.rowCount() > 0)
        self._refresh_playlist_sidebar()

    # รวบรวมรายการใน My Library ที่ผู้ใช้ทำเครื่องหมายเลือกไว้
    def _selected_library_records(self):
        selected = []
        for row in range(self.library_table.rowCount()):
            check_item = self.library_table.item(row, 0)
            media_item = self.library_table.item(row, 1)
            if (
                check_item
                and check_item.checkState() == Qt.CheckState.Checked
                and media_item
            ):
                record = media_item.data(Qt.ItemDataRole.UserRole)
                if record:
                    selected.append(record)
        return selected

    # ตรวจสอบชนิดสื่อและเพิ่มรายการที่เลือกลง Playlist หรือสร้าง Playlist ใหม่
    def _add_selected_to_playlist(self):
        selected = self._selected_library_records()
        if not selected:
            QMessageBox.information(
                self, "Select media first",
                "Tick one or more files in My Library before adding them to a playlist.",
            )
            return

        # ตรวจว่ารายการที่เลือกเป็นสื่อชนิดเดียวกัน เพื่อป้องกัน Audio/Video ปะปนใน Playlist
        media_types = {
            self._media_type(record[5], record[3]).lower()
            for record in selected
        }
        if len(media_types) != 1 or next(iter(media_types)) not in {"audio", "video"}:
            QMessageBox.warning(
                self,
                "Keep playlists separate",
                "A playlist can contain audio or video, not both. Select only MP3/audio "
                "files or only MP4/video files, then try again.",
            )
            return

        media_type = next(iter(media_types))
        playlists = self.db.get_playlists(media_type)
        # ให้ผู้ใช้เลือก Playlist เดิมหรือสร้าง Playlist ใหม่
        dialog = PlaylistDialog(media_type, len(selected), playlists, self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        if dialog.action == "create":
            playlist_id = self.db.create_playlist(dialog.playlist_name, media_type)
            if playlist_id is None:
                QMessageBox.warning(
                    self,
                    "Playlist name already exists",
                    "Choose a different name for this playlist.",
                )
                return
        else:
            playlist_id = dialog.playlist_id

        added = sum(
            1 for record in selected
            if self.db.add_to_playlist(playlist_id, record[0])
        )
        if added:
            for row in range(self.library_table.rowCount()):
                check_item = self.library_table.item(row, 0)
                if check_item:
                    check_item.setCheckState(Qt.CheckState.Unchecked)
            QMessageBox.information(
                self,
                "Playlist updated",
                f"Added {added} item(s) to your {media_type} playlist.",
            )
        else:
            QMessageBox.information(
                self,
                "Nothing new to add",
                "These files are already in that playlist.",
            )
        self._refresh_playlist_sidebar()
        if self.active_playlist_id is not None:
            self._load_history()

    # สร้างรายการ Playlist ใน Sidebar ใหม่ตามข้อมูลล่าสุดจากฐานข้อมูล
    def _refresh_playlist_sidebar(self):
        if not hasattr(self, "playlist_nav_layout"):
            return
        while self.playlist_nav_layout.count():
            item = self.playlist_nav_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        self.playlist_nav_buttons = []
        all_playlists = self.db.get_playlists()
        # แบ่ง Playlist ออกเป็นกลุ่ม Audio และ Video ใน Sidebar
        groups = (
            ("audio", "AUDIO PLAYLISTS", "♫"),
            ("video", "VIDEO PLAYLISTS", "▣"),
        )
        for media_type, heading, icon in groups:
            playlists = [item for item in all_playlists if item[3] == media_type]
            if not playlists:
                continue
            section_label = QLabel(heading)
            section_label.setObjectName("playlistSectionLabel")
            self.playlist_nav_layout.addWidget(section_label)
            for playlist_id, name, _created, _kind in playlists:
                button = QPushButton(f"{icon}  {name}")
                button.setObjectName("playlistNavButton")
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setToolTip(f"Open {name}")
                button.clicked.connect(
                    lambda checked=False, selected_id=playlist_id:
                    self._open_playlist(selected_id)
                )
                self.playlist_nav_layout.addWidget(button)
                self.playlist_nav_buttons.append(button)

        has_playlists = bool(all_playlists)
        self.playlist_nav_frame.setVisible(
            has_playlists and not bool(self._sidebar_compact)
        )

    # เปิด Playlist ที่เลือกและแสดงเฉพาะสื่อภายใน Playlist นั้น
    def _open_playlist(self, playlist_id):
        playlist = self.db.get_playlist(playlist_id)
        if not playlist:
            self._refresh_playlist_sidebar()
            return
        self.active_playlist_id = playlist_id
        self.library_title_label.setText(playlist[1])
        count = len(self.db.get_playlist_items(playlist_id))
        kind = "Audio" if playlist[3] == "audio" else "Video"
        self.library_subtitle_label.setText(
            f"{kind} playlist · {count} saved item(s)"
        )
        self.library_back_button.show()
        self.library_filter = "all"
        self._set_library_filter("all")
        self._navigate(1)
        self._load_history()

    # กลับจากมุมมอง Playlist ไปยังคลังสื่อทั้งหมด
    def _show_all_library(self):
        self.active_playlist_id = None
        self.library_title_label.setText("My library")
        self.library_subtitle_label.setText("Your saved media, ready to play offline.")
        self.library_back_button.hide()
        self.library_filter = "all"
        self._set_library_filter("all")
        self._load_history()

    # เริ่มเล่นสื่อที่ผู้ใช้เลือกจากตาราง History
    def _play_from_history(self, row, column):
        item = self.history_table.item(row, 0)
        if item:
            record = item.data(Qt.ItemDataRole.UserRole)
            self._play_record_from_collection(record, self.db.get_history_downloads())

    # เริ่มเล่นสื่อจากแถวที่ผู้ใช้ดับเบิลคลิกใน My Library
    def _play_library_row(self, row, column):
        item = self.library_table.item(row, 1)
        if item:
            record = item.data(Qt.ItemDataRole.UserRole)
            collection = (
                self.db.get_playlist_items(self.active_playlist_id)
                if self.active_playlist_id is not None
                else self.db.get_library_downloads()
            )
            self._play_record_from_collection(record, collection)


    # สร้างคิวจากไฟล์ที่ยังเล่นได้และเริ่มเล่นรายการที่ผู้ใช้เลือก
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
        if selected_index < 0:
            QMessageBox.information(self, "Media unavailable", "This media file is no longer available.")
            return
        self.player.set_queue(playable, selected_index)

    # ปรับเส้นทางไฟล์ให้อยู่ในรูปแบบมาตรฐานเพื่อใช้ตรวจสอบไฟล์ซ้ำ
    @staticmethod
    def _media_path_key(file_path):
        """Normalize a recorded media path for duplicate-reference checks."""
        if not file_path:
            return None
        try:
            return os.path.normcase(
                os.path.realpath(os.path.abspath(os.path.expanduser(str(file_path))))
            )
        except (OSError, TypeError, ValueError):
            return None

    # ลบเฉพาะไฟล์ธรรมดา โดยป้องกันการลบโฟลเดอร์และ Symbolic Link
    @staticmethod
    def _delete_media_file(file_path):
        """Delete one recorded media file, never a directory or symbolic link."""
        if not file_path:
            return None
        media_path = Path(str(file_path)).expanduser()
        try:
            if media_path.is_symlink():
                return "symbolic links are left untouched"
            if not media_path.exists():
                return None
            if not media_path.is_file():
                return "path is not a regular file"
            media_path.unlink()
            return None
        except (OSError, RuntimeError, ValueError) as exc:
            return str(exc)

    # แจ้งรายการไฟล์ที่ลบไม่สำเร็จพร้อมสาเหตุที่เกิดขึ้น
    def _show_media_delete_warnings(self, failures):
        if not failures:
            return
        details = "\n".join(f"• {name}: {error}" for name, error in failures[:5])
        if len(failures) > 5:
            details += f"\n• and {len(failures) - 5} more"
        QMessageBox.warning(
            self,
            "Some files could not be deleted",
            "These files could not be deleted:\n\n"
            + details,
        )

    # ตรวจสอบว่าเส้นทางไฟล์อยู่ภายในโฟลเดอร์ที่อนุญาตหรือไม่
    @staticmethod
    def _path_is_within_directory(file_path, directory):
        """Return True only when a resolved path is inside the selected download folder."""
        try:
            Path(file_path).expanduser().resolve(strict=False).relative_to(
                Path(directory).expanduser().resolve(strict=False)
            )
            return True
        except (OSError, RuntimeError, ValueError):
            return False

    # ค้นหาไฟล์สื่อที่ไม่อยู่ในฐานข้อมูลและให้ผู้ใช้ตรวจสอบก่อนลบ
    def _clean_orphaned_media_files(self):
        """Let users review old, untracked media files left by earlier app versions."""
        media_filter = (
            "Media files (*.mp3 *.mp4 *.m4a *.m4v *.mov *.mkv *.webm *.avi "
            "*.mpeg *.mpg *.m2ts *.mts *.ts *.3gp *.wmv *.flv *.ogv *.vob "
            "*.aac *.flac *.wav *.ogg *.opus *.wma *.aiff *.alac)"
        )
        selected, _ = QFileDialog.getOpenFileNames(
            self,
            "Select old media files not shown in Velo",
            self.output_dir,
            media_filter,
        )
        if not selected:
            return

        # รวบรวมเส้นทางไฟล์ที่ฐานข้อมูลรู้จัก เพื่อป้องกันการลบไฟล์ใน Library
        tracked_paths = {
            self._media_path_key(record[5])
            for record in self.db.get_all_downloads()
            if record[5]
        }
        # เก็บเฉพาะไฟล์ที่ไม่ถูกติดตาม อยู่ในโฟลเดอร์เป้าหมาย และเป็นไฟล์ปกติ
        eligible = []
        skipped = 0
        for raw_path in selected:
            path = Path(raw_path).expanduser()
            media_key = self._media_path_key(raw_path)
            if (
                not media_key
                or media_key in tracked_paths
                or not self._path_is_within_directory(path, self.output_dir)
                or path.is_symlink()
                or not path.is_file()
            ):
                skipped += 1
                continue
            eligible.append(path)

        if not eligible:
            QMessageBox.information(
                self,
                "No untracked media files selected",
                "The selected files are tracked by Velo, outside the current download folder, "
                "or are not regular files. Nothing was deleted.",
            )
            return

        names = "\n".join(f"• {path.name}" for path in eligible[:8])
        if len(eligible) > 8:
            names += f"\n• and {len(eligible) - 8} more"
        # ขอคำยืนยันจากผู้ใช้ก่อนลบไฟล์จริง เพราะการลบไม่สามารถย้อนกลับได้
        answer = QMessageBox.question(
            self,
            "Delete selected old media files?",
            f"Permanently delete {len(eligible)} selected media file(s) from the current "
            f"download folder? These files are not tracked in My Library.\n\n{names}"
            "\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        # เก็บผลลัพธ์ของไฟล์ที่ลบไม่สำเร็จเพื่อนำไปแจ้งผู้ใช้
        failures = []
        for path in eligible:
            error = self._delete_media_file(path)
            if error:
                failures.append((path.name, error))

        self._update_storage_card()
        self._show_media_delete_warnings(failures)
        if skipped:
            QMessageBox.information(
                self,
                "Some files were skipped",
                f"{skipped} selected file(s) were protected and left untouched.",
            )

    # นำรายการออกจาก History โดยเก็บไฟล์จริงใน My Library ไว้
    def _delete_history_item(self, download_id):
        record = next(
            (
                item for item in self.db.get_history_downloads()
                if item[0] == download_id
            ),
            None,
        )
        if record is None:
            return

        answer = QMessageBox.question(
            self,
            "Remove from Download History?",
            "This removes the entry from History only. The downloaded file will stay "
            "in My Library, remain available in playlists, and stay on this device.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.db.hide_download_from_history(download_id)
        self._load_history()

    # ล้างรายการ History ทั้งหมดโดยไม่ลบไฟล์สื่อที่ดาวน์โหลดไว้
    def _delete_all_history(self):
        records = self.db.get_history_downloads()
        if not records:
            return
        answer = QMessageBox.question(
            self,
            "Clear Download History?",
            "Remove all visible entries from History? Your downloaded files, My Library, "
            "playlists, and saved playback queues will stay untouched.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.db.hide_all_history()
        self._load_history()


    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------
    # คำนวณการใช้พื้นที่ดิสก์และอัปเดตข้อมูลพื้นที่จัดเก็บใน Sidebar
    def _update_storage_card(self):
        # หากโฟลเดอร์ดาวน์โหลดไม่อยู่แล้ว ให้ไล่หาโฟลเดอร์แม่ที่ยังมีอยู่จริง
        target = self.output_dir
        while target and not os.path.exists(target):
            parent = os.path.dirname(target)
            if parent == target:
                break
            target = parent
        try:
            # อ่านพื้นที่รวมและพื้นที่ที่ใช้ไปจากดิสก์ของโฟลเดอร์ปลายทาง
            usage = shutil.disk_usage(target or str(Path.home()))
            percent = int((usage.used / usage.total) * 100) if usage.total else 0
            self.storage_bar.setValue(percent)
            self.storage_usage.setText(
                f"{self._human_size(usage.used)} of {self._human_size(usage.total)} used"
            )
        except OSError:
            self.storage_usage.setText("Local storage information unavailable")

    # จำแนกไฟล์ตามนามสกุลและรูปแบบว่าเป็นวิดีโอ เสียง หรือชนิดอื่น
    @staticmethod
    def _media_type(file_path, fmt=""):
        extension = os.path.splitext(str(file_path or ""))[1].lower()
        if PlayerWidget.is_video_file(file_path):
            return "VIDEO"
        audio_extensions = {
            ".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg",
            ".opus", ".wma", ".aiff", ".alac",
        }
        if extension in audio_extensions or str(fmt).lower() == "mp3":
            return "AUDIO"
        return "OTHER"

    # แปลงขนาดจาก Byte เป็นหน่วย KB, MB, GB หรือ TB เพื่อให้อ่านง่าย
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

    # บันทึกสถานะเครื่องเล่นก่อนปิดหน้าต่างแอป
    def closeEvent(self, event):
        if hasattr(self, "player"):
            self.player.save_state()
        super().closeEvent(event)

# เตรียม QApplication ตั้งค่าเครื่องมือสื่อ สร้างหน้าต่าง และรองรับ Smoke Test
def main():
    # ตรวจว่าถูกเรียกด้วยโหมด Smoke Test สำหรับตรวจสอบการเริ่มต้นแอปหรือไม่
    smoke_test = "--smoke-test" in sys.argv
    # สร้าง QApplication ซึ่งเป็นตัวจัดการ Event Loop ของ Qt
    app = QApplication(sys.argv)
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(QIcon(str(resource_path("assets/velo-logo.svg"))))
    # เตรียมตำแหน่ง FFmpeg และเครื่องมือสื่อก่อนเปิดหน้าต่างหลัก
    configure_media_tools()
    app.setStyle("Fusion")
    # สร้างหน้าต่างหลักและประกอบ UI พร้อมข้อมูลเริ่มต้น
    window = MainWindow()
    # โหมดตรวจสอบจะยืนยันจำนวนหน้า FFmpeg และไอคอน โดยไม่เปิดหน้าต่างให้ผู้ใช้
    if smoke_test:
        app.processEvents()
        if window.pages.count() != 4:
            raise SystemExit("The frozen app did not initialize all active pages.")
        system_report = collect_system_report(window.output_dir)
        if not system_report.get("ffmpeg"):
            raise SystemExit("The bundled FFmpeg executable was not found.")
        if window.windowIcon().isNull():
            raise SystemExit("The app logo could not be loaded.")
        window.close()
        app.processEvents()
        if sys.stdout:
            print("Frozen application smoke test passed.", flush=True)
        os._exit(0)
    # แสดงหน้าต่างหลักและเริ่มรับ Event จากผู้ใช้
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
