# โมดูล QSS ส่วนกลางสำหรับกำหนดหน้าตาและรูปแบบ UI ของ Velo
# เก็บ QSS ส่วนกลางสำหรับกำหนดสี ฟอนต์ ระยะห่าง และสถานะของ Widget ต่าง ๆ
APP_STYLESHEET = """
            QWidget {
                background: #101212;
                color: #e8eae7;
                font-size: 13px;
            }
            QMainWindow, #appRoot, #pageStack { background: #101212; }
            #sidebar {
                background: #171a1a;
                border-right: 1px solid #292e2d;
            }
            #brandIcon {
                background: #c4fb59;
                color: #18200d;
                border-radius: 11px;
                font-size: 24px;
                font-weight: 800;
            }
            #brandName { font-size: 25px; font-weight: 750; letter-spacing: -1px; }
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
            #playlistSectionLabel {
                color:#7d8a80;font-size:9px;font-weight:800;
                letter-spacing:1.1px;padding:8px 8px 3px;
            }
            QPushButton#playlistNavButton {
                background:transparent;color:#aab4ab;border:0;
                border-radius:8px;text-align:left;padding:8px 9px;
                font-size:11px;font-weight:650;
            }
            QPushButton#playlistNavButton:hover {
                background:#222a25;color:#e7f0e1;
            }
            QMessageBox, QFileDialog, QInputDialog {
                background:#171c1b;color:#e8eee6;
            }
            QMessageBox QLabel, QInputDialog QLabel {
                color:#e8eee6;font-size:12px;min-width:300px;
            }
            QMessageBox QPushButton, QFileDialog QPushButton, QInputDialog QPushButton {
                background:#242a28;color:#dce2da;border:1px solid #303936;
                border-radius:7px;padding:8px 14px;min-width:78px;
                font-weight:650;
            }
            QMessageBox QPushButton:hover, QFileDialog QPushButton:hover,
            QInputDialog QPushButton:hover {
                background:#303a34;border-color:#8da94d;
            }
            QFileDialog QListView, QFileDialog QTreeView {
                background:#101413;color:#e8eee6;
                border:1px solid #303936;selection-background-color:#36482a;
            }

            QProgressBar {
                background: #303735; border: 0; border-radius: 2px; min-height: 5px;
                max-height: 5px;
            }
            QProgressBar::chunk { background: #c4fb59; border-radius: 2px; }
        """

# นำ QSS ส่วนกลางไปใช้กับ Widget หลักของแอป
def apply_app_theme(widget):
    widget.setStyleSheet(APP_STYLESHEET)
