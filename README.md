# Velo — Media Downloader

Velo is a desktop media downloader built with Python, PyQt6, and yt-dlp. It supports media search, downloads, a local library, and audio/video playback.

> **Beta release:** Velo 0.1.0-beta.2 is a test release. Features are usable, but compatibility and playback behavior should still be tested on each target OS before calling it stable.

## Run from source

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

On Windows PowerShell, activate the environment with `.\venv\Scripts\Activate.ps1`.

## Shared development environment (Docker Compose)

Use Docker Compose when contributing to Velo and you do not want to install Python, PyQt6, FFmpeg, or Deno on your host machine. You only need Docker Desktop (macOS/Windows) or Docker Engine with the Compose v2 plugin (Linux).

Build the shared image and run the automated checks:

```bash
docker compose build
docker compose run --rm test
```

Open an interactive development shell:

```bash
docker compose run --rm dev
```

Inside that shell, the source is available at `/workspace`. For example:

```bash
python scripts/build_icons.py
python scripts/smoke_test.py
```

The Compose setup supports headless development and smoke tests. It does **not** forward the desktop window to the host, so use the native setup below (or a packaged installer) to test the actual GUI, audio, video playback, and hardware acceleration. The container is removed after each `docker compose run --rm`; project source changes remain in your working directory.

## Requirements

- Python 3.13 when running from source.
- PyQt6 for the desktop interface and media player.
- yt-dlp with its default EJS components, plus requests for supported media sources and metadata.
- Deno 2.9.9 is bundled in the installers for YouTube JavaScript challenge support. Local builds need Deno 2.9.9 on PATH or at tools/deno (tools/deno.exe on Windows).
- imageio-ffmpeg provides the bundled FFmpeg executable; FFprobe is optional.
- One URL is downloaded per action; playlists are not expanded into multiple downloads.

## Build installers

Install the build tools and generate the platform icons:

```bash
python -m pip install -r requirements.txt -r build-requirements.txt
python scripts/build_icons.py
python scripts/smoke_test.py
python scripts/build_app.py
```

Build on the target OS. PyInstaller does not cross-compile applications.

| OS | Installer / package | CPU architecture |
|---|---|---|
| macOS | DMG and ZIP | Intel x64 and Apple Silicon ARM64 |
| Windows | Setup EXE | x64 |
| Linux | DEB and portable TAR.GZ | x64; DEB targets Debian/Ubuntu |

GitHub Actions builds these packages on native OS runners and stores CI artifacts for 30 days. Push a version tag such as v0.1.0-beta.2 to publish all platform installers as GitHub Release assets. Run the **Build Velo installers** workflow from the Actions tab to build a branch manually.

## Hardware and runtime requirements

Velo no longer includes a separate System Check screen in the sidebar. The installer workflow verifies that the packaged FFmpeg executable is available; media playback and conversion still depend on supported platform codecs.

Recommended baseline: 2 CPU threads, 4 GB RAM, and 2 GB of free storage. FFmpeg is needed for merging separate audio/video streams and MP3 conversion. All installers bundle platform-specific FFmpeg and Deno binaries. yt-dlp EJS components are installed with yt-dlp's default extras. FFprobe is optional because the current app does not call it directly.

## Repository layout

- Root Python modules: application window, downloader, player, search, library, database, and UI theme.
- docker/: Dockerfile used by the shared Compose development and test environment.
- assets/: source logo plus OS-specific icons generated locally before packaging.
- docs/: project report and presentation material.
- scripts/: icon generation, smoke tests, packaging, and safe build cleanup.
- installer/windows/: Windows Inno Setup definition.
- .github/workflows/: native build jobs for macOS Intel/Apple Silicon, Windows x64, and Linux x64.

Local-only folders are intentionally excluded from Git: venv/ (Python environment), .venv/ (editor-compatible alias), tools/ (local Deno runtime), build/ and dist/ (generated output). The root history.db is a legacy database migration source; the app copies it into the OS application-data directory on first launch when no user database exists. Keep it until that migration has been verified.

## Clean generated build files

After copying any installers you want to keep, run:

~~~bash
python scripts/clean_build.py
~~~

This removes only build/, dist/, and Python cache folders. It does not delete history.db, media downloads, the Python environment, Deno, or the installed application's data.

## Application data

Velo stores its database in the operating system's user application-data directory. Downloads default to `~/Downloads/Velo`. The virtual environment, build output, and local database are not part of the installer.

## macOS and Windows security notices

The macOS app and Windows installer are currently unsigned. macOS Gatekeeper or Windows SmartScreen may show a first-run warning. Signing and notarization require developer certificates that are not included in this repository.

## Project documentation

- [Project report](docs/PROJECT_REPORT.md)
- [Presentation guide](docs/PRESENTATION_GUIDE.md)
