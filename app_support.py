# โมดูลค้นหาเส้นทางทรัพยากร FFmpeg และ JavaScript Runtime ที่แอปต้องใช้
"""Runtime paths and optional bundled media-tool discovery."""
import os
import shutil
import sys
from pathlib import Path


# แปลงเส้นทางทรัพยากรให้ใช้ได้ทั้งตอนรันจาก Source Code และตอนแพ็กด้วย PyInstaller
def resource_path(relative_path):
    """Return a path that works in source mode and in a PyInstaller bundle."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / relative_path


# รวบรวมโฟลเดอร์มาตรฐานที่อาจมี FFmpeg หรือเครื่องมือสื่อของระบบ
def _system_media_tool_directories():
    """Return common installation directories that GUI apps may omit from PATH."""
    if sys.platform == "darwin":
        # Homebrew uses /opt/homebrew on Apple Silicon and /usr/local on Intel.
        return (
            Path("/opt/homebrew/bin"),
            Path("/usr/local/bin"),
            Path("/opt/local/bin"),
        )
    if os.name == "nt":
        program_files = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        program_files_x86 = Path(
            os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")
        )
        return (
            program_files / "ffmpeg" / "bin",
            program_files_x86 / "ffmpeg" / "bin",
            Path.home() / "scoop" / "apps" / "ffmpeg" / "current" / "bin",
        )
    return (Path("/usr/local/bin"), Path("/usr/bin"), Path("/bin"))


# ค้นหาโปรแกรมเครื่องมือสื่อจากโฟลเดอร์ที่แอปจัดเตรียมไว้และจาก PATH ของระบบ
def find_media_tool(name):
    """Find a bundled executable, then a system install, then imageio's FFmpeg."""
    executable = f"{name}.exe" if os.name == "nt" and not name.endswith(".exe") else name
    bundled_dirs = (
        resource_path("bin"),
        Path(sys.executable).resolve().parent / "bin",
    )
    for directory in bundled_dirs:
        candidate = directory / executable
        if candidate.is_file():
            return str(candidate)

    # Prefer a complete system FFmpeg installation over imageio-ffmpeg.
    # imageio's binary has a platform-specific filename and no matching ffprobe,
    # while yt-dlp expects the standard ffmpeg/ffprobe executable names.
    candidate = shutil.which(executable)
    if candidate:
        return candidate

    for directory in _system_media_tool_directories():
        candidate = directory / executable
        if candidate.is_file():
            return str(candidate)

    if name == "ffmpeg":
        try:
            import imageio_ffmpeg

            candidate = imageio_ffmpeg.get_ffmpeg_exe()
            if Path(candidate).is_file():
                return candidate
        except (ImportError, RuntimeError, OSError):
            pass
    return None


# ค้นหา JavaScript Runtime ที่ yt-dlp สามารถใช้กับเว็บไซต์บางประเภทได้
def find_js_runtime():
    """Find bundled Deno first, then a system-installed Deno runtime."""
    executable = "deno.exe" if os.name == "nt" else "deno"
    bundled_dirs = (
        resource_path("bin"),
        Path(sys.executable).resolve().parent / "bin",
        Path(__file__).resolve().parent / "tools",
    )
    for directory in bundled_dirs:
        candidate = directory / executable
        if candidate.is_file():
            return str(candidate)

    candidate = shutil.which(executable)
    if candidate:
        return candidate

    extra_dirs = (
        Path.home() / ".deno" / "bin",
        Path.home() / ".local" / "bin",
        *_system_media_tool_directories(),
    )
    for directory in extra_dirs:
        candidate = directory / executable
        if candidate.is_file():
            return str(candidate)
    return None


# ค้นหาตำแหน่ง FFmpeg ที่พร้อมใช้งานสำหรับการแปลงและรวมไฟล์สื่อ
def get_ffmpeg_location():
    """Return the actual FFmpeg executable path accepted by yt-dlp."""
    return find_media_tool("ffmpeg")


# ตั้งค่าสภาพแวดล้อมให้ yt-dlp และส่วนอื่นของแอปเรียกใช้เครื่องมือสื่อได้
def configure_media_tools():
    """Expose bundled media tools and Deno to yt-dlp subprocesses."""
    directories = []
    for tool in (find_media_tool("ffmpeg"), find_js_runtime()):
        if tool:
            directory = str(Path(tool).parent)
            if directory not in directories:
                directories.append(directory)
    if directories:
        os.environ["PATH"] = os.pathsep.join(directories + [os.environ.get("PATH", "")])
    return find_media_tool("ffmpeg")
