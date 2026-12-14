"""Check local feeds without taking a photo, writing files or sending camera commands."""

import http.client
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from booth.feeds import read_jpeg, read_mjpeg

HOME = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "FundyFunFactory"
try:
    from booth.config import Event
    from booth.live import Preview, decode
except ImportError:
    Preview = None


def sample(event, reader):
    first = None
    error = "No frame"
    for _ in range(5):
        try:
            data = reader(event.live_port)
            if Preview is not None:
                photo = decode(data)
            elif not data.startswith(b"\xff\xd8") or b"\xff\xd9" not in data:
                error = "Incomplete JPEG"
                continue
            if first is None:
                first = data
            elif first != data:
                if Preview is None:
                    return "Changing JPEG data received (display not tested)"
                try:
                    frame = Preview(None, event).render(photo)
                    if frame.isNull():
                        return "Changing JPEGs, but empty Fundy image"
                except Exception as exc:
                    return f"Changing JPEGs, Fundy rendering failed ({type(exc).__name__}). Check logo and overlay."
                return f"OK - changing frames, Fundy rendered {frame.width()} x {frame.height()}"
        except ConnectionRefusedError:
            return "Connection refused - check webserver, port and Live View"
        except (OSError, ValueError, http.client.HTTPException) as exc:
            error = str(exc)
        time.sleep(0.4)
    if first is not None:
        return "Only one distinct frame - check for motion"
    return error


def load_event():
    db = HOME / "station.sqlite"
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute(
            "SELECT data FROM events WHERE id=(SELECT value FROM settings WHERE key='active')"
        ).fetchone()
    if not row:
        raise ValueError("No active event")
    config = json.loads(row[0])
    if Preview is None:
        event = SimpleNamespace(
            camera=config.get("camera", "Unknown"),
            live_view=config.get("live_view", "Off"),
            live_port=config.get("live_port", 5513),
        )
    else:
        event = Event(**config)
    return event


def main():
    print("Python started. Checking saved settings.")
    try:
        event = load_event()
    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        print("Settings unavailable. Testing default ports only.", exc)
        event = SimpleNamespace(camera="Unknown", live_view="Unknown", live_port=5513)
    if Preview is None:
        print("Standalone mode. Testing camera feeds only.")
    print(f"Camera: {event.camera}   Guest Live View: {event.live_view}")
    if event.live_view == "Off" or event.camera == "Simulation":
        print(
            "Enable Guest Live View and Nikon D500 on the active event for real previews."
        )
    print("Keep digiCamControl Live View open. Move a hand in front of the camera.")
    for name, port, reader in [
        ("JPEG", event.live_port, read_jpeg),
        ("MJPEG", event.live_port + 1, read_mjpeg),
    ]:
        print(f"{name} port {port}: ", end="", flush=True)
        print(sample(event, reader))


if __name__ == "__main__":
    main()
