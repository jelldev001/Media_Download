# Velo — Media Downloader

Velo is a cross-platform desktop media downloader built with Python, PyQt6, and yt-dlp. It supports media search, downloads, a local library, and audio/video playback.

> **Beta release:** Velo 0.1.0-beta.2 is a test release. Features are usable, but compatibility and playback behavior should still be tested on each target OS before calling it stable.

## Download (v0.1.0-beta.2)

| Operating system | File | Download |
| :--- | :--- | :--- |
| Windows (x64) | `Velo-Setup-Windows-x64.exe` | [Download](https://github.com/jelldev001/Media_Download/releases/download/v0.1.0-beta.2/Velo-Setup-Windows-x64.exe) |
| macOS (Apple Silicon / arm64) | `Velo-velo-macos-arm64.dmg` | [Download](https://github.com/jelldev001/Media_Download/releases/download/v0.1.0-beta.2/Velo-velo-macos-arm64.dmg) |
| macOS (Intel / x64) | `Velo-velo-macos-x64.dmg` | [Download](https://github.com/jelldev001/Media_Download/releases/download/v0.1.0-beta.2/Velo-velo-macos-x64.dmg) |
| Linux (Debian/Ubuntu) | `Velo-Linux-x64.deb` | [Download](https://github.com/jelldev001/Media_Download/releases/download/v0.1.0-beta.2/Velo-Linux-x64.deb) |
| All files for this tag | Release `v0.1.0-beta.2` | [Open Release page](https://github.com/jelldev001/Media_Download/releases/tag/v0.1.0-beta.2) |

## Development setup (macOS, Windows, Linux)

The team uses **uv** for Python version management, dependency installation, and lockfile synchronization. Do not create a separate `venv` with `python -m venv`, and do not install project dependencies with `pip`.

The shared baseline is:

- Python **3.13.17**, pinned in `.python-version`.
- uv **0.13.16**, pinned in `pyproject.toml`.
- Python package versions, including transitive dependencies, pinned in the committed `uv.lock`.
- Deno **2.9.9** for yt-dlp JavaScript challenge support.

### 1. Install uv

**macOS / Linux** (Terminal):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows** (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen the terminal, then verify:

```bash
uv --version
```

### 2. Get the project and install the shared environment

Clone the repository, move into its root folder, then run the same commands on every operating system:

```bash
git clone https://github.com/jelldev001/Media_Download.git
cd Media_Download

uv python install
uv sync --locked --all-groups
```

uv reads Python **3.13.17** from `.python-version`, downloads that interpreter if it is missing, creates the local `.venv`, and installs the exact dependency versions from `uv.lock`.

You do not need to uninstall another Python version from your computer. For example, a machine that already has Python 3.15 can keep it; commands run through `uv` use this project's pinned Python 3.13.17.

### 3. Install Deno 2.9.9

Deno is a separate JavaScript runtime, not a Python package. Install Deno **2.9.9** and make sure `deno --version` reports that version, or place the executable in the repository's `tools` folder:

- macOS / Linux: `tools/deno`
- Windows: `tools/deno.exe`

The installer CI downloads the matching Deno binary for each target OS and CPU architecture automatically.

### 4. Verify and run the app

```bash
uv run --locked python scripts/verify_environment.py
uv run --locked python scripts/smoke_test.py
uv run --locked python main.py
```

Use `uv run` for Python commands instead of activating `.venv`. The commands above are the same on macOS, Windows PowerShell, and Linux.

### VS Code

Open the repository folder normally in VS Code (do not use Dev Containers). The Python extension can use the project interpreter:

- macOS / Linux: `.venv/bin/python`
- Windows: `.venv\\Scripts\\python.exe`

You can also run and debug project commands from the integrated terminal with `uv run`.

## Dependency management

`pyproject.toml` is the single source of truth for direct dependencies and build tools. `uv.lock` records the resolved versions and must be committed to Git.

Add a runtime dependency:

```bash
uv add package-name
```

Add a build-only dependency:

```bash
uv add --group build package-name
```

After changing project dependencies, review the generated lockfile and commit both files:

```bash
uv lock
uv sync --locked --all-groups
uv lock --check
```

To update dependencies intentionally:

```bash
uv lock --upgrade
uv sync --locked --all-groups
```

Do not edit `uv.lock` by hand. CI checks that the lockfile matches `pyproject.toml`.

## Build installers

Build on the target operating system. PyInstaller does not cross-compile applications.

```bash
uv sync --locked --all-groups
uv run --locked python scripts/verify_environment.py
uv run --locked python scripts/build_icons.py
uv run --locked python scripts/smoke_test.py
uv run --locked python scripts/build_app.py
```

| OS | Installer / package | CPU architecture |
|---|---|---|
| macOS | DMG and ZIP | Intel x64 and Apple Silicon ARM64 |
| Windows | Setup EXE | x64 |
| Linux | DEB and portable TAR.GZ | x64; DEB targets Debian/Ubuntu |

GitHub Actions builds these packages on native OS runners and stores CI artifacts for 30 days. Push a version tag such as `v0.1.0-beta.2` to publish all platform installers as GitHub Release assets. Run the **Build Velo installers** workflow from the Actions tab to build a branch manually.

## Hardware and runtime requirements

Velo no longer includes a separate System Check screen in the sidebar. The installer workflow verifies that the packaged FFmpeg executable is available; media playback and conversion still depend on supported platform codecs.

Recommended baseline: 2 CPU threads, 4 GB RAM, and 2 GB of free storage. `imageio-ffmpeg` provides the FFmpeg executable used by the application. FFprobe is optional because the current app does not call it directly.

## Repository layout

- Root Python modules: application window, downloader, player, search, library, database, and UI theme.
- `assets/`: source logo plus OS-specific icons generated locally before packaging.
- `docs/`: project report and presentation material.
- `scripts/`: environment verification, icon generation, smoke tests, packaging, and safe build cleanup.
- `installer/windows/`: Windows Inno Setup definition.
- `.github/workflows/`: native build jobs for macOS Intel/Apple Silicon, Windows x64, and Linux x64.

Local-only folders are intentionally excluded from Git: `.venv/`, `venv/`, `tools/`, `build/`, and `dist/`. The root `history.db` is a legacy database migration source; the app copies it into the OS application-data directory on first launch when no user database exists. Keep it until that migration has been verified.

## Clean generated build files

After copying any installers you want to keep, run:

```bash
uv run --locked python scripts/clean_build.py
```

This removes only `build/`, `dist/`, and Python cache folders. It does not delete `history.db`, media downloads, the Python environment, Deno, or the installed application's data.

## Application data

Velo stores the database in the operating system's user application-data directory. Downloads default to `~/Downloads/Velo`. The virtual environment, build output, local database, and user downloads are not part of the native installer.

## macOS and Windows security notices

The macOS app and Windows installer are currently unsigned. macOS Gatekeeper or Windows SmartScreen may show a first-run warning. Signing and notarization require developer certificates that are not included in this repository.

## Project documentation

- [Project report](docs/PROJECT_REPORT.md)
- [Presentation guide](docs/PRESENTATION_GUIDE.md)
