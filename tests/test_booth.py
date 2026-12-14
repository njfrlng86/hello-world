import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from PIL import Image
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from booth.admin import Dashboard
from booth.camera import Nikon, Simulation, run_command
from booth.config import Event, matches, password_hash
from booth.imaging import compose, record
from booth.printing import adapter
from booth.store import Store
from booth.ui import Booth


@pytest.fixture
def station(tmp_path):
    store = Store(tmp_path / "test.sqlite")
    store.startup()
    e = Event(storage=str(tmp_path), countdown=0)
    store.save(e, 1)
    yield store, e
    store.db.close()


def test_password():
    secret = password_hash("a long passphrase")
    assert secret != password_hash("a long passphrase")
    assert matches("a long passphrase", secret)
    assert not matches("wrong", secret)


def test_format_and_print(station):
    db, e = station
    sid, path = record(db, 1, e, Simulation())
    original = Path(path).parent / "original.jpg"
    before = original.read_bytes()
    with Image.open(path) as photo:
        assert photo.size == (1800, 1200) and photo.info["dpi"] == (300, 300)
    db.update(sid, "accepted")
    with pytest.raises(ValueError):
        db.enqueue(sid, e, 3)
    db.enqueue(sid, e, 2)
    with pytest.raises(ValueError):
        db.enqueue(sid, e, 1)
    with pytest.raises(sqlite3.IntegrityError):
        db.enqueue(sid, e, 1, False)
    db.startup()
    assert db.dispatch(adapter)
    assert not db.dispatch(adapter)
    assert len(list(original.parent.glob("proof*"))) == 2
    assert original.read_bytes() == before
    assert db.history(1)[0]["prints"] == "#1 simulated ×2"
    db.enqueue(sid, e, 1, False)
    assert db.dispatch(adapter)


def test_restart(station):
    db, e = station
    sid, path = record(db, 1, e, Simulation())
    db.enqueue(sid, e, 1, False)
    with db.db:
        db.db.execute("UPDATE jobs SET state='sending'")
    db.startup()
    assert not db.dispatch(adapter)
    row = db.history(1)[0]
    assert row["prints"] == "#1 uncertain ×1" and row["state"] == "interrupted"


@pytest.mark.parametrize("fail", [True, False])
def test_spooler_result(station, fail):
    db, e = station
    e.printer = "mock"
    sid, path = record(db, 1, e, Simulation())
    db.enqueue(sid, e, 1, False)
    printer = Mock()
    if fail:
        printer.submit.side_effect = OSError("disconnected")
    else:
        printer.submit.return_value = 1234
    db.dispatch(lambda name: printer)
    assert not db.dispatch(lambda name: printer)
    assert db.history(1)[0]["prints"] == (
        "#1 uncertain ×1" if fail else "#1 submitted ×1 (Windows 1234)"
    )


def test_exif_crop_overlay(tmp_path):
    image = Image.new("RGB", (600, 200), "red")
    image.paste("blue", (300, 0, 600, 200))
    exif = Image.Exif()
    exif[274] = 6
    src = tmp_path / "input.jpg"
    image.save(src, exif=exif)
    layer = tmp_path / "border.png"
    Image.new("RGBA", (2, 3), (0, 255, 0, 128)).save(layer)
    result = compose(src, Event(overlay=str(layer), y=0))
    assert result.size == (1200, 1800)
    r, g, b = result.getpixel((500, 500))
    assert 120 < r < 135 and 120 < g < 135 and b < 5
    assert compose(src, Event(y=100)).getpixel((500, 500))[2] > 240


def test_camera_protocol(monkeypatch):
    run = Mock(return_value=SimpleNamespace(stdout='banner\n:;response:["77"];\n'))
    monkeypatch.setattr("subprocess.run", run)
    assert run_command("remote", "list cameras") == ["77"]
    assert run.call_args.args[0] == ["remote", "/c", "list cameras"]
    run.return_value.stdout = ":;response:error;message:no camera"
    with pytest.raises(RuntimeError):
        run_command("remote", "capture")


def test_nikon_folder(tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "old.jpg").touch()
    event = Event(inbox=str(inbox), serial="77")

    def fake(remote, cmd):
        if cmd == "capture":
            Image.new("RGB", (10, 10)).save(inbox / "next.JPG")
        return {"list cameras": ["77"], "get camera": "77"}.get(cmd)

    camera = Nikon(event, fake)
    camera.check()
    assert not camera.next_file()
    target = tmp_path / "copy.jpg"
    camera.capture(target)
    assert target.read_bytes() == (inbox / "next.JPG").read_bytes()
    assert not camera.next_file()
    Image.new("RGB", (11, 11)).save(inbox / "manual.jpg")
    camera.capture(tmp_path / "manual.jpg", camera.next_file())
    assert not camera.next_file()
    event.serial = "wrong"
    with pytest.raises(RuntimeError):
        camera.check()


def wait_for(predicate):
    deadline = time.monotonic() + 6
    while not predicate():
        assert time.monotonic() < deadline
        QTest.qWait(30)


def test_ui(station):
    app = QApplication.instance() or QApplication([])
    db, e = station
    window = Booth(db)
    window.show()
    try:
        wait_for(lambda: window.online)
        assert window.primary.isEnabled()
        window.primary.click()
        window.primary.click()
        wait_for(lambda: window.screen == "preview")
        assert not window.picture.pixmap().isNull()
        window.secondary.click()
        wait_for(lambda: window.screen == "preview")
        window.primary.click()
        window.plus.click()
        assert not window.primary.isEnabled()
        wait_for(window.primary.isEnabled)
        window.primary.click()
        assert window.screen == "done"
        assert db.dispatch(adapter)
        assert [r["state"] for r in db.history(1)] == ["complete", "retake"]
        assert db.history(1)[0]["prints"] == "#1 simulated ×2"
        window.primary.click()
        window.primary.click()
        wait_for(lambda: window.screen == "preview")
        window.last -= 100
        wait_for(lambda: window.screen == "welcome")
        assert db.history(1)[0]["state"] == "expired"
        admin = Dashboard(window, [])
        assert admin.list.count() == 3
        admin.select.setCurrentIndex(1)
        admin.fields["name"].setText("Another event")
        admin.fields["storage"].setText(e.storage)
        admin.save()
        assert db.events()[2].name == "Another event"
        window.close()
        assert window.isVisible()
    finally:
        window.locked = False
        window.close()
        app.processEvents()


def test_offline_reconnect_and_shutter(station, tmp_path):
    app = QApplication.instance() or QApplication([])
    db, e = station
    e.mode = "Photographer"
    e.inbox = str(tmp_path)
    e.serial = "42"
    db.save(e, 1)
    window = Booth(db)
    connected = False

    def fake(remote, cmd):
        if not connected:
            raise ConnectionError()
        assert cmd != "capture"
        return ["42"] if cmd == "list cameras" else "42"

    window.camera = Nikon(e, fake)
    window.show()
    try:
        wait_for(lambda: window.cam_status == "Camera offline")
        assert not window.primary.isEnabled()
        connected = True
        window.next_check = 0
        wait_for(lambda: window.online)
        Image.new("RGB", (120, 180)).save(tmp_path / "external.jpg")
        wait_for(lambda: window.screen == "preview")
        assert len(db.history(1)) == 1
        assert (
            Path(window.photo).with_name("original.jpg").read_bytes()
            == (tmp_path / "external.jpg").read_bytes()
        )
    finally:
        window.locked = False
        window.close()
        app.processEvents()


def test_gdi_sequence(station, monkeypatch):
    import ctypes

    from booth import printing

    db, event = station
    _, path = record(db, 1, event, Simulation())
    gdi = Mock()
    gdi.CreateDCW.return_value = 1
    caps = {8: 1200, 10: 1800, 88: 300, 90: 300, 110: 1200, 111: 1800}
    gdi.GetDeviceCaps.side_effect = lambda dc, index: caps[index]
    for name in (
        "StartPage",
        "EndPage",
        "SetStretchBltMode",
        "StretchDIBits",
        "EndDoc",
    ):
        getattr(gdi, name).return_value = 1
    gdi.StartDocW.return_value = 47
    monkeypatch.setattr(ctypes, "WinDLL", lambda _: gdi, raising=False)
    monkeypatch.setattr(printing, "status", lambda _: None)
    device = printing.Windows("Fake printer")
    assert device.submit(path, 2, 1) == "47"
    assert gdi.StartDocW.call_count == gdi.EndDoc.call_count == 1
    assert gdi.StartPage.call_count == gdi.EndPage.call_count == 2
    assert gdi.StretchDIBits.call_args.args[3:5] == (1200, 1800)
    gdi.EndPage.return_value = 0
    with pytest.raises(OSError):
        device.submit(path, 1, 2)
    assert gdi.AbortDoc.called
    caps[110] = 2400
    caps[112] = 600
    # An explicit 4 × 6 request must fail if the driver ignores the override.
    monkeypatch.setattr(printing, "driver_settings", lambda *args: b"settings")
    with pytest.raises(ValueError, match="did not apply"):
        device.submit(path, 1, 3, "4 × 6")
    assert gdi.StartDocW.call_count == 2


def test_ambiguous_capture_requires_review(tmp_path):
    def fake(remote, cmd):
        if cmd == "capture":
            for n in range(2):
                Image.new("RGB", (10, 10)).save(tmp_path / f"{n}.jpg")
        return {"list cameras": ["5"], "get camera": "5"}.get(cmd)

    camera = Nikon(Event(inbox=str(tmp_path), serial="5"), fake)
    with pytest.raises(RuntimeError, match="Ambiguous"):
        camera.capture(tmp_path / "original.jpg")
    with pytest.raises(RuntimeError, match="Inspect late"):
        camera.check()
    assert not (tmp_path / "original.jpg").exists()


def test_live_guest_flow(station, tmp_path, monkeypatch):
    import io
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    app = QApplication.instance() or QApplication([])
    db, e = station
    e.live_view = "Mirrored"
    e.camera = "Nikon D500"
    e.serial = "test"
    e.inbox = str(tmp_path)
    e.countdown = 1
    calls = []
    requests = []

    class Feed(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            photo = Image.new("RGB", (360, 240), "red")
            photo.paste("blue", (180, 0, 360, 240))
            photo.paste("white", (0, 0, len(requests) % 100, 40))
            buf = io.BytesIO()
            photo.save(buf, "JPEG")
            self.send_response(200)
            self.send_header("Content-Length", str(len(buf.getvalue())))
            self.end_headers()
            self.wfile.write(buf.getvalue())

    def command(remote, cmd):
        calls.append(cmd)
        if cmd == "capture":
            photo = Image.new("RGB", (360, 240), "red")
            photo.paste("blue", (180, 0, 360, 240))
            photo.save(tmp_path / "new.jpg")
        return {"list cameras": ["test"], "get camera": "test"}.get(cmd)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Feed)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    e.live_port = server.server_port
    db.save(e, 1)
    monkeypatch.setattr("booth.ui.camera_for", lambda event: Nikon(event, command))
    w = Booth(db)
    w.show()
    try:
        wait_for(lambda: w.online)
        w.primary.click()
        wait_for(lambda: w.screen == "pose" and w.image is not None)
        startup = ["do All_Minimize", "do LiveViewWnd_Show", "do All_Minimize"]
        assert [cmd for cmd in calls if cmd.startswith("do ")] == startup
        assert not w.restore_guest_focus
        assert len(requests) >= 2 and set(requests) == {"/liveview.jpg"}
        assert w.image.toImage().pixelColor(100, 200).blue() > 240
        w.primary.click()
        wait_for(lambda: w.digit.isVisible())
        assert w.image is not None
        wait_for(lambda: w.screen == "preview")
        assert (
            calls.index("do LiveViewWnd_Show")
            < calls.index("do LiveViewWnd_Hide")
            < calls.index("capture")
        )
        assert w.image.toImage().pixelColor(100, 200).red() > 240
        w.secondary.click()
        wait_for(lambda: w.screen == "pose" and w.image is not None)
        w.last -= 100
        wait_for(lambda: w.screen == "welcome")
        wait_for(lambda: calls.count("do LiveViewWnd_Hide") == 2)
        assert calls.count("capture") == 1
        assert [cmd for cmd in calls if cmd.startswith("do ")] == (
            startup + ["do LiveViewWnd_Hide"]
        ) * 2
    finally:
        w.locked = False
        w.close()
        app.processEvents()
        server.shutdown()
        server.server_close()


def test_frozen_live_feed(station, monkeypatch):
    import io

    from booth.live import Preview

    _, event = station
    event.camera = "Nikon D500"
    preview = Preview(Mock(), event)
    buf = io.BytesIO()
    Image.new("RGB", (100, 100)).save(buf, "JPEG")
    monkeypatch.setattr("booth.live.read_jpeg", lambda _: buf.getvalue())
    assert preview.frame() is None
    assert preview.frame() is None


def test_simulated_view_cancel_and_fallback(station, monkeypatch):
    app = QApplication.instance() or QApplication([])
    db, e = station
    e.live_view = "Normal"
    db.save(e, 1)
    w = Booth(db)
    w.show()
    try:
        wait_for(lambda: w.online)
        w.primary.click()
        wait_for(lambda: w.image is not None)
        w.secondary.click()
        assert w.screen == "welcome" and w.view is None
        monkeypatch.setattr("booth.live.Preview.frame", lambda self: None)
        w.primary.click()
        w.last_frame -= 10
        wait_for(lambda: w.view is None)
        assert w.image is None
        w.primary.click()
        wait_for(lambda: w.screen == "preview")
        assert len(db.history(1)) == 1
    finally:
        w.locked = False
        w.close()
        app.processEvents()


def test_mjpeg_fallback_and_diagnostic(monkeypatch):
    import io
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from booth.live import Preview, read_mjpeg
    from check_live import sample

    requests = []

    class Feed(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            buf = io.BytesIO()
            Image.new("RGB", (90, 60), (20 * len(requests), 45, 60)).save(buf, "JPEG")
            self.send_response(200)
            self.send_header(
                "Content-type", "multipart/x-mixed-replace; boundary=frame"
            )
            self.end_headers()
            self.wfile.write(
                b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                + buf.getvalue()
                + b"\r\n"
            )

    server = ThreadingHTTPServer(("127.0.0.1", 0), Feed)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        e = Event(
            camera="Nikon D500", live_view="Normal", live_port=server.server_port - 1
        )
        missing = Mock(side_effect=ConnectionRefusedError())
        monkeypatch.setattr("booth.live.read_jpeg", missing)
        view = Preview(Mock(), e)
        assert view.frame() is None
        assert view.frame() is None
        assert view.frame() is None
        assert not view.frame().isNull()
        assert requests == ["/live", "/live"]
        assert "OK" in sample(e, read_mjpeg)
        assert "refused" in sample(e, missing)
    finally:
        server.shutdown()
        server.server_close()


def test_never_mix_stale_endpoints(monkeypatch):
    import io

    from booth.live import Preview

    for endpoint, color in [("read_jpeg", "red"), ("read_mjpeg", "blue")]:
        buf = io.BytesIO()
        Image.new("RGB", (100, 100), color).save(buf, "JPEG")
        monkeypatch.setattr("booth.live." + endpoint, Mock(return_value=buf.getvalue()))
    preview = Preview(Mock(), Event(camera="Nikon D500"))
    assert all(preview.frame() is None for _ in range(12))
    assert len(preview.previous) == 2


def test_print_settings(station):
    from booth.layout import LETTER, PAIR, PDF

    app = QApplication.instance() or QApplication([])
    db, event = station
    window = Booth(db)
    window.show()
    admin = Dashboard(window, ["Adobe PDF", "Brother"])
    try:
        admin.show()
        admin.tabs.setCurrentWidget(admin.print_tab)
        admin.fields["printer"].setCurrentText(PDF)
        admin.fields["layout"].setCurrentText(PAIR)
        assert admin.fields["paper"].currentText() == LETTER
        assert admin.preview_count.value() == 2
        admin.sample_sheet()
        wait_for(lambda: admin.future is None)
        assert "2 on this sheet" in admin.sheet_label.text()
        assert not admin.sheet.pixmap().isNull()
        assert not db.history(1)
        admin.save()
        saved = db.events()[1]
        assert (saved.paper, saved.layout, saved.printer) == (LETTER, PAIR, PDF)
    finally:
        admin.close()
        window.locked = False
        window.close()
        app.processEvents()
