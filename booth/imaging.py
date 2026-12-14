import os
from pathlib import Path

from PIL import Image, ImageOps


def compose(source, event):
    with Image.open(source) as image:
        photo = ImageOps.exif_transpose(image).convert("RGB")
    return format_photo(photo, event)


def format_photo(photo, event, long_side=1800, mirror=False):
    portrait = event.orientation == "Portrait" or (
        event.orientation == "Auto" and photo.height > photo.width
    )
    short = long_side * 2 // 3
    size = (short, long_side) if portrait else (long_side, short)
    margin = round(long_side * 0.02)
    result = ImageOps.fit(
        photo, size, Image.Resampling.LANCZOS, centering=(event.x / 100, event.y / 100)
    )
    if mirror:
        result = ImageOps.mirror(result)
    for path, is_logo in [(event.overlay, False), (event.logo, True)]:
        if not path:
            continue
        with Image.open(path) as asset:
            png = asset.convert("RGBA")
        box = (size[0] // 4, size[1] // 6) if is_logo else size
        layer = ImageOps.contain(png, box, Image.Resampling.LANCZOS)
        pos = (
            (size[0] - layer.width - margin, size[1] - layer.height - margin)
            if is_logo
            else ((size[0] - layer.width) // 2, (size[1] - layer.height) // 2)
        )
        result.paste(layer, pos, layer)
    return result


def process(folder, event):
    photo = folder / "print.jpg"
    tmp = folder / "print.tmp"
    compose(folder / "original.jpg", event).save(
        tmp, "JPEG", quality=96, dpi=(300, 300)
    )
    os.replace(tmp, photo)
    return str(photo)


def record(store, event_id, event, camera, incoming=None):
    sid = store.begin(event_id, event)
    folder = Path(event.storage) / str(event_id) / sid
    try:
        folder.mkdir(parents=True)
        original = folder / "original.jpg"
        store.update(sid, "capturing", str(original))
        camera.capture(original, incoming)
        photo = process(folder, event)
        store.update(sid, "preview", photo=photo)
        return sid, photo
    except Exception:
        store.update(sid, "interrupted")
        raise
