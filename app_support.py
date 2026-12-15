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


def get_ffmpeg_location():
    """Return the directory yt-dlp should use for ffmpeg and ffprobe."""
    ffmpeg = find_media_tool("ffmpeg")
    return str(Path(ffmpeg).parent) if ffmpeg else None


def configure_media_tools():
    """Make bundled media tools visible to subprocesses launched by yt-dlp."""
    ffmpeg = find_media_tool("ffmpeg")
    if ffmpeg:
        directory = str(Path(ffmpeg).parent)
        os.environ["PATH"] = directory + os.pathsep + os.environ.get("PATH", "")
    return ffmpeg
