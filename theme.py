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
                max-height: 5px;
            }
            QProgressBar::chunk { background: #c4fb59; border-radius: 2px; }
        """

def apply_app_theme(widget):
    widget.setStyleSheet(APP_STYLESHEET)
