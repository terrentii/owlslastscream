"""Собирает фоны: resources/UI/title.png (загрузка, меню) и intro.png (вступление).

Запуск из корня проекта: .venv/bin/python -m scripts.make_title_art

Пейзаж собирается в 1280x460, уменьшается вдвое и выводится 1:1 на пиксельный холст игры: по ширине по центру,
низ у нижнего края экрана. Все спрайты вставляются в том же пикселе, без растяжения.
На обычном мониторе видны x 320..960, y 100..460, важное держим там.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

from src.pixel import scale2x, scale3x
from src.ship3d import render

W, H = 1280, 460
OX, OY = 320, 100  # левый верхний угол всегда видимой части


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def sky():
    stops = [(0, (6, 9, 22)), (0.45, (12, 24, 48)), (0.75, (24, 48, 74)), (1, (40, 70, 94))]
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = min(1, max(0, (y - OY) / 359))
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                d.line([(0, y), (W, y)], fill=mix(c0, c1, (t - t0) / (t1 - t0)))
    rnd = random.Random(7)
    for _ in range(1100):
        x, y = rnd.randrange(W), int(rnd.random() ** 1.4 * (OY + 230))
        b = rnd.randint(90, 230)
        x, y = x & ~1, y & ~1  # звезда 2x2 переживает уменьшение
        ImageDraw.Draw(img).rectangle([x, y, x + 1, y + 1], fill=(b, b, min(255, b + 20), 255))
    return img


def aurora(img):
    """Полосы сияния: яркие снизу, тают вверх. Дизеринг вместо плавности."""
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for base, amp, freq, phase, color, strength in [
        (128, 24, 0.011, 0.4, (70, 230, 170), 0.62),
        (100, 30, 0.008, 2.6, (90, 170, 220), 0.38),
    ]:
        for x in range(W):
            u = x - OX
            bottom = OY + base + amp * math.sin(u * freq + phase) + 7 * math.sin(u * freq * 4.3)
            ray = 0.65 + 0.35 * math.sin(u * 0.11 + 3 * math.sin(u * 0.023))
            tall = 56 + 26 * math.sin(u * 0.017 + phase)
            for y in range(int(bottom - tall), int(bottom)):
                if 0 <= y < H:
                    k = max(0, 1 - (bottom - y) / tall) ** 1.7 * ray * strength
                    k = int(k * 12 + bayer[y % 4][x % 4] / 16) / 12
                    r, g, b, _ = img.getpixel((x, y))
                    img.putpixel((x, y), (*mix((r, g, b), color, max(0, min(1, k))), 255))


def glow(img, xy, radius, color, alpha):
    layer = Image.new("RGBA", img.size)
    x, y = xy
    ImageDraw.Draw(layer).ellipse([x - radius, y - radius, x + radius, y + radius], fill=(*color, alpha))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius * 0.6)))


# (цвет на снимке, цвет в игре): палитра задана вручную, чтобы оттенки не уплывали
EARTH = [((15, 30, 65), (24, 52, 108)), ((55, 85, 135), (44, 96, 164)), ((130, 150, 185), (134, 166, 208)),
         ((225, 230, 238), (232, 238, 246)), ((170, 135, 112), (178, 146, 108)), ((110, 85, 75), (134, 106, 86))]
MOON = [((70, 70, 70), (108, 112, 126)), ((115, 115, 115), (148, 152, 166)),
        ((165, 165, 165), (188, 192, 204)), ((215, 215, 215), (222, 226, 234))]


def disk(name, diameter, palette):
    """Круг по снимку NASA: несколько плоских цветов, без мелкой ряби."""
    photo = Image.open(f"resources/cutscene/source/{name}.jpg").convert("RGB")
    left, top, right, bottom = photo.convert("L").point(lambda v: 255 if v > 24 else 0).getbbox()
    rim = (right - left) // 40  # тёмную кромку снимка отрезаем
    photo = photo.crop((left + rim, top + rim, right - rim, bottom - rim))
    small = photo.resize((diameter, diameter), Image.Resampling.BOX)
    px = small.load()
    for y in range(diameter):
        for x in range(diameter):
            here = px[x, y]
            px[x, y] = min(palette, key=lambda c: sum((a - b) ** 2 for a, b in zip(here, c[0])))[1]
    small = small.filter(ImageFilter.ModeFilter(3)).convert("RGBA")
    mask = Image.new("L", (diameter, diameter))
    ImageDraw.Draw(mask).ellipse([0, 0, diameter - 1, diameter - 1], fill=255)
    small.putalpha(mask)
    return small


def moon_disk(diameter):
    return disk("moon", diameter, MOON)


def moon(img, x, y, diameter):
    """Луна ставится на уже уменьшенный фон, чтобы не потерять детали."""
    glow(img, (x, y), diameter, (170, 200, 230), 60)
    img.alpha_composite(moon_disk(diameter), (x - diameter // 2, y - diameter // 2))


def halve(img):
    """Уменьшает вдвое: из блока 2x2 берётся самый частый цвет, без смазывания."""
    src = img.convert("RGB")
    px = src.load()
    out = Image.new("RGBA", (src.width // 2, src.height // 2))
    dst = out.load()
    for y in range(out.height):
        for x in range(out.width):
            block = [px[x * 2, y * 2], px[x * 2 + 1, y * 2], px[x * 2, y * 2 + 1], px[x * 2 + 1, y * 2 + 1]]
            dst[x, y] = (*max(block, key=block.count), 255)
    return out


def ridge(img, base, amp, color, seed):
    r = random.Random(seed)
    pts, y = [], base
    for x in range(0, W + 16, 16):
        y = max(base - amp, min(base + amp, y + r.randint(-9, 9)))
        pts.append((x, y))
    ImageDraw.Draw(img).polygon(pts + [(W, H), (0, H)], fill=color)


def spruce(n, height, haze, flip=False):
    """Нарисованная ёлка нужной высоты, всегда в родном пикселе холста.

    Крупные получаются перерисовкой (Scale2x/3x), а не растяжением. Луна подсвечивает
    правый бок, низ и левый край в тени, haze (0..1) растворяет дальние в дымке."""
    s = Image.open(f"resources/background/outer_space/spruce_{n}.png").convert("RGBA")
    s = s.resize((70, 70), Image.Resampling.NEAREST)  # исходный рисунок без увеличения
    s = s.crop(s.getbbox())
    if height > 180:
        s = scale3x(s)
    elif height > 100:
        s = scale2x(s)
    s = s.resize((round(s.width * height / s.height), height), Image.Resampling.NEAREST)
    if flip:
        s = s.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    px = s.load()
    for y in range(s.height):
        for x in range(s.width):
            r, g, b, a = px[x, y]
            if not a:
                continue
            side = x / max(1, s.width - 1)  # 0 слева, 1 справа
            down = y / max(1, s.height - 1)  # 0 макушка, 1 корни
            light = (0.45 + 0.55 * side ** 0.8) * (1 - 0.5 * down ** 1.5)
            night = (r * light * 0.72, g * light * 0.82, b * light * 1.05)
            px[x, y] = (*mix(night, (22, 40, 64), haze), a)
    return s


def put_spruce(img, n, x, ground, height, haze=0.0, flip=False):
    s = spruce(n, height, haze, flip)
    img.alpha_composite(s, (x - s.width // 2, ground - s.height))


def forest(img, ground, step, height, haze, seed):
    """Ряд ёлок по всей ширине холста."""
    r = random.Random(seed)
    for x in range(0, W + step, step):
        h = height + r.randint(-height // 6, height // 6)
        put_spruce(img, r.randint(1, 3), x + r.randint(-5, 5), ground + r.randint(-4, 4),
                   h, haze, r.random() < 0.5)


def sprite(img, image, xy, tint=0.0):
    """Ставит спрайт игры низом по центру в точку xy, 1:1."""
    s = image.crop(image.getbbox())
    if tint:  # ночной синий оттенок
        alpha = s.getchannel("A")
        s = Image.blend(s, Image.new("RGBA", s.size, (20, 36, 66, 255)), tint)
        s.putalpha(alpha)
    img.alpha_composite(s, (xy[0] - s.width // 2, xy[1] - s.height))


def load(path):
    return Image.open(f"resources/{path}.png").convert("RGBA")


def title():
    img = sky()
    aurora(img)
    ridge(img, OY + 224, 30, (24, 42, 66), 3)
    ridge(img, OY + 246, 18, (19, 34, 55), 11)
    forest(img, OY + 254, 13, 34, 0.62, 5)
    forest(img, OY + 268, 16, 46, 0.32, 8)

    # снежная поляна
    rnd = random.Random(3)
    d = ImageDraw.Draw(img)
    for x in range(W):
        top = OY + 263 + int(5 * math.sin(x * 0.019) + 3 * math.sin(x * 0.047))
        for y in range(top, H):
            d.point((x, y), fill=mix((104, 134, 168), (44, 62, 96), max(0, (y - OY - 256) / 104)))
    for _ in range(520):
        x, y = rnd.randrange(W), rnd.randrange(OY + 272, H)
        d.line([(x, y), (x + rnd.randint(1, 3), y)], fill=(150, 178, 208))

    # борозда от падения
    ImageDraw.Draw(img).polygon([(W, OY + 262), (W, OY + 276), (OX + 548, OY + 310), (OX + 520, OY + 296)],
                                fill=(52, 70, 102))
    glow(img, (OX + 520, OY + 278), 60, (240, 190, 80), 55)
    for i in range(16):  # дым
        t = i / 15
        glow(img, (int(OX + 562 + 60 * t + 8 * math.sin(i)), int(OY + 232 - 120 * t)),
             int(5 + 13 * t), (110, 118, 140), int(120 * (1 - t) + 20))
        # передний план: (номер, x, низ, высота, отражение) в видимой части
    for n, x, y, height, flip in [
        (2, 150, 356, 70, True), (3, 30, 368, 200, False), (1, 98, 372, 140, False),
        (1, 594, 370, 200, True), (2, 640, 374, 210, False),
    ]:
        put_spruce(img, n, OX + x, OY + y, height, 0.08, flip)
    for n, x, height in [(1, -40, 140), (3, -130, 190), (2, -240, 120), (1, 700, 150),
                         (3, 790, 200), (2, 900, 130)]:  # края для широких мониторов
        put_spruce(img, n, OX + x, OY + 368, height, 0.12)

    img = halve(img)
    moon(img, 452, 96, 26)

    # корабль в сугробе
    ship = render(yaw=28, pitch=-8, roll=4, length=96)[0]
    sprite(img, ship, (432, 217))  # по видимым пикселям, чтобы лежал на снегу
    d = ImageDraw.Draw(img)
    for box in [(366, 192, 424, 220), (390, 196, 476, 228), (444, 188, 500, 218)]:
        d.ellipse(box, fill=(116, 146, 180))

    # команда из четырёх: родные пиксели, как в игре
    for path, x, y, flip in [
        ("persons/alien_ness/ness_in_spacesuit", 206, 214, False),
        ("persons/steady_alien_spacesuit_right-export", 240, 219, False),
        ("persons/alien_sor/alien_sor_not_animated", 270, 213, False),
        ("persons/steady_alien_spacesuit_right-export", 386, 223, True),
    ]:
        ImageDraw.Draw(img).ellipse([x - 12, y - 3, x + 12, y + 2], fill=(48, 66, 98))
        alien = load(path)
        if flip:
            alien = alien.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        sprite(img, alien, (x, y), tint=0.22)
    img.convert("RGB").save("resources/UI/title.png")


def intro():
    """То же небо с сиянием и луной, под ним лес из нарисованных ёлок."""
    img = sky()
    aurora(img)
    ridge(img, OY + 262, 16, (19, 34, 55), 21)
    forest(img, OY + 278, 13, 34, 0.66, 13)
    forest(img, OY + 298, 18, 46, 0.4, 14)
    ImageDraw.Draw(img).rectangle([0, OY + 294, W, H], fill=(11, 24, 38))
    forest(img, OY + 332, 36, 70, 0.2, 4)
    forest(img, OY + 370, 56, 120, 0.05, 9)
    img = halve(img)
    moon(img, 235, 100, 24)
    img.convert("RGB").save("resources/UI/intro.png")


if __name__ == "__main__":
    title()
    intro()
