# Fundy Fun Factory

Offline Windows 11 photo booth prototype for a single station. The default event uses a simulated camera and printer. The Nikon and Windows adapters are experimental and require [bench testing](docs/HARDWARE.md) before guest use.

[Optional guest Live View and upgrade instructions](docs/LIVE_VIEW.md) cover the simulated preview, D500 setup and network privacy precautions.

## Printing update

[Upgrade and multi-printer guide](docs/PRINTING.md) covers the Brother on Letter, SELPHY postcard media, PDF proofs and previews. Use **Operator → Printing** to select a queue, paper and layout, then **Save & activate**.

## Start on Windows

1. Install **64-bit Python 3.12** with the Python launcher. Extract the project to a writable local folder such as `C:\Fundy`. Run `setup.cmd` with internet access. It creates a project-local virtual environment and installs the pinned packages. No account or cloud service is needed to operate the booth.
2. Double-click `launch.cmd`. On first launch, choose and confirm an operator password of at least ten characters. Keep it in a password manager. The app stores a random salt and PBKDF2-SHA256 digest. There is no default password or reset button.
3. Leave both devices on **Simulation**. Press **Take a photo**, wait for the countdown and inspect the sample lighthouse picture. Try **Retake**, then **Use this photo**. Adjust the number of copies and press **Print**, or finish without printing.
4. Open **Operator → Active event • Photos & jobs**. Refresh history to see the simulated order. Simulation writes a proof JPEG per sheet. Use **Exit booth** to quit, or **Toggle full screen** to work in a window. Opening operator access ends the guest preview to protect privacy.

For an offline installation, use a connected Windows x64 machine with Python 3.12 to run `py -3.12 -m pip download --only-binary=:all: -r requirements.txt -d wheels`. Copy the project and wheels together. In Command Prompt set `set PIP_NO_INDEX=1` and `set PIP_FIND_LINKS=%CD%\wheels` in the project directory before running `setup.cmd`. Install Python, device software and drivers separately.

## Configure an event

Open **Operator → Event & devices**, select an event or **+ Create event**, edit settings and choose **Save & activate**. The gallery always shows the active event. [Example settings](examples/event.json) illustrate the fields for a manual setup in `C:\Fundy`. The app stores settings in SQLite and does not automatically import JSON.

- Choose a dedicated writable local photo directory. Keep it separate from the camera download folder. Changing storage affects future captures only.
- Set the countdown to 0–20 seconds, guest inactivity timeout to 10–600 seconds and copy limit in Printing to 1–10 photos per order. A successful guest print request ends that session. The queue continues in the background.
- Auto orientation follows the EXIF-corrected image. Forced portrait or landscape crops to fill 4×6. Set horizontal and vertical crop positions from 0 (left/top) through 50 (centre) to 100 (right/bottom). Only the excess dimension is cropped.
- Select a transparent PNG overlay and/or a bottom-right PNG logo. Try `assets/frame.png` and `assets/logo.png`. Full-frame artwork should match the chosen orientation, 1800×1200 or 1200×1800. Mismatched artwork fits inside the frame without distortion. Use dark background and light accent colours in #RRGGBB format.
- **Photographer** watches new JPEGs in the configured digiCamControl folder when the camera is ready and the welcome or preview screen is visible. Existing files at initialization are ignored. New shots replace the local preview. Use a private operator-facing monitor and disable display mirroring. The simulated camera uses the on-screen shutter in either mode.
- For real devices follow the [hardware guide](docs/HARDWARE.md). Both devices are independent. Keep the simulated printer selected while validating the camera.

## Storage and safety

The default Windows data folder is `%LOCALAPPDATA%\FundyFunFactory`. It contains `station.sqlite`, rotating `booth.log` files and the default `Photos` directory. Each attempt has its own `<event number>\<random session ID>\` directory. It contains the unchanged `original.jpg`, a 300 DPI `print.jpg` and, in simulation, `proof-<job>-<sheet>.jpg`. Retakes and expired photos are retained. No automatic upload, web server, deletion or secondary display is enabled.

Use a dedicated Windows account, local encrypted storage and restricted folder permissions. Keep photos outside sync folders. Set retention, backup and consent procedures for each event. Close the booth and back up the entire station folder, any external photo directories and the digiCamControl download folder together. Kiosk controls protect the application UI only. Windows shortcuts, the console, other apps and local file access require separate OS controls.

Queued jobs resume at startup, including orders from a previously active event. The printer name is recorded at order time. **Submitted** means Windows accepted a job. **Uncertain** requires checking the spooler and physical output before any manual reprint. There is no automatic retry of an attempted submission or claim of physical completion.

## Development and packaging

Run these commands from the project root after Windows setup.

```bat
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\python -m PyInstaller --clean --noconfirm --onedir --windowed --name FundyBooth --add-data "assets;assets" --hidden-import win32print --hidden-import PySide6.QtSvg main.py
```

Build on Windows x64. Distribute the whole `dist\FundyBooth` directory. Run `FundyBooth.exe` on a clean test account and repeat the checklist. Install digiCamControl and the printer separately. Review dependencies, licensing, signing and data-handling requirements before distribution. Packaging has not been exercised on Windows.

Linux simulation development uses Python 3.12 with `python -m pip install -r requirements.txt pytest`, then `python main.py` on a desktop or `python -m pytest -q` for offscreen tests. Linux data defaults to `~/FundyFunFactory`.

See [troubleshooting](docs/TROUBLESHOOTING.md) and [development status](DEVELOPMENT.md).
