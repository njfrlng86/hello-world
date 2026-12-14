import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from pathlib import Path

from .layout import ACTUAL, AUTO, FIT, LETTER, PAIR, PAPERS

HOME = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "FundyFunFactory"


@dataclass
class Event:
    name: str = "Fundy by the Sea"
    brand: str = "Fundy Fun Factory"
    navy: str = "#08182e"
    teal: str = "#42ead4"
    mode: str = "Self-service"
    camera: str = "Simulation"
    remote: str = r"C:\Program Files (x86)\digiCamControl\CameraControlRemoteCmd.exe"
    serial: str = ""
    live_view: str = "Off"
    live_port: int = 5513
    inbox: str = ""
    printer: str = "Simulation"
    paper: str = AUTO
    layout: str = FIT
    storage: str = str(HOME / "Photos")
    countdown: int = 3
    idle: int = 60
    copies: int = 2
    orientation: str = "Auto"
    x: int = 50
    y: int = 50
    overlay: str = ""
    logo: str = ""

    def validate(self):
        from PIL import Image

        if not self.name.strip() or not self.brand.strip():
            raise ValueError("Enter an event name and brand.")
        for color in (self.navy, self.teal):
            if not re.fullmatch("#[0-9a-fA-F]{6}", color):
                raise ValueError("Use #RRGGBB colours.")
        for key, (low, high) in RANGES.items():
            if not low <= getattr(self, key) <= high:
                raise ValueError(key)
        for key, items in CHOICES.items():
            if getattr(self, key) not in items:
                raise ValueError(key)
        if self.layout == PAIR and self.paper not in (AUTO, LETTER):
            raise ValueError("Select Letter or Auto for two photos on one sheet.")
        for file in (self.logo, self.overlay):
            if file:
                with Image.open(file) as im:
                    if im.format != "PNG":
                        raise ValueError("Choose PNG artwork.")
                    im.verify()
        if not Path(self.storage).is_absolute():
            raise ValueError("Choose an absolute storage path.")
        if self.camera != "Simulation":
            if not Path(self.inbox).is_absolute() or not Path(self.inbox).is_dir():
                raise ValueError("Select the dedicated digiCamControl session folder.")
            if (
                Path(self.remote).name.lower() != "cameracontrolremotecmd.exe"
                or not Path(self.remote).is_file()
            ):
                raise ValueError("Select CameraControlRemoteCmd.exe.")
            if not self.serial.strip():
                raise ValueError("Enter the selected camera serial number.")
        Path(self.storage).mkdir(parents=True, exist_ok=True)


RANGES = dict(
    live_port=(1, 65535),
    countdown=(0, 20),
    idle=(10, 600),
    copies=(1, 10),
    x=(0, 100),
    y=(0, 100),
)
CHOICES = dict(
    paper=[AUTO, *PAPERS],
    layout=[FIT, ACTUAL, PAIR],
    live_view=["Off", "Mirrored", "Normal"],
    mode=["Self-service", "Photographer"],
    camera=["Simulation", "Nikon D500"],
    orientation=["Auto", "Landscape", "Portrait"],
)


def password_hash(password, salt=None):
    salt = salt or os.urandom(16)
    return salt + hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def matches(password, saved):
    return hmac.compare_digest(password_hash(password, saved[:16]), saved)
