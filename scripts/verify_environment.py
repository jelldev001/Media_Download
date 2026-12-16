"""Fail fast when the Velo development runtime drifts from the team baseline."""
from __future__ import annotations

import importlib.metadata
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app_support import find_js_runtime, get_ffmpeg_location


EXPECTED_PYTHON = (3, 13, 18)
EXPECTED_PYTHON_MINOR = EXPECTED_PYTHON[:2]
EXPECTED_PACKAGES = {
    "certifi": "2026.11.20",
    "charset-normalizer": "3.5.3",
    "idna": "3.22",
    "PyQt6": "6.6.1",
    "PyQt6-Qt6": "6.6.1",
    "PyQt6-sip": "13.13.1",
    "requests": "2.34.2",
    "urllib3": "2.8.0",
    "yt-dlp": "2026.12.12",
    "imageio-ffmpeg": "0.8.2",
    "pyinstaller": "6.22.3",
    "Pillow": "12.3.0",
}
EXPECTED_DENO = "2.9.9"


def main() -> int:
    errors: list[str] = []

    actual_python = sys.version_info[:3]
    require_exact_python = os.environ.get("VELO_REQUIRE_EXACT_PYTHON", "1").lower() not in {
        "0", "false", "no"
    }
    if actual_python[:2] != EXPECTED_PYTHON_MINOR:
        errors.append(
            f"Python must be {'.'.join(map(str, EXPECTED_PYTHON_MINOR))}.x; "
            f"found {'.'.join(map(str, actual_python))}"
        )
    elif require_exact_python and actual_python != EXPECTED_PYTHON:
        errors.append(
            f"Development Python must be {'.'.join(map(str, EXPECTED_PYTHON))}; "
            f"found {'.'.join(map(str, actual_python))}"
        )

    for package, expected in EXPECTED_PACKAGES.items():
        try:
            actual = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            errors.append(f"{package} is not installed (expected {expected})")
            continue
        if actual != expected:
            errors.append(f"{package} must be {expected}; found {actual}")

    ffmpeg_path = get_ffmpeg_location()
    if not ffmpeg_path:
        errors.append("FFmpeg could not be located")

    deno_path = find_js_runtime()
    if not deno_path:
        errors.append("Deno is not available (expected 2.9.9)")

    if deno_path:
        result = subprocess.run(
            [deno_path, "--version"],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0 or f"deno {EXPECTED_DENO}" not in result.stdout:
            errors.append(
                f"Deno must be {EXPECTED_DENO}; output was "
                f"{(result.stdout or result.stderr).strip()!r}"
            )

    pip_check = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        check=False,
        capture_output=True,
        text=True,
    )
    if pip_check.returncode != 0:
        errors.append(f"pip check failed: {(pip_check.stdout + pip_check.stderr).strip()}")

    if errors:
        print("Velo environment check FAILED:")
        for error in errors:
            print(f"  - {error}")
        return 1

    print("Velo environment check PASSED")
    print(f"Python: {'.'.join(map(str, actual_python))}")
    if not require_exact_python and actual_python != EXPECTED_PYTHON:
        print("Note: native CI uses the latest available Python 3.13 patch on this runner.")
    print(f"Deno: {EXPECTED_DENO}")
    for package, version in EXPECTED_PACKAGES.items():
        print(f"{package}: {version}")
    print(f"FFmpeg: {ffmpeg_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
