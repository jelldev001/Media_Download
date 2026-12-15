"""Runtime paths and optional bundled media-tool discovery."""
import os
import shutil
import sys
from pathlib import Path


def resource_path(relative_path):
    """Return a path that works in source mode and in a PyInstaller bundle."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / relative_path


def find_media_tool(name):
    """Find a bundled ffmpeg/ffprobe first, then use the system installation."""
    executable = f"{name}.exe" if os.name == "nt" and not name.endswith(".exe") else name
    bundled_dirs = (
        resource_path("bin"),
        Path(sys.executable).resolve().parent / "bin",
    )
    for directory in bundled_dirs:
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
    return shutil.which(executable)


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
    return shutil.which(executable)


def get_ffmpeg_location():
    """Return the directory yt-dlp should use for ffmpeg and ffprobe."""
    ffmpeg = find_media_tool("ffmpeg")
    return str(Path(ffmpeg).parent) if ffmpeg else None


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
