# neaSNOM file cleanup

A Qt app for finding and removing unwanted files from neaSNOM export folders.
It previews matching filenames before anything is deleted.

> **Warning:** Deletion is permanent and bypasses the Recycle Bin. Review the
> selected files carefully and keep a backup when needed.

## Run the Windows executable

On 64-bit Windows, double-click
[`dist\neaSNOM File Cleanup.exe`](dist/neaSNOM%20File%20Cleanup.exe).
Python, PySide6, and the `odev` environment are not needed to run it.

## Run the macOS app

On an Apple Silicon Mac, unzip
[`dist/neaSNOM File Cleanup-macOS-arm64.zip`](dist/neaSNOM%20File%20Cleanup-macOS-arm64.zip),
then double-click **neaSNOM File Cleanup.app**. You can also run the app from
Terminal in this folder:

```sh
open "dist/neaSNOM File Cleanup.app"
```

The app includes Python and Qt, so you do not need to install Python, PySide6,
or activate `odev`. This build is for Apple Silicon (`arm64`), not Intel Macs.
Because it is not notarized, macOS may prevent the first launch. If so,
Control-click the app, choose **Open**, and confirm **Open** in the dialog.

## Run from Python

The app requires Python and PySide6. In the existing `odev` environment,
activate it and run the app from this folder:

```powershell
conda activate odev
python clean_nea_save.py
```

If PySide6 is not installed in your chosen Python environment, install it with
`python -m pip install PySide6`.

## Rebuild the executable

From this folder on Windows, activate an environment with PySide6 and
PyInstaller installed, then run:

```powershell
python -m PyInstaller --onefile --windowed --name "neaSNOM File Cleanup" clean_nea_save.py
```

The executable is written to `dist`. The supplied build used the `odev`
environment and PyInstaller 6.22.3; activate the Conda environment before
building so its Qt libraries are available.

## Build for Apple Silicon

The Windows executable cannot run on macOS, and PyInstaller cannot cross-build
a macOS app from Windows. Build on an Apple Silicon Mac with native `arm64`
Python. This workflow was verified with the `odev` Conda environment
(Python 3.14.10, PySide6 6.12.0, and PyInstaller 6.22.3).

Activate `odev` and install PyInstaller there if needed:

```sh
conda activate odev
conda install -n odev pyinstaller
python -c "import platform; print(platform.machine()); assert platform.machine() == 'arm64', 'Use native Apple Silicon Python, not Rosetta'"
```

Build to local disk first. This avoids AppleDouble metadata issues when the
project folder is on an external drive:

```sh
python -m PyInstaller --clean --noconfirm --onedir --windowed --target-arch arm64 \
  --name "neaSNOM File Cleanup" \
  --distpath /tmp/neaSNOM-dist \
  --workpath /tmp/neaSNOM-build \
  --specpath /tmp/neaSNOM-spec \
  clean_nea_save.py
mkdir -p dist
ditto "/tmp/neaSNOM-dist/neaSNOM File Cleanup.app" "dist/neaSNOM File Cleanup.app"
dot_clean -m "dist/neaSNOM File Cleanup.app"
codesign --verify --deep --strict "dist/neaSNOM File Cleanup.app"
lipo -archs "dist/neaSNOM File Cleanup.app/Contents/MacOS/neaSNOM File Cleanup"
open "dist/neaSNOM File Cleanup.app"
```

To share the complete app bundle as a zip:

```sh
ditto -c -k --sequesterRsrc --keepParent "dist/neaSNOM File Cleanup.app" "dist/neaSNOM File Cleanup-macOS-arm64.zip"
```

The recipient does not need Python, but macOS may block the ad-hoc-signed,
non-notarized app. For distribution to others, use an Apple Developer ID to
sign and notarize the app; see Apple's
[notarization documentation](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution).

## How to use

Use **Light theme** or **Dark theme** at the top of the window to switch
appearance without changing the current selections or preview. The app starts
in dark mode each time.

1. Choose a folder. The app searches files in that folder and its subfolders;
   it does not delete folders.
2. Select filename filters:
   - To build filters, choose at least one option in **each** row: Direction
     (`R-` for reverse or an empty prefix for forward), Channel (`M`, `O`, `A`,
     `B`), Order (`0`–`5`), and Type (`A` for amplitude or `P` for phase).
     By default, both directions, channel `M`, all orders, amplitude, and phase
     are selected; review these defaults before previewing.
     Multiple selections generate every combination. For example, reverse,
     channels `M` and `O`, order `2`, and phase produce `R-M2P` and `R-O2P`.
   - Add custom filename strings to use instead of or alongside the component
     filters. Added strings are checked automatically; uncheck a string to
     exclude it, or highlight it and select **Remove highlighted**. `.gwy` is
     provided by default but is unchecked.
   - If you use component filters, all four rows must have a selection. Clear
     all component selections to use only custom strings.
3. Select **Preview matching files**. Matching is a case-sensitive substring
   search on filenames, not folder names; spaces in custom strings matter.
   For example, `.gwy` matches any filename containing `.gwy`, not only files
   whose extension is exactly `.gwy`.
4. Review the results. All matches are initially checked. Uncheck files to
   keep them, or use **Select all** and **Select none**. Changing the folder or
   filters clears the preview, so preview again before deleting.
5. Select **Delete selected files...** and confirm. If a file cannot be
   deleted, the app reports the error and leaves that file in the list.

**Forward matching:** Because the forward prefix is empty, a forward filter
such as `O0A` also matches a reverse filename containing `R-O0A`. Check the
preview before deleting.

## Tests

From this folder, run:

```powershell
python -m unittest discover -s . -p test_clean_nea_save.py -v
```

The tests use temporary files and Qt's offscreen platform; they do not delete
files from your measurement folders.
