from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
                              QPushButton, QListWidget, QListWidgetItem, QLabel,
                              QComboBox, QCheckBox)
from PyQt6.QtCore import Qt
from downloader import SearchWorker

class SearchDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ค้นหาวิดีโอ/เพลง")
        self.resize(700, 500)
        self.results = []
        self.selected = []  # list of dict {url, title, fmt, quality}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Search bar
        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("พิมพ์คำค้นหา...")
        self.query.returnPressed.connect(self.do_search)
        self.btn_search = QPushButton("ค้นหา")
        self.btn_search.clicked.connect(self.do_search)
        row.addWidget(self.query, 1)
        row.addWidget(self.btn_search)
        layout.addLayout(row)

        # Format selection
        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel("รูปแบบ:"))
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems(["mp4", "mp3"])
        fmt_row.addWidget(self.fmt_combo)
        fmt_row.addWidget(QLabel("คุณภาพ:"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["best", "1080", "720", "480", "360"])
        fmt_row.addWidget(self.quality_combo)
        fmt_row.addStretch()
        layout.addLayout(fmt_row)

        # Results list with checkboxes
        self.list = QListWidget()
        layout.addWidget(self.list, 1)

        # Buttons
        btn_row = QHBoxLayout()
        self.btn_select_all = QPushButton("เลือกทั้งหมด")
        self.btn_select_all.clicked.connect(self._select_all)
        self.btn_add = QPushButton("เพิ่มลงคิว")
        self.btn_add.clicked.connect(self._add_selected)
        self.btn_cancel = QPushButton("ยกเลิก")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_select_all)
        btn_row.addStretch()
        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_cancel)
        layout.addLayout(btn_row)

        self.status = QLabel("พร้อมค้นหา")
        layout.addWidget(self.status)

    def do_search(self):
        q = self.query.text().strip()
        if not q:
            return
        self.status.setText("กำลังค้นหา...")
        self.btn_search.setEnabled(False)
        self.list.clear()
        self.results = []
        self.worker = SearchWorker(q)
        self.worker.finished.connect(self._on_results)
        self.worker.error.connect(self._on_error)
        self.worker.start()

    def _on_results(self, results):
        self.results = results
        self.list.clear()
        for r in results:
            item = QListWidgetItem()
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            dur = ""
            if r.get('duration'):
                s = int(r['duration'])
                dur = f" [{s // 60}:{s % 60:02d}]"
            item.setText(f"{r['title']}{dur} — {r.get('uploader', '')}")
            item.setData(Qt.ItemDataRole.UserRole, r)
            self.list.addItem(item)
        self.status.setText(f"พบ {len(results)} รายการ")
        self.btn_search.setEnabled(True)

    def _on_error(self, err):
        self.status.setText(f"ผิดพลาด: {err}")
        self.btn_search.setEnabled(True)

    def _select_all(self):
        for i in range(self.list.count()):
            self.list.item(i).setCheckState(Qt.CheckState.Checked)

    def _add_selected(self):
        fmt = self.fmt_combo.currentText()
        quality = self.quality_combo.currentText()
        self.selected = []
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                data = item.data(Qt.ItemDataRole.UserRole)
                data['fmt'] = fmt
                data['quality'] = quality
                self.selected.append(data)
        if self.selected:
            self.accept()