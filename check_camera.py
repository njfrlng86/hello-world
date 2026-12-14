"""Read-only camera diagnostics for the active Fundy event."""

import json
import os
import sqlite3
import subprocess
from contextlib import closing
from datetime import datetime
from pathlib import Path


def query(remote, command):
    try:
        output = subprocess.run(
            [remote, "/c", command],
            timeout=20,
            capture_output=True,
            text=True,
            errors="replace",
            check=True,
        ).stdout
        payload = output.partition(":;response:")[2].strip().removesuffix(";")
        value = json.loads(payload)
        if isinstance(value, str) and value and value != "-":
            return value
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def inspect_folder(folder, name):
    print("Checking", folder)
    if not folder.is_dir():
        print("  Folder unavailable.")
        return
    direct = folder / name
    if direct.is_file():
        info = direct.stat()
        print(
            "  FOUND directly in folder:",
            info.st_size,
            "bytes, modified",
            datetime.fromtimestamp(info.st_mtime).isoformat(timespec="seconds"),
        )
        return
    print("  Filename absent at top level.")
    for child in folder.iterdir():
        if child.is_symlink() or child.is_junction():
            continue
        if child.is_dir() and (child / name).is_file():
            print("  FOUND in subfolder:", child)
            print("  The booth only watches the top level.")
            return


def main():
    db = Path(os.environ["LOCALAPPDATA"]) / "FundyFunFactory" / "station.sqlite"
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute(
            "SELECT data FROM events WHERE id=(SELECT value FROM settings WHERE key='active')"
        ).fetchone()
    if not row:
        print("No active event.")
        return
    event = json.loads(row[0])
    if event["camera"] == "Simulation" or not event["inbox"]:
        print("Active event has no configured Nikon inbox.")
        return
    inbox = Path(event["inbox"])
    print("Booth JPEG folder:", inbox, flush=True)
    remote = Path(event["remote"])
    if remote.name.lower() != "cameracontrolremotecmd.exe" or not remote.is_file():
        print("Remote utility missing. Check the operator settings.")
        return
    name = query(remote, "get lastcaptured")
    print("Last reported file:", name or "unavailable", flush=True)
    folders = [inbox]
    for cmd in ("get camera.session.folder", "get session.folder"):
        value = query(remote, cmd)
        print(cmd, "->", value or "unavailable", flush=True)
        if value and Path(value).is_absolute() and Path(value) not in folders:
            folders.append(Path(value))
    if (
        not name
        or Path(name).name != name
        or Path(name).suffix.lower() not in (".jpg", ".jpeg")
    ):
        print("No usable JPEG filename reported. Check digiCamControl and JPEG mode.")
        return
    for folder in folders:
        try:
            inspect_folder(folder, name)
        except OSError as error:
            print("Folder check failed:", error)
    print("A matching name alone cannot confirm which capture produced a file.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        print("Could not read station settings:", error)
