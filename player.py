# โมดูลเครื่องเล่นเสียงและวิดีโอ คิวเล่น หน้าเต็มจอ และ Mini Player
import json
import os

from PyQt6.QtCore import QEvent, QUrl, Qt, QTimer, QSettings, QThreadPool, pyqtSignal
from PyQt6.QtGui import QFontMetrics, QPixmap
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel,
    QFrame, QStackedWidget
)

from thumbnail_loader import ThumbnailTask


# เครื่องเล่นหลักสำหรับไฟล์เสียงและวิดีโอ รวมถึงคิวเล่น การควบคุมเสียง และการบันทึกตำแหน่งเล่น
class PlayerWidget(QWidget):
    """Persistent compact player with queue navigation and resume position."""

    mediaChanged = pyqtSignal(str, str, bool, str)
    openPlayerRequested = pyqtSignal()

    # เตรียมสถานะเครื่องเล่น สร้าง QMediaPlayer และเรียกสร้างส่วนติดต่อผู้ใช้
    def __init__(self):
        super().__init__()
        self.setObjectName("playerBar")
        self.setMinimumHeight(86)

        self.settings = QSettings("Jelly", "Velo")
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.5)

        self.current_file = None
        self.current_title = ""
        self.current_thumbnail = ""
        self._art_pixmap = None
        self._art_task = None
        self.current_download_id = None
        self.is_video = False
        self.queue = []
        self.current_index = -1
        self._pending_seek = None
        self._restoring = False
        self._position_dirty = False
        self._slider_is_dragging = False
        self._start_playback_after_load = None
        self._queue_finished = False
        self.is_auto_advancing = False

        self._init_ui()
        self._connect_signals()

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._update_position)

        self._restore_state()

    # สร้างแถบเครื่องเล่น ปุ่มควบคุม เวลาเล่น แถบเสียง และภาพปก
    def _init_ui(self):
        self.setStyleSheet("""
            #playerBar { background:#171c1b; border-top:1px solid #303735; }
            QLabel { color:#e9eee6; }
            QLabel#playerTitle { font-size:12px; font-weight:700; }
            QLabel#playerSubtitle { color:#8e9991; font-size:10px; }
            QLabel#playerTime { color:#9aa39c; font-size:10px; }
            QLabel#playerArt {
                background:#475b45; color:#e5f0dd; border-radius:10px;
                font-size:25px; font-weight:700;
            }
            QPushButton {
                background:transparent; border:0; color:#b3bcb4;
                border-radius:18px; min-width:32px; min-height:32px;
                font-size:14px;
            }
            QPushButton:hover { background:#29312d; color:#eff5e9; }
            QPushButton#playButton {
                background:#353d38; color:#d7dfd7;
                min-width:42px; min-height:42px; border-radius:21px;
                font-size:16px; font-weight:800;
                border:1px solid #465149;
            }
            QPushButton#playButton:checked {
                background:#c4fb59; color:#18200e; border:0;
            }
            QPushButton#playButton:hover { border-color:#c4fb59; }
            QPushButton#skipButton { font-size:17px; font-weight:700; }
            QSlider::groove:horizontal {
                background:#343c37; height:4px; border-radius:2px;
            }
            QSlider::sub-page:horizontal {
                background:#c4fb59; border-radius:2px;
            }
            QSlider::handle:horizontal {
                background:#c4fb59; width:9px; margin:-3px 0; border-radius:4px;
            }
        """)

        root = QHBoxLayout(self)
        self.root_layout = root
        root.setContentsMargins(24, 12, 24, 12)
        root.setSpacing(22)

        media_info = QHBoxLayout()
        media_info.setSpacing(12)

        self.art_label = QLabel("♫")
        self.art_label.setObjectName("playerArt")
        self.art_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.art_label.setFixedSize(54, 54)
        self.art_label.setToolTip("Current media artwork")
        self.art_label.installEventFilter(self)
        media_info.addWidget(self.art_label)

        text_column = QVBoxLayout()
        text_column.setSpacing(5)

        self.title_label = QLabel("Nothing playing yet")
        self.title_label.setObjectName("playerTitle")
        self.title_label.setMaximumWidth(245)
        self.title_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.subtitle_label = QLabel("Your local media library")
        self.subtitle_label.setObjectName("playerSubtitle")

        text_column.addWidget(self.title_label)
        text_column.addWidget(self.subtitle_label)
        media_info.addLayout(text_column)
        root.addLayout(media_info, 2)

        playback = QVBoxLayout()
        playback.setSpacing(7)

        controls = QHBoxLayout()
        controls.setSpacing(12)
        controls.addStretch()

        self.btn_previous = QPushButton("≪")
        self.btn_previous.setObjectName("skipButton")
        self.btn_previous.setToolTip("Previous track")
        self.btn_previous.clicked.connect(self.previous_track)
        controls.addWidget(self.btn_previous)

        self.btn_play = QPushButton("▶")
        self.btn_play.setObjectName("playButton")
        self.btn_play.setCheckable(True)
        self.btn_play.setToolTip("Play")
        self.btn_play.clicked.connect(self.toggle_play)
        controls.addWidget(self.btn_play)

        self.btn_next = QPushButton("≫")
        self.btn_next.setObjectName("skipButton")
        self.btn_next.setToolTip("Next track")
        self.btn_next.clicked.connect(self.next_track)
        controls.addWidget(self.btn_next)

        controls.addStretch()
        playback.addLayout(controls)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(9)

        self.pos_label = QLabel("0:00")
        self.pos_label.setObjectName("playerTime")
        self.dur_label = QLabel("0:00")
        self.dur_label.setObjectName("playerTime")

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.sliderPressed.connect(self._on_slider_pressed)
        self.slider.sliderReleased.connect(self._on_slider_released)
        self.slider.sliderMoved.connect(self._seek)

        progress_row.addWidget(self.pos_label)
        progress_row.addWidget(self.slider, 1)
        progress_row.addWidget(self.dur_label)
        playback.addLayout(progress_row)
        root.addLayout(playback, 4)

        volume_row = QHBoxLayout()
        volume_label = QLabel("◖))")
        self.volume_label = volume_label
        volume_label.setStyleSheet("color:#a8b1aa;font-size:12px;")
        volume_row.addWidget(volume_label)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(50)
        self.vol_slider.setFixedWidth(105)
        self.vol_slider.valueChanged.connect(self._set_volume)
        volume_row.addWidget(self.vol_slider)
        root.addLayout(volume_row, 1)

        self._sync_queue_buttons()

    # ตรวจจับ Event ของ Widget ที่ติดตั้งตัวกรองไว้และจัดการปฏิสัมพันธ์ที่เกี่ยวข้อง
    def eventFilter(self, obj, event):
        if (
            obj is self.art_label
            and event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
            and self.current_file
        ):
            self.openPlayerRequested.emit()
            return True
        return super().eventFilter(obj, event)

    # ปรับขนาดภาพปกและองค์ประกอบเครื่องเล่นเมื่อ Widget เปลี่ยนขนาด
    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = event.size().width()
        compact = width < 900
        self.art_label.setVisible(width >= 560)
        self.subtitle_label.setVisible(not compact)
        self.volume_label.setVisible(not compact)
        self.vol_slider.setVisible(not compact)
        self.title_label.setMaximumWidth(150 if compact else 245)
        self.root_layout.setContentsMargins(12 if compact else 24, 8, 12 if compact else 24, 8)
        self.root_layout.setSpacing(10 if compact else 22)
        self._scale_art()

    # แสดงภาพปกเริ่มต้นเมื่อยังไม่มีภาพจาก Metadata
    def _set_default_art(self):
        self.art_label.setPixmap(QPixmap())
        self.art_label.setText("♫")
        self.art_label.setStyleSheet(
            "background:#475b45;color:#e5f0dd;border-radius:10px;"
            "font-size:25px;font-weight:700;"
        )

    # โหลดภาพปกจาก URL ผ่าน Thread Pool
    def _load_art(self, source):
        self._art_pixmap = None
        self._set_default_art()
        source = str(source or "").strip()
        if not source:
            return

        if os.path.isfile(source):
            pixmap = QPixmap(source)
            if not pixmap.isNull():
                self._set_art_pixmap(pixmap)
            return

        if not source.startswith(("https://", "http://")):
            return

        task = ThumbnailTask(source)
        task.signals.loaded.connect(self._on_art_loaded)
        task.signals.failed.connect(self._on_art_failed)
        self._art_task = task
        QThreadPool.globalInstance().start(task)

    # รับภาพปกที่โหลดสำเร็จและนำไปแสดงในเครื่องเล่น
    def _on_art_loaded(self, url, data):
        if url != self.current_thumbnail:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            self._set_art_pixmap(pixmap)

    # จัดการกรณีโหลดภาพปกไม่สำเร็จโดยใช้ภาพเริ่มต้น
    def _on_art_failed(self, url, _error):
        if url == self.current_thumbnail:
            self._set_default_art()

    # กำหนดภาพปกใหม่และเตรียมปรับขนาดให้พอดีกับพื้นที่แสดงผล
    def _set_art_pixmap(self, pixmap):
        self._art_pixmap = pixmap
        self.art_label.setText("")
        self.art_label.setStyleSheet(
            "background:#171c1b;border:0;border-radius:10px;"
        )
        self._scale_art()

    # ปรับขนาดภาพปกตามขนาด Widget โดยรักษาสัดส่วนภาพ
    def _scale_art(self):
        if not self._art_pixmap or self._art_pixmap.isNull():
            return
        target = self.art_label.size()
        if target.width() <= 0 or target.height() <= 0:
            return
        self.art_label.setPixmap(
            self._art_pixmap.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    # เชื่อมสัญญาณของ QMediaPlayer ปุ่ม และ Slider เข้ากับเมธอดที่เกี่ยวข้อง
    def _connect_signals(self):
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.mediaStatusChanged.connect(self._on_status)
        self.player.playbackStateChanged.connect(self._sync_play_button)

    # ------------------------------------------------------------------
    # Queue and track navigation
    # ------------------------------------------------------------------
    # กำหนดคิวสื่อและตำแหน่งเริ่มต้นสำหรับการเล่นต่อเนื่อง
    def set_queue(self, records, start_index=0):
        """Load a queue of database records (id, url, title, ..., file_path)."""
        tracks = []
        for record in records:
            if isinstance(record, dict):
                path = record.get("path") or record.get("file_path")
                title = record.get("title") or os.path.basename(path or "")
                download_id = record.get("download_id", record.get("id"))
            else:
                try:
                    download_id = record[0]
                    path = record[5]
                    title = record[2]
                except (IndexError, TypeError):
                    continue

            if path and os.path.isfile(path):
                thumbnail = (
                    record.get("thumbnail", "")
                    if isinstance(record, dict)
                    else (record[6] if len(record) > 6 else "")
                )
                tracks.append({
                    "path": path,
                    "title": title or os.path.basename(path),
                    "download_id": download_id,
                    "thumbnail": thumbnail or "",
                })

        if not tracks:
            return False

        self.queue = tracks
        self.current_index = max(0, min(start_index, len(tracks) - 1))
        self._sync_queue_buttons()
        self._play_index(self.current_index, start_playback=True)
        self._save_state()
        return True

    # โหลดไฟล์หนึ่งรายการเข้าสู่เครื่องเล่นพร้อมชื่อและภาพตัวอย่าง
    def load_file(self, path, title="", download_id=None, thumbnail=""):
        """Load one local media file, optionally linked to a library record."""
        if not path or not os.path.isfile(path):
            self.subtitle_label.setText("File is not available")
            return
        self.queue = [{
            "path": path,
            "title": title or os.path.basename(path),
            "download_id": download_id,
            "thumbnail": thumbnail or "",
        }]
        self.current_index = 0
        self._sync_queue_buttons()
        self._play_index(0, start_playback=True)

    # เปิดรายการตามลำดับในคิวและกำหนดว่าจะเริ่มเล่นหรือคืนตำแหน่งเดิม
    def _play_index(self, index, start_playback=True, restore_position=0):
        if not (0 <= index < len(self.queue)):
            return

        track = self.queue[index]
        self._queue_finished = False
        self.current_index = index
        self.current_file = track["path"]
        self.current_title = track["title"]
        self.current_download_id = track.get("download_id")
        self.current_thumbnail = str(track.get("thumbnail") or "")
        self._load_art(self.current_thumbnail)
        self.art_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.art_label.setToolTip("Open media player view")
        self.is_video = self.is_video_file(self.current_file)
        self._pending_seek = max(0, int(restore_position or 0))
        self._restoring = restore_position > 0

        self.timer.stop()
        self.player.stop()
        self.slider.setValue(0)
        self.slider.setMaximum(0)
        self.pos_label.setText("0:00")
        self.dur_label.setText("0:00")

        self.title_label.setText(self.current_title)
        self.subtitle_label.setText(
            f"{index + 1} of {len(self.queue)}  ·  Playing from your local library"
            if len(self.queue) > 1 else "Playing from your local library"
        )

        self._start_playback_after_load = bool(start_playback)
        self.player.setSource(QUrl.fromLocalFile(self.current_file))
        self.mediaChanged.emit(self.current_file, self.current_title, self.is_video, self.current_thumbnail)
        self.player.play() if start_playback else self.player.pause()
        self.timer.start()
        self._sync_queue_buttons()
        self._save_state()

    # ย้อนกลับไปยังรายการก่อนหน้าในคิวที่สามารถเล่นได้
    def previous_track(self):
        if not self.queue:
            return
        # A quick previous press restarts the current track; otherwise go back.
        if self.player.position() > 3000:
            self.player.setPosition(0)
            self._save_state()
            return
        if self.current_index > 0:
            self._play_index(self.current_index - 1, start_playback=True)

    # ข้ามไปยังรายการถัดไปในคิวที่สามารถเล่นได้
    def next_track(self):
        if self.current_index + 1 < len(self.queue):
            self._play_index(self.current_index + 1, start_playback=True)

    # เปิดหรือปิดปุ่มก่อนหน้าและถัดไปตามสถานะคิวปัจจุบัน
    def _sync_queue_buttons(self):
        has_previous = self.current_index > 0
        has_next = 0 <= self.current_index < len(self.queue) - 1
        self.btn_previous.setEnabled(has_previous)
        self.btn_next.setEnabled(has_next)

    # ปรับเส้นทางไฟล์ให้อยู่ในรูปแบบมาตรฐานสำหรับเปรียบเทียบ
    @staticmethod
    def _normalized_path(path):
        return os.path.normcase(os.path.abspath(str(path))) if path else ""

    # หยุดและล้างสื่อปัจจุบันพร้อมคืนสถานะส่วนแสดงผล
    def clear_media(self):
        """Stop playback and clear all persisted references to the current media."""
        self.timer.stop()
        self._start_playback_after_load = None
        self._pending_seek = None
        self._restoring = False
        self._queue_finished = False
        self.is_auto_advancing = False
        self.player.stop()
        self.player.setSource(QUrl())

        self.queue = []
        self.current_index = -1
        self.current_file = None
        self.current_title = ""
        self.current_download_id = None
        self.current_thumbnail = ""
        self._art_pixmap = None
        self._set_default_art()
        self.art_label.setCursor(Qt.CursorShape.ArrowCursor)
        self.art_label.setToolTip("Current media artwork")
        self.is_video = False

        self.title_label.setText("Nothing playing yet")
        self.subtitle_label.setText("Your local media library")
        self.pos_label.setText("0:00")
        self.dur_label.setText("0:00")
        self.slider.setRange(0, 0)
        self._sync_queue_buttons()
        self._sync_play_button(self.player.playbackState())

        for key in (
            "player/current_file",
            "player/current_title",
            "player/current_thumbnail",
            "player/current_download_id",
            "player/position_ms",
            "player/current_index",
            "player/queue",
        ):
            self.settings.remove(key)
        self.settings.sync()
        self.mediaChanged.emit("", "", False, "")

    # นำรายการดาวน์โหลดที่ถูกลบออกจากคิวเครื่องเล่นโดยไม่ทำให้รายการอื่นเสียหาย
    def remove_download(self, download_id, file_path=None):
        """Remove a deleted library item from the player queue and stop it if active."""
        path_key = self._normalized_path(file_path)
        current_matches = self.current_download_id == download_id
        if (
            not current_matches
            and self.current_download_id is None
            and path_key
        ):
            current_matches = self._normalized_path(self.current_file) == path_key

        # ตรวจว่ารายการในคิวตรงกับดาวน์โหลดที่กำลังถูกลบหรือไม่
        def is_removed(track):
            track_id = track.get("download_id")
            if track_id is not None:
                return track_id == download_id
            return bool(
                path_key
                and self._normalized_path(track.get("path")) == path_key
            )

        previous_count = len(self.queue)
        self.queue = [track for track in self.queue if not is_removed(track)]

        if current_matches:
            self.clear_media()
            return True

        if self.current_file:
            current_index = next(
                (
                    index for index, track in enumerate(self.queue)
                    if self._normalized_path(track.get("path"))
                    == self._normalized_path(self.current_file)
                    and (
                        self.current_download_id is None
                        or track.get("download_id") == self.current_download_id
                    )
                ),
                -1,
            )
            if current_index < 0:
                self.clear_media()
                return True
            self.current_index = current_index

        self._sync_queue_buttons()
        self._save_state()
        return len(self.queue) != previous_count

    # ตรวจสอบคิวเครื่องเล่นกับรายการที่ยังมีอยู่จริงในฐานข้อมูล
    def reconcile_downloads(self, records):
        """Discard persisted player entries that no longer exist in My Library."""
        records_by_id = {}
        records_by_path = {}
        for record in records:
            try:
                download_id = record[0]
                file_path = record[5]
            except (IndexError, TypeError):
                continue
            if not file_path:
                continue
            records_by_id[download_id] = record
            records_by_path[self._normalized_path(file_path)] = record

        if not self.current_file:
            if (
                self.queue
                or self.settings.contains("player/current_file")
                or self.settings.contains("player/queue")
            ):
                self.clear_media()
            else:
                self.queue = []
                self.current_index = -1
                self.current_download_id = None
                self._sync_queue_buttons()
            return False

        current_record = (
            records_by_id.get(self.current_download_id)
            if self.current_download_id is not None else None
        )
        if current_record is None:
            current_record = records_by_path.get(
                self._normalized_path(self.current_file)
            )
        if current_record is None:
            self.clear_media()
            return False

        valid_queue = []
        for track in self.queue:
            track_path = self._normalized_path(track.get("path"))
            track_id = track.get("download_id")
            record = records_by_id.get(track_id) if track_id is not None else None
            if record is None:
                record = records_by_path.get(track_path)
            if record is None:
                continue
            track["download_id"] = record[0]
            track["path"] = record[5]
            track["title"] = record[2] or track.get("title", "")
            track["thumbnail"] = record[6] or track.get("thumbnail", "")
            valid_queue.append(track)

        current_id = current_record[0]
        current_track_index = next(
            (
                index for index, track in enumerate(valid_queue)
                if track.get("download_id") == current_id
            ),
            -1,
        )
        if current_track_index < 0:
            valid_queue.append({
                "path": current_record[5],
                "title": current_record[2],
                "download_id": current_id,
                "thumbnail": current_record[6] or "",
            })
            current_track_index = len(valid_queue) - 1

        self.queue = valid_queue
        self.current_index = current_track_index
        self.current_file = current_record[5]
        self.current_title = current_record[2]
        self.current_thumbnail = current_record[6] or ""
        self.current_download_id = current_id
        self.is_video = self.is_video_file(self.current_file)
        self._load_art(self.current_thumbnail)
        self.art_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.art_label.setToolTip("Open media player view")
        self._sync_queue_buttons()
        self._save_state()
        return True

    # ------------------------------------------------------------------
    # Play / pause and resume
    # ------------------------------------------------------------------
    # สลับระหว่างเล่นและหยุดชั่วคราวตามสถานะปัจจุบันของเครื่องเล่น
    def toggle_play(self):
        if not self.current_file:
            if self.queue:
                self._queue_finished = False
                self._play_index(max(self.current_index, 0), start_playback=True)
            return

        if self._queue_finished and self.queue:
            self._queue_finished = False
            self._play_index(0, start_playback=True)
            return

        state = self.player.playbackState()
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self._save_state()
        else:
            # QMediaPlayer.pause() preserves its current position.
            self._queue_finished = False
            self.player.play()
            self.timer.start()

        self._sync_play_button(self.player.playbackState())

    # ปรับข้อความหรือไอคอนปุ่มเล่นให้ตรงกับสถานะ QMediaPlayer
    def _sync_play_button(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText("Ⅱ" if playing else "▶")
        self.btn_play.setChecked(playing)
        self.btn_play.setToolTip("Pause" if playing else "Play")
        self.btn_play.setAccessibleName("Pause" if playing else "Play")

    # จัดการสถานะการเล่น เช่น กำลังโหลด เล่นจบ หรือเกิดข้อผิดพลาด
    def _on_status(self, status):
        if status in (
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
        ):
            if self._pending_seek is not None:
                self.player.setPosition(self._pending_seek)
                self._pending_seek = None
            if self._start_playback_after_load is not None:
                should_start = self._start_playback_after_load
                self._start_playback_after_load = None
                if should_start:
                    self.player.play()
                else:
                    self.player.pause()
            self._restoring = False
            self._update_position()
            self._save_state()

        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            if (
                self._restoring
                or self._pending_seek is not None
                or self._start_playback_after_load is not None
            ):
                return
            self.timer.stop()
            next_index = self._next_playable_index(self.current_index + 1)
            if next_index is not None:
                self.is_auto_advancing = True
                try:
                    self._play_index(next_index, start_playback=True)
                finally:
                    self.is_auto_advancing = False
                return

            self._queue_finished = True
            self.player.stop()
            self._on_position_changed(0)
            self._sync_play_button(QMediaPlayer.PlaybackState.StoppedState)
            self._save_state()

    # ค้นหาดัชนีของรายการถัดไปที่มีไฟล์พร้อมให้เล่น
    def _next_playable_index(self, start_index):
        for index in range(max(0, start_index), len(self.queue)):
            path = self.queue[index].get("path")
            if path and os.path.isfile(path):
                return index
        return None

    # อัปเดตระยะเวลารวมของสื่อเมื่อเครื่องเล่นอ่านค่าได้
    def _on_duration_changed(self, duration):
        self.slider.setMaximum(duration)
        self.dur_label.setText(self._fmt(duration))

    # อัปเดตเวลาปัจจุบันและตำแหน่ง Slider ตามการเล่น
    def _on_position_changed(self, position):
        if not self._slider_is_dragging:
            self.slider.setValue(position)
        self.pos_label.setText(self._fmt(position))

    # บันทึกว่าผู้ใช้เริ่มลาก Slider เพื่อป้องกันการอัปเดตทับตำแหน่ง
    def _on_slider_pressed(self):
        self._slider_is_dragging = True

    # นำตำแหน่ง Slider ที่ผู้ใช้เลือกไปใช้เปลี่ยนตำแหน่งเล่น
    def _on_slider_released(self):
        self._slider_is_dragging = False
        self._seek(self.slider.value())
        self._save_state()

    # เลื่อนตำแหน่งการเล่นไปยังเวลาที่กำหนด
    def _seek(self, position):
        self._queue_finished = False
        self.player.setPosition(position)
        self.pos_label.setText(self._fmt(position))

    # ปรับระดับเสียงตามค่าที่ได้รับจาก Volume Slider
    def _set_volume(self, value):
        self.audio_output.setVolume(value / 100.0)

    # อัปเดตเวลาเล่นเป็นระยะเพื่อให้ข้อมูลบน UI เป็นปัจจุบัน
    def _update_position(self):
        position = self.player.position()
        self._on_position_changed(position)
        self.dur_label.setText(self._fmt(self.player.duration()))
        if self.current_file:
            self._save_state()

    # ------------------------------------------------------------------
    # Persist current file, queue and playhead position
    # ------------------------------------------------------------------
    # บันทึกไฟล์ คิว และตำแหน่งเล่นปัจจุบันลงใน QSettings
    def _save_state(self):
        if not self.current_file or self._restoring or self._pending_seek is not None:
            return
        self.settings.setValue("player/current_file", self.current_file)
        self.settings.setValue("player/current_title", self.current_title)
        self.settings.setValue("player/current_thumbnail", self.current_thumbnail)
        if self.current_download_id is None:
            self.settings.remove("player/current_download_id")
        else:
            self.settings.setValue("player/current_download_id", self.current_download_id)
        self.settings.setValue("player/position_ms", int(self.player.position()))
        self.settings.setValue("player/current_index", self.current_index)
        self.settings.setValue("player/queue", json.dumps(self.queue, ensure_ascii=False))
        self.settings.sync()

    # คืนค่าไฟล์ คิว และตำแหน่งเล่นจาก QSettings เมื่อเปิดแอปใหม่
    def _restore_state(self):
        raw_queue = self.settings.value("player/queue", "[]")
        try:
            saved_queue = json.loads(raw_queue) if isinstance(raw_queue, str) else raw_queue
        except (TypeError, ValueError):
            saved_queue = []

        self.queue = [
            item for item in saved_queue
            if isinstance(item, dict) and item.get("path") and os.path.isfile(item["path"])
        ]
        current_file = self.settings.value("player/current_file", "")
        if not current_file or not os.path.isfile(current_file):
            self.clear_media()
            return

        saved_index = int(self.settings.value("player/current_index", 0))
        matching_index = next(
            (i for i, item in enumerate(self.queue) if item["path"] == current_file),
            -1
        )
        if matching_index < 0:
            self.queue.insert(0, {
                "path": current_file,
                "title": self.settings.value("player/current_title", os.path.basename(current_file)),
                "thumbnail": self.settings.value("player/current_thumbnail", ""),
            })
            matching_index = 0

        self.current_index = max(0, min(saved_index, len(self.queue) - 1))
        if self.queue[self.current_index]["path"] != current_file:
            self.current_index = matching_index
        self.current_download_id = self.queue[self.current_index].get("download_id")
        self.current_thumbnail = self.queue[self.current_index].get("thumbnail", "")

        position = int(self.settings.value("player/position_ms", 0))
        self._play_index(
            self.current_index,
            start_playback=False,
            restore_position=position
        )
        self.subtitle_label.setText("Restored · paused where you left off")

    # เรียกบันทึกสถานะเครื่องเล่นก่อนปิดแอปหรือเปลี่ยนสถานะสำคัญ
    def save_state(self):
        """Called by MainWindow.closeEvent before the application exits."""
        self._save_state()

    # ตรวจสอบว่านามสกุลไฟล์เป็นไฟล์วิดีโอที่เครื่องเล่นรองรับหรือไม่
    @staticmethod
    def is_video_file(path):
        """Return True for common local video formats supported by Qt's backend."""
        extension = os.path.splitext(str(path or ""))[1].lower()
        return extension in {
            ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".mpeg", ".mpg",
            ".m2ts", ".mts", ".ts", ".3gp", ".wmv", ".flv", ".ogv", ".vob",
        }

    # แปลงเวลาเล่นจากมิลลิวินาทีเป็นรูปแบบ MM:SS หรือ HH:MM:SS
    @staticmethod
    def _fmt(milliseconds):
        if milliseconds <= 0:
            return "0:00"
        seconds = milliseconds // 1000
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"



# พื้นที่แสดงวิดีโอเต็มจอที่รองรับการโต้ตอบด้วยเมาส์
class FullscreenVideoWidget(QVideoWidget):
    """Video surface that requests in-window fullscreen instead of opening a new window."""

    fullscreenToggleRequested = pyqtSignal()

    # เตรียมสถานะเครื่องเล่น สร้าง QMediaPlayer และเรียกสร้างส่วนติดต่อผู้ใช้
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # สลับโหมดเต็มจอเมื่อผู้ใช้ดับเบิลคลิกบนพื้นที่วิดีโอ
    def mouseDoubleClickEvent(self, event):
        self.fullscreenToggleRequested.emit()
        event.accept()


# หน้าสำหรับเล่นสื่อแบบเต็มพื้นที่ โดยใช้ QMediaPlayer ร่วมกับเครื่องเล่นหลัก
class VideoPlayerPage(QWidget):
    """Integrated media view: video output for MP4 and artwork for audio."""

    backRequested = pyqtSignal()
    fullscreenRequested = pyqtSignal(bool)

    # เตรียมสถานะเครื่องเล่น สร้าง QMediaPlayer และเรียกสร้างส่วนติดต่อผู้ใช้
    def __init__(self, media_player):
        super().__init__()
        self.setObjectName("videoPlayerPage")
        self.media_player = media_player
        self.current_is_video = False
        self.current_path = ""
        self.current_thumbnail = ""
        self._cover_pixmap = None
        self._fullscreen_mode = False
        self._thumbnail_task = None

        root = QVBoxLayout(self)
        self.root_layout = root
        root.setContentsMargins(30, 24, 30, 24)
        root.setSpacing(12)

        self.toolbar = QWidget()
        toolbar = QHBoxLayout(self.toolbar)
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.addStretch()

        self.fullscreen_button = QPushButton("⛶")
        self.fullscreen_button.setObjectName("fullscreenButton")
        self.fullscreen_button.setToolTip("Open video fullscreen")
        self.fullscreen_button.setAccessibleName("Fullscreen video")
        self.fullscreen_button.setFixedSize(38, 38)
        self.fullscreen_button.clicked.connect(self._toggle_fullscreen)
        toolbar.addWidget(self.fullscreen_button)

        self.back_button = QPushButton("←  Back")
        self.back_button.setObjectName("quietButton")
        self.back_button.setToolTip("Return to the previous page")
        self.back_button.clicked.connect(self.backRequested.emit)
        toolbar.addWidget(self.back_button)
        root.addWidget(self.toolbar)

        self.surface = QFrame()
        self.surface.setObjectName("mediaSurface")
        surface_layout = QVBoxLayout(self.surface)
        surface_layout.setContentsMargins(1, 1, 1, 1)

        self.preview_stack = QStackedWidget()
        self.video_widget = FullscreenVideoWidget()
        self.video_widget.setMinimumSize(0, 0)
        self.video_widget.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.video_widget.setStyleSheet("background:#050606;")
        self.video_widget.fullscreenToggleRequested.connect(self._toggle_fullscreen)
        self.preview_stack.addWidget(self.video_widget)

        self.artwork_panel = QFrame()
        self.artwork_panel.setObjectName("artworkPanel")
        artwork_layout = QVBoxLayout(self.artwork_panel)
        artwork_layout.setContentsMargins(24, 24, 24, 24)
        artwork_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.cover_label = QLabel("♫")
        self.cover_label.setObjectName("mediaCover")
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setMinimumSize(180, 180)
        self.cover_label.setMaximumSize(560, 560)
        self.cover_label.setStyleSheet(
            "background:#202923;color:#c4fb59;border:1px solid #374536;"
            "border-radius:22px;font-size:112px;font-weight:700;"
        )
        artwork_layout.addWidget(self.cover_label, 0, Qt.AlignmentFlag.AlignCenter)
        self.preview_stack.addWidget(self.artwork_panel)
        surface_layout.addWidget(self.preview_stack)
        root.addWidget(self.surface, 1)

        self.status_label = QLabel("")
        self.status_label.setObjectName("mediaViewStatus")
        self.status_label.hide()
        root.addWidget(self.status_label)

        self.setStyleSheet("""
            #videoPlayerPage { background:#101212; }
            QFrame#mediaSurface {
                background:#050606;border:1px solid #2c3430;border-radius:12px;
            }
            QFrame#artworkPanel { background:#050606; }
            QLabel#mediaViewStatus { color:#89958c;font-size:11px; }
            QPushButton#fullscreenButton {
                background:#202624;color:#dce2da;border:1px solid #3a443e;
                border-radius:5px;padding:0;font-size:18px;font-weight:700;
            }
            QPushButton#fullscreenButton:hover {
                background:#303a34;border-color:#9acb4c;color:#c4fb59;
            }
        """)

        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.mediaStatusChanged.connect(self._on_media_status)
        self.media_player.errorOccurred.connect(self._on_player_error)

    # ปรับขนาดภาพปกและองค์ประกอบเครื่องเล่นเมื่อ Widget เปลี่ยนขนาด
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._cover_pixmap and not self._cover_pixmap.isNull():
            self._scale_cover()

    # กำหนดสื่อที่หน้า Video Player จะแสดงและปรับ UI ตามชนิดเสียงหรือวิดีโอ
    def set_media(self, path, title, is_video, thumbnail=""):
        if self._fullscreen_mode and not is_video:
            self.fullscreenRequested.emit(False)

        self.current_path = path or ""
        self.current_is_video = bool(is_video and self.current_path)
        self.current_thumbnail = str(thumbnail or "")
        self._cover_pixmap = None
        self.fullscreen_button.setVisible(self.current_is_video)
        self._set_default_cover()
        self.status_label.clear()
        self.status_label.hide()

        if not self.current_path:
            self.preview_stack.setCurrentWidget(self.artwork_panel)
            return

        if self.current_is_video:
            self.preview_stack.setCurrentWidget(self.video_widget)
            return

        self.preview_stack.setCurrentWidget(self.artwork_panel)
        self._load_cover(self.current_thumbnail)

    # แสดงภาพปกเริ่มต้นเมื่อไม่มีภาพตัวอย่างของสื่อ
    def _set_default_cover(self):
        self.cover_label.setPixmap(QPixmap())
        self.cover_label.setText("♫")
        self.cover_label.setStyleSheet(
            "background:#202923;color:#c4fb59;border:1px solid #374536;"
            "border-radius:22px;font-size:112px;font-weight:700;"
        )

    # โหลดภาพปกของสื่อผ่านระบบ ThumbnailTask
    def _load_cover(self, source):
        source = str(source or "").strip()
        if not source:
            return
        if os.path.isfile(source):
            pixmap = QPixmap(source)
            if not pixmap.isNull():
                self._set_cover_pixmap(pixmap)
            return
        if not source.startswith(("https://", "http://")):
            return

        task = ThumbnailTask(source)
        task.signals.loaded.connect(self._on_thumbnail_loaded)
        task.signals.failed.connect(self._on_thumbnail_failed)
        self._thumbnail_task = task
        QThreadPool.globalInstance().start(task)

    # รับภาพปกที่โหลดเสร็จและนำไปแสดงในหน้า Video Player
    def _on_thumbnail_loaded(self, url, data):
        if url != self.current_thumbnail or self.current_is_video:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            self._set_cover_pixmap(pixmap)

    # จัดการเมื่อไม่สามารถโหลดภาพปกของสื่อได้
    def _on_thumbnail_failed(self, url, _error):
        if url == self.current_thumbnail and not self.current_is_video:
            self._set_default_cover()

    # กำหนดภาพปกและเตรียมปรับให้พอดีกับพื้นที่แสดงผล
    def _set_cover_pixmap(self, pixmap):
        self._cover_pixmap = pixmap
        self.cover_label.setText("")
        self.cover_label.setStyleSheet("background:#050606;border:0;border-radius:8px;")
        self._scale_cover()

    # ปรับขนาดภาพปกให้เหมาะกับขนาดพื้นที่แสดงผล
    def _scale_cover(self):
        if not self._cover_pixmap or self._cover_pixmap.isNull():
            return
        target = self.cover_label.size()
        if target.width() <= 0 or target.height() <= 0:
            return
        scaled = self._cover_pixmap.scaled(
            target,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.cover_label.setPixmap(scaled)

    # เปลี่ยนรูปแบบหน้าเครื่องเล่นระหว่างโหมดปกติและเต็มจอ
    def set_fullscreen_mode(self, enabled):
        self._fullscreen_mode = bool(enabled)
        self.toolbar.setVisible(not self._fullscreen_mode)
        self.back_button.setVisible(not self._fullscreen_mode)
        self.fullscreen_button.setVisible(
            not self._fullscreen_mode and self.current_is_video
        )
        self.status_label.setVisible(
            not self._fullscreen_mode and bool(self.status_label.text().strip())
        )
        if self._fullscreen_mode:
            self.root_layout.setContentsMargins(0, 0, 0, 0)
            self.root_layout.setSpacing(0)
            self.surface.setStyleSheet(
                "QFrame#mediaSurface { background:#050606;border:0;border-radius:0; }"
            )
        else:
            self.root_layout.setContentsMargins(30, 24, 30, 24)
            self.root_layout.setSpacing(12)
            self.surface.setStyleSheet("")

    # ส่งคำขอสลับโหมดเต็มจอไปยังหน้าต่างหลัก
    def _toggle_fullscreen(self):
        if self.current_is_video:
            self.fullscreenRequested.emit(not self._fullscreen_mode)

    # ติดตามสถานะสื่อของ QMediaPlayer เพื่อปรับข้อความและส่วนควบคุม
    def _on_media_status(self, status):
        if not self.current_is_video:
            return

        from PyQt6.QtMultimedia import QMediaPlayer
        if status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.preview_stack.setCurrentWidget(self.artwork_panel)
            self._load_cover(self.current_thumbnail)
            self.status_label.setText(
                "Video format is not supported. Try an H.264 (AVC1) MP4 file."
            )
            self.status_label.show()
        elif status in (
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
            QMediaPlayer.MediaStatus.EndOfMedia,
        ):
            self.status_label.clear()
            self.status_label.hide()

    # แสดงข้อความผิดพลาดเมื่อระบบเล่นสื่อไม่สามารถเปิดไฟล์ได้
    def _on_player_error(self, error, error_string):
        if not self.current_is_video:
            return

        details = error_string or "The video could not be played."
        normalized = details.lower()
        if "av1" in normalized or "pixel format" in normalized:
            message = (
                "This file uses AV1 or an unsupported video stream. "
                "Use an H.264 (AVC1) MP4 file, or download it again with the "
                "updated MP4 format selector."
            )
        else:
            message = details
        self.preview_stack.setCurrentWidget(self.artwork_panel)
        self._load_cover(self.current_thumbnail)
        self.status_label.setText(f"Playback error · {message}")
        self.status_label.show()


# พื้นผิววิดีโอขนาดเล็กที่ส่งต่อเหตุการณ์คลิกให้ Mini Player
class MiniVideoSurface(QVideoWidget):
    """Compact video surface that restores the full media player when clicked."""

    clicked = pyqtSignal()

    # เตรียมสถานะเครื่องเล่น สร้าง QMediaPlayer และเรียกสร้างส่วนติดต่อผู้ใช้
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.setStyleSheet("background:#050606;")

    # ตรวจจับการคลิกบนพื้นผิว Mini Player เพื่อเปิดหน้าเครื่องเล่นหลัก
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


# เครื่องเล่นวิดีโอแบบย่อที่แสดงทับบนหน้าอื่นระหว่างใช้งาน
class MiniVideoPlayer(QFrame):
    """Floating bottom-right mini video player shown while browsing other tabs."""

    expandRequested = pyqtSignal()
    closeRequested = pyqtSignal()

    # เตรียมสถานะเครื่องเล่น สร้าง QMediaPlayer และเรียกสร้างส่วนติดต่อผู้ใช้
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("miniVideoPlayer")
        self._full_title = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        header = QWidget()
        header.setObjectName("miniVideoHeader")
        header.setFixedHeight(32)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(10, 4, 6, 4)
        header_layout.setSpacing(6)

        badge = QLabel("▣")
        badge.setStyleSheet("color:#c4fb59;font-size:11px;font-weight:700;background:transparent;")
        header_layout.addWidget(badge)

        self.title_label = QLabel("Now playing")
        self.title_label.setObjectName("miniVideoTitle")
        self.title_label.setMinimumWidth(0)
        header_layout.addWidget(self.title_label, 1)

        self.expand_button = QPushButton("⤢")
        self.expand_button.setObjectName("miniExpandButton")
        self.expand_button.setFixedSize(24, 24)
        self.expand_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.expand_button.setToolTip("Return to full video view")
        self.expand_button.setAccessibleName("Expand mini video")
        self.expand_button.clicked.connect(self.expandRequested.emit)
        header_layout.addWidget(self.expand_button)

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("miniCloseButton")
        self.close_button.setFixedSize(24, 24)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setToolTip("Hide mini video")
        self.close_button.setAccessibleName("Close mini video")
        self.close_button.clicked.connect(self.closeRequested.emit)
        header_layout.addWidget(self.close_button)

        root.addWidget(header)

        self.video_widget = MiniVideoSurface()
        self.video_widget.setToolTip("Click to continue watching in full view")
        self.video_widget.clicked.connect(self.expandRequested.emit)
        root.addWidget(self.video_widget, 1)

        self.setStyleSheet("""
            QFrame#miniVideoPlayer {
                background:#171c1b;
                border:1px solid #3c4842;
                border-radius:10px;
            }
            QWidget#miniVideoHeader {
                background:#171c1b;
                border-bottom:1px solid #28302c;
                border-top-left-radius:10px;
                border-top-right-radius:10px;
            }
            QLabel#miniVideoTitle {
                color:#e8eee6;
                font-size:11px;
                font-weight:700;
                background:transparent;
            }
            QPushButton#miniExpandButton, QPushButton#miniCloseButton {
                background:transparent;
                color:#aeb7b0;
                border:0;
                border-radius:6px;
                padding:0;
                font-size:13px;
                font-weight:700;
            }
            QPushButton#miniExpandButton:hover {
                background:#28312c;
                color:#c4fb59;
            }
            QPushButton#miniCloseButton:hover {
                background:#3a2524;
                color:#f29a91;
            }
        """)

    # กำหนดชื่อสื่อที่แสดงใน Mini Player
    def set_title(self, title):
        self._full_title = str(title or "").strip() or "Now playing"
        self.title_label.setToolTip(self._full_title)
        self._elide_title()

    # ตัดชื่อสื่อให้สั้นลงเมื่อพื้นที่แสดงผลไม่เพียงพอ
    def _elide_title(self):
        available = max(80, self.width() - 92)
        metrics = QFontMetrics(self.title_label.font())
        self.title_label.setText(
            metrics.elidedText(self._full_title, Qt.TextElideMode.ElideRight, available)
        )

    # ปรับขนาดภาพปกและองค์ประกอบเครื่องเล่นเมื่อ Widget เปลี่ยนขนาด
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide_title()

