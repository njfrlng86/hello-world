"""Original vector-style Bay of Fundy simulation scene."""

import math

from PIL import Image, ImageDraw


def postcard():
    image = Image.new("RGB", (1800, 1200))
    d = ImageDraw.Draw(image)
    for y in range(1200):
        t = min(y / 770, 1)
        d.line(
            (0, y, 1800, y),
            fill=(int(44 + 211 * t), int(120 + 83 * t), int(178 - 38 * t)),
        )
    d.ellipse((440, 340, 940, 840), "#fff2bb")
    d.rectangle((0, 730, 1800, 1200), "#117d92")
    for i in range(40):
        x = 670 + math.sin(i * 19) * 110
        w = 250 - i * 4
        y = 740 + 11 * i
        d.rounded_rectangle((x - w, y, x + w, y + 5), 3, "#ffd797")
    for x, y in [(260, 350), (387, 295), (510, 410), (920, 225)]:
        for a in [-1, 1]:
            d.line([(x, y), (x + a * 26, y - 21), (x + a * 60, y - 25)], "#143453", 7)
    d.polygon([(0, 620), (310, 699), (450, 770), (0, 820)], "#315575")
    d.polygon(
        [(600, 1200), (1000, 870), (1450, 808), (1800, 640), (1800, 1200)], "#142d48"
    )
    d.polygon(
        [(905, 950), (1040, 830), (1450, 770), (1800, 630), (1800, 700)], "#22ad96"
    )
    d.polygon([(1130, 820), (1180, 365), (1310, 365), (1360, 820)], "#ffefd7")
    d.polygon([(1153, 610), (1166, 495), (1324, 495), (1337, 610)], "#ec5947")
    d.rectangle((1180, 250, 1310, 365), "#112b48")
    d.rectangle((1200, 270, 1290, 350), "#ffcd69")
    d.polygon([(1140, 250), (1245, 170), (1350, 250)], "#de483f")
    d.rectangle((1140, 360, 1350, 384), "#112b48")
    d.rounded_rectangle((1215, 680, 1275, 820), 20, "#112b48")
    return image
