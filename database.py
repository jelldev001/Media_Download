# โมดูลฐานข้อมูล SQLite สำหรับประวัติ คลังสื่อ และ Playlist
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


# กำหนดนามสกุลไฟล์ที่ถือว่าเป็นสื่อประเภทเสียง
AUDIO_EXTENSIONS = {
    ".mp3", ".m4a", ".m4b", ".m4p", ".flac", ".wav", ".aac",
    ".ogg", ".opus", ".wma", ".aiff", ".alac",
}
# กำหนดนามสกุลไฟล์ที่ถือว่าเป็นสื่อประเภทวิดีโอ
VIDEO_EXTENSIONS = {
    ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".mpeg",
    ".mpg", ".m2ts", ".mts", ".ts", ".3gp", ".wmv", ".flv",
    ".ogv", ".vob",
}
# กำหนดลำดับคอลัมน์ที่ใช้ประกอบผลลัพธ์การอ่านข้อมูลดาวน์โหลด
DOWNLOAD_COLUMNS = (
    "id, url, title, format_type, quality, file_path, thumbnail, "
    "duration, status, created_at"
)


# จัดการการเชื่อมต่อ SQLite โครงสร้างตาราง ประวัติ คลังสื่อ และ Playlist ทั้งหมดของ Velo
class Database:
    """SQLite storage for download history, local library records and playlists."""

    # กำหนดตำแหน่งฐานข้อมูลและเตรียมตารางที่จำเป็นเมื่อเริ่มต้นใช้งาน
    def __init__(self, db_path="history.db"):
        self.db_path = db_path
        self._init_db()

    # เปิดการเชื่อมต่อฐานข้อมูลและจัดการ Commit หรือ Rollback อย่างปลอดภัย
    @contextmanager
    def _connection(self):
        """Open one SQLite transaction and always release the file handle."""
        connection = sqlite3.connect(self.db_path)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    # จำแนกประเภทสื่อจากรูปแบบไฟล์และนามสกุลของไฟล์
    @staticmethod
    def media_type_for(format_type="", file_path=""):
        extension = Path(str(file_path or "")).suffix.lower()
        fmt = str(format_type or "").strip().lower().lstrip(".")
        if extension in VIDEO_EXTENSIONS or fmt in {"mp4", "m4v", "mov", "mkv", "webm", "avi"}:
            return "video"
        if extension in AUDIO_EXTENSIONS or fmt in {
            "mp3", "m4a", "m4b", "flac", "wav", "aac", "ogg", "opus", "wma"
        }:
            return "audio"
        return "audio"

    # สร้างตาราง ดัชนี และโครงสร้างฐานข้อมูลที่แอปต้องใช้
    def _init_db(self):
        with self._connection() as conn:
            c = conn.cursor()
            c.execute(
                """CREATE TABLE IF NOT EXISTS downloads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT,
                    title TEXT,
                    format_type TEXT,
                    quality TEXT,
                    file_path TEXT,
                    thumbnail TEXT,
                    duration INTEGER,
                    status TEXT,
                    created_at TEXT,
                    history_hidden INTEGER NOT NULL DEFAULT 0
                )"""
            )
            c.execute(
                """CREATE TABLE IF NOT EXISTS playlists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE,
                    created_at TEXT,
                    media_type TEXT NOT NULL DEFAULT 'audio'
                )"""
            )
            c.execute(
                """CREATE TABLE IF NOT EXISTS playlist_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    playlist_id INTEGER,
                    download_id INTEGER,
                    position INTEGER,
                    FOREIGN KEY(playlist_id) REFERENCES playlists(id),
                    FOREIGN KEY(download_id) REFERENCES downloads(id),
                    UNIQUE(playlist_id, download_id)
                )"""
            )

            download_columns = {
                row[1] for row in c.execute("PRAGMA table_info(downloads)").fetchall()
            }
            if "history_hidden" not in download_columns:
                c.execute(
                    "ALTER TABLE downloads ADD COLUMN history_hidden INTEGER NOT NULL DEFAULT 0"
                )

            playlist_columns = {
                row[1] for row in c.execute("PRAGMA table_info(playlists)").fetchall()
            }
            added_media_type = "media_type" not in playlist_columns
            if added_media_type:
                c.execute(
                    "ALTER TABLE playlists ADD COLUMN media_type TEXT NOT NULL DEFAULT 'audio'"
                )
                self._migrate_legacy_playlists(c)

    # ปรับข้อมูล Playlist จากโครงสร้างเก่าให้เข้ากับรูปแบบปัจจุบัน
    def _migrate_legacy_playlists(self, cursor):
        """Split legacy mixed playlists so audio and video never share a list."""
        playlists = cursor.execute(
            "SELECT id, name FROM playlists ORDER BY id"
        ).fetchall()
        for playlist_id, name in playlists:
            records = cursor.execute(
                """SELECT d.id, d.format_type, d.file_path
                   FROM downloads d
                   JOIN playlist_items pi ON pi.download_id=d.id
                   WHERE pi.playlist_id=?
                   ORDER BY pi.position""",
                (playlist_id,),
            ).fetchall()
            typed_ids = {"audio": [], "video": []}
            for download_id, fmt, path in records:
                typed_ids[self.media_type_for(fmt, path)].append(download_id)

            if typed_ids["audio"] and typed_ids["video"]:
                video_name = f"{name} (Videos)"
                suffix = 2
                while cursor.execute(
                    "SELECT 1 FROM playlists WHERE name=?", (video_name,)
                ).fetchone():
                    video_name = f"{name} (Videos {suffix})"
                    suffix += 1
                cursor.execute(
                    "INSERT INTO playlists (name, created_at, media_type) VALUES (?, ?, 'video')",
                    (video_name, datetime.now().isoformat()),
                )
                video_playlist_id = cursor.lastrowid
                cursor.executemany(
                    "UPDATE playlist_items SET playlist_id=? WHERE playlist_id=? AND download_id=?",
                    [
                        (video_playlist_id, playlist_id, download_id)
                        for download_id in typed_ids["video"]
                    ],
                )
                cursor.execute(
                    "UPDATE playlists SET media_type='audio' WHERE id=?",
                    (playlist_id,),
                )
            elif typed_ids["video"]:
                cursor.execute(
                    "UPDATE playlists SET media_type='video' WHERE id=?",
                    (playlist_id,),
                )
            else:
                cursor.execute(
                    "UPDATE playlists SET media_type='audio' WHERE id=?",
                    (playlist_id,),
                )

    # บันทึกข้อมูลการดาวน์โหลดและไฟล์สื่อหนึ่งรายการลงฐานข้อมูล
    def add_download(self, url, title, fmt, quality, file_path, thumbnail, duration, status="completed"):
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """INSERT INTO downloads
                   (url, title, format_type, quality, file_path, thumbnail,
                    duration, status, created_at, history_hidden)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                (
                    url, title, fmt, quality, file_path, thumbnail, duration,
                    status, datetime.now().isoformat(),
                ),
            )
            return cursor.lastrowid

    # อ่านรายการดาวน์โหลดตามเงื่อนไข SQL และเรียงลำดับผลลัพธ์
    def _get_download_rows(self, where="", params=()):
        with self._connection() as conn:
            query = f"SELECT {DOWNLOAD_COLUMNS} FROM downloads"
            if where:
                query += f" WHERE {where}"
            query += " ORDER BY created_at DESC"
            return conn.execute(query, params).fetchall()

    # ดึงรายการดาวน์โหลดทั้งหมดที่เก็บอยู่ในฐานข้อมูล
    def get_all_downloads(self):
        """Return every record, including entries hidden from Download History."""
        return self._get_download_rows()

    # ดึงรายการที่ยังแสดงอยู่ในหน้า Download History
    def get_history_downloads(self):
        """Return entries still visible in Download History."""
        return self._get_download_rows("history_hidden=0")

    # ดึงรายการสื่อที่มีไฟล์พร้อมใช้งานใน My Library
    def get_library_downloads(self):
        """Return completed media records independently of history visibility."""
        return self._get_download_rows("status='completed' AND file_path IS NOT NULL AND file_path != ''")

    # ซ่อนรายการเดียวจาก History โดยไม่ลบไฟล์สื่อออกจากคลัง
    def hide_download_from_history(self, download_id):
        """Hide a history row without deleting its media or playlist relationships."""
        with self._connection() as conn:
            cursor = conn.execute(
                "UPDATE downloads SET history_hidden=1 WHERE id=?",
                (download_id,),
            )
            return cursor.rowcount > 0

    # ซ่อนรายการ History ทั้งหมดโดยเก็บไฟล์และข้อมูลคลังสื่อไว้
    def hide_all_history(self):
        """Clear the visible history while retaining local library media and playlists."""
        with self._connection() as conn:
            cursor = conn.execute("UPDATE downloads SET history_hidden=1")
            return cursor.rowcount

    # อัปเดตภาพตัวอย่างของรายการสื่อ
    def update_thumbnail(self, download_id, thumbnail):
        with self._connection() as conn:
            conn.execute(
                "UPDATE downloads SET thumbnail=? WHERE id=?",
                (thumbnail, download_id),
            )

    # ลบข้อมูลรายการดาวน์โหลดและความสัมพันธ์ที่เกี่ยวข้องในฐานข้อมูล
    def delete_download(self, download_id):
        """Permanently remove a library record and its playlist links."""
        with self._connection() as conn:
            conn.execute("DELETE FROM playlist_items WHERE download_id=?", (download_id,))
            conn.execute("DELETE FROM downloads WHERE id=?", (download_id,))

    # ลบข้อมูลการดาวน์โหลดทั้งหมดตามขอบเขตของฐานข้อมูล
    def delete_all_downloads(self):
        """Permanently remove all library records and their playlist links."""
        with self._connection() as conn:
            conn.execute("DELETE FROM playlist_items")
            conn.execute("DELETE FROM downloads")

    # --- Playlists ---

    # สร้าง Playlist ใหม่และกำหนดว่าเป็น Playlist สำหรับเสียงหรือวิดีโอ
    def create_playlist(self, name, media_type="audio"):
        name = str(name or "").strip()
        media_type = str(media_type or "").strip().lower()
        if not name or media_type not in {"audio", "video"}:
            return None
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    "INSERT INTO playlists (name, created_at, media_type) VALUES (?, ?, ?)",
                    (name, datetime.now().isoformat(), media_type),
                )
                return cursor.lastrowid
            except sqlite3.IntegrityError:
                return None

    # ดึงรายการ Playlist ทั้งหมด หรือกรองตามประเภทสื่อ
    def get_playlists(self, media_type=None):
        with self._connection() as conn:
            if media_type in {"audio", "video"}:
                return conn.execute(
                    """SELECT id, name, created_at, media_type
                       FROM playlists WHERE media_type=?
                       ORDER BY created_at DESC""",
                    (media_type,),
                ).fetchall()
            return conn.execute(
                """SELECT id, name, created_at, media_type
                   FROM playlists ORDER BY created_at DESC"""
            ).fetchall()

    # ค้นหา Playlist ด้วยรหัสประจำรายการ
    def get_playlist(self, playlist_id):
        with self._connection() as conn:
            return conn.execute(
                "SELECT id, name, created_at, media_type FROM playlists WHERE id=?",
                (playlist_id,),
            ).fetchone()

    # เพิ่มรายการสื่อเข้า Playlist และป้องกันการเพิ่มซ้ำหรือชนิดสื่อไม่ตรงกัน
    def add_to_playlist(self, playlist_id, download_id):
        """Add one record only when its audio/video type matches the playlist."""
        with self._connection() as conn:
            cursor = conn.cursor()
            playlist = cursor.execute(
                "SELECT media_type FROM playlists WHERE id=?",
                (playlist_id,),
            ).fetchone()
            download = cursor.execute(
                "SELECT format_type, file_path, status FROM downloads WHERE id=?",
                (download_id,),
            ).fetchone()
            if not playlist or not download or download[2] != "completed":
                return False
            item_type = self.media_type_for(download[0], download[1])
            if playlist[0] != item_type:
                return False
            exists = cursor.execute(
                "SELECT 1 FROM playlist_items WHERE playlist_id=? AND download_id=?",
                (playlist_id, download_id),
            ).fetchone()
            if exists:
                return False
            max_pos = cursor.execute(
                "SELECT MAX(position) FROM playlist_items WHERE playlist_id=?",
                (playlist_id,),
            ).fetchone()[0]
            cursor.execute(
                """INSERT INTO playlist_items (playlist_id, download_id, position)
                   VALUES (?, ?, ?)""",
                (playlist_id, download_id, (max_pos or 0) + 1),
            )
            return True

    # ดึงรายการดาวน์โหลดที่เชื่อมอยู่กับ Playlist ที่ระบุ
    def get_playlist_items(self, playlist_id):
        with self._connection() as conn:
            return conn.execute(
                f"""SELECT {', '.join('d.' + col.strip() for col in DOWNLOAD_COLUMNS.split(','))}
                    FROM downloads d
                    JOIN playlist_items pi ON d.id = pi.download_id
                    WHERE pi.playlist_id=? AND d.status='completed'
                    ORDER BY pi.position""",
                (playlist_id,),
            ).fetchall()

    # ลบ Playlist และข้อมูลความสัมพันธ์ของรายการภายใน Playlist
    def delete_playlist(self, playlist_id):
        with self._connection() as conn:
            conn.execute("DELETE FROM playlist_items WHERE playlist_id=?", (playlist_id,))
            conn.execute("DELETE FROM playlists WHERE id=?", (playlist_id,))
