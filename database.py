import sqlite3
from datetime import datetime
from pathlib import Path

class Database:
    def __init__(self, db_path="history.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT,
            title TEXT,
            format_type TEXT,
            quality TEXT,
            file_path TEXT,
            thumbnail TEXT,
            duration INTEGER,
            status TEXT,
            created_at TEXT
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            created_at TEXT
        )''')
        c.execute('''CREATE TABLE IF NOT EXISTS playlist_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            playlist_id INTEGER,
            download_id INTEGER,
            position INTEGER,
            FOREIGN KEY(playlist_id) REFERENCES playlists(id),
            FOREIGN KEY(download_id) REFERENCES downloads(id)
        )''')
        conn.commit()
        conn.close()

    def add_download(self, url, title, fmt, quality, file_path, thumbnail, duration, status="completed"):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''INSERT INTO downloads 
            (url, title, format_type, quality, file_path, thumbnail, duration, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
            (url, title, fmt, quality, file_path, thumbnail, duration, status, datetime.now().isoformat()))
        conn.commit()
        cid = c.lastrowid
        conn.close()
        return cid

    def get_all_downloads(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT * FROM downloads ORDER BY created_at DESC")
        rows = c.fetchall()
        conn.close()
        return rows

    def delete_download(self, download_id):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("DELETE FROM playlist_items WHERE download_id=?", (download_id,))
        c.execute("DELETE FROM downloads WHERE id=?", (download_id,))
        conn.commit()
        conn.close()

    def delete_all_downloads(self):
        """Clear history records and playlist links without deleting media files."""
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("DELETE FROM playlist_items")
        c.execute("DELETE FROM downloads")
        conn.commit()
        conn.close()

    # --- Playlist ---
    def create_playlist(self, name):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO playlists (name, created_at) VALUES (?, ?)",
                      (name, datetime.now().isoformat()))
            conn.commit()
            pid = c.lastrowid
        except sqlite3.IntegrityError:
            pid = None
        conn.close()
        return pid

    def get_playlists(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT * FROM playlists ORDER BY created_at DESC")
        rows = c.fetchall()
        conn.close()
        return rows

    def add_to_playlist(self, playlist_id, download_id):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("SELECT MAX(position) FROM playlist_items WHERE playlist_id=?", (playlist_id,))
        max_pos = c.fetchone()[0] or 0
        c.execute("INSERT INTO playlist_items (playlist_id, download_id, position) VALUES (?, ?, ?)",
                  (playlist_id, download_id, max_pos + 1))
        conn.commit()
        conn.close()

    def get_playlist_items(self, playlist_id):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''SELECT d.* FROM downloads d
                     JOIN playlist_items pi ON d.id = pi.download_id
                     WHERE pi.playlist_id=? ORDER BY pi.position''', (playlist_id,))
        rows = c.fetchall()
        conn.close()
        return rows

    def delete_playlist(self, playlist_id):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute("DELETE FROM playlist_items WHERE playlist_id=?", (playlist_id,))
        c.execute("DELETE FROM playlists WHERE id=?", (playlist_id,))
        conn.commit()
        conn.close()