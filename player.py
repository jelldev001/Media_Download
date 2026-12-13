from PyQt6.QtCore import QUrl, Qt, QTimer
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QSlider,
    QLabel, QFrame
)


class PlayerWidget(QWidget):
    """Compact persistent player bar matching the Velo desktop layout."""

    def __init__(self):
        super().__init__()
        self.setObjectName("playerBar")
        self.setMinimumHeight(100)

        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.5)
        self.current_file = None

        self._init_ui()
        self._connect_signals()

        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self._update_position)

    def _init_ui(self):
        self.setStyleSheet("""
            #playerBar {
                background: #171c1b;
                border-top: 1px solid #303735;
            }
            QLabel { color: #e9eee6; }
            QLabel#playerTitle { font-size: 12px; font-weight: 700; }
            QLabel#playerSubtitle { color: #8e9991; font-size: 10px; }
            QLabel#playerTime { color: #9aa39c; font-size: 10px; }
            QLabel#playerArt {
                background: #475b45; color: #e5f0dd; border-radius: 10px;
                font-size: 25px; font-weight: 700;
            }
            QPushButton {
                background: transparent; border: 0; color: #b3bcb4;
                border-radius: 18px; min-width: 30px; min-height: 30px;
                font-size: 14px;
            }
            QPushButton:hover { background: #29312d; color: #eff5e9; }
            QPushButton#playButton {
                background: #c4fb59; color: #18200e;
                min-width: 40px; min-height: 40px; border-radius: 20px;
                font-size: 15px; font-weight: 800;
            }
            QPushButton#playButton:hover { background: #d5ff82; }
            QSlider::groove:horizontal {
                background: #343c37; height: 4px; border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #c4fb59; border-radius: 2px;
            }
            QSlider::handle:horizontal {
                background: #c4fb59; width: 9px; margin: -3px 0;
                border-radius: 4px;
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
        self.title_label.setMaximumWidth(230)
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
        controls.setSpacing(13)
        controls.addStretch()

        self.btn_stop = QPushButton("■")
        self.btn_stop.setToolTip("Stop")
        self.btn_stop.clicked.connect(self.stop)
        controls.addWidget(self.btn_stop)

        self.btn_play = QPushButton("▶")
        self.btn_play.setObjectName("playButton")
        self.btn_play.setToolTip("Play / pause")
        self.btn_play.clicked.connect(self.toggle_play)
        controls.addWidget(self.btn_play)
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

    def _connect_signals(self):
        self.player.durationChanged.connect(self.slider.setMaximum)
        self.player.mediaStatusChanged.connect(self._on_status)
        self.player.playbackStateChanged.connect(self._sync_play_button)

    def load_file(self, path, title=""):
        self.current_file = path
        self.title_label.setText(title or path)
        self.subtitle_label.setText("Playing from your local library")
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()
        self.timer.start()
        self._sync_play_button(self.player.playbackState())

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()
        self._sync_play_button(self.player.playbackState())

    def stop(self):
        self.player.stop()
        self.timer.stop()
        self.slider.setValue(0)
        self.pos_label.setText("0:00")
        self._sync_play_button(self.player.playbackState())

    def _sync_play_button(self, state):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self.btn_play.setText("Ⅱ" if playing else "▶")

    def _seek(self, position):
        self.player.setPosition(position)

    def _set_volume(self, value):
        self.audio_output.setVolume(value / 100.0)

    def _update_position(self):
        self.slider.setValue(self.player.position())
        self.pos_label.setText(self._fmt(self.player.position()))
        self.dur_label.setText(self._fmt(self.player.duration()))

    def _on_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.timer.stop()
            self._sync_play_button(self.player.playbackState())

    @staticmethod
    def _fmt(milliseconds):
        if milliseconds <= 0:
            return "0:00"
        seconds = milliseconds // 1000
        return f"{seconds // 60}:{seconds % 60:02d}"
