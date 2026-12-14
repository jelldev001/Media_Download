import json
import os

from PyQt6.QtCore import QUrl, Qt, QTimer, QSettings
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider, QLabel
)


class PlayerWidget(QWidget):
    """Persistent compact player with queue navigation and resume position."""

    def __init__(self):
        super().__init__()
        self.setObjectName("playerBar")
        self.setMinimumHeight(100)

        self.settings = QSettings("Jelly", "Velo")
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.5)

        self.current_file = None
        self.current_title = ""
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
    def _fmt(milliseconds):
        if milliseconds <= 0:
            return "0:00"
        seconds = milliseconds // 1000
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"
