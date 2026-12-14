import ctypes
import sqlite3
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

from booth import printing
from booth.config import Event
from booth.layout import (
    ACTUAL,
    AUTO,
    FIT,
    LETTER,
    PAIR,
    PAPERS,
    PDF,
    Sheet,
    page_counts,
)
from booth.store import Store


@pytest.mark.parametrize("size", list(PAPERS.values()))
def test_fit_both_orientations(size):
    for w, h in [size, size[::-1]]:
        x, y, a, b = Sheet(w, h).positions(FIT)[0]
        assert min(x, y) >= -1e-8
        assert x * 2 + a == pytest.approx(w)
        assert y * 2 + b == pytest.approx(h)
        assert max(a, b) / min(a, b) == pytest.approx(1.5)


def test_true_size_and_pairs():
    with pytest.raises(ValueError):
        Sheet(4, 6, 0, 0, 3.9, 5.9).positions(ACTUAL)
    with pytest.raises(ValueError):
        Sheet(8, 10).positions(PAIR)
    for sheet in [
        Sheet(8.5, 11, 0.25, 0.25, 8, 10.5),
        Sheet(11, 8.5, 0.25, 0.25, 10.5, 8),
    ]:
        for layout in (ACTUAL, PAIR):
            positions = sheet.positions(layout)
            assert len(positions) == (2 if layout == PAIR else 1)
            for x, y, w, h in positions:
                assert sorted((w, h)) == [4, 6]
                assert 0 <= x <= sheet.printable_width - w
                assert 0 <= y <= sheet.printable_height - h
        (x, y, w, h), (u, v, _, _) = positions
        assert x + w <= u or y + h <= v
    assert page_counts(5, PAIR) == [2, 2, 1]


def test_form_matching():
    sizes = [{"x": 1480, "y": 1000}, {"x": 1016, "y": 1524}, {"x": 2159, "y": 2794}]
    assert printing.select_form([61, 81, 1], sizes, "4 × 6") == 81
    assert printing.select_form([61], sizes[:1], "4 × 6") == 61
    assert printing.select_form([61, 81, 1], sizes, LETTER) == 1
    with pytest.raises(ValueError):
        printing.select_form([61, 81, 1], sizes, "5 × 7")


def test_migration(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript("""CREATE TABLE jobs(id INTEGER PRIMARY KEY,session TEXT,printer TEXT,copies INTEGER,state TEXT,receipt TEXT,guest INTEGER,created TEXT);
        INSERT INTO jobs(session,printer,copies,state,guest) VALUES ('one','Canon',1,'queued',1);""")
    db.close()
    store = Store(path)
    store.startup()
    store.startup()
    row = store.db.execute("SELECT * FROM jobs").fetchone()
    assert (row["paper"], row["layout"], row["state"]) == ("4 × 6", FIT, "queued")
    store.db.close()


def test_queue_snapshot_pdf(tmp_path):
    store = Store(tmp_path / "db")
    store.startup()
    event = Event(printer=PDF, paper=LETTER, layout=PAIR, copies=4)
    store.save(event, 1)
    sid = store.begin(1, event)
    path = tmp_path / "photo.jpg"
    Image.new("RGB", (1800, 1200), "red").save(path)
    store.update(sid, "accepted", photo=str(path))
    store.enqueue(sid, event, 3)
    store.save(Event(printer="Other", paper="5 × 7"), 1)
    assert store.dispatch(printing.adapter)
    row = store.db.execute("SELECT * FROM jobs").fetchone()
    assert row["state"] == "pdf" and row["printer"] == PDF
    data = Path(row["receipt"]).read_bytes()
    assert data.startswith(b"%PDF") and data.count(b"/MediaBox") == 2
    assert not store.dispatch(printing.adapter)
    store.db.close()


def test_brother_letter_and_paper_override(tmp_path, monkeypatch):
    gdi = Mock()
    caps = {8: 2400, 10: 3150, 88: 300, 90: 300, 110: 2550, 111: 3300, 112: 75, 113: 75}
    gdi.GetDeviceCaps.side_effect = lambda dc, i: caps[i]
    gdi.CreateDCW.return_value = 1
    for name in (
        "StartDocW",
        "StartPage",
        "SetStretchBltMode",
        "StretchDIBits",
        "EndPage",
        "EndDoc",
    ):
        getattr(gdi, name).return_value = 1
    monkeypatch.setattr(ctypes, "WinDLL", lambda _: gdi, raising=False)
    monkeypatch.setattr(printing, "status", lambda name: None)
    photo = tmp_path / "photo.jpg"
    Image.new("RGB", (1800, 1200)).save(photo)
    device = printing.Windows("Brother")
    device.submit(photo, 3, 1, AUTO, PAIR)
    assert gdi.StartPage.call_count == 2 and gdi.StretchDIBits.call_count == 3
    assert all(
        call.args[3:5] == (1800, 1200) for call in gdi.StretchDIBits.call_args_list
    )

    def settings(name, paper):
        assert name == "Brother" and paper == "5 × 7"
        caps.update({8: 1500, 10: 2100, 110: 1500, 111: 2100})
        return b"private"

    monkeypatch.setattr(printing, "driver_settings", settings)
    device.submit(photo, 1, 2, "5 × 7", FIT)
    assert gdi.CreateDCW.call_args.args[-1] == b"private"
    assert gdi.StretchDIBits.call_args.args[3:5] == (1400, 2100)
    assert gdi.StartDocW.call_count == 2


def test_blocked_job_has_actionable_receipt(tmp_path, monkeypatch):
    store = Store(tmp_path / "db")
    store.startup()
    event = Event(printer="Canon")
    sid = store.begin(1, event)
    store.update(sid, "accepted", photo="unused.jpg")
    store.enqueue(sid, event, 1)
    monkeypatch.setattr(printing, "status", Mock(side_effect=RuntimeError("offline")))
    assert store.dispatch(printing.adapter)
    row = store.db.execute("SELECT * FROM jobs").fetchone()
    assert row["state"] == "blocked" and row["receipt"] == "offline"
    assert not store.dispatch(printing.adapter)
    store.db.close()
