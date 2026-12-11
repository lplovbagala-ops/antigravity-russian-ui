# Antigravity Russian UI

One-button Russian localization installer for **Antigravity Hub 2.39.0 on Windows x64**.

## Download and use

1. Download `AntigravityRu.exe` from [the latest release](https://github.com/lplovbagala-ops/antigravity-russian-ui/releases/latest).
2. Close Antigravity.
3. Open `AntigravityRu.exe` and click **Русифицировать**.
4. Start Antigravity using its normal shortcut.

The portable executable includes Python and its translation files. Installation runs offline. The supported application location is `%LOCALAPPDATA%/Programs/antigravity`, the default per-user installation directory.

## What is translated

The package contains over 7,500 dictionary entries for interface labels, descriptions, placeholders, tooltips, menus and standard dialogs. Common terms have manual translations. The rest were machine translated from public application strings. Some dynamically assembled messages and newly introduced strings may remain in English. The standalone Antigravity IDE is a separate application and is outside this package's scope.

The installer checks the application version, creates and verifies a backup, then replaces `resources/app.asar` using an atomic file operation. Repeating installation updates an earlier copy of this translation. Open Antigravity processes prevent changes to its archive. Account data and conversation databases are outside the installer operation.

This is an unofficial community localization. Antigravity is a Google product. The release executable is unsigned.

## Restore the previous interface

Close Antigravity. Start the same executable in restore mode and click **Восстановить**:

```powershell
./AntigravityRu.exe --restore
```

Backups and recovery records are stored in `%LOCALAPPDATA%/Codex/AntigravityRussian`. The installer verifies SHA-256 hashes before restoring. If an application update replaces the archive, restoration preserves that newer file. Application updates can replace this translation. Only Hub version 2.39.0 is supported.

## Run from source

Use Python for Windows with Tk support:

```powershell
python gui.py
```

The command-line installer is also available:

```powershell
python install.py
python install.py --status
python install.py --restore
```

## Build the executable

```powershell
python -m pip install -r requirements-build.txt
./build.ps1
```

The output is `dist/AntigravityRu.exe` with its checksum in `dist/SHA256SUMS.txt`.

## Verification

```powershell
python -m unittest -v test_install
python gui.py --smoke-report smoke.json
```

Regression checks cover repeated installation, dictionary updates, archive entry preservation, unsupported versions, open-app rejection, corrupted backups and recovery after an interrupted final manifest write. The smoke check opens the real window, checks initialization and resource inclusion, writes a report and exits without applying changes.

To improve a translation, add an English-to-Russian entry to `overrides.json`, then rebuild and run the installer. The translation runtime uses an embedded dictionary and a preload layer restricted to the local Hub window.
