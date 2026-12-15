"""Remove generated local build output without touching app/user data."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
GENERATED_DIRS = ("build", "dist", "__pycache__")
GENERATED_NESTED_DIRS = (Path("scripts") / "__pycache__",)


def remove_generated(path: Path) -> bool:
    # Refuse paths outside the repository and never follow a symlink.
    if path.parent != ROOT and ROOT not in path.parents:
        raise RuntimeError(f"Refusing to clean a path outside the repository: {path}")
    if path.is_symlink():
        path.unlink()
        return True
    if path.is_dir():
        shutil.rmtree(path)
        return True
    return False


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
