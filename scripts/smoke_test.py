"""Create the real Qt window off-screen and verify critical startup paths."""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtGui import QIcon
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
        playlist_id = database.create_playlist("Smoke test")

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


def verify_media_file_deletion(window):
    """Verify UI deletion also removes tracked files without touching unrelated files."""
    previous_db = window.db
    previous_output_dir = window.output_dir

    with tempfile.TemporaryDirectory() as temp_dir:
        window.db = Database(str(Path(temp_dir) / "history.db"))
        window.output_dir = temp_dir

        try:
            shared_file = Path(temp_dir) / "shared.mp4"
            shared_file.write_bytes(b"shared media")
            first_id = window.db.add_download(
                "https://example.com/shared-1",
                "Shared item one",
                "mp4",
                "best",
                str(shared_file),
                "",
                0,
            )
            second_id = window.db.add_download(
                "https://example.com/shared-2",
                "Shared item two",
                "mp4",
                "best",
                str(shared_file),
                "",
                0,
            )

            with patch(
                "main.QMessageBox.question",
                return_value=QMessageBox.StandardButton.Yes,
            ):
                window._delete_history_item(first_id)
            assert shared_file.is_file(), (
                "Deleting one of multiple records must keep their shared media file"
            )
            assert any(row[0] == second_id for row in window.db.get_all_downloads()), (
                "The remaining shared-file history record was unexpectedly removed"
            )

            with patch(
                "main.QMessageBox.question",
                return_value=QMessageBox.StandardButton.Yes,
            ):
                window._delete_history_item(second_id)
            assert not shared_file.exists(), (
                "Deleting the last record must remove its downloaded media file"
            )

            bulk_one = Path(temp_dir) / "bulk-one.mp4"
            bulk_two = Path(temp_dir) / "bulk-two.mp3"
            untracked = Path(temp_dir) / "not-managed-by-velo.txt"
            for path in (bulk_one, bulk_two, untracked):
                path.write_bytes(b"test content")

            window.db.add_download(
                "https://example.com/bulk-one", "Bulk one", "mp4", "best",
                str(bulk_one), "", 0
            )
            window.db.add_download(
                "https://example.com/bulk-two", "Bulk two", "mp3", "best",
                str(bulk_two), "", 0
            )
            window.db.add_download(
                "https://example.com/bulk-two-duplicate", "Bulk duplicate", "mp4", "best",
                str(bulk_one), "", 0
            )

            with patch(
                "main.QMessageBox.question",
                return_value=QMessageBox.StandardButton.Yes,
            ):
                window._delete_all_history()

            assert not bulk_one.exists(), "Delete all left a tracked MP4 file on disk"
            assert not bulk_two.exists(), "Delete all left a tracked MP3 file on disk"
            assert untracked.is_file(), (
                "Delete all must not remove unrelated files from the download folder"
            )
            assert not window.db.get_all_downloads(), "Delete all left database records"

            # Files left behind by older releases have no database row. Let users
            # select these manually, while protecting tracked files and other folders.
            orphan = Path(temp_dir) / "old-leftover.m4a"
            tracked = Path(temp_dir) / "still-listed.mp4"
            orphan.write_bytes(b"old orphan")
            tracked.write_bytes(b"still tracked")
            window.db.add_download(
                "https://example.com/tracked",
                "Still tracked",
                "mp4",
                "best",
                str(tracked),
                "",
                0,
            )

            with tempfile.TemporaryDirectory() as outside_dir:
                outside_file = Path(outside_dir) / "outside.mp4"
                outside_file.write_bytes(b"outside current output folder")
                with patch(
                    "main.QFileDialog.getOpenFileNames",
                    return_value=(
                        [str(orphan), str(tracked), str(outside_file)],
                        "Media files",
                    ),
                ):
                    with patch(
                        "main.QMessageBox.question",
                        return_value=QMessageBox.StandardButton.Yes,
                    ):
                        with patch("main.QMessageBox.information"):
                            window._clean_orphaned_media_files()

                assert not orphan.exists(), (
                    "The reviewed cleanup did not remove an old untracked media file"
                )
                assert tracked.is_file(), (
                    "The reviewed cleanup must not delete a file still tracked by History"
                )
                assert outside_file.is_file(), (
                    "The reviewed cleanup must not delete files outside the selected folder"
                )
        finally:
            window.db = previous_db
            window.output_dir = previous_output_dir
            window._load_history()
            window._update_storage_card()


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
    assert set(window.nav_buttons) == {0, 1, 2, 3}, "Navigation indexes do not match the page stack"
    assert window.history_delete_all_button.text() == "Delete all", "History clear control is missing"
    assert window.history_table.columnCount() == 5, "History table has an unexpected action-column layout"
    verify_player_cleanup(window)
    verify_media_file_deletion(window)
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
