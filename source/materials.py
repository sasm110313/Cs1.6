"""Generate original, tileable WAD3 materials for the architectural exhibit."""
import math
import random
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 128
COLORS = {
    "walnut": (100, 65, 48), "steel": (146, 156, 162),
    "darksteel": (62, 70, 76), "blueglass": (75, 120, 132),
    "amberlight": (241, 168, 93), "mirrorblue": (142, 164, 170),
    "crateyellow": (223, 180, 34), "tea": (144, 71, 41),
    "crosswhite": (169, 167, 162), "asphalt": (61, 64, 69),
    "nightwall": (23, 29, 47), "foliage": (65, 75, 46),
    "plaster": (220, 214, 200), "gold": (190, 163, 106),
    "black": (25, 30, 34), "white": (225, 228, 219),
    "teal": (52, 118, 119), "wood": (183, 162, 134),
    "glasswhite": (242, 240, 218), "blue": (43, 82, 181),
    "red": (172, 67, 93), "green": (72, 152, 126),
    "crystal": (232, 223, 186), "portal": (68, 139, 131),
    "stem": (44, 71, 45), "petal": (236, 226, 205),
    "chairamber": (170, 140, 70), "chromed": (136, 143, 143),
    "tabletop": (166, 152, 126), "cloth": (27, 24, 27),
    "opal": (151, 152, 138), "led": (240, 244, 249),
    "stainedred": (150, 32, 63), "stainedblue": (28, 43, 157),
    "stainedgreen": (28, 134, 117), "warmglass": (231, 210, 149),
}


def star(draw, x, y, outer, inner, fill, count=8):
    points = []
    for i in range(count * 2):
        angle = math.pi * i / count
        radius = outer if i % 2 == 0 else inner
        points.append((x + radius * math.cos(angle), y + radius * math.sin(angle)))
    draw.polygon(points, fill=fill)


def noisy(base, amplitude=6, size=SIZE):
    rng = random.Random(510)
    image = Image.new("RGB", (size, size))
    image.putdata([tuple(max(0, min(255, v + delta)) for v in base)
                   for delta in rng.choices(range(-amplitude, amplitude + 1), k=size * size)])
    return image


def masonry(base, row_height, columns):
    image = noisy(base, 8)
    draw = ImageDraw.Draw(image)
    rng = random.Random(85)
    width = SIZE // columns
    for y in range(0, SIZE, row_height):
        draw.line((0, y, SIZE, y), fill=(99, 88, 65))
        draw.line((0, y + 1, SIZE, y + 1), fill=tuple(min(255, c + 18) for c in base))
        for x in range(-width, SIZE + width, width):
            offset = width // 2 if y // row_height % 2 else 0
            x += offset
            draw.line((x, y + 2, x, y + row_height - 1), fill=(126, 112, 80))
            # Fine horizontal grain on each individual slip.
            length = rng.randrange(3, max(4, width))
            draw.line((x + 2, y + row_height - 2, x + length, y + row_height - 2),
                      fill=tuple(max(0, c - 12) for c in base))
    return image


def tile(base, style):
    image = noisy(base, 4)
    draw = ImageDraw.Draw(image)
    pale, jade, ochre, ink = (203, 200, 164), (76, 144, 135), (177, 144, 86), (31, 52, 66)
    for offset, color in [(1, ochre), (4, ink), (7, jade), (10, pale)]:
        draw.rectangle((offset, offset, 127 - offset, 127 - offset), outline=color)
    if style == "cap":
        for x in (24, 64, 104):
            draw.polygon([(x, 14), (x + 15, 54), (x + 10, 104), (x, 112),
                          (x - 10, 104), (x - 15, 54)], fill=ink, outline=jade, width=2)
            star(draw, x, 66, 12, 4, pale, 6)
    else:
        for x, y, radius in [(64, 64, 33), (28, 28, 13), (100, 28, 13),
                              (28, 100, 13), (100, 100, 13)]:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=jade, width=2)
            star(draw, x, y, radius - 3, radius / 2.8, pale)
            star(draw, x, y, radius / 2, radius / 6, ochre)
        for x, y in ((64, 19), (64, 109), (19, 64), (109, 64)):
            star(draw, x, y, 7, 3, jade, 6)
    return image


def rug():
    image = noisy((86, 103, 99), 13)
    draw = ImageDraw.Draw(image)
    for margin, color in [(0, (62, 92, 83)), (3, (161, 144, 126)), (5, (102, 83, 73)),
                          (8, (184, 160, 137)), (11, (73, 100, 91)), (14, (161, 142, 122))]:
        draw.rectangle((margin, margin, 127 - margin, 127 - margin), outline=color, width=2)
    for x in range(19, 114, 9):
        for y in range(19, 114, 9):
            star(draw, x, y, 2, 1, (132, 139, 118), 4)
    star(draw, 64, 64, 30, 22, (139, 128, 111), 12)
    star(draw, 64, 64, 24, 14, (83, 106, 96), 12)
    star(draw, 64, 64, 13, 6, (184, 158, 133), 8)
    return image


def stone():
    image = noisy((180, 188, 193), 8)
    draw = ImageDraw.Draw(image)
    rng = random.Random(93)
    for _ in range(75):
        x, y = rng.randrange(128), rng.randrange(128)
        length = rng.randrange(6, 43)
        draw.line((x, y, x + length, y + length // 2), fill=rng.choice(
            [(168, 177, 183), (188, 196, 198), (155, 166, 173)]))
    draw.rectangle((0, 0, 127, 127), outline=(122, 135, 142))
    return image


def label(code, title):
    image = Image.new("RGB", (128, 64), (26, 48, 51))
    draw = ImageDraw.Draw(image)
    draw.rectangle((1, 1, 126, 62), outline=(173, 149, 93), width=2)
    draw.text((64, 22), code, anchor="mm", fill=(214, 184, 123), font=ImageFont.load_default(size=17))
    draw.text((64, 44), title, anchor="mm", fill=(232, 227, 205), font=ImageFont.load_default(size=12))
    return image


def woodgrain():
    image = noisy((175, 154, 126), 5)
    draw = ImageDraw.Draw(image)
    rng = random.Random(302)
    for x in range(128):
        shade = 160 + rng.randrange(25)
        wobble = rng.randrange(-2, 3)
        draw.line([(x, 0), (x + wobble, 45), (x - wobble, 84), (x, 127)],
                  fill=(shade, shade - 19, shade - 43))
    return image


def vine_tile(base, border=False):
    image = noisy(base, 4)
    draw = ImageDraw.Draw(image)
    shades = [(141, 167, 162), (71, 116, 113), (168, 136, 82), (198, 185, 143)]
    for dx in range(16, 128, 24):
        for dy in range(14, 128, 21):
            x = dx + (dy // 21 % 2) * 5
            draw.arc((x - 11, dy - 11, x + 11, dy + 11), 15, 320, fill=shades[1])
            draw.arc((x - 7, dy - 7, x + 7, dy + 7), 45, 305, fill=shades[0])
            star(draw, x, dy, 4, 1.8, shades[2 if (dx + dy) % 3 else 3], 6)
    if border:
        for dy in (1, 5, 121, 126):
            draw.line((0, dy, 127, dy), fill=shades[2 if dy in (1, 126) else 0])
    return image


def upholstery():
    image = noisy((95, 62, 52), 7)
    draw = ImageDraw.Draw(image)
    for x in range(9, 128, 17):
        for y in range(9, 128, 16):
            star(draw, x, y, 4, 2, (130, 102, 79), 6)
    return image


def chairback():
    image = noisy(COLORS["chairamber"], 5)
    draw = ImageDraw.Draw(image)
    for x in (38, 63, 88):
        draw.rounded_rectangle((x - 5, 43, x + 5, 72), radius=4, fill=(76, 62, 39))
    return image


def visitor_scale():
    image = Image.new("RGB", (192, 192), (22, 43, 48))
    draw = ImageDraw.Draw(image)
    ink, guide = (235, 231, 207), (202, 176, 115)
    draw.rectangle((2, 2, 189, 189), outline=guide, width=2)
    draw.rectangle((46, 28, 110, 172), fill=(40, 77, 78), outline=ink, width=2)
    draw.line((28, 28, 28, 172), fill=guide, width=2)
    for y in range(28, 173, 24):
        draw.line((21, y, 35, y), fill=guide, width=2)
    draw.line((46, 179, 110, 179), fill=guide, width=2)
    font = ImageFont.load_default(size=13)
    for (x, y), line in [((119, 43), "STANDING"), ((119, 68), "72 HIGH"),
                         ((119, 88), "32 WIDE"), ((119, 115), "GAME"),
                         ((119, 133), "UNITS")]:
        draw.text((x, y), line, font=font, fill=ink)
    return image


def book_spines():
    image = Image.new("RGB", (192, 64), (47, 33, 23))
    draw = ImageDraw.Draw(image)
    rng = random.Random(160)
    x = 1
    while x < 190:
        width = rng.randint(4, 12)
        top = rng.randint(7, 31)
        color = rng.choice([(111, 58, 46), (127, 108, 62), (46, 83, 87),
                            (105, 121, 105), (164, 141, 103), (64, 57, 91)])
        draw.rectangle((x, top, min(190,x+width-1), 61), fill=color)
        for y in (top+3,top+8,55):
            draw.line((x,y,min(190,x+width-1),y),fill=(191,162,100))
        x += width + 1
    return image


def red_rug():
    image = rug().convert("RGB")
    pixels = []
    for r, g, b in image.getdata():
        if g >= r - 9:
            pixels.append((min(205,r+62), max(25,g-42), max(34,b-40)))
        else:
            pixels.append((r, g, b))
    image.putdata(pixels)
    return image


def ceramic(base, size, joint):
    image = noisy(base, 8)
    draw = ImageDraw.Draw(image)
    for i in range(0,128,size):
        draw.line((i,0,i,128), fill=joint)
        draw.line((0,i,128,i), fill=joint)
    return image


def corridor_cladding():
    image = noisy((203, 195, 176), 4, size=128)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 93, 127, 127), fill=(123, 123, 116))
    draw.rectangle((0, 92, 127, 97), fill=(95, 98, 91))
    for x in (0, 32, 63, 95, 127):
        draw.line((x, 98, x, 127), fill=(102, 105, 99))
    rng = random.Random(196)
    for _ in range(32):
        x,y = rng.randrange(128),rng.randrange(99,125)
        dx = rng.randrange(4,17)
        draw.line((x,y,x+dx,y+dx*.22),fill=rng.choice(((117,118,110),(145,143,131),(132,132,124))))
    return image


def make_materials(stations):
    images = {name: noisy(color, 3) for name, color in COLORS.items()}
    images.update(brick=masonry((182, 162, 113), 8, 2),
                  oldbrick=masonry((129, 111, 84), 16, 2), stone=stone(), carpet=rug(),
                  floral=tile((28, 49, 56), "floral"), capital=tile((32, 63, 65), "cap"),
                  mosaic=vine_tile((39, 68, 72)), band=vine_tile((16, 27, 34), border=True),
                  niche=vine_tile((27, 47, 57)), upholstery=upholstery(),
                  wood=woodgrain(), chairback=chairback())
    images.update(redcarpet=red_rug(), books=book_spines(), softmarble=stone(),
                  kitchentile=ceramic((185,172,147), 32, (134,116,97)),
                  wornfloor=ceramic((119,111,101), 24, (90,82,73)),
                  blackmosaic=ceramic((45,46,49), 8, (85,87,90)))
    images["corridorwall"] = corridor_cladding()
    images["player_scale"] = visitor_scale()
    images["return"] = label("EXIT", "GALLERY")
    for station in stations:
        images[station["id"].lower()] = label(station["id"], station["label"])
    return images


def write_wad(path: Path, images):
    data = bytearray(b"\0" * 12)
    entries = []
    for name, image in sorted(images.items()):
        image = image.quantize(colors=256, dither=Image.Dither.NONE)
        size = image.size
        offsets = [40]
        payload = bytearray()
        for level in range(4):
            mip = image.resize((size[0] >> level, size[1] >> level), Image.Resampling.NEAREST)
            payload.extend(mip.tobytes())
            offsets.append(40 + len(payload))
        palette = bytes(image.getpalette())
        payload.extend(struct.pack("<H", 256) + palette.ljust(768, b"\0") + b"\0\0")
        lump = struct.pack("<16s6I", name.encode(), *size, *offsets[:4]) + payload
        entries.append(struct.pack("<III4B16s", len(data), len(lump), len(lump), 67, 0, 0, 0, name.encode()))
        data.extend(lump)
    struct.pack_into("<4sII", data, 0, b"WAD3", len(entries), len(data))
    path.write_bytes(data + b"".join(entries))
