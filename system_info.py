# โมดูลรวบรวมข้อมูลฮาร์ดแวร์ ระบบปฏิบัติการ และ Runtime เพื่อใช้วินิจฉัยปัญหา
"""Cross-platform, non-blocking hardware and runtime diagnostics."""
import ctypes
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from app_support import find_media_tool, find_js_runtime


# อ่านจำนวนหน่วยความจำ RAM รวมของเครื่องด้วยวิธีที่เหมาะกับระบบปฏิบัติการ
def _total_memory_bytes():
    try:
        if sys.platform == "darwin":
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True, text=True, timeout=3, check=True,
            )
            return int(result.stdout.strip())
        if os.name == "posix":
            return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        if os.name == "nt":
            # โครงสร้างข้อมูลของ Windows API สำหรับอ่านหน่วยความจำที่ระบบใช้งาน
            class MemoryStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.ullTotalPhys
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        pass
    return None


# ค้นหาโฟลเดอร์ที่มีอยู่จริงเพื่อใช้ตรวจสอบพื้นที่จัดเก็บ
def _existing_storage_path(path):
    target = Path(path or Path.home()).expanduser()
    while not target.exists() and target != target.parent:
        target = target.parent
    return target


# รวบรวมข้อมูลระบบ ฮาร์ดแวร์ Runtime และพื้นที่จัดเก็บสำหรับรายงานวินิจฉัย
def collect_system_report(storage_path=None):
    """Collect device details and practical warnings without blocking app startup."""
    system = platform.system()
    os_label = {
        "Darwin": f"macOS {platform.mac_ver()[0] or platform.release()}",
        "Windows": f"Windows {platform.release()}",
        "Linux": f"Linux {platform.release()}",
    }.get(system, platform.platform())

    raw_arch = platform.machine().lower()
    architecture = {
        "x86_64": "x64", "amd64": "x64", "x64": "x64",
        "aarch64": "ARM64", "arm64": "ARM64",
    }.get(raw_arch, raw_arch or "Unknown")

    cores = os.cpu_count() or 1
    memory_bytes = _total_memory_bytes()
    memory_gb = round(memory_bytes / (1024 ** 3), 1) if memory_bytes else None
    disk_path = _existing_storage_path(storage_path)
    try:
        free_gb = round(shutil.disk_usage(disk_path).free / (1024 ** 3), 1)
    except OSError:
        free_gb = None

    ffmpeg = find_media_tool("ffmpeg")
    ffprobe = find_media_tool("ffprobe")
    deno = find_js_runtime()
    warnings = []
    if cores < 2:
        warnings.append("The device has fewer than 2 CPU threads; downloads may feel slow.")
    if memory_gb is not None and memory_gb < 4:
        warnings.append("Less than 4 GB RAM is available; avoid running many downloads at once.")
    if free_gb is not None and free_gb < 2:
        warnings.append("Less than 2 GB free disk space remains; choose another save location.")
    if not ffmpeg:
        warnings.append("FFmpeg was not found; merging streams and MP3 conversion may fail.")
    if not deno:
        warnings.append("Deno was not found; full YouTube JavaScript challenge support may be unavailable.")
    # FFprobe is optional for the current download and conversion workflows.

    return {
        "os": os_label,
        "architecture": architecture,
        "cpu_cores": cores,
        "memory_gb": memory_gb,
        "free_disk_gb": free_gb,
        "storage_path": str(disk_path),
        "ffmpeg": ffmpeg,
        "ffprobe": ffprobe,
        "deno": deno,
        "warnings": warnings,
        "ready": not warnings,
    }


# จัดรูปแบบข้อมูลวินิจฉัยให้อยู่ในข้อความที่อ่านและคัดลอกได้ง่าย
def format_system_report(report):
    """Format diagnostics for the System Check dialog."""
    # แปลงค่ารายงานให้เป็นข้อความหรือเครื่องหมายที่เหมาะกับการแสดงผล
    def shown(value, suffix=""):
        return f"{value}{suffix}" if value is not None else "Not available"

    lines = [
        "READY" if report["ready"] else "ATTENTION RECOMMENDED",
        "",
        f"Operating system: {report['os']}",
        f"Architecture: {report['architecture']}",
        f"CPU threads: {report['cpu_cores']}",
        f"Installed RAM: {shown(report['memory_gb'], ' GB')}",
        f"Free storage: {shown(report['free_disk_gb'], ' GB')}",
        f"FFmpeg: {report['ffmpeg'] or 'Not found'}",
        f"FFprobe: {report['ffprobe'] or 'Optional · not installed'}",
        f"Deno: {report.get('deno') or 'Not found'}",
        f"Storage location: {report['storage_path']}",
    ]
    if report["warnings"]:
        lines.extend(["", "Recommendations:"])
        lines.extend(f"• {warning}" for warning in report["warnings"])
    else:
        lines.extend(["", "This device meets the basic Velo recommendations."])
    lines.extend([
        "",
        "Recommended baseline: 2 CPU threads, 4 GB RAM, and 2 GB free disk space.",
        "Hardware acceleration is optional; supported video codecs depend on the OS media backend.",
    ])
    return "\n".join(lines)
