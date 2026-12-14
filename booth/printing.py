import ctypes as c
import logging
import os
import struct
import threading
from contextlib import ExitStack, contextmanager
from ctypes import wintypes as w
from pathlib import Path
from typing import Protocol

from PIL import Image

from .layout import (
    AUTO,
    FIT,
    PAPERS,
    PDF,
    PrintBlocked,
    Sheet,
    matches_sheet,
    orient,
    page_counts,
    virtual_sheet,
)
from .store import Store


class Printer(Protocol):
    def submit(
        self, path: str, copies: int, job: int, paper: str, layout: str
    ) -> str: ...


class Proof:
    def __init__(self, pdf=False):
        self.pdf = pdf

    def submit(self, path, copies, job, paper=AUTO, layout=FIT):
        folder = Path(path).parent
        sheet = virtual_sheet(paper, layout)
        with Image.open(path) as im:
            photo = im.convert("RGB")
        counts = page_counts(copies, layout)
        pages = {n: sheet.render(photo, layout, n, 300) for n in set(counts)}
        if self.pdf:
            target = folder / f"proof-{job}.pdf"
            with target.open("xb") as out:
                pages[counts[0]].save(
                    out,
                    "PDF",
                    resolution=300,
                    quality=95,
                    save_all=True,
                    append_images=[pages[n] for n in counts[1:]],
                )
            return str(target)
        for i, count in enumerate(counts, 1):
            with (folder / f"proof-{job}-{i}.jpg").open("xb") as out:
                pages[count].save(out, "JPEG", quality=96, dpi=(300, 300))
        return "Local proofs"


def installed():
    if os.name != "nt":
        return []
    import win32print as w32

    return [
        p["pPrinterName"]
        for p in w32.EnumPrinters(
            w32.PRINTER_ENUM_LOCAL | w32.PRINTER_ENUM_CONNECTIONS, None, 4
        )
    ]


def is_pdf_driver(name):
    return name.casefold().startswith(("adobe pdf", "microsoft print to pdf"))


def status(name):
    if name == "Simulation":
        return "Simulated printer"
    if name == PDF:
        return "Local PDF proofs"
    import win32print as w32

    handle = w32.OpenPrinter(name)
    try:
        p = w32.GetPrinter(handle, 2)
        if p["Status"] & 0x004018FF or p["Attributes"] & 0x400:
            raise RuntimeError(f"Check printer queue (status {p['Status']})")
        if p["pPortName"].upper() in ("FILE:", "PORTPROMPT:") and not is_pdf_driver(
            name
        ):
            raise RuntimeError("Select a physical printer or Save PDF locally.")
    finally:
        w32.ClosePrinter(handle)
    return name + " • installed"


def select_form(ids, sizes, paper):
    """DC_PAPERSIZE dimensions are tenths of a millimetre."""
    target = PAPERS[paper]
    candidates = []
    for code, point in zip(ids, sizes, strict=True):
        size = sorted((point["x"] / 254, point["y"] / 254))
        if matches_sheet(size, paper):
            candidates.append((sum(abs(a - b) for a, b in zip(size, target)), code))
    if not candidates:
        raise ValueError(
            f"Driver does not list {paper}. Check Printing preferences or use Auto."
        )
    return min(candidates)[1]


class DevModeHeader(c.Structure):
    """Public prefix of DEVMODEW. The driver owns the remaining buffer."""

    _fields_ = [
        ("device", c.c_wchar * 32),
        ("spec", w.WORD),
        ("version", w.WORD),
        ("size", w.WORD),
        ("extra", w.WORD),
        ("fields", w.DWORD),
        ("orientation", c.c_short),
        ("paper", c.c_short),
        ("length", c.c_short),
        ("width", c.c_short),
        ("scale", c.c_short),
        ("copies", c.c_short),
    ]


def driver_settings(name, paper):
    """Validate a private DEVMODE without persisting any changes to Windows."""
    import win32print as w32

    handle = w32.OpenPrinter(name)
    try:
        port = w32.GetPrinter(handle, 2)["pPortName"]
        code = select_form(
            w32.DeviceCapabilities(name, port, 2),
            w32.DeviceCapabilities(name, port, 3),
            paper,
        )
        props = c.WinDLL("winspool.drv").DocumentPropertiesW
        props.argtypes = [w.HWND, w.HANDLE, w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD]
        props.restype = c.c_long
        size = props(None, int(handle), name, None, None, 0)
        if size < c.sizeof(DevModeHeader):
            raise OSError("Missing printer settings")
        data = c.create_string_buffer(size)
        if props(None, int(handle), name, data, None, 2) != 1:
            raise OSError("Cannot read printer settings")
        dev = DevModeHeader.from_buffer(data)
        # Clear paper length, width and form name. Set paper ID and one driver copy.
        dev.fields = (dev.fields & ~(0x4 | 0x8 | 0x10000)) | 0x2 | 0x100
        dev.paper = code
        dev.copies = 1
        if props(None, int(handle), name, data, data, 10) != 1:
            raise OSError(f"Driver rejected {paper}")
        return data
    finally:
        w32.ClosePrinter(handle)


class Doc(c.Structure):
    _fields_ = [
        ("size", c.c_int),
        ("name", w.LPCWSTR),
        ("output", w.LPCWSTR),
        ("datatype", w.LPCWSTR),
        ("flags", w.DWORD),
    ]


class Device:
    def __init__(self, name, settings):
        self.gdi = c.WinDLL("gdi32")
        create = self.function(
            "CreateDCW", c.c_void_p, w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, c.c_void_p
        )
        self.dc = create("WINSPOOL", name, None, settings)
        if not self.dc:
            raise OSError("Cannot open printer device context.")

    def function(self, name, result, *args):
        fn = getattr(self.gdi, name)
        fn.argtypes = args
        fn.restype = result
        return fn

    def call(self, name, types=(), *args):
        value = self.function(name, c.c_int, c.c_void_p, *types)(self.dc, *args)
        if value <= 0:
            raise OSError(f"{name} failed. Inspect the spooler.")
        return value

    def measure(self):
        def cap(index):
            return self.call("GetDeviceCaps", [c.c_int], index)

        self.dx, self.dy = cap(88), cap(90)
        width, height = cap(110), cap(111)
        area_w, area_h = cap(8), cap(10)

        def offset(index):
            return self.function("GetDeviceCaps", c.c_int, c.c_void_p, c.c_int)(
                self.dc, index
            )

        self.sheet = Sheet(
            width / self.dx,
            height / self.dy,
            offset(112) / self.dx if area_w < width else 0,
            offset(113) / self.dy if area_h < height else 0,
            area_w / self.dx,
            area_h / self.dy,
        )

    def close(self):
        self.function("DeleteDC", c.c_int, c.c_void_p)(self.dc)


@contextmanager
def device(name, paper):
    status(name)
    dc = Device(name, None)
    try:
        dc.measure()
        if not matches_sheet((dc.sheet.width, dc.sheet.height), paper):
            settings = driver_settings(name, paper)
            dc.close()
            dc = None
            dc = Device(name, settings)
            dc.measure()
            if not matches_sheet((dc.sheet.width, dc.sheet.height), paper):
                raise ValueError(
                    f"Driver did not apply {paper}. Check Windows printing preferences."
                )
        yield dc
    finally:
        if dc:
            dc.close()


def preview(name, paper, layout, path, copies):
    if name in ("Simulation", PDF):
        sheet = virtual_sheet(paper, layout)
    else:
        with device(name, paper) as dc:
            sheet = dc.sheet
    if path:
        with Image.open(path) as image:
            photo = image.convert("RGB")
    else:
        from .sample import postcard

        photo = postcard()
    counts = page_counts(copies, layout)
    dpi = min(95, 900 / max(sheet.width, sheet.height))
    image = sheet.render(photo, layout, counts[0], dpi)
    return (
        image,
        f"{sheet.width:.2f} × {sheet.height:.2f} in   •   Sheet 1 of {len(counts)}   •   {counts[0]} on this sheet",
    )


class Windows:
    def __init__(self, name):
        self.name = name

    def submit(self, path, copies, job, paper=AUTO, layout=FIT):
        with ExitStack() as stack:
            try:
                dc = stack.enter_context(device(self.name, paper))
                positions = dc.sheet.positions(layout)
                with Image.open(path) as image:
                    photo = orient(image.convert("RGB"), *positions[0][2:])
                a, b = photo.size
                data = photo.tobytes("raw", "BGRX")
                header = struct.pack(
                    "<IiiHHIIiiII", 40, a, -b, 1, 32, 0, len(data), 0, 0, 0, 0
                )
                output = None
                if is_pdf_driver(self.name):
                    target = Path(path).parent / f"driver-{job}.pdf"
                    if target.exists():
                        raise FileExistsError("PDF already exists.")
                    output = str(target)
                doc = Doc(c.sizeof(Doc), f"Fundy {job}", output, None, 0)
            except Exception as exc:
                raise PrintBlocked(str(exc)) from exc
            receipt = dc.call("StartDocW", [c.c_void_p], c.byref(doc))
            try:
                for count in page_counts(copies, layout):
                    dc.call("StartPage")
                    dc.call("SetStretchBltMode", [c.c_int], 4)
                    for x, y, width, height in positions[:count]:
                        dc.call(
                            "StretchDIBits",
                            [c.c_int] * 8 + [c.c_void_p, c.c_void_p, c.c_int, w.DWORD],
                            round(x * dc.dx),
                            round(y * dc.dy),
                            round(width * dc.dx),
                            round(height * dc.dy),
                            0,
                            0,
                            a,
                            b,
                            data,
                            header,
                            0,
                            0x00CC0020,
                        )
                    dc.call("EndPage")
                dc.call("EndDoc")
            except Exception:
                dc.function("AbortDoc", c.c_int, c.c_void_p)(dc.dc)
                raise
            return str(receipt)


def adapter(name) -> Printer:
    return Proof(name == PDF) if name in ("Simulation", PDF) else Windows(name)


def spool(path, stop: threading.Event):
    store = Store(path)
    try:
        while not stop.is_set():
            try:
                if store.dispatch(adapter):
                    continue
            except Exception:
                logging.exception("Print queue unavailable")
            stop.wait(0.5)
    finally:
        store.db.close()
