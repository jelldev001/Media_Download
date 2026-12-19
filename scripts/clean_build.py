# สคริปต์ลบเฉพาะไฟล์ Build และ Cache ที่สร้างใหม่ได้อย่างปลอดภัย
"""Remove generated local build output without touching app/user data."""
from pathlib import Path
import shutil

# ระบุตำแหน่งรากของ Repository เป็นขอบเขตความปลอดภัยในการลบ
ROOT = Path(__file__).resolve().parents[1]
# กำหนดรายชื่อโฟลเดอร์ Build ที่สามารถสร้างใหม่ได้
GENERATED_DIRS = ("build", "dist", "__pycache__")
# กำหนดโฟลเดอร์ Cache ที่อยู่ภายในโฟลเดอร์ย่อยของโปรเจกต์
GENERATED_NESTED_DIRS = (Path("scripts") / "__pycache__",)


# ลบเฉพาะโฟลเดอร์ Build ที่สร้างอัตโนมัติ พร้อมป้องกันการลบออกนอก Repository
def remove_generated(path: Path) -> bool:
    # ปฏิเสธเส้นทางที่อยู่นอก Repository และไม่ติดตาม Symbolic Link เพื่อป้องกันการลบผิดตำแหน่ง
    if path.parent != ROOT and ROOT not in path.parents:
        raise RuntimeError(f"Refusing to clean a path outside the repository: {path}")
    if path.is_symlink():
        path.unlink()
        return True
    if path.is_dir():
        shutil.rmtree(path)
        return True
    return False


# ไล่ตรวจและทำความสะอาดโฟลเดอร์ผลลัพธ์จากการ Build ที่ไม่จำเป็น
def main() -> None:
    removed = []
    for name in GENERATED_DIRS:
        path = ROOT / name
        if remove_generated(path):
            removed.append(name)
    for relative in GENERATED_NESTED_DIRS:
        path = ROOT / relative
        if remove_generated(path):
            removed.append(relative.as_posix())

    print("Removed generated output:")
    if removed:
        for name in removed:
            print(f"  - {name}/")
    else:
        print("  (nothing to clean)")
    print("Preserved: history.db, virtual environments, tools/, downloads, and OS application data.")


if __name__ == "__main__":
    main()
