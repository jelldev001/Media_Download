# สคริปต์แพ็กแอป Velo ให้เป็นโปรแกรมสำหรับติดตั้งหรือแจกจ่าย
"""Build the Velo desktop application with PyInstaller on the current OS."""
import os
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__

# ระบุตำแหน่งรากของ Repository เพื่อให้สคริปต์ทำงานได้จากทุกโฟลเดอร์
ROOT = Path(__file__).resolve().parents[1]
# ระบุตำแหน่งไฟล์ไอคอนและทรัพยากรที่ใช้ระหว่าง Build
ASSETS = ROOT / "assets"


# เตรียมทรัพยากรและเรียก PyInstaller เพื่อสร้างโปรแกรม Velo สำหรับระบบปฏิบัติการปัจจุบัน
def main():
    icon = ASSETS / ("velo.icns" if sys.platform == "darwin" else "velo.ico")
    if sys.platform.startswith("linux"):
        icon = ASSETS / "velo.png"
    if not icon.is_file():
        raise SystemExit(f"Icon file is missing: {icon}. Run scripts/build_icons.py first.")

    arguments = [
        str(ROOT / "main.py"),
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name", "Velo",
        "--icon", str(icon),
        "--add-data", f"{ASSETS / 'velo-logo.svg'}{os.pathsep}assets",
        "--add-data", f"{ASSETS / 'velo.png'}{os.pathsep}assets",
        "--collect-all", "yt_dlp",
        "--collect-all", "yt_dlp_ejs",
        "--collect-all", "imageio_ffmpeg",
        "--hidden-import", "PyQt6.QtMultimedia",
        "--hidden-import", "PyQt6.QtMultimediaWidgets",
        "--hidden-import", "PyQt6.QtSvg",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build" / "pyinstaller"),
        "--specpath", str(ROOT / "build"),
    ]

    deno_name = "deno.exe" if os.name == "nt" else "deno"
    bundled_deno = ROOT / "tools" / deno_name
    deno_binary = str(bundled_deno) if bundled_deno.is_file() else shutil.which(deno_name)
    if not deno_binary:
        raise SystemExit(
            "Deno was not found. Install Deno or place its executable in the tools folder before building."
        )
    arguments.extend(["--add-binary", f"{deno_binary}{os.pathsep}bin"])

    if sys.platform == "darwin":
        arguments.extend(["--osx-bundle-identifier", "com.jelly.velo"])

    previous_directory = Path.cwd()
    try:
        os.chdir(ROOT)
        PyInstaller.__main__.run(arguments)
    finally:
        os.chdir(previous_directory)


if __name__ == "__main__":
    main()
