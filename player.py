import json
import os

from PyQt6.QtCore import QUrl, Qt, QTimer, QSettings, pyqtSignal
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel,
    QFrame, QStackedWidget
)


class PlayerWidget(QWidget):
    """Persistent compact player with queue navigation and resume position."""

    mediaChanged = pyqtSignal(str, str, bool)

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
        self.is_video = False
        self.queue = []
        self.current_index = -1
        self._pending_seek = None
        self._restoring = False
        self._position_dirty = False
        self._slider_is_dragging = False

        self._init_ui()
        self._connect_signals()

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._update_position)

        self._restore_state()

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

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = event.size().width()
        compact = width < 900
        self.art_label.setVisible(width >= 760)
        self.subtitle_label.setVisible(not compact)
        self.volume_label.setVisible(not compact)
        self.vol_slider.setVisible(not compact)
        self.title_label.setMaximumWidth(150 if compact else 245)
        self.root_layout.setContentsMargins(12 if compact else 24, 8, 12 if compact else 24, 8)
        self.root_layout.setSpacing(10 if compact else 22)

    def _connect_signals(self):
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.mediaStatusChanged.connect(self._on_status)
        self.player.playbackStateChanged.connect(self._sync_play_button)

    # ------------------------------------------------------------------
    # Queue and track navigation
    # ------------------------------------------------------------------
    def set_queue(self, records, start_index=0):
        """Load a queue of database records (id, url, title, ..., file_path)."""
        tracks = []
        for record in records:
            if isinstance(record, dict):
                path = record.get("path") or record.get("file_path")
                title = record.get("title") or os.path.basename(path or "")
            else:
                try:
                    path = record[5]
                    title = record[2]
                except (IndexError, TypeError):
                    continue

            if path and os.path.isfile(path):
                tracks.append({"path": path, "title": title or os.path.basename(path)})

        if not tracks:
            return False

        self.queue = tracks
        self.current_index = max(0, min(start_index, len(tracks) - 1))
        self._sync_queue_buttons()
        self._play_index(self.current_index, auto_play=True)
        self._save_state()
        return True

    def load_file(self, path, title=""):
        """Backward-compatible single-file playback."""
        if not path or not os.path.isfile(path):
            self.subtitle_label.setText("File is not available")
            return
        self.queue = [{"path": path, "title": title or os.path.basename(path)}]
        self.current_index = 0
        self._sync_queue_buttons()
        self._play_index(0, auto_play=True)

    def _play_index(self, index, auto_play=True, restore_position=0):
        if not (0 <= index < len(self.queue)):
            return

        track = self.queue[index]
        self.current_index = index
        self.current_file = track["path"]
        self.current_title = track["title"]
        self.is_video = self.is_video_file(self.current_file)
        self.art_label.setText("▶" if self.is_video else "♫")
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

        self.player.setSource(QUrl.fromLocalFile(self.current_file))
        self.mediaChanged.emit(self.current_file, self.current_title, self.is_video)
        self._auto_play_after_load = auto_play
        self.player.play() if auto_play else self.player.pause()
        self.timer.start()
        self._sync_queue_buttons()
        self._save_state()

    def previous_track(self):
        if not self.queue:
            return
        # A quick previous press restarts the current track; otherwise go back.
        if self.player.position() > 3000:
            self.player.setPosition(0)
            self._save_state()
            return
        if self.current_index > 0:
            self._play_index(self.current_index - 1, auto_play=True)

    def next_track(self):
        if self.current_index + 1 < len(self.queue):
            self._play_index(self.current_index + 1, auto_play=True)

    def _sync_queue_buttons(self):
        has_previous = self.current_index > 0
        has_next = 0 <= self.current_index < len(self.queue) - 1
        self.btn_previous.setEnabled(has_previous)
        self.btn_next.setEnabled(has_next)

    # ------------------------------------------------------------------
    # Play / pause and resume
    # ------------------------------------------------------------------
    def toggle_play(self):
        if not self.current_file:
            if self.queue:
                self._play_index(max(self.current_index, 0), auto_play=True)
            return

        state = self.player.playbackState()
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self._save_state()
        else:
            # QMediaPlayer.pause() preserves its current position.
            self.player.play()
            self.timer.start()

        self._sync_play_button(self.player.playbackState())

    def _sync_play_button(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText("Ⅱ" if playing else "▶")
        self.btn_play.setChecked(playing)
        self.btn_play.setToolTip("Pause" if playing else "Play")
        self.btn_play.setAccessibleName("Pause" if playing else "Play")

    def _on_status(self, status):
        if status in (
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
        ):
            if self._pending_seek is not None:
                self.player.setPosition(self._pending_seek)
                self._pending_seek = None
            if getattr(self, "_auto_play_after_load", False):
                self.player.play()
            else:
                self.player.pause()
            self._restoring = False
            self._update_position()
            self._save_state()

        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            if self.current_index + 1 < len(self.queue):
                self.next_track()
            else:
                self.timer.stop()
                self._sync_play_button(self.player.playbackState())
                self._save_state()

    def _on_duration_changed(self, duration):
        self.slider.setMaximum(duration)
        self.dur_label.setText(self._fmt(duration))

    def _on_position_changed(self, position):
        if not self._slider_is_dragging:
            self.slider.setValue(position)
        self.pos_label.setText(self._fmt(position))

    def _on_slider_pressed(self):
        self._slider_is_dragging = True

    def _on_slider_released(self):
        self._slider_is_dragging = False
        self._seek(self.slider.value())
        self._save_state()

    def _seek(self, position):
        self.player.setPosition(position)
        self.pos_label.setText(self._fmt(position))

    def _set_volume(self, value):
        self.audio_output.setVolume(value / 100.0)

    def _update_position(self):
        position = self.player.position()
        self._on_position_changed(position)
        self.dur_label.setText(self._fmt(self.player.duration()))
        if self.current_file:
            self._save_state()

    # ------------------------------------------------------------------
    # Persist current file, queue and playhead position
    # ------------------------------------------------------------------
    def _save_state(self):
        if not self.current_file or self._restoring or self._pending_seek is not None:
            return
        self.settings.setValue("player/current_file", self.current_file)
        self.settings.setValue("player/current_title", self.current_title)
        self.settings.setValue("player/position_ms", int(self.player.position()))
        self.settings.setValue("player/current_index", self.current_index)
        self.settings.setValue("player/queue", json.dumps(self.queue, ensure_ascii=False))
        self.settings.setValue(
            "player/was_playing",
            self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        )
        self.settings.sync()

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
            self.queue = []
            self.current_index = -1
            self._sync_queue_buttons()
            return

        saved_index = int(self.settings.value("player/current_index", 0))
        matching_index = next(
            (i for i, item in enumerate(self.queue) if item["path"] == current_file),
            -1
        )
        if matching_index < 0:
            self.queue.insert(0, {
                "path": current_file,
                "title": self.settings.value("player/current_title", os.path.basename(current_file))
            })
            matching_index = 0

        self.current_index = max(0, min(saved_index, len(self.queue) - 1))
        if self.queue[self.current_index]["path"] != current_file:
            self.current_index = matching_index

        position = int(self.settings.value("player/position_ms", 0))
        was_playing = self.settings.value("player/was_playing", False)
        if isinstance(was_playing, str):
            was_playing = was_playing.strip().lower() in {"1", "true", "yes", "on"}
        else:
            was_playing = bool(was_playing)

        self._play_index(
            self.current_index,
            auto_play=was_playing,
            restore_position=position
        )
        self.subtitle_label.setText(
            "Restored · playback resumed"
            if was_playing else "Restored · paused where you left off"
        )

    def save_state(self):
        """Called by MainWindow.closeEvent before the application exits."""
        self._save_state()

    @staticmethod
    def is_video_file(path):
        """Return True for common local video formats supported by Qt's backend."""
        extension = os.path.splitext(str(path or ""))[1].lower()
        return extension in {
            ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".mpeg", ".mpg",
            ".m2ts", ".mts", ".ts", ".3gp", ".wmv", ".flv", ".ogv", ".vob",
        }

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



class FullscreenVideoWidget(QVideoWidget):
    """QVideoWidget with predictable keyboard and mouse fullscreen controls."""

    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.setFullScreen(False)
            event.accept()
            return
        super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.setFullScreen(not self.isFullScreen())
        event.accept()


class VideoPlayerPage(QWidget):
    """Video playback page sharing the application's existing QMediaPlayer."""

    backRequested = pyqtSignal()

    def __init__(self, media_player):
        super().__init__()
        self.setObjectName("videoPlayerPage")
        self.media_player = media_player
        self.current_is_video = False
        self.current_path = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 24)
        root.setSpacing(16)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(5)

        eyebrow = QLabel("NOW PLAYING")
        eyebrow.setStyleSheet(
            "color:#91a27e;font-size:10px;font-weight:800;letter-spacing:1.4px;"
        )
        self.title_label = QLabel("Video Player")
        self.title_label.setObjectName("videoPageTitle")
        self.detail_label = QLabel("Choose a video from your library or download queue.")
        self.detail_label.setObjectName("videoPageDetail")
        heading.addWidget(eyebrow)
        heading.addWidget(self.title_label)
        heading.addWidget(self.detail_label)
        header.addLayout(heading, 1)

        self.fullscreen_button = QPushButton("⛶  Fullscreen")
        self.fullscreen_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fullscreen_button.clicked.connect(self._toggle_fullscreen)
        header.addWidget(self.fullscreen_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.back_button = QPushButton("←  Back")
        self.back_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_button.clicked.connect(self.backRequested.emit)
        header.addWidget(self.back_button, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header)

        surface = QFrame()
        surface.setObjectName("videoSurface")
        surface_layout = QVBoxLayout(surface)
        surface_layout.setContentsMargins(1, 1, 1, 1)

        self.preview_stack = QStackedWidget()
        self.empty_panel = QWidget()
        empty_layout = QVBoxLayout(self.empty_panel)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_icon = QLabel("▶")
        empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_icon.setStyleSheet("color:#c4fb59;font-size:46px;font-weight:700;")
        empty_title = QLabel("Your video will appear here")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_title.setStyleSheet("color:#e8eee5;font-size:17px;font-weight:700;")
        empty_hint = QLabel("Play an MP4 from Downloads, My library or History.")
        empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_hint.setStyleSheet("color:#87918a;font-size:12px;")
        empty_layout.addWidget(empty_icon)
        empty_layout.addSpacing(8)
        empty_layout.addWidget(empty_title)
        empty_layout.addWidget(empty_hint)
        self.preview_stack.addWidget(self.empty_panel)

        self.video_widget = FullscreenVideoWidget()
        self.video_widget.setMinimumSize(0, 0)
        self.video_widget.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.video_widget.setStyleSheet("background:#050606;")
        self.video_widget.fullScreenChanged.connect(self._sync_fullscreen_button)
        self.preview_stack.addWidget(self.video_widget)
        surface_layout.addWidget(self.preview_stack)
        root.addWidget(surface, 1)

        footer = QHBoxLayout()
        self.status_label = QLabel("Ready · playback controls are in the player bar below.")
        self.status_label.setObjectName("videoStatus")
        footer.addWidget(self.status_label, 1)
        audio_hint = QLabel("VIDEO · AUDIO · SEEK · VOLUME")
        audio_hint.setStyleSheet(
            "color:#69756d;font-size:9px;font-weight:800;letter-spacing:1px;"
        )
        footer.addWidget(audio_hint)
        root.addLayout(footer)

        self.setStyleSheet("""
            #videoPlayerPage { background:#101212; }
            QLabel#videoPageTitle {
                color:#f2f4ef;font-size:27px;font-weight:750;
            }
            QLabel#videoPageDetail { color:#929c94;font-size:12px; }
            QFrame#videoSurface {
                background:#050606;border:1px solid #2c3430;border-radius:13px;
            }
            QLabel#videoStatus { color:#9ca79e;font-size:11px; }
            QPushButton {
                background:#202624;color:#dce2da;border:1px solid #303936;
                border-radius:8px;padding:9px 13px;font-weight:600;
            }
            QPushButton:hover { background:#2d3531;border-color:#465149; }
        """)

        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.mediaStatusChanged.connect(self._on_media_status)
        self.media_player.errorOccurred.connect(self._on_player_error)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = event.size().width() < 900
        margin = 14 if compact else 30
        self.layout().setContentsMargins(margin, 18 if compact else 26, margin, 18 if compact else 24)
        self.title_label.setStyleSheet(
            "color:#f2f4ef;font-size:21px;font-weight:750;" if compact
            else "color:#f2f4ef;font-size:27px;font-weight:750;"
        )

    def set_media(self, path, title, is_video):
        self.current_path = path or ""
        self.current_is_video = bool(is_video)
        if not self.current_is_video:
            self.title_label.setText("Video Player")
            self.detail_label.setText("Audio is playing in the mini player.")
            self.preview_stack.setCurrentWidget(self.empty_panel)
            self.status_label.setText(
                "This is an audio file · playback continues in the player bar below."
            )
            return

        self.title_label.setText(title or os.path.basename(self.current_path))
        self.detail_label.setText(os.path.basename(self.current_path))
        self.preview_stack.setCurrentWidget(self.video_widget)
        self.status_label.setText("Loading video…")

    def _on_media_status(self, status):
        if not self.current_is_video:
            return

        if status == QMediaPlayer.MediaStatus.LoadingMedia:
            self.status_label.setText("Loading video…")
        elif status == QMediaPlayer.MediaStatus.LoadedMedia:
            self.status_label.setText(
                "Video ready · use the player bar below. Double-click or press Esc to exit fullscreen."
            )
        elif status == QMediaPlayer.MediaStatus.BufferingMedia:
            self.status_label.setText("Buffering video…")
        elif status == QMediaPlayer.MediaStatus.BufferedMedia:
            self.status_label.setText(
                "Video ready · use the player bar below. Double-click or press Esc to exit fullscreen."
            )
        elif status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.status_label.setText("Playback finished.")
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.status_label.setText(
                "Video format is not supported. Try an H.264 (AVC1) MP4 file."
            )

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
        self.status_label.setText(f"Playback error · {message}")

    def _toggle_fullscreen(self):
        self.video_widget.setFullScreen(not self.video_widget.isFullScreen())
        if self.video_widget.isFullScreen():
            self.video_widget.setFocus(Qt.FocusReason.OtherFocusReason)

    def _sync_fullscreen_button(self, is_fullscreen):
        self.fullscreen_button.setText(
            "⛶  Exit fullscreen" if is_fullscreen else "⛶  Fullscreen"
        )
