"""Create the real Qt window off-screen and verify critical startup paths."""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from app_support import resource_path
from app_version import APP_NAME, ORGANIZATION_NAME
from database import Database
from main import MainWindow
from system_info import collect_system_report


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


def main():
    verify_history_deletion()
    app = QApplication([])
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setApplicationName(APP_NAME)

    window = MainWindow()
    assert window.pages.count() == 4, "Expected the four active application pages"
    assert set(window.nav_buttons) == {0, 1, 2, 3}, "Navigation indexes do not match the page stack"
    assert window.history_delete_all_button.text() == "Delete all", "History clear control is missing"
    assert window.history_table.columnCount() == 5, "History table has an unexpected action-column layout"
    verify_player_cleanup(window)
    assert not QIcon(str(resource_path("assets/velo.png"))).isNull(), "Raster icon did not load"
    assert not window.windowIcon().isNull(), "Vector app logo did not load"
    assert not hasattr(window, "sidebar_system_button"), "Removed System Check control is still present"
    report = collect_system_report(window.output_dir)
    assert report["cpu_cores"] >= 1, "CPU check returned an invalid value"
    assert report["architecture"], "Architecture check returned no value"
    assert report["ffmpeg"], "FFmpeg is required for a complete build"
    window.close()
    app.quit()
    print(
        "Smoke test passed:",
        f"{report['os']} / {report['architecture']} /",
        f"{report['cpu_cores']} CPU threads / {report['memory_gb']} GB RAM",
    )


if __name__ == "__main__":
    main()
