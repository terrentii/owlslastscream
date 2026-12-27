"""Кола: дома, фонарь, снеговик, ребёнок, лёд и дорога — «от руки», как предметы в лагерях.

Свет окон и фонаря тёплый: это людской свет. Ночь и тени накладывает `src/light.py`.
Запуск из корня проекта: .venv/bin/python -m scripts.make_city_art
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

from scripts.make_camp_art import INK, Pen, Scaled

OUT = "resources/city/"
GLOW = (255, 252, 150)     # этот цвет шейдер не затемняет: горящее окно
GLASS = (44, 58, 92)
SNOW = (228, 234, 248)
SNOW_SHADE = (176, 188, 220)
FRAME = (214, 204, 188)


BIG = 1.35  # этаж — около 1,6 роста пришельца, дверь — метра два


def big(width, height, k=BIG):
    pen = Pen(width, height)
    if k != 1:
        pen.img = Image.new("RGBA", (round(width * k), round(height * k)))
        pen.draw = Scaled(ImageDraw.Draw(pen.img), k)
    return pen


def save(image, name):
    image.save(f"{OUT}{name}.png")


def hand(image, amp=2.2, wave=34, seed=1):
    """Как от руки: всё плывёт по плавным волнам — прямых линий не остаётся,
    а контур снаружи местами жирнее."""
    rng = random.Random(seed)
    pad = math.ceil(amp) + 2
    source = Image.new("RGBA", (image.width + 2 * pad, image.height + 2 * pad))
    source.paste(image, (pad, pad))
    waves = [(rng.uniform(0, math.tau), rng.uniform(0.7, 1.3), rng.uniform(0, math.tau)) for _ in range(4)]

    def noise(x, y, n):
        (p1, k1, q1), (p2, k2, q2) = waves[n], waves[n + 2]
        return (math.sin(y * k1 * math.tau / wave + p1) + 0.6 * math.sin(x * k2 * math.tau / wave * 1.7 + p2)
                + 0.3 * math.sin((x + y) * math.tau / wave * 2.3 + q1 + q2)) / 1.6

    out = Image.new("RGBA", source.size)
    src, dst = source.load(), out.load()
    for y in range(source.height):
        for x in range(source.width):
            sx, sy = round(x + amp * noise(x, y, 0)), round(y + amp * noise(y, x, 1))
            if 0 <= sx < source.width and 0 <= sy < source.height:
                dst[x, y] = src[sx, sy]
    solid = out.copy().load()
    for y in range(1, out.height - 1):
        for x in range(1, out.width - 1):
            if not solid[x, y][3] and math.sin(x / 5.3 + waves[0][0]) + math.sin(y / 4.1) > -0.3 and any(
                    solid[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                dst[x, y] = INK if len(INK) == 4 else (*INK, 255)
    return out.crop(out.getbbox())


def lump(pen, cx, cy, rx, ry, fill, seed, rough=0.14):
    """Комок: не круг, а что вышло."""
    rng = random.Random(seed)
    points = []
    for n in range(14):
        k = 1 + rng.uniform(-rough, rough)
        a = n / 14 * math.tau
        points.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
    pen.shape(points, fill, 0.6)


def window(pen, x, y, w=16, h=18, lit=False, slope=0.0):
    """Окно с наличником, переплётом и снегом на подоконнике; slope — наклон боковой стены."""
    def at(px, py):
        return px, py - round((px - x) * slope)

    def box(left, top, right, bottom):
        return [at(left, top), at(right, top), at(right, bottom), at(left, bottom)]

    pen.draw.polygon(box(x - 2, y - 2, x + w + 2, y + h + 2), fill=(*FRAME, 255), outline=INK)
    pen.draw.polygon(box(x, y, x + w, y + h), fill=(*(GLOW if lit else GLASS), 255), outline=INK)
    bar = (150, 108, 66, 255) if lit else (24, 30, 52, 255)
    pen.draw.line([at(x + w // 2, y + 1), at(x + w // 2, y + h - 1)], fill=bar)
    pen.draw.line([at(x + 1, y + h // 3), at(x + w - 1, y + h // 3)], fill=bar)
    if not lit:
        pen.draw.line([at(x + 2, y + h - 3), at(x + 5, y + h // 2 + 1)], fill=(92, 112, 156, 255))
    pen.draw.line([at(x - 3, y + h + 3), at(x + w + 3, y + h + 3)], fill=(*SNOW, 255), width=2)


def house(name, wall, side, trim, roof, lit=(), garland=False, seed=1):
    """Деревенский дом: бревенчатый фасад с фронтоном, бок и заснеженный скат уходят вправо."""
    rng = random.Random(seed)
    w, h, d, peak = 88, 56, 40, 38
    rise = round(d * 0.6)
    pen = big(w + d + 14, h + peak + rise + 12)
    x, base = 7, h + peak + rise + 9
    top, mid = base - h, x + w // 2
    pen.shape([(x + w, base), (x + w + d, base - rise), (x + w + d, top - rise), (x + w, top)], side)
    pen.shape([(x, base), (x + w, base), (x + w, top), (mid, top - peak), (x, top)], wall)
    for y in range(base - 8, top - 2, -8):  # венцы
        pen.line([(x + 1, y), (x + w - 1, y)], side)
        pen.line([(x + w + 1, y), (x + w + d - 1, y - rise)], trim)
        for end in (x - 1, x + w - 1):
            pen.oval([end - 2, y - 3, end + 3, y + 3], trim)
    for y in range(top - 10, top - peak + 8, -8):
        half = (w / 2) * (y - (top - peak)) / peak
        pen.line([(mid - half + 3, y), (mid + half - 3, y)], side)

    # скаты: правый виден целиком, под снегом; по фронтону — доски и снежная кромка
    ridge = (mid, top - peak - 3)
    eave = (x + w + 6, top + 3)
    pen.shape([ridge, (ridge[0] + d, ridge[1] - rise), (eave[0] + d, eave[1] - rise), eave], roof)
    pen.shape([(ridge[0] + 2, ridge[1] + 1), (ridge[0] + d, ridge[1] - rise + 1),
               (eave[0] + d - 4, eave[1] - rise - 6), (eave[0] - 5, eave[1] - 5)], SNOW, 1.4)
    for edge in ([ridge, (x - 6, top + 3)], [ridge, eave]):
        pen.line(edge, INK, 6, 0.3)
        pen.line(edge, SNOW, 3, 0.3)
    pen.line([(ridge[0], ridge[1]), (ridge[0] + d, ridge[1] - rise)], SNOW, 4, 0.8)
    for n in range(5):  # сосульки
        ix = x + w + 8 + n * 7 + rng.randint(-1, 1)
        iy = top + 2 - round((ix - x - w - 6) * 0.6)
        pen.draw.line([(ix, iy), (ix, iy + rng.randint(3, 7))], fill=(200, 222, 255, 255))

    cx, cy = mid + d // 2 + 14, top - peak // 2 - rise // 2
    pen.box(cx, cy, 9, 18, 6, ((150, 76, 62), (108, 52, 48), (172, 96, 76)))
    pen.oval([cx - 1, cy - 25, cx + 14, cy - 18], SNOW)

    door = x + w // 2 - 11
    pen.shape([(door - 2, base), (door - 2, base - 44), (door + 22, base - 44), (door + 22, base)], FRAME, 0.3)
    pen.shape([(door, base), (door, base - 42), (door + 20, base - 42), (door + 20, base)], trim, 0.3)
    pen.line([(door + 10, base - 40), (door + 10, base - 2)], side)
    pen.draw.point((door + 16, base - 20), fill=(*GLOW, 255))
    pen.shape([(door - 7, base - 46), (door + 27, base - 46), (door + 23, base - 52), (door - 3, base - 52)], SNOW, 0.8)
    pen.line([(door - 4, base + 1), (door + 24, base + 1)], SNOW_SHADE, 3)

    window(pen, x + 8, base - 40, lit=0 in lit)
    window(pen, x + w - 24, base - 40, lit=1 in lit)
    window(pen, mid - 7, top - 22, 14, 14, lit=2 in lit)
    sx = x + w + 13
    window(pen, sx, base - 40 - round((sx - x - w) * 0.6), 13, 18, lit=3 in lit, slope=rise / d)
    if garland:
        colors = [(255, 90, 80), GLOW, (110, 240, 170), (120, 170, 255)]
        for n, gx in enumerate(range(x + 2, x + w, 6)):
            gy = top + 3 + round(3 * abs((n % 4) - 1.5))
            pen.draw.line([(gx, gy - 1), (gx + 6, gy)], fill=INK)
            pen.draw.rectangle([gx, gy, gx + 1, gy + 1], fill=(*colors[n % 4], 255))
    pen.line([(x - 4, base + 1), (x + w + 2, base + 1), (x + w + d + 2, base - rise + 2)], SNOW, 3, 1.5)
    walls(name, pen, x, base, w, h, d, peak)
    save(hand(pen.img, 2.0, 36, seed), name)


def block(name, wall, side, lit=(), seed=1):
    """Трёхэтажка: ряды окон, подъезд, плоская крыша в снегу, антенны."""
    rng = random.Random(seed)
    w, h, d = 176, 148, 36
    rise = round(d * 0.6)
    pen = big(w + d + 10, h + rise + 40)
    x, base = 4, h + rise + 37
    top = base - h
    pen.box(x, base, w, h, d, (wall, side, SNOW_SHADE), 0)
    pen.line([(x - 2, top), (x + w + 1, top), (x + w + d + 2, top - rise)], SNOW, 6, 1.0)
    for y in (base - 52, base - 100):
        pen.line([(x + 1, y), (x + w - 1, y)], side)
        pen.line([(x + w + 1, y), (x + w + d - 1, y - rise)], INK)
    number = 0
    for floor in range(3):
        for column in range(4):
            if floor == 0 and column == 2:
                continue
            wx = x + 14 + column * 42
            window(pen, wx, base - 42 - floor * 48, 20, 24, lit=number in lit)
            number += 1
        sx = x + w + 10
        window(pen, sx, base - 42 - floor * 48 - round((sx - x - w) * 0.6), 13, 22, slope=rise / d)
    door = x + 14 + 2 * 42 - 2
    pen.shape([(door, base), (door, base - 44), (door + 26, base - 44), (door + 26, base)], (58, 46, 52), 0.3)
    pen.line([(door + 13, base - 42), (door + 13, base - 1)], (32, 26, 34))
    pen.shape([(door - 8, base - 46), (door + 34, base - 46), (door + 28, base - 54), (door - 2, base - 54)], SNOW, 0.8)
    for ax in (x + 34, x + w - 30):
        ay = top - 8
        pen.line([(ax, ay), (ax, ay - 24)], (60, 60, 80))
        for k in (0, 6, 12):
            pen.line([(ax - 8 + k // 3, ay - 22 + k), (ax + 8 - k // 3, ay - 22 + k)], (60, 60, 80))
    for _ in range(26):  # выбоины штукатурки
        px, py = rng.randrange(x + 4, x + w - 4), rng.randrange(top + 10, base - 4)
        if pen.img.getpixel((round(px * BIG), round(py * BIG)))[:3] == wall:
            pen.draw.line([(px, py), (px + rng.randint(1, 3), py)], fill=(*side, 255))
    pen.line([(x - 2, base + 1), (x + w, base + 1), (x + w + d, base - rise + 2)], SNOW, 3, 1.5)
    walls(name, pen, x, base, w, h, d)
    save(hand(pen.img, 1.8, 46, seed), name)


def shop():
    """Магазин «Жакеты», как у автора: вывеска, две витрины с костюмами и дверь."""
    w, h, d = 150, 74, 30
    rise = round(d * 0.6)
    pen = big(w + d + 10, h + rise + 16)
    x, base = 4, h + rise + 13
    top = base - h
    pen.box(x, base, w, h, d, ((112, 112, 128), (78, 78, 98), (60, 60, 78)), 0)
    pen.line([(x - 2, top - 1), (x + w + 1, top - 1), (x + w + d + 2, top - rise)], SNOW, 7, 1.0)
    for left in (x + 8, x + w - 56):
        pen.shape([(left, base - 8), (left, base - 46), (left + 48, base - 46), (left + 48, base - 8)], (150, 80, 52), 0.3)
        for body in (left + 12, left + 32):  # манекены в костюмах
            pen.shape([(body - 8, base - 9), (body - 6, base - 30), (body + 6, base - 30), (body + 8, base - 9)], (26, 24, 36), 0.3)
            pen.shape([(body - 2, base - 30), (body + 2, base - 30), (body, base - 20)], (232, 232, 240), 0)
            pen.draw.line([(body, base - 28), (body, base - 23)], fill=(220, 60, 70, 255))
            pen.oval([body - 4, base - 40, body + 4, base - 31], (214, 190, 170))
        pen.line([(left + 3, base - 42), (left + 14, base - 30)], (255, 214, 160))
        pen.line([(left - 2, base - 6), (left + 50, base - 6)], SNOW, 3)
    door = x + w // 2 - 13
    pen.shape([(door, base), (door, base - 46), (door + 26, base - 46), (door + 26, base)], (122, 132, 84), 0.3)
    pen.draw.point((door + 21, base - 22), fill=(*GLOW, 255))
    pen.draw.fontmode = "1"
    font = ImageFont.truetype("resources/fonts/Tiny5-Regular.ttf", 16)
    pen.draw.rectangle([x + 40, top + 6, x + 110, top + 24], fill=(34, 30, 46, 255), outline=INK)
    pen.draw.text((x + 75, top + 15), "ЖАКЕТЫ", font=font, fill=(255, 76, 176, 255), anchor="mm")
    walls("shop", pen, x, base, w, h, d)
    save(hand(pen.img, 2.0, 38, 9), "shop")


def grocery():
    """Обычный продуктовый: вывеска, полосатый навес, в витринах банки, хлеб и яблоки."""
    w, h, d = 150, 76, 30
    rise = round(d * 0.6)
    pen = big(w + d + 10, h + rise + 16)
    x, base = 4, h + rise + 13
    top = base - h
    pen.box(x, base, w, h, d, ((206, 188, 150), (158, 140, 112), (112, 96, 84)), 0)
    pen.line([(x - 2, top - 1), (x + w + 1, top - 1), (x + w + d + 2, top - rise)], SNOW, 7, 1.0)
    for left in (x + 8, x + w - 56):
        pen.shape([(left, base - 8), (left, base - 44), (left + 48, base - 44), (left + 48, base - 8)], GLOW, 0.3)
        for shelf in (base - 30, base - 13):
            pen.line([(left + 2, shelf), (left + 46, shelf)], (150, 108, 66), 2, 0.3)
            for n in range(5):
                color = ((200, 70, 60), (90, 140, 90), (196, 132, 66), (80, 110, 170))[(n + shelf) % 4]
                pen.oval([left + 3 + n * 9, shelf - 9, left + 10 + n * 9, shelf - 1], color)
        for n in range(6):  # навес
            sx = left - 3 + n * 9
            pen.shape([(sx, base - 52), (sx + 9, base - 52), (sx + 10, base - 45), (sx - 1, base - 45)],
                      (196, 70, 66) if n % 2 else SNOW, 0.6)
    door = x + w // 2 - 13
    pen.shape([(door, base), (door, base - 46), (door + 26, base - 46), (door + 26, base)], (96, 74, 66), 0.3)
    pen.shape([(door + 4, base - 24), (door + 4, base - 42), (door + 22, base - 42), (door + 22, base - 24)], GLOW, 0.3)
    pen.draw.fontmode = "1"
    font = ImageFont.truetype("resources/fonts/Tiny5-Regular.ttf", 16)
    pen.draw.rectangle([x + 32, top + 4, x + 118, top + 21], fill=(52, 96, 70, 255), outline=INK)
    pen.draw.text((x + 75, top + 13), "ПРОДУКТЫ", font=font, fill=(244, 236, 214, 255), anchor="mm")
    walls("grocery", pen, x, base, w, h, d)
    save(hand(pen.img, 2.0, 38, 11), "grocery")


def school():
    """Наша типовая школа: три этажа, жёлтые стены с белыми пилястрами, крыльцо с козырьком."""
    w, h, d = 260, 132, 36
    rise = round(d * 0.6)
    wall, side, white = (214, 176, 104), (168, 134, 86), (232, 228, 220)
    pen = big(w + d + 10, h + rise + 24)
    x, base = 4, h + rise + 21
    top = base - h
    pen.box(x, base, w, h, d, (wall, side, SNOW_SHADE), 0)
    pen.shape([(x, base), (x + w, base), (x + w, base - 10), (x, base - 10)], (128, 112, 108), 0.4)  # цоколь
    for px in (2, 62, 196, 253):  # пилястры
        pen.shape([(x + px, base - 10), (x + px + 5, base - 10), (x + px + 5, top), (x + px, top)], white, 0.4)
    for y in (base - 47, base - 89):
        pen.line([(x + 1, y), (x + w - 1, y)], white, 2)
    pen.shape([(x - 2, top + 5), (x + w, top + 5), (x + w, top), (x - 2, top)], white, 0.4)  # карниз
    pen.line([(x - 2, top - 1), (x + w + 1, top - 1), (x + w + d + 2, top - rise)], SNOW, 6, 1.0)
    for floor in range(3):
        y = base - 40 - floor * 42
        for column, wx in enumerate((14, 36, 72, 94, 150, 172, 206, 228)):
            if floor == 0 and wx in (94, 150):
                continue
            window(pen, x + wx, y, 18, 28, lit=(floor, column) in ((1, 2), (1, 3), (2, 6), (0, 0)))
        sx = x + w + 10
        window(pen, sx, y - round((sx - x - w) * 0.6), 13, 26, slope=rise / d)
    mid = x + w // 2
    window(pen, mid - 9, base - 82, 18, 28)
    window(pen, mid - 9, base - 124, 18, 28, lit=True)
    pen.shape([(mid - 24, base), (mid - 24, base - 40), (mid + 24, base - 40), (mid + 24, base)], (92, 62, 58), 0.3)
    for dx in (-8, 8):
        pen.line([(mid + dx, base - 38), (mid + dx, base - 1)], (52, 36, 40))
    for px in (-34, 29):  # столбы крыльца
        pen.shape([(mid + px, base), (mid + px + 5, base), (mid + px + 5, base - 42), (mid + px, base - 42)], white, 0.3)
    pen.shape([(mid - 52, base - 41), (mid + 52, base - 41), (mid + 52, base - 56), (mid - 52, base - 56)], white, 0.5)
    pen.line([(mid - 52, base - 57), (mid + 52, base - 57)], SNOW, 4, 0.8)
    pen.draw.fontmode = "1"
    font = ImageFont.truetype("resources/fonts/Tiny5-Regular.ttf", 16)
    pen.draw.text((mid, base - 48), "ШКОЛА № 1", font=font, fill=(52, 58, 110, 255), anchor="mm")
    pen.line([(x - 2, base + 1), (x + w, base + 1), (x + w + d, base - rise + 2)], SNOW, 3, 1.5)
    walls("school", pen, x, base, w, h, d)
    save(hand(pen.img, 1.8, 46, 13), "school")


def walls(name, pen, x, base, w, h, d, peak=0):
    """Стены для вида с дрона — вырезаны из самого рисунка: фасад как есть, боковая без перспективы."""
    os.makedirs(f"{OUT}3d", exist_ok=True)

    def px(value):
        return round(value * BIG)

    mask = Image.new("L", pen.img.size)
    outline = [(x - 1, base + 1), (x - 1, base - h)] + ([(x + w / 2, base - h - peak - 3)] if peak else []) \
        + [(x + w + 1, base - h), (x + w + 1, base + 1)]
    ImageDraw.Draw(mask).polygon([(px(a), px(b)) for a, b in outline], fill=255)
    front = Image.new("RGBA", pen.img.size)
    front.paste(pen.img, (0, 0), mask)
    # неровность есть, но слабее, чем на земле
    save(hand(front.crop(mask.getbbox()), 0.9, 44, 3), f"3d/{name}_front")

    rise = round(d * 0.6)
    side = Image.new("RGBA", (px(d), px(h)), (*INK[:3], 255))
    for column in range(side.width):
        lift = column * rise / d  # боковая стена на рисунке уходит вверх: выпрямляем по столбцам
        strip = pen.img.crop((px(x + w) + column, px(base - h) - round(lift), px(x + w) + column + 1,
                              px(base) - round(lift)))
        side.paste(strip, (column, 0), strip)
    save(hand(side, 0.9, 40, 4), f"3d/{name}_side")


def bench():
    pen = Pen(46, 30)
    wood, dark = (150, 108, 76), (96, 68, 56)
    for leg in (6, 36):
        pen.line([(leg, 28), (leg + 1, 17)], (54, 52, 68), 3, 0.4)
        pen.line([(leg + 4, 24), (leg + 4, 5)], (54, 52, 68), 2, 0.4)
    for y in (4, 10):  # спинка
        pen.shape([(3, y), (43, y - 1), (43, y + 4), (3, y + 5)], wood, 0.6)
    pen.shape([(2, 17), (41, 16), (44, 21), (4, 22)], wood, 0.6)  # сиденье
    pen.line([(4, 22), (44, 21)], dark, 2, 0.6)
    pen.line([(4, 3), (16, 2), (24, 3)], SNOW, 2, 0.8)
    pen.line([(28, 16), (40, 16)], SNOW, 2, 0.8)
    save(hand(pen.img, 1.0, 30, 5), "bench")


def bank(name, width, height, seed):
    """Сгребённый сугроб: несколько комьев один на другом, синеватый низ."""
    pen, rng = Pen(width + 4, height + 6), random.Random(seed)
    base = height + 3
    for _ in range(max(4, width // 9)):
        cx = rng.uniform(height * 0.6, width - height * 0.6) + 2
        r = rng.uniform(height * 0.35, height * 0.62)
        lump(pen, cx, base - r * 0.7, r * 1.35, r * 0.75, SNOW, rng.randrange(999), 0.18)
    pen.shape([(2, base), (8, base - 5), (width - 6, base - 6), (width + 2, base), (width // 2, base + 2)],
              SNOW_SHADE, 1.2, outline=(140, 154, 190))
    for _ in range(width // 6):
        x, y = rng.randrange(6, width - 4), rng.randrange(base - height // 2, base - 2)
        if pen.img.getpixel((x, y))[:3] == SNOW:
            pen.draw.line([(x, y), (x + 2, y)], fill=(*SNOW_SHADE, 255))
    save(hand(pen.img, 1.0, 23, seed), name)


def swing():
    """Качели: две треноги, перекладина и доска на цепях."""
    pen = Pen(96, 88)
    metal, red = (86, 96, 138), (190, 76, 72)
    for x in (12, 82):
        pen.line([(x - 10, 86), (x, 8), (x + 10, 86)], INK, 5, 0.6)
        pen.line([(x - 10, 86), (x, 8), (x + 10, 86)], metal, 3, 0.6)
    pen.line([(8, 9), (88, 7)], INK, 6, 0.6)
    pen.line([(8, 9), (88, 7)], red, 4, 0.6)
    for x in (34, 60):
        pen.line([(x, 10), (x - 2, 62)], (60, 62, 82), 1, 0.4)
    pen.shape([(27, 60), (65, 61), (64, 67), (28, 66)], (150, 108, 76), 0.5)
    pen.line([(30, 60), (48, 59)], SNOW, 2, 0.8)
    pen.line([(20, 7), (50, 4), (76, 6)], SNOW, 2, 0.8)
    save(hand(pen.img, 1.1, 34, 21), "swing")


def slide():
    """Ледяная горка с деревянными ступеньками."""
    pen = Pen(132, 72)
    wood, dark = (150, 108, 76), (96, 68, 56)
    pen.shape([(34, 70), (36, 28), (62, 28), (64, 70)], wood, 0.6)
    for y in range(36, 70, 9):
        pen.line([(36, y), (62, y)], dark, 2, 0.6)
    for x in (36, 62):
        pen.line([(x, 28), (x, 8)], INK, 4, 0.4)
        pen.line([(x, 28), (x, 8)], dark, 2, 0.4)
    pen.line([(34, 10), (64, 9)], (190, 76, 72), 4, 0.6)
    pen.shape([(60, 28), (78, 34), (100, 58), (130, 66), (130, 72), (94, 70), (70, 46), (60, 38)], (168, 208, 236), 0.9)
    pen.line([(64, 31), (80, 39), (101, 63), (126, 68)], (232, 244, 255), 2, 0.8)
    pen.shape([(2, 72), (12, 56), (30, 62), (36, 72)], SNOW, 1.2)
    save(hand(pen.img, 1.1, 36, 23), "slide")


def fort():
    """Снежная крепость: стена из комьев с бойницей и флажком."""
    pen, rng = Pen(120, 52), random.Random(31)
    for row, y in enumerate((40, 28)):
        for x in range(12 + row * 7, 108 - row * 5, 17):
            lump(pen, x, y + rng.uniform(-2, 2), 10, 8, SNOW, rng.randrange(999), 0.14)
            pen.line([(x - 6, y + 4), (x + 5, y + 5)], SNOW_SHADE, 1, 0.8)
    for x in (20, 54, 92):
        lump(pen, x, 18, 7, 6, SNOW, x, 0.16)
    pen.line([(96, 16), (98, 1)], (92, 62, 46), 2, 0.6)
    pen.shape([(99, 1), (114, 5), (99, 10)], (200, 72, 70), 0.8)
    save(hand(pen.img, 1.1, 25, 31), "fort")


def sled():
    pen = Pen(44, 22)
    pen.line([(4, 18), (34, 19), (40, 14), (36, 9)], INK, 4, 0.5)
    pen.line([(4, 18), (34, 19), (40, 14), (36, 9)], (190, 76, 72), 2, 0.5)
    for x in (10, 26):
        pen.line([(x, 18), (x, 11)], INK, 3, 0.3)
    pen.shape([(5, 9), (31, 8), (33, 13), (7, 14)], (150, 108, 76), 0.5)
    pen.line([(36, 9), (43, 3)], (60, 50, 60), 1, 1.0)
    save(hand(pen.img, 0.8, 19, 33), "sled")


def yard():
    """Натоптанный снег: тропы, площадь, площадка и съезды к дороге — по разметке из src/city.py."""
    from src.city import AREAS, TRAILS, YARD

    left, bottom, right, top = YARD
    size = (right - left) // 3, (top - bottom) // 3
    image = Image.new("RGBA", size)
    draw, rng = ImageDraw.Draw(image), random.Random(17)

    def at(x, y):
        return (x - left) / 3, (top - y) / 3

    def blot(x, y, rx, ry, color):
        draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=color)

    def smooth(points):
        """Кривая через все точки: люди не ходят углами."""
        points = [points[0], *points, points[-1]]
        for p0, p1, p2, p3 in zip(points, points[1:], points[2:], points[3:]):
            steps = max(2, int(math.dist(p1, p2) // 9))
            for n in range(steps):
                t = n / steps
                yield tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                   + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3))

    edge, packed, dirty = (188, 198, 224, 255), (168, 178, 208, 255), (146, 156, 190, 255)
    trails = [([at(*p) for p in smooth(points)], width) for points, width in TRAILS]
    for grow, color in ((5, edge), (0, packed)):  # сначала все кромки, потом середины: стыки сливаются
        for x, y, rx, ry in AREAS:
            cx, cy = at(x, y)
            for n in range(60):
                a = n / 60 * math.tau
                k = 0.86 + 0.14 * math.sin(3 * a + x) * math.sin(5 * a + y)
                blot(cx + rx / 3 * k * math.cos(a) * 0.82, cy + ry / 3 * k * math.sin(a) * 0.82,
                     rx / 14 + grow, ry / 14 + grow, color)
            blot(cx, cy, rx / 3 * 0.8, ry / 3 * 0.8, color)
        for dots, width in trails:
            for x, y in dots:
                r = width / 6 + grow * 0.7 + rng.uniform(-1.4, 1.4)
                blot(x, y, r, r * 0.8, color)

    def footprint(x, y, horizontal):
        if 0 <= x < size[0] - 3 and 0 <= y < size[1] - 3 and image.getpixel((int(x), int(y)))[3]:
            draw.rectangle([x, y, x + (2 if horizontal else 1), y + (1 if horizontal else 2)], fill=dirty)

    for dots, width in trails:
        for n in range(3, len(dots) - 3, 2):
            (ax, ay), (bx, by) = dots[n - 2], dots[n + 2]
            horizontal = abs(bx - ax) > abs(by - ay)
            side = (3 if n % 4 else -3) + rng.uniform(-width / 18, width / 18)
            x, y = dots[n]
            footprint(x + (0 if horizontal else side), y + (side if horizontal else 0), horizontal)
    for x, y, rx, ry in AREAS:  # на площадях топчутся во все стороны
        cx, cy = at(x, y)
        for _ in range(int(rx * ry / 900)):
            a, r = rng.uniform(0, math.tau), math.sqrt(rng.random())
            footprint(cx + rx / 3.4 * r * math.cos(a), cy + ry / 3.4 * r * math.sin(a), rng.random() < 0.5)
    save(image, "yard")


def lamp():
    """Уличный фонарь: чугунный столб и жёлтый фонарь — ничего похожего пришельцы не строят."""
    pen = big(30, 112, 1.2)
    pen.shape([(9, 111), (21, 111), (18, 103), (12, 103)], (54, 52, 68), 0.3)
    pen.shape([(13, 104), (17, 104), (16, 24), (14, 24)], (70, 68, 88), 0.3)
    pen.line([(10, 40), (20, 40)], (54, 52, 68), 2)
    pen.shape([(9, 24), (21, 24), (24, 10), (6, 10)], GLOW, 0.3)
    pen.line([(15, 11), (15, 23)], (150, 108, 66))
    pen.shape([(4, 10), (26, 10), (19, 3), (11, 3)], (54, 52, 68), 0.3)
    pen.line([(9, 4), (15, 1), (21, 4)], SNOW, 3, 0.5)
    pen.line([(8, 25), (22, 25)], INK, 2)
    save(hand(pen.img, 1.2, 40, 6), "lamp")


def child(n):
    """Ребёнок в пуховике сидит в снегу и лепит сугробик; третий кадр — смеётся, вскинув руки."""
    pen = Pen(40, 32)
    coat, dark, trousers, skin, hat = (208, 76, 70), (150, 50, 56), (58, 74, 118), (232, 190, 160), (240, 200, 90)
    pen.shape([(2, 30), (6, 27), (30, 27), (36, 30), (26, 31), (8, 31)], SNOW_SHADE, 0.8, outline=(140, 154, 190))
    pen.shape([(9, 29), (10, 24), (19, 19), (23, 22), (15, 29)], trousers, 0.3)  # согнутые колени
    pen.shape([(17, 20), (23, 22), (22, 29), (18, 29)], trousers, 0.3)
    pen.shape([(17, 28), (23, 27), (24, 31), (17, 31)], (44, 34, 42), 0.2)
    pen.shape([(5, 28), (7, 16), (15, 15), (17, 28)], coat, 0.2)
    pen.line([(7, 18), (15, 17)], hat, 3, 0)
    lump(pen, 12, 9.5, 7.5, 6.5, skin, 2, 0.1)
    pen.shape([(5, 9), (19, 8), (16, 2), (8, 2)], hat, 0.2)
    pen.oval([9, -1, 14, 3], SNOW)
    for eye in (12, 16):
        pen.draw.point((eye, 10), fill=INK)
    pen.draw.line([(13, 13), (16, 13)], fill=(*dark, 255))
    if n == 2:
        pen.draw.point((14, 14), fill=(*dark, 255))
    paw = ((24, 19), (25, 23), (20, 7))[n]
    for shoulder, end in (((9, 18), (paw[0] - 5, paw[1] - 1)), ((13, 19), paw)):
        pen.line([shoulder, end], INK, 5, 0)
        pen.line([shoulder, end], coat, 3, 0)
        pen.oval([end[0] - 2, end[1] - 2, end[0] + 2, end[1] + 2], (244, 244, 248))
    pen.shape([(23, 30), (25, 26), (28, 26), (30, 21), (33, 24), (35, 23), (38, 30)], SNOW, 1.0)  # сугробик
    pen.line([(29, 25), (33, 27)], SNOW_SHADE, 1, 0)
    save(hand(pen.img, 1.0, 17, seed=2), f"child{n}")


def draft(sprite):
    """Черновик ребёнка на холсте 48×40: низом на землю, посередине."""
    canvas = Image.new("RGBA", (48, 40))
    canvas.paste(sprite, ((48 - sprite.width) // 2, 40 - sprite.height))
    return canvas


# цвета из рисунка автора: чёрный контур, снег светлый и в тени, глаз, лицо
ART_SNOW, ART_SNOW_SHADE = (206, 206, 215, 255), (187, 186, 215, 255)
ART_EYE, ART_FACE = (40, 48, 189, 255), (245, 228, 246, 255)


def animate_child(drawing):
    """Три кадра из одного рисунка автора: держит снежок, прихлопывает его, смеётся.

    ponytail: привязано к цветам и раскладке нынешнего рисунка; переделает — кадры 1 и 2 лучше рисовать руками.
    """
    left, top = drawing.getbbox()[:2]
    src = drawing.load()
    ball = [(x, y) for y in range(top, top + 15) for x in range(left + 10, drawing.width)
            if src[x, y] in (ART_SNOW, ART_SNOW_SHADE)]
    head = [(x, y) for y in range(top, top + 7) for x in range(left, left + 12) if src[x, y][3]]

    def frame(ball_dy=0, laugh=False):
        out = drawing.copy()
        px = out.load()
        for point in ball:  # голову не стираем: сдвинутая ложится поверх, без щели у шеи
            px[point] = (0, 0, 0, 0)
        for x, y in head if laugh else []:  # голова запрокидывается на пиксель, глаз зажмурен
            px[x, y - 1] = (0, 0, 0, 255) if src[x, y] == ART_EYE else src[x, y]
        if laugh:
            px[left + 10, top + 5] = (136, 37, 37, 255)
            px[left + 10, top + 4] = ART_FACE
        for x, y in ball:
            px[x, y + ball_dy] = src[x, y]
        face = (58, 56, 96, 255)  # снежок улыбается: зачаток снеговика
        for x, y in ((13, 10), (15, 10), (12, 11), (13, 12), (14, 12), (15, 11)):
            px[left + x, top + y + ball_dy] = face
        whiter = {ART_SNOW: (240, 244, 254, 255), ART_SNOW_SHADE: (212, 220, 244, 255)}
        out.putdata([whiter.get(p, p) for p in out.getdata()])
        return out

    return [frame(), frame(ball_dy=1), frame(ball_dy=-1, laugh=True)]


def drawn_child():
    """Ребёнок, нарисованный автором (hand/child0..2.png, не перезаписывать), заменяет сгенерированного.

    Пока в черновике лежит нетронутая копия — ничего не меняется. child1 и child2 необязательны.
    """
    os.makedirs(f"{OUT}hand", exist_ok=True)
    path = f"{OUT}hand/child0.png"
    template = draft(Image.open(f"{OUT}child0.png").convert("RGBA"))
    if not os.path.exists(path):
        template.save(path)
    first = Image.open(path).convert("RGBA")
    if first.tobytes() == template.tobytes():
        return
    frames = [Image.open(f"{OUT}hand/child{n}.png").convert("RGBA")
              if os.path.exists(f"{OUT}hand/child{n}.png") else None for n in range(3)]
    if frames[1] is None and frames[2] is None:
        frames = animate_child(first)
    frames = [f or first for f in frames]
    boxes = [f.getbbox() for f in frames]  # общая рамка, чтобы кадры не прыгали
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    for n, frame in enumerate(frames):
        save(frame.crop(box), f"child{n}")


def ice():
    """Замёрзшее озеро: берег в снегу, тёмный лёд, трещины и прорубь."""
    pen = Pen(420, 300)
    shore = [(8, 60), (60, 8), (170, 30), (300, 44), (380, 90), (414, 160), (380, 214), (300, 240),
             (270, 294), (180, 290), (150, 220), (80, 170), (20, 110)]
    pen.shape(shore, SNOW_SHADE, 3)
    inner = [(210 + (px - 210) * 0.92, 150 + (py - 150) * 0.9) for px, py in shore]
    pen.shape(inner, (72, 128, 172), 3, outline=(44, 80, 124))
    pen.shape([(110, 80), (250, 90), (320, 160), (260, 220), (190, 180)], (96, 156, 196), 4, outline=(96, 156, 196))
    for path in ([(60, 60), (120, 100), (140, 150), (200, 170)], [(320, 80), (300, 130), (330, 180)],
                 [(230, 250), (220, 210), (250, 180)]):
        pen.line(path, (176, 214, 240), 1, 2)
    pen.oval([246, 112, 276, 128], (22, 34, 60))
    save(pen.img, "ice")


def road():
    """Дорога в две колеи, припорошенная снегом. Кусок стыкуется сам с собой."""
    width, height = 512, 64
    image = Image.new("RGBA", (width, height))
    px, rng = image.load(), random.Random(8)

    def wave(x, a, b):  # целое число волн на ширине куска: стык не виден
        return round(2 * math.sin(math.tau * a * x / width) + math.sin(math.tau * b * x / width))

    for x in range(width):
        for y in range(3 + wave(x, 3, 11), height - 3 + wave(x, 5, 13)):
            px[x, y] = (178, 188, 214, 255)
        for middle in (19 + wave(x, 2, 9), 45 + wave(x, 3, 7)):
            for y in range(middle - 6, middle + 7):
                edge = abs(y - middle) > 4
                tread = (x + 2 * abs(y - middle)) % 9 < 2
                px[x, y] = (146, 154, 184, 255) if edge else (98, 102, 130, 255) if tread else (116, 122, 150, 255)
    for _ in range(1500):  # пороша
        x, y = rng.randrange(width - 2), rng.randrange(5, height - 5)
        if px[x, y][3]:
            for dx in range(rng.choice((1, 1, 2, 3))):
                px[(x + dx) % width, y] = (*SNOW, 255)
    save(image, "road")
    for x in range(360):  # начало дороги: колеи проступают из-под снега понемногу
        for y in range(height):
            if rng.random() > x / 360:
                px[x, y] = (0, 0, 0, 0)
    save(image, "road_start")


def circle():
    """Странный круг из старой карты автора: вырезается из неё как есть, без серого фона."""
    image = Image.open("resources/background/gorod.png").convert("RGBA").crop((28, 218, 142, 334))
    key = image.getpixel((0, 0))
    pixels = [(0, 0, 0, 0) if sum(abs(a - b) for a, b in zip(p, key)) < 40 else p for p in image.getdata()]
    image.putdata(pixels)
    save(image.resize((image.width * 2, image.height * 2), Image.Resampling.NEAREST), "circle")


def main():
    os.makedirs(OUT, exist_ok=True)
    house("house_dark", (118, 70, 66), (84, 48, 52), (72, 40, 44), (96, 58, 66), lit=(3,), seed=2)
    house("house_dark_lit", (118, 70, 66), (84, 48, 52), (72, 40, 44), (96, 58, 66), lit=(0, 3), seed=3)
    house("house_yellow", (196, 154, 80), (152, 114, 66), (124, 90, 56), (120, 84, 70), lit=(1,), seed=4)
    house("house_yellow_dim", (196, 154, 80), (152, 114, 66), (124, 90, 56), (120, 84, 70), seed=5)
    house("house_xmas", (140, 66, 60), (100, 44, 50), (82, 36, 42), (86, 50, 60), lit=(0, 2), garland=True, seed=6)
    house("house_blue", (92, 120, 160), (68, 90, 128), (54, 70, 102), (112, 70, 72), lit=(0, 1), seed=7)
    block("block_olive", (142, 142, 76), (104, 104, 60), lit=(2, 9), seed=1)
    block("block_green", (90, 126, 92), (64, 92, 72), lit=(5,), seed=2)
    block("block_dark", (72, 78, 100), (52, 56, 76), lit=(0, 7), seed=3)
    shop()
    grocery()
    school()
    bench()
    for n, (width, height) in enumerate(((66, 20), (108, 24), (40, 22))):
        bank(f"bank{n}", width, height, 40 + n)
    swing()
    slide()
    fort()
    sled()
    yard()
    lamp()
    for n in range(3):
        child(n)
    drawn_child()
    ice()
    road()
    circle()


if __name__ == "__main__":
    main()
