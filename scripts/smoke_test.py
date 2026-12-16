"""Create the real Qt window off-screen and verify critical startup paths."""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtGui import QIcon, QPixmap, QColor
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox
from yt_dlp import YoutubeDL
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor

from app_support import get_ffmpeg_location, resource_path
from app_version import APP_NAME, ORGANIZATION_NAME
from database import Database
from downloader import validate_single_url
from search_dialog import SearchDialog
from main import MainWindow
from system_info import collect_system_report


def verify_ffmpeg_resolution():
    """Ensure yt-dlp receives a real FFmpeg executable, not just its folder."""
    ffmpeg_path = get_ffmpeg_location()
    assert ffmpeg_path, "FFmpeg could not be located"
    assert Path(ffmpeg_path).is_file(), f"FFmpeg path does not exist: {ffmpeg_path}"

    with YoutubeDL({"quiet": True, "ffmpeg_location": ffmpeg_path}) as ydl:
        executables = FFmpegPostProcessor(ydl)._determine_executables()
    resolved_ffmpeg = executables.get("ffmpeg")
    assert resolved_ffmpeg and Path(resolved_ffmpeg).is_file(), (
        f"yt-dlp resolved a missing FFmpeg executable: {resolved_ffmpeg}"
    )


def verify_history_deletion():
    """Exercise single and bulk history deletion without touching media files."""
    with tempfile.TemporaryDirectory() as temp_dir:
        database = Database(str(Path(temp_dir) / "history.db"))
        playlist_id = database.create_playlist("Smoke test", "video")

        def playlist_link_count():
            connection = sqlite3.connect(database.db_path)
            try:
                return connection.execute(
                    "SELECT COUNT(*) FROM playlist_items"
                ).fetchone()[0]
            finally:
                connection.close()

        media_path = Path(temp_dir) / "keep-this-file.mp4"
        media_path.write_bytes(b"local media placeholder")

        single_id = database.add_download(
            "https://example.com/single",
            "Single item",
            "mp4",
            "best",
            str(media_path),
            "",
            0,
        )
        database.add_to_playlist(playlist_id, single_id)
        database.delete_download(single_id)
        assert not database.get_all_downloads(), "Single-item delete did not clear history"
        assert playlist_link_count() == 0, "Single-item delete left an orphan playlist item"
        assert media_path.is_file(), "Deleting history must not delete the downloaded media file"

        first_id = database.add_download(
            "https://example.com/first", "First", "mp4", "best", str(media_path), "", 0
        )
        second_id = database.add_download(
            "https://example.com/second", "Second", "mp4", "best", str(media_path), "", 0
        )
        database.add_to_playlist(playlist_id, first_id)
        database.add_to_playlist(playlist_id, second_id)
        database.delete_all_downloads()
        assert not database.get_all_downloads(), "Delete all did not clear download history"
        assert playlist_link_count() == 0, "Delete all left orphan playlist items"
        assert database.get_playlists(), "Clearing history should keep saved playlist names"
        assert media_path.is_file(), "Delete all must not delete the downloaded media file"


def verify_history_library_separation(window):
    """History cleanup must not remove local media or playlist relationships."""
    previous_db = window.db
    previous_output_dir = window.output_dir
    previous_playlist = window.active_playlist_id

    with tempfile.TemporaryDirectory() as temp_dir:
        window.db = Database(str(Path(temp_dir) / "history.db"))
        window.output_dir = temp_dir
        window.active_playlist_id = None

        audio_path = Path(temp_dir) / "audio.mp3"
        video_path = Path(temp_dir) / "video.mp4"
        audio_path.write_bytes(b"local audio")
        video_path.write_bytes(b"local video")

        audio_id = window.db.add_download(
            "https://example.com/audio", "Audio track", "mp3", "best",
            str(audio_path), "", 0
        )
        video_id = window.db.add_download(
            "https://example.com/video", "Video clip", "mp4", "best",
            str(video_path), "", 0
        )

        audio_playlist = window.db.create_playlist("Audio favorites", "audio")
        video_playlist = window.db.create_playlist("Video favorites", "video")
        assert audio_playlist and video_playlist, "Typed playlists were not created"
        assert window.db.add_to_playlist(audio_playlist, audio_id), "Audio item was rejected by audio playlist"
        assert window.db.add_to_playlist(video_playlist, video_id), "Video item was rejected by video playlist"
        assert not window.db.add_to_playlist(audio_playlist, video_id), (
            "A video was incorrectly allowed in an audio playlist"
        )
        assert not window.db.add_to_playlist(video_playlist, audio_id), (
            "Audio was incorrectly allowed in a video playlist"
        )

        try:
            window._load_history()
            assert len(window.playlist_nav_buttons) == 2, (
                "Audio and video playlists should appear separately in the sidebar"
            )

            with patch(
                "main.QMessageBox.question",
                return_value=QMessageBox.StandardButton.Yes,
            ):
                window._delete_history_item(audio_id)

            assert all(
                row[0] != audio_id for row in window.db.get_history_downloads()
            ), "Removing one history entry did not hide it from History"
            assert any(
                row[0] == audio_id for row in window.db.get_library_downloads()
            ), "Removing history also removed the item from My Library"
            assert audio_path.is_file(), "Removing history deleted the local media file"
            assert [row[0] for row in window.db.get_playlist_items(audio_playlist)] == [audio_id], (
                "Removing history deleted the item's playlist relationship"
            )

            with patch(
                "main.QMessageBox.question",
                return_value=QMessageBox.StandardButton.Yes,
            ):
                window._delete_all_history()

            assert not window.db.get_history_downloads(), (
                "Delete all did not clear visible Download History"
            )
            library_ids = {row[0] for row in window.db.get_library_downloads()}
            assert library_ids == {audio_id, video_id}, (
                "Clearing History also removed records from My Library"
            )
            assert audio_path.is_file() and video_path.is_file(), (
                "Clearing History deleted local media files"
            )
            assert window.db.get_playlist_items(audio_playlist)[0][0] == audio_id
            assert window.db.get_playlist_items(video_playlist)[0][0] == video_id

            # The independent library still plays both media types from local files.
            window._load_history()
            assert window.library_table.rowCount() == 2, (
                "Hidden history items are not visible in My Library"
            )
            assert window.library_table.columnCount() == 6, (
                "Library checkbox selection column is missing"
            )

            window.video_page.set_media(str(audio_path), "Audio track", False, "")
            assert window.video_page.preview_stack.currentWidget() is window.video_page.artwork_panel, (
                "MP3 playback did not use the central artwork panel"
            )
            assert window.video_page.fullscreen_button.isHidden(), (
                "Fullscreen control should be hidden for audio"
            )
            window.video_page.set_media(str(video_path), "Video clip", True, "")
            assert window.video_page.preview_stack.currentWidget() is window.video_page.video_widget, (
                "MP4 playback did not use the in-app video surface"
            )
            assert not window.video_page.fullscreen_button.isHidden(), (
                "Fullscreen control should be available for video"
            )

            # The compact player artwork is retained for both formats. If the
            # source has no cover, the fallback icon must remain visible.
            cover_path = Path(temp_dir) / "cover.png"
            cover = QPixmap(64, 64)
            cover.fill(QColor("#c4fb59"))
            assert cover.save(str(cover_path)), "Could not create test cover artwork"

            window.player.current_thumbnail = str(cover_path)
            window.player._load_art(str(cover_path))
            assert not window.player.art_label.pixmap().isNull(), (
                "Player bar did not show an available media cover"
            )
            window.player.is_video = True
            window.player.current_thumbnail = str(cover_path)
            window.player._load_art(str(cover_path))
            assert not window.player.art_label.pixmap().isNull(), (
                "Player bar cover artwork should also show for video"
            )
            window.player.current_thumbnail = ""
            window.player._load_art("")
            assert window.player.art_label.text() == "♫", (
                "Missing media artwork did not fall back to the default icon"
            )
        finally:
            window.db = previous_db
            window.output_dir = previous_output_dir
            window.active_playlist_id = previous_playlist
            window.video_page.set_media("", "", False, "")
            window._load_history()
            window._update_storage_card()


def verify_legacy_playlist_migration():
    """Old playlists with mixed file types are split when the DB is upgraded."""
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "legacy.db"
        connection = sqlite3.connect(path)
        connection.executescript(
            """
            CREATE TABLE downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT, title TEXT, format_type TEXT, quality TEXT,
                file_path TEXT, thumbnail TEXT, duration INTEGER,
                status TEXT, created_at TEXT
            );
            CREATE TABLE playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                created_at TEXT
            );
            CREATE TABLE playlist_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                playlist_id INTEGER,
                download_id INTEGER,
                position INTEGER
            );
            INSERT INTO downloads VALUES
                (1, 'audio-url', 'Audio', 'mp3', 'best', '/tmp/legacy.mp3', '', 0, 'completed', '2026-01-01'),
                (2, 'video-url', 'Video', 'mp4', 'best', '/tmp/legacy.mp4', '', 0, 'completed', '2026-01-02');
            INSERT INTO playlists VALUES (1, 'Legacy mix', '2026-01-01');
            INSERT INTO playlist_items VALUES (1, 1, 1, 1);
            INSERT INTO playlist_items VALUES (2, 1, 2, 2);
            """
        )
        connection.commit()
        connection.close()

        database = Database(str(path))
        playlists = database.get_playlists()
        assert len(playlists) == 2, "A legacy mixed playlist was not separated"
        audio_playlist = next(item for item in playlists if item[3] == "audio")
        video_playlist = next(item for item in playlists if item[3] == "video")
        assert [row[0] for row in database.get_playlist_items(audio_playlist[0])] == [1]
        assert [row[0] for row in database.get_playlist_items(video_playlist[0])] == [2]




def verify_player_cleanup(window):
    """A deleted library record must not remain playable through a stale queue."""
    player = window.player
    player.clear_media()
    stale_path = str(Path(tempfile.gettempdir()) / "velo-deleted-smoke-test.mp4")

    player.queue = [{
        "path": stale_path,
        "title": "Deleted media",
        "download_id": 987654321,
    }]
    player.current_index = 0
    player.current_file = stale_path
    player.current_title = "Deleted media"
    player.current_download_id = 987654321
    player.remove_download(987654321, stale_path)

    assert player.current_file is None, "Deleting the active item did not stop the player"
    assert not player.queue, "Deleted media remained in the player queue"
    assert not player.settings.value("player/current_file", ""), "Deleted media path remained persisted"

    player.queue = [{"path": stale_path, "title": "Legacy stale media"}]
    player.current_index = 0
    player.current_file = stale_path
    player.current_title = "Legacy stale media"
    player.current_download_id = None
    assert not player.reconcile_downloads([]), "A stale legacy player item survived startup reconciliation"
    assert player.current_file is None, "Startup reconciliation did not clear deleted media"


def verify_single_url_workflow():
    assert validate_single_url("https://example.com/video?id=1") == "https://example.com/video?id=1"
    invalid_values = (
        "",
        "https://example.com/1 https://example.com/2",
        "https://example.com/1,https://example.com/2",
        "file:///tmp/video.mp4",
    )
    for value in invalid_values:
        try:
            validate_single_url(value)
        except ValueError:
            continue
        raise AssertionError(f"Invalid or multiple URL was accepted: {value!r}")


def main():
    verify_ffmpeg_resolution()
    verify_history_deletion()
    verify_single_url_workflow()
    app = QApplication([])
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setApplicationName(APP_NAME)

    window = MainWindow()
    assert window.pages.count() == 4, "Expected the four active application pages"
    assert window.url_input.__class__.__name__ == "QLineEdit", "Download URL input must be single-line"
    search_dialog = SearchDialog(window)
    assert search_dialog.list.selectionMode().name == "SingleSelection", "Search must select one result at a time"
    assert not hasattr(search_dialog, "btn_select_all"), "Bulk search selection must be removed"
    search_dialog.close()
    assert set(window.nav_buttons) == {0, 1, 2}, "Video Player should not be a sidebar navigation tab"
    assert window.history_delete_all_button.text() == "Delete all", "History clear control is missing"
    assert window.history_table.columnCount() == 5, "History table has an unexpected action-column layout"
    assert window.library_table.columnCount() == 6, "My Library selection controls are missing"
    assert hasattr(window, "add_to_playlist_button"), "Add to playlist action is missing"
    verify_player_cleanup(window)
    verify_history_library_separation(window)
    verify_legacy_playlist_migration()
    assert not QIcon(str(resource_path("assets/velo-logo.svg"))).isNull(), (
        "Source vector app logo did not load"
    )
    assert not window.windowIcon().isNull(), "Vector app logo did not load"
    assert not hasattr(window, "sidebar_system_button"), "Removed System Check control is still present"
    report = collect_system_report(window.output_dir)
    assert report["cpu_cores"] >= 1, "CPU check returned an invalid value"
    assert report["architecture"], "Architecture check returned no value"
    assert report["ffmpeg"], "FFmpeg is required for a complete build"
    assert report["deno"], "Deno is required for complete YouTube JavaScript challenge support"
    window.close()
    app.quit()
    print(
        "Smoke test passed:",
        f"{report['os']} / {report['architecture']} /",
        f"{report['cpu_cores']} CPU threads / {report['memory_gb']} GB RAM",
    )


if __name__ == "__main__":
    main()
