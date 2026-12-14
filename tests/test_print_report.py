import ctypes
from unittest.mock import Mock

import pytest

import check_print
from booth.config import Event
from booth.store import Store


def test_saved_order_is_read_only(tmp_path, capsys):
    path = tmp_path / "station.sqlite"
    db = Store(path)
    db.startup()
    event = Event(printer="Printer A")
    db.save(event, 1)
    sid = db.begin(1, event)
    db.update(sid, "accepted", photo="private.jpg")
    db.enqueue(sid, event, 1)
    db.save(Event(printer="Printer B"), 1)
    assert check_print.report_jobs(path) == "Printer B"
    text = capsys.readouterr().out
    assert "different printer" in text and "Printer A | queued" in text
    assert "private.jpg" not in text
    assert db.history(1)[0]["prints"] == "#1 queued ×1"
    with db.db:
        db.db.execute(
            "UPDATE jobs SET state='uncertain',receipt='Select a physical printer.'"
        )
    check_print.report_jobs(path)
    assert "Select a physical printer." in capsys.readouterr().out
    db.db.close()


@pytest.mark.parametrize(
    "width,height,expected",
    [(1181, 1748, "3.94 x 5.83"), (2480, 3508, "8.27 x 11.69"), (0, 0, "dimensions")],
)
def test_paper_report(monkeypatch, width, height, expected, capsys):
    gdi = Mock()
    gdi.CreateDCW.return_value = 5
    gdi.GetDeviceCaps.side_effect = [300, 300, width, height]
    monkeypatch.setattr(ctypes, "WinDLL", lambda name: gdi, raising=False)
    check_print.paper("mock printer")
    assert expected in capsys.readouterr().out
    gdi.DeleteDC.assert_called_once_with(5)
    gdi.StartDocW.assert_not_called()
