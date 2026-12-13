from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtCore import QUrl, Qt, QTimer
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                              QSlider, QLabel, QStyle)

class PlayerWidget(QWidget):
    def __init__(self):
        super().__init__()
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
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # Title
        self.title_label = QLabel("ไม่ได้เลือกไฟล์")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        layout.addWidget(self.title_label)

        # Progress
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimum(0)
        self.slider.sliderMoved.connect(self._seek)
        layout.addWidget(self.slider)

        # Time labels
        time_row = QHBoxLayout()
        self.pos_label = QLabel("0:00")
        self.dur_label = QLabel("0:00")
        time_row.addWidget(self.pos_label)
        time_row.addStretch()
        time_row.addWidget(self.dur_label)
        layout.addLayout(time_row)

        # Controls
        ctrl_row = QHBoxLayout()
        self.btn_play = QPushButton("▶")
        self.btn_play.setFixedSize(48, 48)
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_stop = QPushButton("■")
        self.btn_stop.setFixedSize(48, 48)
        self.btn_stop.clicked.connect(self.stop)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(50)
        self.vol_slider.setFixedWidth(120)
        self.vol_slider.valueChanged.connect(self._set_volume)

        ctrl_row.addStretch()
        ctrl_row.addWidget(self.btn_stop)
        ctrl_row.addWidget(self.btn_play)
        ctrl_row.addWidget(QLabel("🔊"))
        ctrl_row.addWidget(self.vol_slider)
        ctrl_row.addStretch()
        layout.addLayout(ctrl_row)

    def _connect_signals(self):
        self.player.durationChanged.connect(self.slider.setMaximum)
        self.player.mediaStatusChanged.connect(self._on_status)

    def load_file(self, path, title=""):
        self.current_file = path
        self.title_label.setText(title or path)
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()
        self.timer.start()

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def stop(self):
        self.player.stop()
        self.timer.stop()

    def _seek(self, pos):
        self.player.setPosition(pos)

    def _set_volume(self, v):
        self.audio_output.setVolume(v / 100.0)

    def _update_position(self):
        self.slider.setValue(self.player.position())
        self.pos_label.setText(self._fmt(self.player.position()))
        self.dur_label.setText(self._fmt(self.player.duration()))

    def _on_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.timer.stop()

    @staticmethod
    def _fmt(ms):
        if ms <= 0:
            return "0:00"
        s = ms // 1000
        return f"{s // 60}:{s % 60:02d}"