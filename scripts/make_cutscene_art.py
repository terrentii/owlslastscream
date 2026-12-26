"""Рисует декорации пролога: resources/cutscene/. Всё в родном пикселе холста.

Собирается в двойном размере и уменьшается вдвое; Луна и Земля делаются из снимков NASA.

Запуск из корня проекта: .venv/bin/python -m scripts.make_cutscene_art
"""
import math
import random

from PIL import Image, ImageDraw

from scripts.make_title_art import (EARTH, H, OY, W, aurora, disk, forest, glow, halve, mix, moon,
                                    moon_disk, ridge, sky, spruce)

OUT = "resources/cutscene/"
EARTH_SIZES = range(40, 161, 4)


def space():
    w, h = W // 2, H // 2
    img = Image.new("RGBA", (w, h), (4, 6, 16, 255))
    for x, y, r, color in [(130, 85, 75, (50, 40, 110)), (450, 150, 95, (20, 70, 100)),
                           (320, 40, 60, (90, 40, 90))]:
        glow(img, (x, y), r, color, 70)
    rnd = random.Random(11)
    for _ in range(420):
        x, y, b = rnd.randrange(w), rnd.randrange(h), rnd.randint(60, 230)
        img.putpixel((x, y), (b, b, min(255, b + 25), 255))
    for _ in range(14):  # яркие звёзды крестиком
        x, y = rnd.randrange(1, w - 1), rnd.randrange(1, h - 1)
        for dx, dy, b in [(0, 0, 255), (1, 0, 140), (-1, 0, 140), (0, 1, 140), (0, -1, 140)]:
            img.putpixel((x + dx, y + dy), (b, b, 255, 255))
    img.convert("RGB").save(OUT + "space.png")


def moon_ball():
    moon_disk(88).save(OUT + "moon.png")


def earth_balls():
    """Земля растёт без растяжения картинки: каждый размер нарисован отдельно."""
    for d in EARTH_SIZES:
        pad = max(3, d // 14)
        img = Image.new("RGBA", (d + pad * 2, d + pad * 2))
        draw = ImageDraw.Draw(img)
        for i in range(pad, 0, -1):  # атмосфера
            draw.ellipse([pad - i, pad - i, pad + d - 1 + i, pad + d - 1 + i],
                         fill=(90, 160, 240, int(150 * (1 - i / (pad + 1)))))
        img.alpha_composite(disk("earth", d, EARTH), (pad, pad))
        img.save(f"{OUT}earth_{d}.png")


def clouds():
    for n in range(3):
        rnd = random.Random(30 + n)
        img = Image.new("RGBA", (360, 120))
        d = ImageDraw.Draw(img)
        for shade, lift in [((70, 90, 122, 235), 10), ((104, 126, 158, 235), 0),
                            ((140, 160, 190, 235), -8)]:
            for _ in range(22):
                x, r = rnd.randint(50, 310), rnd.randint(12, 30)
                y = 66 + lift + rnd.randint(-10, 10) - int(18 * math.sin((x - 50) / 260 * math.pi))
                d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=shade)
        img.resize((180, 60), Image.Resampling.NEAREST).save(f"{OUT}cloud{n}.png")


def night_forest():
    img = sky()
    aurora(img)
    ridge(img, OY + 236, 28, (24, 42, 66), 41)
    forest(img, OY + 280, 13, 34, 0.62, 42)
    forest(img, OY + 306, 17, 50, 0.4, 43)
    forest(img, OY + 340, 26, 68, 0.2, 44)
    ImageDraw.Draw(img).rectangle([0, OY + 334, W, H], fill=(16, 30, 48))
    forest(img, OY + 372, 40, 74, 0.1, 45)
    img = halve(img)
    moon(img, 250, 98, 24)
    img.convert("RGB").save(OUT + "night.png")


def tower():
    """Обычная красно-белая мачта."""
    w, h = 35, 140
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    top, mid = 14, w // 2
    half = lambda y: 3 + (y - top) * 13 // (h - top)
    for y in range(top, h - 10, 10):
        a, b = half(y), half(min(h - 1, y + 10))
        d.line([(mid - a, y), (mid + b, y + 10)], fill=(255, 255, 255))
        d.line([(mid + a, y), (mid - b, y + 10)], fill=(255, 255, 255))
        d.line([(mid - a, y), (mid + a, y)], fill=(255, 255, 255))
    for side in (-1, 1):
        d.line([(mid + side * half(top), top), (mid + side * half(h), h - 1)], fill=(255, 255, 255), width=2)
    d.line([(mid, 2), (mid, top)], fill=(255, 255, 255))
    for y in (26, 40):  # тарелки антенн
        d.ellipse([mid + half(y), y - 3, mid + half(y) + 4, y + 3], fill=(255, 255, 255))
    px = img.load()
    for y in range(h):  # полосы: красная, белая, ...; слева тень
        for x in range(w):
            if px[x, y][3]:
                color = (184, 50, 54) if (y // 18) % 2 == 0 else (214, 220, 232)
                px[x, y] = (*mix(color, (26, 36, 66), 0.38 if x < mid else 0.08), 255)
    img.save(OUT + "tower.png")


def clearing():
    img = sky()
    aurora(img)
    ridge(img, OY + 220, 24, (24, 42, 66), 51)
    forest(img, OY + 250, 13, 40, 0.6, 52)
    forest(img, OY + 270, 20, 62, 0.35, 53)
    d = ImageDraw.Draw(img)
    for x in range(W):
        top = OY + 266 + int(5 * math.sin(x * 0.02) + 3 * math.sin(x * 0.05))
        for y in range(top, H):
            d.point((x, y), fill=mix((104, 134, 168), (44, 62, 96), (y - top) / 100))
    rnd = random.Random(6)
    for _ in range(600):
        x, y = rnd.randrange(W), rnd.randrange(OY + 276, H)
        d.line([(x, y), (x + rnd.randint(1, 3), y)], fill=(150, 178, 208))
    for x, height in [(70, 190), (190, 140), (290, 110), (980, 120), (1090, 200), (1200, 150)]:
        s = spruce(1 + x % 3, height, 0.08)
        img.alpha_composite(s, (x - s.width // 2, H - 6 - s.height))
    img = halve(img)
    moon(img, 420, 95, 20)
    img.convert("RGB").save(OUT + "clearing.png")


if __name__ == "__main__":
    space()
    moon_ball()
    earth_balls()
    clouds()
    night_forest()
    tower()
    tree = spruce(2, 210, 0.04)
    small = halve(tree)
    small.putalpha(tree.getchannel("A").resize(small.size, Image.Resampling.NEAREST))
    small.save(OUT + "spruce.png")
    clearing()
