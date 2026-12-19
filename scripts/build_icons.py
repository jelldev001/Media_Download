# สคริปต์สร้างไอคอนสำหรับระบบปฏิบัติการจากไฟล์ SVG ต้นฉบับ
"""Render the SVG master into platform icon formats."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

# ระบุตำแหน่งรากของ Repository
ROOT = Path(__file__).resolve().parents[1]
# ระบุตำแหน่งจัดเก็บไฟล์ไอคอน
ASSETS = ROOT / "assets"
# กำหนดไฟล์ SVG ต้นฉบับที่จะนำไปสร้างไอคอน
SVG = ASSETS / "velo-logo.svg"


# วาดไฟล์ SVG ลงในภาพ Raster ตามขนาดที่ต้องการและบันทึกเป็นไฟล์ไอคอน
def render_icon(renderer, size, destination):
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    if not image.save(str(destination), "PNG"):
        raise RuntimeError(f"Could not render icon: {destination}")


# สร้างไอคอนหลายขนาดและรูปแบบให้เหมาะกับ macOS, Windows และ Linux
def main():
    app = QGuiApplication.instance() or QGuiApplication([])
    renderer = QSvgRenderer(str(SVG))
    if not renderer.isValid():
        raise RuntimeError(f"Invalid SVG logo: {SVG}")

    png_path = ASSETS / "velo.png"
    render_icon(renderer, 512, png_path)

    with Image.open(png_path) as image:
        image.save(
            ASSETS / "velo.ico",
            format="ICO",
            sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )

    if sys.platform == "darwin" and shutil.which("iconutil"):
        iconset = ASSETS / "Velo.iconset"
        iconset.mkdir(exist_ok=True)
        for size in (16, 32, 64, 128, 256, 512):
            render_icon(renderer, size, iconset / f"icon_{size}x{size}.png")
            render_icon(renderer, size * 2, iconset / f"icon_{size}x{size}@2x.png")
        subprocess.run(
            ["iconutil", "-c", "icns", str(iconset), "-o", str(ASSETS / "velo.icns")],
            check=True,
        )
        shutil.rmtree(iconset)

    app.quit()
    print("Created assets/velo.png and assets/velo.ico")
    if (ASSETS / "velo.icns").exists():
        print("Created assets/velo.icns")


if __name__ == "__main__":
    main()
