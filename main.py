import os
import sys
from pathlib import Path
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                              QHBoxLayout, QLineEdit, QPushButton, QLabel,
                              QComboBox, QTableWidget, QTableWidgetItem,
                              QFileDialog, QTabWidget, QListWidget, QListWidgetItem,
                              QInputDialog, QMessageBox, QHeaderView, QProgressBar,
                              QSplitter, QGroupBox)
from PyQt6.QtCore import Qt, QSettings
from downloader import Downloader, InfoFetcher, parse_multi_urls
from database import Database
from player import PlayerWidget
from search_dialog import SearchDialog

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎵 Media Downloader — MP3 / MP4")
        self.resize(1100, 720)

        self.db = Database()
        self.settings = QSettings("MyCompany", "MediaDownloader")
        self.output_dir = self.settings.value("output_dir",
                                              str(Path.home() / "Downloads" / "MediaDownloader"))
        self.active_downloaders = {}  # url -> Downloader
        self.current_playlist_id = None

        self._init_ui()
        self._load_history()
        self._load_playlists()

    # ----------------- UI -----------------
    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # Tabs
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_download_tab(), "⬇️ ดาวน์โหลด")
        self.tabs.addTab(self._build_history_tab(), "📜 ประวัติ")
        self.tabs.addTab(self._build_playlist_tab(), "🎶 Playlist")

        # Player (ด้านล่างสุด)
        self.player = PlayerWidget()
        root.addWidget(self.player)

    # ---------- Download Tab ----------
    def _build_download_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        # URL input
        url_group = QGroupBox("URL (คั่นด้วย , หรือขึ้นบรรทัดใหม่ได้หลายอัน)")
        url_layout = QVBoxLayout(url_group)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(
            "https://youtube.com/watch?v=xxx , https://soundcloud.com/...")
        url_layout.addWidget(self.url_input)

        btn_row = QHBoxLayout()
        self.btn_search_online = QPushButton("🔍 ค้นหาจาก YouTube")
        self.btn_search_online.clicked.connect(self.open_search)
        self.btn_fetch_info = QPushButton("📋 ดูข้อมูล URL")
        self.btn_fetch_info.clicked.connect(self.fetch_info)
        btn_row.addWidget(self.btn_search_online)
        btn_row.addWidget(self.btn_fetch_info)
        url_layout.addLayout(btn_row)
        layout.addWidget(url_group)

        # Options
        opt_group = QGroupBox("ตัวเลือก")
        opt_layout = QHBoxLayout(opt_group)

        opt_layout.addWidget(QLabel("รูปแบบ:"))
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems(["mp4", "mp3"])
        self.fmt_combo.currentTextChanged.connect(self._on_fmt_changed)
        opt_layout.addWidget(self.fmt_combo)

        opt_layout.addWidget(QLabel("คุณภาพ:"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["best", "1080", "720", "480", "360"])
        opt_layout.addWidget(self.quality_combo)

        opt_layout.addWidget(QLabel("ที่เก็บไฟล์:"))
        self.dir_input = QLineEdit(self.output_dir)
        opt_layout.addWidget(self.dir_input, 1)
        self.btn_browse = QPushButton("เลือก...")
        self.btn_browse.clicked.connect(self.browse_dir)
        opt_layout.addWidget(self.btn_browse)

        layout.addWidget(opt_group)

        # Action buttons
        action_row = QHBoxLayout()
        self.btn_download = QPushButton("⬇️ เริ่มดาวน์โหลด")
        self.btn_download.setStyleSheet("background:#4CAF50;color:white;padding:8px;font-weight:bold;")
        self.btn_download.clicked.connect(self.start_download)
        self.btn_clear = QPushButton("ล้าง URL")
        self.btn_clear.clicked.connect(lambda: self.url_input.clear())
        action_row.addWidget(self.btn_download, 1)
        action_row.addWidget(self.btn_clear)
        layout.addLayout(action_row)

        # Queue table
        self.queue_table = QTableWidget(0, 5)
        self.queue_table.setHorizontalHeaderLabels(
            ["URL", "ชื่อ", "รูปแบบ", "สถานะ", ""])
        self.queue_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.queue_table, 1)

        return w

    def _on_fmt_changed(self, fmt):
        if fmt == "mp3":
            self.quality_combo.setEnabled(False)
            self.quality_combo.setCurrentText("best")
        else:
            self.quality_combo.setEnabled(True)

    def browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "เลือกที่เก็บไฟล์", self.output_dir)
        if d:
            self.output_dir = d
            self.dir_input.setText(d)
            self.settings.setValue("output_dir", d)

    def open_search(self):
        dlg = SearchDialog(self)
        if dlg.exec() and dlg.selected:
            urls = []
            # เก็บข้อมูลแต่ละ URL พร้อม fmt/quality ของมัน
            self._search_selection = dlg.selected
            text_parts = []
            for s in dlg.selected:
                text_parts.append(s['url'])
            self.url_input.setText("\n".join(text_parts))
            # ใช้ fmt/quality ของรายการแรกเป็นค่าเริ่มต้น (ผู้ใช้ปรับได้)
            first = dlg.selected[0]
            self.fmt_combo.setCurrentText(first.get('fmt', 'mp4'))
            self.quality_combo.setCurrentText(first.get('quality', 'best'))

    def fetch_info(self):
        url = self.url_input.text().strip().split('\n')[0].split(',')[0].strip()
        if not url:
            return
        self.fetcher = InfoFetcher(url)
        self.fetcher.finished.connect(self._show_info)
        self.fetcher.error.connect(lambda e: QMessageBox.warning(self, "Error", e))
        self.fetcher.start()

    def _show_info(self, info):
        title = info.get('title', '')
        duration = info.get('duration', 0)
        uploader = info.get('uploader', '')
        formats = info.get('formats', []) or []
        mp4_fmts = [f for f in formats if f.get('vcodec') != 'none' and f.get('ext') == 'mp4']
        mp3_fmts = [f for f in formats if f.get('acodec') != 'none']
        msg = (f"ชื่อ: {title}\n"
               f"ช่อง: {uploader}\n"
               f"ความยาว: {duration} วินาที\n"
               f"รูปแบบ MP4 ที่มี: {len(mp4_fmts)}\n"
               f"รูปแบบเสียงที่มี: {len(mp3_fmts)}")
        QMessageBox.information(self, "ข้อมูลวิดีโอ", msg)

    def start_download(self):
        text = self.url_input.text().strip()
        if not text:
            QMessageBox.warning(self, "ไม่มี URL", "กรุณาใส่ URL")
            return
        urls = parse_multi_urls(text)
        fmt = self.fmt_combo.currentText()
        quality = self.quality_combo.currentText()
        out_dir = self.dir_input.text().strip() or self.output_dir

        for url in urls:
            if url in self.active_downloaders:
                continue
            row = self.queue_table.rowCount()
            self.queue_table.insertRow(row)
            self.queue_table.setItem(row, 0, QTableWidgetItem(url))
            self.queue_table.setItem(row, 1, QTableWidgetItem("กำลังดึงข้อมูล..."))
            self.queue_table.setItem(row, 2, QTableWidgetItem(fmt.upper()))
            progress = QProgressBar()
            self.queue_table.setCellWidget(row, 3, progress)
            cancel_btn = QPushButton("ยกเลิก")
            self.queue_table.setCellWidget(row, 4, cancel_btn)

            dl = Downloader(url, out_dir, fmt=fmt, quality=quality)
            dl.progress.connect(self._on_progress)
            dl.finished_ok.connect(self._on_finished)
            dl.failed.connect(self._on_failed)
            self.active_downloaders[url] = dl
            cancel_btn.clicked.connect(lambda _, u=url: self._cancel(u))
            dl.start()

    def _cancel(self, url):
        dl = self.active_downloaders.pop(url, None)
        if dl:
            dl.requestInterruption()
            dl.terminate()

    def _find_row_by_url(self, url):
        for r in range(self.queue_table.rowCount()):
            if self.queue_table.item(r, 0).text() == url:
                return r
        return -1

    def _on_progress(self, url, pct, speed):
        row = self._find_row_by_url(url)
        if row < 0:
            return
        w = self.queue_table.cellWidget(row, 3)
        if isinstance(w, QProgressBar):
            w.setValue(pct)
            w.setFormat(f"{pct}% — {speed/1024/1024:.2f} MB/s" if speed else f"{pct}%")

    def _on_finished(self, url, file_path, title):
        self.active_downloaders.pop(url, None)
        row = self._find_row_by_url(url)
        if row >= 0:
            self.queue_table.item(row, 1).setText(title)
            w = self.queue_table.cellWidget(row, 3)
            if isinstance(w, QProgressBar):
                w.setValue(100)
                w.setFormat("เสร็จแล้ว ✓")
            btn = self.queue_table.cellWidget(row, 4)
            if isinstance(btn, QPushButton):
                btn.setText("▶ เล่น")
                btn.clicked.disconnect()
                btn.clicked.connect(lambda _, p=file_path, t=title: self.player.load_file(p, t))
        # บันทึกประวัติ
        fmt = self.queue_table.item(row, 2).text().lower() if row >= 0 else "mp4"
        self.db.add_download(url, title, fmt, "best", file_path, "", 0, "completed")
        self._load_history()

    def _on_failed(self, url, err):
        self.active_downloaders.pop(url, None)
        row = self._find_row_by_url(url)
        if row >= 0:
            w = self.queue_table.cellWidget(row, 3)
            if isinstance(w, QProgressBar):
                w.setFormat(f"ผิดพลาด: {err[:40]}")
                w.setStyleSheet("color:red;")

    # ---------- History Tab ----------
    def _build_history_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(
            ["ชื่อ", "รูปแบบ", "คุณภาพ", "วันที่", ""])
        self.history_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self.history_table.cellDoubleClicked.connect(self._play_from_history)
        layout.addWidget(self.history_table, 1)

        btn_row = QHBoxLayout()
        self.btn_refresh = QPushButton("🔄 รีเฟรช")
        self.btn_refresh.clicked.connect(self._load_history)
        self.btn_delete_hist = QPushButton("🗑️ ลบรายการที่เลือก")
        self.btn_delete_hist.clicked.connect(self._delete_history)
        self.btn_open_folder = QPushButton("📂 เปิดโฟลเดอร์")
        self.btn_open_folder.clicked.connect(self._open_history_folder)
        btn_row.addWidget(self.btn_refresh)
        btn_row.addWidget(self.btn_delete_hist)
        btn_row.addWidget(self.btn_open_folder)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        return w

    def _load_history(self):
        self.history_table.setRowCount(0)
        for row in self.db.get_all_downloads():
            # row: id, url, title, format_type, quality, file_path, thumbnail, duration, status, created_at
            rid, url, title, fmt, quality, fpath, thumb, dur, status, created = row
            r = self.history_table.rowCount()
            self.history_table.insertRow(r)
            self.history_table.setItem(r, 0, QTableWidgetItem(title))
            self.history_table.setItem(r, 1, QTableWidgetItem(fmt.upper()))
            self.history_table.setItem(r, 2, QTableWidgetItem(quality))
            self.history_table.setItem(r, 3, QTableWidgetItem(created[:19]))
            play_btn = QPushButton("▶ เล่น")
            play_btn.clicked.connect(lambda _, p=fpath, t=title: self.player.load_file(p, t))
            self.history_table.setCellWidget(r, 4, play_btn)
            self.history_table.item(r, 0).setData(Qt.ItemDataRole.UserRole, row)

    def _play_from_history(self, r, c):
        item = self.history_table.item(r, 0)
        if item:
            row_data = item.data(Qt.ItemDataRole.UserRole)
            fpath = row_data[5]
            title = row_data[2]
            self.player.load_file(fpath, title)

    def _delete_history(self):
        rows = sorted(set(i.row() for i in self.history_table.selectedIndexes()), reverse=True)
        for r in rows:
            item = self.history_table.item(r, 0)
            if item:
                row_data = item.data(Qt.ItemDataRole.UserRole)
                self.db.delete_download(row_data[0])
        self._load_history()

    def _open_history_folder(self):
        rows = set(i.row() for i in self.history_table.selectedIndexes())
        if not rows:
            return
        r = list(rows)[0]
        item = self.history_table.item(r, 0)
        if item:
            row_data = item.data(Qt.ItemDataRole.UserRole)
            fpath = row_data[5]
            folder = os.path.dirname(fpath)
            if sys.platform == "win32":
                os.startfile(folder)
            elif sys.platform == "darwin":
                os.system(f'open "{folder}"')
            else:
                os.system(f'xdg-open "{folder}"')

    # ---------- Playlist Tab ----------
    def _build_playlist_tab(self):
        w = QWidget()
        layout = QHBoxLayout(w)

        # Left: playlist list
        left = QVBoxLayout()
        left.addWidget(QLabel("Playlist"))
        self.playlist_list = QListWidget()
        self.playlist_list.currentRowChanged.connect(self._on_playlist_selected)
        left.addWidget(self.playlist_list, 1)

        btn_row = QHBoxLayout()
        self.btn_new_pl = QPushButton("+ ใหม่")
        self.btn_new_pl.clicked.connect(self._new_playlist)
        self.btn_del_pl = QPushButton("🗑️ ลบ")
        self.btn_del_pl.clicked.connect(self._delete_playlist)
        btn_row.addWidget(self.btn_new_pl)
        btn_row.addWidget(self.btn_del_pl)
        left.addLayout(btn_row)

        left_widget = QWidget()
        left_widget.setLayout(left)
        left_widget.setMaximumWidth(260)

        # Right: playlist items
        right = QVBoxLayout()
        right.addWidget(QLabel("รายการใน Playlist"))
        self.pl_items = QListWidget()
        self.pl_items.itemDoubleClicked.connect(self._play_playlist_item)
        right.addWidget(self.pl_items, 1)

        action_row = QHBoxLayout()
        self.btn_add_to_pl = QPushButton("➕ เพิ่มจากประวัติ")
        self.btn_add_to_pl.clicked.connect(self._add_history_to_playlist)
        self.btn_play_all = QPushButton("▶ เล่นทั้งหมด")
        self.btn_play_all.clicked.connect(self._play_all_playlist)
        action_row.addWidget(self.btn_add_to_pl)
        action_row.addWidget(self.btn_play_all)
        right.addLayout(action_row)

        right_widget = QWidget()
        right_widget.setLayout(right)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter)
        return w

    def _load_playlists(self):
        self.playlist_list.clear()
        for p in self.db.get_playlists():
            item = QListWidgetItem(p[1])
            item.setData(Qt.ItemDataRole.UserRole, p[0])
            self.playlist_list.addItem(item)

    def _new_playlist(self):
        name, ok = QInputDialog.getText(self, "สร้าง Playlist", "ชื่อ Playlist:")
        if ok and name.strip():
            pid = self.db.create_playlist(name.strip())
            if pid:
                self._load_playlists()
            else:
                QMessageBox.warning(self, "ซ้ำ", "มีชื่อนี้อยู่แล้ว")

    def _delete_playlist(self):
        item = self.playlist_list.currentItem()
        if not item:
            return
        pid = item.data(Qt.ItemDataRole.UserRole)
        if QMessageBox.question(self, "ยืนยัน", f"ลบ Playlist '{item.text()}'?") == QMessageBox.StandardButton.Yes:
            self.db.delete_playlist(pid)
            self._load_playlists()
            self.pl_items.clear()

    def _on_playlist_selected(self, row):
        if row < 0:
            self.current_playlist_id = None
            self.pl_items.clear()
            return
        item = self.playlist_list.item(row)
        self.current_playlist_id = item.data(Qt.ItemDataRole.UserRole)
        self._load_playlist_items()

    def _load_playlist_items(self):
        self.pl_items.clear()
        if not self.current_playlist_id:
            return
        for row in self.db.get_playlist_items(self.current_playlist_id):
            rid, url, title, fmt, quality, fpath, thumb, dur, status, created = row
            item = QListWidgetItem(f"{title}  [{fmt.upper()}]")
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.pl_items.addItem(item)

    def _add_history_to_playlist(self):
        if not self.current_playlist_id:
            QMessageBox.warning(self, "ยังไม่มี Playlist", "เลือกหรือสร้าง Playlist ก่อน")
            return
        # ให้เลือกจากประวัติ
        rows, ok = QInputDialog.getText(
            self, "เพิ่มจากประวัติ",
            "ใส่เลขแถวจากแท็บประวัติ (คั่นด้วย ,) เช่น 1,3,5\nหรือเว้นว่างเพื่อเพิ่มทั้งหมด")
        if not ok:
            return
        history = self.db.get_all_downloads()
        if not rows.strip():
            for h in history:
                self.db.add_to_playlist(self.current_playlist_id, h[0])
        else:
            try:
                idxs = [int(x.strip()) - 1 for x in rows.split(",") if x.strip()]
                for i in idxs:
                    if 0 <= i < len(history):
                        self.db.add_to_playlist(self.current_playlist_id, history[i][0])
            except ValueError:
                QMessageBox.warning(self, "ผิดพลาด", "รูปแบบตัวเลขไม่ถูกต้อง")
        self._load_playlist_items()

    def _play_playlist_item(self, item):
        row_data = item.data(Qt.ItemDataRole.UserRole)
        fpath = row_data[5]
        title = row_data[2]
        self.player.load_file(fpath, title)

    def _play_all_playlist(self):
        items = [self.pl_items.item(i) for i in range(self.pl_items.count())]
        if not items:
            return
        first = items[0].data(Qt.ItemDataRole.UserRole)
        self.player.load_file(first[5], first[2])


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()