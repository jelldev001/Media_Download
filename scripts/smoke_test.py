"""Create the real Qt window off-screen and verify critical startup paths."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from app_support import resource_path
from app_version import APP_NAME, ORGANIZATION_NAME
from main import MainWindow
from system_info import collect_system_report


def main():
    app = QApplication([])
    app.setOrganizationName(ORGANIZATION_NAME)
    app.setApplicationName(APP_NAME)

    window = MainWindow()
    assert window.pages.count() == 4, "Expected the four active application pages"
    assert set(window.nav_buttons) == {0, 1, 2, 3}, "Navigation indexes do not match the page stack"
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
