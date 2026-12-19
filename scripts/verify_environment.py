# สคริปต์ตรวจสอบเวอร์ชัน Python Dependency และเครื่องมือ Runtime ที่โปรเจกต์กำหนด
"""Verify the pinned Velo Python, package, FFmpeg, and Deno runtime versions."""
from __future__ import annotations

import importlib.metadata
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

# ระบุตำแหน่งรากของโปรเจกต์เพื่ออ่านไฟล์ตั้งค่าและโมดูลหลัก
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app_support import find_js_runtime, get_ffmpeg_location


# กำหนดเวอร์ชัน Deno ที่ Build และ Runtime ต้องใช้ให้ตรงกัน
EXPECTED_DENO = "2.9.9"
# เตรียม Pattern สำหรับแยกชื่อแพ็กเกจและเวอร์ชันจากข้อกำหนด Dependency
PACKAGE_SPEC_RE = re.compile(
    r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==([^;\s]+)$"
)


# อ่าน pyproject.toml เพื่อใช้เป็นแหล่งอ้างอิงเวอร์ชัน Python และ Dependency
def read_project_config() -> dict:
    with (PROJECT_ROOT / "pyproject.toml").open("rb") as project_file:
        return tomllib.load(project_file)


# อ่านเวอร์ชัน Python ที่โปรเจกต์กำหนดไว้จากไฟล์ .python-version
def expected_python_version() -> tuple[int, int, int]:
    version_text = (PROJECT_ROOT / ".python-version").read_text(encoding="utf-8").strip()
    try:
        parts = tuple(int(part) for part in version_text.split("."))
    except ValueError as error:
        raise RuntimeError(f"Invalid .python-version value: {version_text!r}") from error
    if len(parts) != 3:
        raise RuntimeError(
            f".python-version must pin a full patch version (for example 3.13.18); got {version_text!r}"
        )
    return parts


# รวบรวมเวอร์ชันแพ็กเกจที่ต้องติดตั้งให้ตรงกับค่าที่ Pin ไว้
def expected_package_versions(config: dict) -> dict[str, str]:
    project = config.get("project", {})
    groups = config.get("dependency-groups", {})
    specs = list(project.get("dependencies", []))
    specs.extend(groups.get("build", []))

    expected: dict[str, str] = {}
    for spec in specs:
        match = PACKAGE_SPEC_RE.match(spec)
        if not match:
            raise RuntimeError(
                f"Dependency must use an exact == version pin for environment verification: {spec}"
            )
        package_name, version = match.groups()
        expected[package_name] = version
    return expected


# ตรวจสอบ Python, Packages, FFmpeg และ Deno พร้อมรายงานความแตกต่างของสภาพแวดล้อม
def main() -> int:
    errors: list[str] = []
    config = read_project_config()
    expected_python = expected_python_version()
    actual_python = sys.version_info[:3]

    if actual_python != expected_python:
        errors.append(
            f"Python must be {'.'.join(map(str, expected_python))}; "
            f"found {'.'.join(map(str, actual_python))}"
        )

    required_uv = config.get("tool", {}).get("uv", {}).get("required-version", "")
    expected_uv = required_uv.removeprefix("==")
    uv_path = shutil.which("uv")
    if not uv_path:
        errors.append("uv executable is not available on PATH")
    else:
        uv_result = subprocess.run(
            [uv_path, "--version"],
            check=False,
            capture_output=True,
            text=True,
        )
        actual_uv = (uv_result.stdout or uv_result.stderr).strip()
        actual_uv_version = actual_uv.split()[1] if actual_uv.startswith("uv ") else ""
        if uv_result.returncode != 0 or actual_uv_version != expected_uv:
            errors.append(f"uv must be {expected_uv}; found {actual_uv!r}")

    package_versions = expected_package_versions(config)
    for package, expected in package_versions.items():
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
        errors.append(f"Deno is not available (expected {EXPECTED_DENO})")
    else:
        deno_result = subprocess.run(
            [deno_path, "--version"],
            check=False,
            capture_output=True,
            text=True,
        )
        deno_output = (deno_result.stdout or deno_result.stderr).strip()
        if deno_result.returncode != 0 or f"deno {EXPECTED_DENO}" not in deno_result.stdout:
            errors.append(
                f"Deno must be {EXPECTED_DENO}; output was {deno_output!r}"
            )

    if uv_path:
        dependency_check = subprocess.run(
            [uv_path, "pip", "check", "--python", sys.executable],
            check=False,
            capture_output=True,
            text=True,
        )
        if dependency_check.returncode != 0:
            errors.append(
                "uv dependency check failed: "
                f"{(dependency_check.stdout + dependency_check.stderr).strip()}"
            )

    if errors:
        print("Velo environment check FAILED:")
        for error in errors:
            print(f"  - {error}")
        return 1

    print("Velo environment check PASSED")
    print(f"Python: {'.'.join(map(str, actual_python))}")
    print(f"uv: {expected_uv}")
    for package, version in package_versions.items():
        print(f"{package}: {version}")
    print(f"Deno: {EXPECTED_DENO}")
    print(f"FFmpeg: {ffmpeg_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
