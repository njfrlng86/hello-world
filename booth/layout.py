"""Page and printable-area geometry in inches for preview, PDF and GDI."""

from dataclasses import dataclass


class PrintBlocked(ValueError):
    """A confirmed failure before a print job was started."""


AUTO = "Auto (printer default)"
LETTER = "Letter (8.5 × 11)"
PAPERS = {
    "4 × 6": (4, 6),
    "5 × 7": (5, 7),
    "8 × 10": (8, 10),
    LETTER: (8.5, 11),
    "A4": (210 / 25.4, 297 / 25.4),
    "Legal (8.5 × 14)": (8.5, 14),
}
FIT = "Fit to page"
ACTUAL = "Actual size (4 × 6)"
PAIR = "Two 4 × 6 on Letter"
PDF = "Save PDF locally"


def matches_sheet(size, paper):
    if paper == AUTO:
        return True
    a, b = sorted(size)
    x, y = PAPERS[paper]
    # Postcard media is typically 100 × 148 mm.
    return abs(a - x) <= 0.13 and abs(b - y) <= 0.2


def page_counts(copies, layout):
    if layout == PAIR:
        return [2] * (copies // 2) + [1] * (copies % 2)
    return [1] * copies


@dataclass(frozen=True)
class Sheet:
    width: float
    height: float
    left: float = 0
    top: float = 0
    printable_width: float | None = None
    printable_height: float | None = None

    def positions(self, layout):
        """Return photo rectangles relative to the printable origin, in inches."""
        w = self.printable_width or self.width
        h = self.printable_height or self.height
        if min(w, h) <= 0:
            raise ValueError("Invalid printable area.")
        if layout == FIT:
            scale = min(max(w, h) / 6, min(w, h) / 4)
            a, b = 6 * scale, 4 * scale
        elif layout in (PAIR, ACTUAL):
            a, b = 6, 4
        else:
            raise ValueError("Unknown print layout.")
        if layout == PAIR:
            if not matches_sheet((self.width, self.height), LETTER):
                raise ValueError("Choose Letter paper for the two-photo layout.")
            if w > h:
                return [(y, x, b, a) for x, y, a, b in self._pair(h, w)]
            return self._pair(w, h)
        if w < h:
            a, b = b, a
        if a > w + 1e-6 or b > h + 1e-6:
            raise ValueError(
                "The printable area is smaller than 4 × 6. Use Fit to page or larger paper."
            )
        return [((w - a) / 2, (h - b) / 2, a, b)]

    @staticmethod
    def _pair(w, h):
        if w < 6 or h < 8:
            raise ValueError(
                "The printer margins leave too little room for two 4 × 6 photos."
            )
        gap = min(0.25, h - 8)
        return [
            ((w - 6) / 2, (h - 8 - gap) / 2 + i * (4 + gap), 6, 4) for i in range(2)
        ]

    def render(self, photo, layout, count, dpi):
        from PIL import Image

        page = Image.new(
            "RGB", (round(self.width * dpi), round(self.height * dpi)), "white"
        )
        for x, y, w, h in self.positions(layout)[:count]:
            rotated = orient(photo, w, h)
            item = rotated.resize(
                (round(w * dpi), round(h * dpi)), Image.Resampling.LANCZOS
            )
            page.paste(
                item, (round((self.left + x) * dpi), round((self.top + y) * dpi))
            )
        return page


def orient(photo, w, h):
    from PIL import Image

    if (w > h) != (photo.width > photo.height):
        return photo.transpose(Image.Transpose.ROTATE_90)
    return photo


def virtual_sheet(paper, layout):
    if paper == AUTO:
        paper = LETTER if layout == PAIR else "4 × 6"
    return Sheet(*PAPERS[paper])
