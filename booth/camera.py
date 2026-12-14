"""Serialize all calls to each camera on one worker."""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Protocol

from PIL import Image


class Camera(Protocol):
    def check(self) -> str: ...
    def capture(self, target: Path, incoming=None): ...
    def next_file(self): ...


class Simulation:
    def check(self):
        return "Simulated camera"

    def next_file(self):
        return None

    def capture(self, target, incoming=None):
        from .sample import postcard

        postcard().save(target, quality=97)


def run_command(remote, command):
    result = subprocess.run(
        [remote, "/c", command],
        timeout=45 if command == "capture" else 18,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        capture_output=True,
        text=True,
        check=True,
    )
    # The GUI can report an error even when the command utility exits zero.
    _, marker, data = result.stdout.partition(":;response:")
    if not marker or data.startswith("error"):
        raise RuntimeError("digiCamControl: " + (data or "unexpected response"))
    return json.loads(data.strip().removesuffix(";"))


class Nikon:
    def __init__(self, event, run=run_command):
        self.event = event
        self.run = lambda cmd: run(event.remote, cmd)
        self.inbox = Path(event.inbox)
        self.seen = None
        self.needs_review = False

    def start_view(self):
        # LiveViewWnd normally inherits its owner's window state. A saved
        # window layout can override that, so minimize again after Show.
        # All_Minimize targets digiCamControl only and leaves the feed running.
        self.run("do All_Minimize")
        self.run("do LiveViewWnd_Show")
        self.run("do All_Minimize")

    def stop_view(self):
        self.run("do LiveViewWnd_Hide")

    def files(self):
        return {
            p
            for p in self.inbox.iterdir()
            if p.suffix.lower() in (".jpg", ".jpeg") and p.is_file()
        }

    def check(self):
        if self.needs_review:
            raise RuntimeError(
                "Inspect late downloads, then save and reactivate the event."
            )
        if self.seen is None:
            self.seen = self.files()
        if (
            self.run("list cameras") != [self.event.serial]
            or self.run("get camera") != self.event.serial
        ):
            raise RuntimeError(
                "Connect only the configured D500 and select it in digiCamControl."
            )
        if not self.inbox.is_dir():
            raise RuntimeError("Check the download folder.")
        return "Nikon D500"

    def next_file(self):
        if self.seen is None:
            self.seen = self.files()
        return min(
            self.files() - self.seen, key=lambda p: p.stat().st_mtime_ns, default=None
        )

    def capture(self, target, incoming=None):
        if incoming is None:
            self.check()
            before = self.files()
            # If the command or transfer fails, a delayed photo could belong to
            # the previous guest. Hold this adapter until operator reactivation.
            self.needs_review = True
            self.run("capture")
        else:
            self.needs_review = True
        deadline = time.monotonic() + 35
        previous = None
        while time.monotonic() < deadline:
            if incoming is None:
                files = self.files() - before
                if len(files) > 1:
                    raise RuntimeError("Ambiguous capture. Check the session folder.")
                source = next(iter(files), None)
            else:
                source = incoming
            if source and source.exists():
                info = source.stat()
                signature = (source, info.st_size, info.st_mtime_ns)
                if signature == previous:
                    try:
                        with Image.open(source) as photo:
                            photo.load()
                    except OSError:
                        time.sleep(0.4)
                        continue
                    tmp = target.with_suffix(".part")
                    shutil.copyfile(source, tmp)
                    if (
                        source.stat().st_mtime_ns == info.st_mtime_ns
                        and tmp.stat().st_size == info.st_size
                    ):
                        os.replace(tmp, target)
                        self.seen.add(source)
                        self.needs_review = False
                        return
                previous = signature
            time.sleep(0.4)
        raise TimeoutError(
            "No complete JPEG received. Check the camera and session folder."
        )


def camera_for(event) -> Camera:
    return Simulation() if event.camera == "Simulation" else Nikon(event)
