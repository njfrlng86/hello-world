"""Read-only Fundy and Windows print checks. No print submission or photo access."""

import ctypes as c
import json
import os
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path


def report_jobs(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        active, config = db.execute(
            "SELECT id,data FROM events WHERE id=(SELECT value FROM settings WHERE key='active')"
        ).fetchone()
        event = json.loads(config)
        printer = event["printer"]
        print(
            "Paper and layout:",
            event.get("paper", "Auto"),
            event.get("layout", "Fit to page"),
        )
        print("Active event printer:", printer)
        jobs = db.execute(
            """SELECT j.id,j.created,j.printer,j.state,j.receipt,j.copies
        FROM jobs j JOIN sessions s ON j.session=s.id
        WHERE s.event=? ORDER BY j.id DESC LIMIT 5""",
            (active,),
        ).fetchall()
        if not jobs:
            print("No print jobs recorded for this event.")
        elif jobs[0][2] != printer:
            print(
                "The latest order targeted a different printer. Changing the setting does not redirect an existing order."
            )
        for number, created, target, state, receipt, copies in jobs:
            print(f"#{number} {created} UTC | {target} | {state} | copies {copies}")
            if state == "submitted":
                print("  Windows job ID:", receipt, "(physical completion unknown)")
            if state in ("uncertain", "blocked"):
                reason = receipt or "Interrupted while sending"
                if "\\" in reason or "/" in reason:
                    reason = "Error contains a path. Check Operator > Logs locally."
                print("  Error:", reason[:250])
        pending = db.execute(
            "SELECT COUNT(*) FROM jobs WHERE state IN ('queued','sending')"
        ).fetchone()[0]
        print("Pending Fundy orders across all events:", pending)
        if printer == "Save PDF locally":
            print("Local PDF output only. No Windows job requested.")
        if printer == "Simulation":
            print(
                "Simulation writes JPEG proofs only. Select your physical queue and save the event."
            )
        return printer


def paper(name):
    gdi = c.WinDLL("gdi32")
    gdi.CreateDCW.argtypes = [c.c_wchar_p] * 3 + [c.c_void_p]
    gdi.CreateDCW.restype = c.c_void_p
    gdi.GetDeviceCaps.argtypes = [c.c_void_p, c.c_int]
    gdi.DeleteDC.argtypes = [c.c_void_p]
    dc = gdi.CreateDCW("WINSPOOL", name, None, None)
    if not dc:
        print("Windows could not open this printer for GDI output.")
        return
    try:
        x, y, w, h = [gdi.GetDeviceCaps(dc, i) for i in (88, 90, 110, 111)]
        if min(x, y, w, h) <= 0:
            print("Driver did not report usable paper dimensions.")
            return
        a, b = sorted((w / x, h / y))
        print(f"Windows default paper: {a:.2f} x {b:.2f} inches")
        print(
            "Auto uses this sheet. Check the selected layout in Operator > Printing > Preview sample."
        )
    finally:
        gdi.DeleteDC(dc)


def windows(name):
    if name in ("Simulation", "Save PDF locally"):
        return
    # Pass the saved name as data. Omit unrelated jobs and document names.
    command = """
    $ErrorActionPreference='Stop'
    [Console]::OutputEncoding=[Text.Encoding]::UTF8
    $q=Get-Printer | Where-Object { $_.Name -eq $env:FUNDY_QUEUE }
    if (!$q) { Write-Output 'Saved printer is missing from Windows. Check the selected queue.'; exit 2 }
    Write-Output ("Driver: "+$q.DriverName)
    Write-Output ("Windows status: "+$q.PrinterStatus)
    Write-Output ("Queue length: "+$q.JobCount)
    if (($q.PortName -in 'FILE:', 'PORTPROMPT:') -and ($q.Name -notmatch '^(Adobe PDF|Microsoft Print to PDF)')) { Write-Output 'Virtual file port. Select a physical printer.'; exit 2 }
    Get-PrintJob -PrinterName $q.Name | Where-Object { $_.DocumentName -match '^Fundy [0-9]+$' } | ForEach-Object {
        Write-Output ("Pending "+$_.DocumentName+" | Windows ID "+$_.ID+" | "+$_.JobStatus)
    }
    """
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        env={**os.environ, "FUNDY_QUEUE": name},
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
    )
    print(result.stdout.strip())
    if result.returncode == 2:
        return
    if result.returncode:
        print(
            "Windows queue query unavailable. Check the Print Spooler and Windows printer settings."
        )
    paper(name)


if __name__ == "__main__":
    try:
        folder = Path(os.environ["LOCALAPPDATA"]) / "FundyFunFactory"
        selected = report_jobs(folder / "station.sqlite")
        print("Check the Windows queue and actual output before reprinting.")
        windows(selected)
    except (
        OSError,
        sqlite3.Error,
        KeyError,
        TypeError,
        ValueError,
        subprocess.TimeoutExpired,
    ) as error:
        print("Could not finish the check:", error)
