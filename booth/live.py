"""One preview per guest. Methods run on the same serial worker as capture."""

import http.client
import io
import logging
import time

from PIL import Image
from PySide6.QtGui import QImage

from .feeds import read_jpeg, read_mjpeg
from .imaging import format_photo


def decode(data):
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
        if image.width * image.height > 12_000_000:
            raise ValueError("Unexpected preview size")
        image.draft("RGB", (960, 640))
        return image.convert("RGB")


class Preview:
    def __init__(self, camera, event):
        self.camera = camera
        self.event = event
        self.started = False
        self.previous = {}
        self.stream = False
        self.failures = 0
        self.issues = {}
        self.sample = None
        self.error = None

    def frame(self):
        if self.event.camera == "Simulation":
            if self.sample is None:
                from .sample import postcard

                self.sample = self.render(postcard())
            return self.sample
        if not self.started:
            self.camera.check()
            self.started = True
            self.camera.start_view()
        source = "MJPEG" if self.stream else "JPEG"
        reader = read_mjpeg if self.stream else read_jpeg
        try:
            data = reader(self.event.live_port)
            previous = self.previous.get(source)
            if data == previous:
                raise ValueError("unchanged image")
            photo = decode(data)
            self.previous[source] = data
            # Each endpoint can cache a different old frame. Establish a
            # separate baseline before showing a guest either source.
            if previous is None:
                self.issues[source] = "waiting for second frame"
                self.failures = 0
                return None
        except (OSError, ValueError, http.client.HTTPException) as exc:
            self.issues[source] = str(exc)
            self.error = " | ".join(
                f"{name} {msg}" for name, msg in self.issues.items()
            )
            self.failures += 1
            if self.failures >= 2:
                self.stream = not self.stream
                self.failures = 0
            return None
        self.failures = 0
        self.error = None
        self.issues.clear()
        return self.render(photo)

    def render(self, photo):
        frame = format_photo(
            photo, self.event, 960, mirror=self.event.live_view == "Mirrored"
        )
        return QImage(
            frame.tobytes(),
            frame.width,
            frame.height,
            frame.width * 3,
            QImage.Format_RGB888,
        ).copy()

    def stop(self):
        if self.started:
            try:
                self.camera.stop_view()
                time.sleep(0.4)
            except Exception:
                self.camera.needs_review = True
                logging.exception(
                    "Could not close Live View. Check digiCamControl before reactivation."
                )
