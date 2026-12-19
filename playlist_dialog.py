# โมดูลหน้าต่างสำหรับเลือกหรือสร้าง Playlist
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)


# หน้าต่างให้เลือก Playlist เดิมหรือสร้าง Playlist ใหม่สำหรับสื่อที่เลือก
class PlaylistDialog(QDialog):
    """Small themed dialog for adding selected media to an existing or new playlist."""

    # รับชนิดสื่อ จำนวนรายการที่เลือก และ Playlist ที่มีอยู่เพื่อสร้างหน้าต่างเลือก
    def __init__(self, media_type, selected_count, playlists, parent=None):
        super().__init__(parent)
        self.media_type = media_type
        self.action = None
        self.playlist_id = None
        self.playlist_name = None
        self.setWindowTitle("Add to playlist")
        self.setModal(True)
        self.setMinimumWidth(430)
        self.setObjectName("playlistDialog")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(13)

        heading = QLabel("Organize your media")
        heading.setStyleSheet("font-size:20px;font-weight:800;color:#f2f4ef;")
        root.addWidget(heading)

        kind = "Audio" if media_type == "audio" else "Video"
        detail = QLabel(
            f"{selected_count} {kind.lower()} item(s) selected. "
            "Audio and video stay in separate playlists."
        )
        detail.setWordWrap(True)
        detail.setStyleSheet("color:#9aa59c;font-size:12px;")
        root.addWidget(detail)

        existing_card = QFrame()
        existing_card.setStyleSheet(
            "QFrame { background:#202624;border:1px solid #303936;border-radius:11px; }"
        )
        existing_layout = QVBoxLayout(existing_card)
        existing_layout.setContentsMargins(14, 13, 14, 13)
        existing_layout.setSpacing(9)

        existing_title = QLabel("Add to an existing playlist")
        existing_title.setStyleSheet("color:#dfe7dd;font-weight:700;")
        existing_layout.addWidget(existing_title)

        self.playlist_combo = QComboBox()
        for playlist_id, name, _created, _media_type in playlists:
            self.playlist_combo.addItem(name, playlist_id)
        self.playlist_combo.setEnabled(bool(playlists))
        existing_layout.addWidget(self.playlist_combo)

        self.add_button = QPushButton("Add selected media")
        self.add_button.setObjectName("primaryButton")
        self.add_button.setEnabled(bool(playlists))
        self.add_button.clicked.connect(self._accept_existing)
        existing_layout.addWidget(self.add_button)
        root.addWidget(existing_card)

        separator = QLabel("OR CREATE A NEW PLAYLIST")
        separator.setStyleSheet(
            "color:#89958c;font-size:9px;font-weight:800;letter-spacing:1.1px;"
        )
        root.addWidget(separator)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter playlist name")
        self.name_input.setMaxLength(64)
        root.addWidget(self.name_input)

        create_button = QPushButton("＋  Create playlist")
        create_button.setObjectName("primaryButton")
        create_button.clicked.connect(self._accept_new)
        root.addWidget(create_button)

        footer = QHBoxLayout()
        footer.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        root.addLayout(footer)

        self.setStyleSheet("""
            QDialog#playlistDialog { background:#171c1b; }
            QDialog#playlistDialog QLabel { background:transparent; }
            QDialog#playlistDialog QLineEdit, QComboBox {
                background:#101413;color:#edf1e9;border:1px solid #303936;
                border-radius:8px;padding:10px;
            }
            QDialog#playlistDialog QLineEdit:focus, QComboBox:focus {
                border:1px solid #91b94c;
            }
            QDialog#playlistDialog QPushButton {
                background:#242a28;color:#dce2da;border:1px solid #303936;
                border-radius:8px;padding:9px 13px;font-weight:650;
            }
            QDialog#playlistDialog QPushButton#primaryButton {
                background:#c4fb59;color:#18200e;border:0;font-weight:800;
            }
            QDialog#playlistDialog QPushButton:disabled { color:#657067; }
        """)

    # ยืนยันการเพิ่มสื่อเข้า Playlist ที่มีอยู่
    def _accept_existing(self):
        self.action = "existing"
        self.playlist_id = self.playlist_combo.currentData()
        if self.playlist_id is not None:
            self.accept()

    # ตรวจสอบชื่อและยืนยันการสร้าง Playlist ใหม่
    def _accept_new(self):
        name = self.name_input.text().strip()
        if not name:
            self.name_input.setFocus()
            self.name_input.setPlaceholderText("Please enter a playlist name")
            return
        self.action = "create"
        self.playlist_name = name
        self.accept()
