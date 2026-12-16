# Velo — Media Downloader

Velo is a desktop media downloader built with Python, PyQt6, and yt-dlp. It supports media search, downloads, a local library, and audio/video playback.

> **Beta release:** Velo 0.1.0-beta.2 is a test release. Features are usable, but compatibility and playback behavior should still be tested on each target OS before calling it stable.

## Team development environment

Velo uses a shared Docker environment so contributors can use different Python versions on their host machines while developing and testing against the same project runtime.

**Team baseline:** Docker development and tests use Python 3.13.18 exactly, Deno 2.9.9, and the pinned direct Python packages in `requirements.txt` and `build-requirements.txt`. Native GitHub build runners use the latest available Python 3.13 patch because the hosted runner currently does not provide 3.13.18 on every OS.

Install Docker Desktop (macOS/Windows) or Docker Engine with the Compose v2 plugin (Linux). For the VS Code workflow, also install the **Dev Containers** extension.

### Start development and the GUI

From the repository root:

```bash
docker compose build
docker compose up -d
```

This starts:

- `dev`: a persistent terminal environment for Python commands and debugging.
- `gui`: the actual PyQt application running in a virtual Linux desktop.

Open the Velo window in your browser:

```text
http://localhost:6080/vnc.html?autoconnect=true&resize=scale
```

The noVNC port is bound to host localhost only. It is not published to your local network.

### Develop in VS Code

1. Open the repository folder in VS Code.
2. Install the **Dev Containers** extension if it is not already installed.
3. Run **Dev Containers: Reopen in Container** from the Command Palette.
4. VS Code attaches to the `dev` service and uses `/usr/local/bin/python` inside Docker.
5. The `gui` service is started with the same source folder mounted, so code edits are visible to the running GUI.

The repository is mounted at `/workspace`. Save a source file in VS Code, then restart the GUI to load the new code:

```bash
docker compose restart gui
```

The GUI service starts Velo automatically. To inspect its logs:

```bash
docker compose logs -f gui
```

### Run commands in the development container

```bash
docker compose exec dev bash
python --version
python scripts/verify_environment.py
python scripts/smoke_test.py
```

Or run the full headless check in a disposable container:

```bash
docker compose run --rm test
```

### Data isolation and cleanup

Development, GUI, and test data are kept separate:

- `dev` uses the `velo_dev_home` named volume.
- `gui` stores its SQLite database, settings, and downloaded media in separate named volumes. Compose disables legacy root `history.db` migration so a developer database in the source folder is never copied into the GUI test profile.
- `test` uses a temporary home directory and Python bytecode cache under `/home/velo/.cache/pycache`, and is removed after the test run.
- The repository is bind-mounted for source edits; generated icons/build output remain in the working tree and are covered by `.gitignore`.

`docker compose down` stops and removes containers but preserves named volumes.

**Warning:** `docker compose down -v` also deletes the named volumes, including the GUI's test library and downloaded media. Do not use it when you need to keep GUI test data.

### GUI testing limitations

The noVNC desktop is useful for inspecting layouts, clicking controls, and reproducing UI issues. It runs in a Linux virtual display. Browser noVNC does not forward the Mac's audio output or provide the host's hardware video acceleration.

Before release, test audio playback, video playback, codec behavior, file dialogs, and native OS integration using the native application on each target OS.

## Run from source on the host

To test the native desktop window directly, use Python 3.13.18 and a virtual environment on the host:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/verify_environment.py
python main.py
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`. The host virtual environment is optional when using Docker for development; native testing is still required before release. The environment verifier requires exactly 3.13.18 by default. CI sets `VELO_REQUIRE_EXACT_PYTHON=0` for native builds and still enforces Python 3.13.

## Requirements

- Python 3.13.18 is the team development and CI baseline.
- PyQt6 for the desktop interface and media player.
- yt-dlp with its default EJS components, plus requests for supported media sources and metadata.
- Deno 2.9.9 is bundled in the installers for YouTube JavaScript challenge support. Local builds need Deno 2.9.9 on PATH or at tools/deno (tools/deno.exe on Windows).
- imageio-ffmpeg provides a platform-specific FFmpeg executable; the Docker development image also installs the system FFmpeg executable.
- One URL is downloaded per action; playlists are not expanded into multiple downloads.

## Build installers

Install the build tools and generate the platform icons:

```bash
python -m pip install -r requirements.txt -r build-requirements.txt
python scripts/build_icons.py
python scripts/verify_environment.py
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
- `.devcontainer/`: VS Code Dev Containers configuration.
- `docker/`: Dockerfile and GUI entrypoint for the shared development environment.
- `assets/`: source logo plus OS-specific icons generated locally before packaging.
- `docs/`: project report and presentation material.
- `scripts/`: environment verification, icon generation, smoke tests, packaging, and safe build cleanup.
- `installer/windows/`: Windows Inno Setup definition.
- `.github/workflows/`: native build jobs for macOS Intel/Apple Silicon, Windows x64, and Linux x64, plus Docker environment validation.

Local-only folders are intentionally excluded from Git: `.venv/`, `venv/`, `tools/`, `build/`, and `dist/`. The root `history.db` is a legacy database migration source; the app copies it into the OS application-data directory on first launch when no user database exists. Keep it until that migration has been verified.

## Clean generated build files

After copying any installers you want to keep, run:

```bash
python scripts/clean_build.py
```

This removes only `build/`, `dist/`, and Python cache folders. It does not delete `history.db`, media downloads, the Python environment, Deno, or the installed application's data.

## Application data

Velo stores the database in the operating system's user application-data directory. Downloads default to `~/Downloads/Velo`. The virtual environment, build output, local database, and user downloads are not part of the native installer.

## macOS and Windows security notices

The macOS app and Windows installer are currently unsigned. macOS Gatekeeper or Windows SmartScreen may show a first-run warning. Signing and notarization require developer certificates that are not included in this repository.

## Project documentation

- [Project report](docs/PROJECT_REPORT.md)
- [Presentation guide](docs/PRESENTATION_GUIDE.md)
