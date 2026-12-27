"""Ёлки, снег и дорожный знак для поляны, всё в пикселях холста.

Ночи и теней в картинках нет: их накладывает `src/light.py`.
Запуск из корня проекта: .venv/bin/python -m scripts.make_forest_art
"""
import random

from PIL import Image, ImageDraw, ImageFont

from src.pixel import scale3x

OUT = "resources/pixel/"
HEIGHTS = (44, 54, 80, 100, 116, 132)  # низкие для южной кромки, высокие для чащи
SNOW = (226, 231, 242)
TILE = 512


def spruce(n, height):
    """Нарисованная ёлка нужной высоты: тот же рисунок и приём, что в прологе."""
    s = Image.open(f"resources/background/outer_space/spruce_{n}.png").convert("RGBA")
    s = s.resize((70, 70), Image.Resampling.NEAREST)
    s = s.crop(s.getbbox())
    if height > 90:  # крупные перерисовываются, а не растягиваются
        s = scale3x(s)
    s = s.resize((round(s.width * height / s.height), height), Image.Resampling.NEAREST)
    s.putalpha(s.getchannel("A").point(lambda a: 255 if a > 128 else 0))
    return s


def snow():
    """Бесшовный тайл: пятна двух оттенков, крупинки и редкие сугробы."""
    rnd = random.Random(11)
    img = Image.new("RGB", (TILE, TILE), SNOW)
    d = ImageDraw.Draw(img)

    def ellipse(x, y, w, h, color):
        for dx in (-TILE, 0, TILE):  # продолжается на соседнем тайле
            for dy in (-TILE, 0, TILE):
                d.ellipse([x + dx - w, y + dy - h, x + dx + w, y + dy + h], fill=color)

    for _ in range(46):  # мягкие пятна наста
        x, y, w = rnd.randrange(TILE), rnd.randrange(TILE), rnd.randint(14, 44)
        color = rnd.choice([(220, 226, 239), (232, 236, 246)])
        for _ in range(3):
            ellipse(x + rnd.randint(-w, w), y + rnd.randint(-6, 6), w, w // 3, color)
    for _ in range(13):  # сугробы: тень снизу, свет на гребне
        x, y, w = rnd.randrange(TILE), rnd.randrange(TILE), rnd.randint(12, 26)
        ellipse(x + 2, y + 3, w, w // 3, (176, 187, 215))
        ellipse(x, y, w, w // 3, (232, 237, 248))
        ellipse(x - 2, y - 2, w * 2 // 3, w // 5, (255, 255, 255))
    for _ in range(900):
        x, y = rnd.randrange(TILE - 1), rnd.randrange(TILE)
        d.point((x, y), fill=rnd.choice([(248, 250, 255), (206, 214, 233)]))
    img.save(OUT + "snow.png")


def sign():
    """Знак у выхода в город."""
    img = Image.new("RGBA", (44, 52))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 18, 23, 51], fill=(26, 34, 30))
    d.rectangle([0, 0, 43, 19], fill=(26, 34, 30))
    d.rectangle([1, 1, 42, 18], fill=(232, 238, 248))
    d.rectangle([3, 3, 40, 16], fill=(20, 104, 214))
    d.fontmode = "1"
    d.text((22, 10), "КОЛА", font=ImageFont.truetype("resources/fonts/Tiny5-Regular.ttf", 10),
           fill=(240, 244, 252), anchor="mm")
    img.save(OUT + "sign.png")


if __name__ == "__main__":
    for n in (1, 2, 3):
        for height in HEIGHTS:
            spruce(n, height).save(f"{OUT}trees/spruce_{n}_{height}.png")
    snow()
    sign()
