"""Магазин «Жакеты» изнутри «от руки»: стены и полы с отделкой, лестницы, мебель, находки и свет.

Запуск из корня проекта: .venv/bin/python -m scripts.make_shop_art
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

from scripts.make_camp_art import INK, Pen
from src.shop import BASE, DEPTH, ENTRY, HALL, LAMPS, SPAN, STAIR_D, STAIRS, STORE, UTILITY, WIDTH

OUT = "resources/shop/"
BOTTOM, TOP = -110, 340           # что занимает картинка уровня по высоте
WALL = 114                        # высота стены над задним краем пола
WOOD, WOOD_DARK, WOOD_LIGHT = (150, 108, 76), (100, 70, 56), (188, 146, 108)
JACKETS = [(180, 60, 56), (62, 96, 140), (70, 120, 84), (196, 150, 66), (110, 78, 130), (78, 80, 96)]
METAL = (150, 156, 178)


def font():
    return ImageFont.truetype("resources/fonts/Tiny5-Regular.ttf", 8)


def Y(y):
    return TOP - y


def rect(pen, x0, y0, x1, y1, color, amp=0.6, outline=INK):
    """Прямоугольник в координатах уровня (y вверх)."""
    pen.shape([(x0, Y(y0)), (x1, Y(y0)), (x1, Y(y1)), (x0, Y(y1))], color, amp, outline)


def line(pen, a, b, color, width=1, amp=0.5):
    pen.line([(a[0], Y(a[1])), (b[0], Y(b[1]))], color, width, amp)


def label(pen, x, y, text, color):
    pen.draw.fontmode = "1"
    pen.draw.text((x, Y(y)), text, font=font(), fill=(*color, 255), anchor="mm")


def walls(pen, rng, floor, color, trim, bricks=False):
    base, right = BASE[floor], SPAN[floor][1] + 12
    back = base + DEPTH
    rect(pen, 0, back, right, back + WALL, color, 0.8)
    if bricks:  # подвальная кладка
        for row, y in enumerate(range(back + 8, back + WALL - 4, 9)):
            line(pen, (2, y), (right - 2, y), trim, 1, 1.0)
            for x in range(12 + row % 2 * 11, right, 22):
                line(pen, (x, y), (x + rng.randint(-1, 1), y + 9), trim)
    else:       # обои в полоску и панель понизу
        for x in range(10, right, 17):
            line(pen, (x, back + 30), (x + rng.randint(-1, 1), back + WALL - 4), trim, 2, 0.9)
        rect(pen, 0, back, right, back + 30, tuple(v - 18 for v in color), 0.6)
        line(pen, (0, back + 30), (right, back + 30), (176, 150, 130), 3)
    rect(pen, 0, back + WALL - 6, right, back + WALL, (48, 40, 52), 0.4)


def floor_boards(pen, rng, floor, color):
    """Пол в перспективе: доски уходят вглубь, спереди — торец."""
    base, right = BASE[floor], SPAN[floor][1] + 12
    rect(pen, 0, base, right, base + DEPTH, color, 0.5)
    dark = tuple(v - 24 for v in color)
    for n, y in enumerate((base + 8, base + 17, base + 24)):
        line(pen, (1, y), (right - 1, y), dark, 1, 0.8)
        for x in range(18 + n * 19, right, 58):
            line(pen, (x, y - 8 + n), (x + 2, y), dark)
    for _ in range(right // 9):  # сучки и пыль
        x, y = rng.randrange(4, right - 4), base + rng.randrange(3, DEPTH - 2)
        pen.draw.line([(x, Y(y)), (x + rng.randint(1, 3), Y(y))], fill=(*dark, 255))
    line(pen, (0, base + DEPTH), (right, base + DEPTH), (40, 30, 36), 2)
    rect(pen, 0, base - 8, right, base, WOOD_DARK, 0.6)
    line(pen, (1, base - 1), (right - 1, base - 1), WOOD_LIGHT, 2)


def poster(pen, x, y, w, h, color, text, ink):
    rect(pen, x, y, x + w, y + h, color, 1.0)
    label(pen, x + w // 2, y + h // 2, text, ink)
    for px, py in ((x + 2, y + h - 2), (x + w - 2, y + h - 2)):
        pen.draw.point((px, Y(py)), fill=(*INK[:3], 255))


def cobweb(pen, x, y, side):
    for dx, dy in ((18, 0), (13, -10), (0, -16)):
        line(pen, (x, y), (x + dx * side, y + dy), (150, 154, 176), 1, 0.3)
    for k in (0.45, 0.8):
        pen.line([(x + 18 * side * k, Y(y)), (x + 13 * side * k * 0.8, Y(y - 10 * k * 0.8)), (x, Y(y - 16 * k))],
                 (150, 154, 176), 1, 0.8)


def window_(pen, rng, x, y):
    rect(pen, x - 3, y - 3, x + 57, y + 43, (170, 160, 168), 0.5)
    rect(pen, x, y, x + 54, y + 40, (30, 42, 74), 0.3)
    for _ in range(16):
        pen.draw.point((x + rng.randrange(3, 52), Y(y + rng.randrange(3, 38))), fill=(230, 236, 250, 255))
    pen.shape([(x, Y(y)), (x + 16, Y(y + 7)), (x + 34, Y(y + 4)), (x + 54, Y(y + 9)), (x + 54, Y(y))],
              (206, 214, 238), 1.2)
    line(pen, (x + 27, y), (x + 27, y + 40), (150, 140, 150), 2)
    line(pen, (x - 5, y - 4), (x + 59, y - 4), (188, 180, 188), 4)


def stairs(pen):
    for top, top_x, bottom, bottom_x in STAIRS:
        a = (top_x, BASE[top] + STAIR_D)
        b = (bottom_x, BASE[bottom] + STAIR_D)
        side = 1 if b[0] > a[0] else -1
        rect(pen, top_x - 15, BASE[top] - 8, top_x + 15, BASE[top] + 24, (26, 20, 30), 0.5)  # проём в полу
        steps = 13
        for n in range(steps + 1):
            k = n / steps
            x, y = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
            rect(pen, x - 13, y - 9, x + 13, y - 4, WOOD, 0.5)
            line(pen, (x - 12, y - 5), (x + 12, y - 5), WOOD_LIGHT, 1)
        for dx in (-13, 13):  # тетивы
            line(pen, (a[0] + dx, a[1] - 9), (b[0] + dx, b[1] - 9), WOOD_DARK, 3, 0.8)
        for k in (0.05, 0.35, 0.65, 0.95):  # перила
            x, y = a[0] + (b[0] - a[0]) * k - 12 * side, a[1] + (b[1] - a[1]) * k
            line(pen, (x, y - 5), (x, y + 20), (90, 94, 112), 2)
        line(pen, (a[0] - 12 * side, a[1] + 20), (b[0] - 12 * side, b[1] + 20), (186, 150, 100), 3, 0.8)


def level():
    pen, rng = Pen(WIDTH, TOP - BOTTOM), random.Random(5)
    pen.draw.rectangle([0, 0, WIDTH, TOP - BOTTOM], fill=(20, 16, 26, 255))
    walls(pen, rng, HALL, (112, 90, 108), (100, 78, 98))
    walls(pen, rng, STORE, (86, 76, 92), (70, 60, 76), bricks=True)
    walls(pen, rng, UTILITY, (68, 70, 84), (54, 56, 70), bricks=True)

    hall = BASE[HALL] + DEPTH
    for x in (96, 290, 420):
        window_(pen, rng, x, hall + 52)
    poster(pen, 34, hall + 82, 44, 16, (222, 70, 90), "СКИДКИ", (255, 240, 240))
    poster(pen, 170, hall + 58, 46, 30, (236, 226, 196), "2005 ГОД", (90, 60, 60))
    poster(pen, 362, hall + 70, 46, 24, (90, 130, 160), "МОДА", (240, 246, 255))
    pen.oval([226, Y(hall + 100), 248, Y(hall + 78)], (236, 232, 220))  # часы
    line(pen, (237, hall + 89), (237, hall + 96), INK[:3], 1)
    line(pen, (237, hall + 89), (243, hall + 87), INK[:3], 1)
    rect(pen, 476, hall + 8, 498, hall + 76, (150, 190, 214), 0.6)  # зеркало
    line(pen, (480, hall + 20), (492, hall + 66), (226, 240, 255), 2)
    door = ENTRY[1] - 22
    rect(pen, door, hall, door + 36, hall + 64, (122, 132, 84))
    rect(pen, door + 6, hall + 34, door + 30, hall + 56, (40, 56, 84))
    pen.oval([door + 27, Y(hall + 30), door + 32, Y(hall + 25)], (220, 200, 90))
    label(pen, door + 18, hall + 72, "ВЫХОД", (120, 230, 160))

    store = BASE[STORE] + DEPTH
    for x in (20, 208, 344, 420):  # стеллажи на стене
        for y in (store + 34, store + 68):
            line(pen, (x, y), (x + 52, y), WOOD, 4)
            for n in range(3):
                w = rng.randint(11, 15)
                rect(pen, x + 3 + n * 17, y + 2, x + 3 + n * 17 + w, y + rng.randint(11, 24), rng.choice(JACKETS), 1.5)
        for dx in (2, 50):
            line(pen, (x + dx, store + 8), (x + dx, store + 90), (60, 56, 70), 2)
    label(pen, 312, store + 58, "СКЛАД", (226, 230, 240))
    line(pen, (0, store + 98), (WIDTH, store + 100), (130, 120, 126), 5, 1.2)
    for x, side in ((2, 1), (548, -1)):
        cobweb(pen, x, store + WALL - 7, side)

    cellar = BASE[UTILITY] + DEPTH
    pen.line([(262, Y(cellar + 40)), (262, Y(cellar + 90)), (130, Y(cellar + 96)), (0, Y(cellar + 86))],
             (130, 120, 126), 7, 1.2)
    pen.line([(0, Y(cellar + 60)), (90, Y(cellar + 64)), (96, Y(cellar))], (160, 96, 70), 4, 1.0)
    for x in (60, 190):  # вентили и щиток
        pen.oval([x - 7, Y(cellar + 70), x + 7, Y(cellar + 56)], (180, 60, 56))
        pen.oval([x - 3, Y(cellar + 66), x + 3, Y(cellar + 60)], (60, 50, 60))
    rect(pen, 214, cellar + 46, 240, cellar + 76, (120, 130, 110))
    label(pen, 227, cellar + 61, "220", (240, 220, 90))
    cobweb(pen, 2, cellar + WALL - 7, 1)

    for floor, color in ((HALL, (164, 122, 92)), (STORE, (128, 100, 86)), (UTILITY, (100, 92, 98))):
        floor_boards(pen, rng, floor, color)
    rect(pen, 228, BASE[HALL] + 5, 344, BASE[HALL] + 20, (150, 60, 66), 0.8)  # половик у кассы
    line(pen, (234, BASE[HALL] + 12), (338, BASE[HALL] + 12), (196, 150, 66), 1, 0.8)
    pen.shape([(120, Y(BASE[UTILITY] + 8)), (150, Y(BASE[UTILITY] + 13)), (186, Y(BASE[UTILITY] + 7)),
               (150, Y(BASE[UTILITY] + 4))], (90, 120, 150), 1.2)  # лужа
    stairs(pen)
    for x, floor in LAMPS:  # лампы под потолком
        top = BASE[floor] + DEPTH + WALL - 6
        line(pen, (x, top), (x, top - 9), (60, 56, 70), 1)
        pen.shape([(x - 9, Y(top - 15)), (x - 4, Y(top - 8)), (x + 4, Y(top - 8)), (x + 9, Y(top - 15))],
                  (70, 110, 90), 0.4)
        pen.draw.rectangle([x - 4, Y(top - 15), x + 4, Y(top - 17)], fill=(255, 240, 180, 255))
    pen.img.save(OUT + "level.png")


# ---------- мебель: низ картинки стоит на полу ----------
def prop(name, width, height, draw):
    pen = Pen(width, height)
    draw(pen, height - 2, random.Random(sum(map(ord, name))))
    pen.img.save(f"{OUT}{name}.png")


def box(pen, x0, y0, x1, y1, color, amp=0.6):
    pen.shape([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], color, amp)


def jacket(pen, x, y, color, rng):
    dark = tuple(v * 6 // 10 for v in color)
    pen.line([(x, y - 4), (x, y + 1)], METAL, 1, 0.3)
    w = rng.randint(8, 10)
    pen.shape([(x - w, y + 4), (x - 3, y), (x + 3, y), (x + w, y + 4), (x + w + 2, y + 25), (x + w - 3, y + 26),
               (x + w - 3, y + 15), (x + w - 3, y + 30), (x - w + 3, y + 30), (x - w + 3, y + 15),
               (x - w + 3, y + 26), (x - w - 2, y + 25)], color, 0.7)
    pen.line([(x, y + 4), (x, y + 29)], dark, 1, 0.5)
    pen.line([(x - 3, y), (x, y + 5), (x + 3, y)], dark, 2, 0.3)


def rack(count, start):
    def draw(pen, base, rng):
        width = pen.img.width
        for x in (5, width - 6):
            pen.line([(x, base), (x, base - 50)], METAL, 3, 0.4)
            pen.line([(x - 4, base), (x + 4, base)], METAL, 3, 0.3)
        for n in range(count):
            jacket(pen, 16 + n * (width - 32) / max(1, count - 1), base - 44, JACKETS[(start + n) % 6], rng)
        pen.line([(3, base - 49), (width - 4, base - 50)], INK, 4, 0.4)
        pen.line([(3, base - 49), (width - 4, base - 50)], METAL, 2, 0.4)
    return draw


def counter(pen, base, rng):
    box(pen, 2, base - 24, 56, base, WOOD)
    box(pen, 0, base - 28, 58, base - 23, WOOD_LIGHT)
    for x in (16, 30, 44):
        pen.line([(x, base - 21), (x + 1, base - 3)], WOOD_DARK, 1, 0.8)
    box(pen, 34, base - 40, 52, base - 29, (90, 94, 112))     # касса
    box(pen, 37, base - 46, 47, base - 40, (60, 66, 84))
    pen.draw.line([(39, base - 43), (45, base - 43)], fill=(120, 230, 160, 255))
    for x in (38, 43, 48):
        pen.draw.point((x, base - 35), fill=(230, 232, 240, 255))


def mannequin(color):
    def draw(pen, base, rng):
        pen.line([(14, base), (14, base - 14)], METAL, 3, 0.3)
        pen.oval([6, base - 3, 22, base + 1], (60, 62, 82))
        jacket(pen, 14, base - 42, color, rng)
        pen.oval([8, base - 56, 20, base - 44], (214, 190, 170))
    return draw


def booth(pen, base, rng):
    box(pen, 2, base - 72, 44, base, (84, 64, 70))
    pen.line([(2, base - 70), (44, base - 71)], METAL, 3, 0.3)
    for n in range(5):  # занавеска в складках
        x = 5 + n * 8
        pen.shape([(x, base - 68), (x + 7, base - 68), (x + 8, base - 4 - n % 2 * 3), (x - 1, base - 2)],
                  (150, 64, 84) if n % 2 else (128, 52, 74), 1.2)


def table(pen, base, rng):
    for x in (6, 40):
        pen.line([(x, base), (x, base - 18)], WOOD_DARK, 3, 0.4)
    box(pen, 2, base - 22, 46, base - 17, WOOD)
    for n in range(3):
        x = 5 + n * 9
        box(pen, x, base - 27 - n % 2 * 2, x + 8, base - 22, rng.choice(JACKETS), 1.2)
    pen.oval([34, base - 30, 42, base - 22], (200, 206, 220))  # кружка
    pen.line([(36, base - 33), (38, base - 37), (36, base - 40)], (180, 186, 204), 1, 0.8)


def bin_(pen, base, rng):
    for n in range(8):  # одежда горой и свисает
        x = 8 + n * 6
        pen.oval([x - 8, base - 36 + rng.randint(-4, 4), x + 8, base - 18], JACKETS[n % 6])
    box(pen, 2, base - 24, 56, base, WOOD)
    pen.line([(5, base - 4), (53, base - 20)], WOOD_DARK, 3, 0.8)
    pen.line([(4, base - 21), (54, base - 21)], WOOD_LIGHT, 2, 0.5)
    pen.shape([(12, base - 25), (20, base - 26), (21, base - 8), (15, base - 6)], (62, 96, 140), 1.2)


def crate(pen, base, rng):
    box(pen, 2, base - 20, 30, base, WOOD)
    pen.line([(4, base - 3), (28, base - 17)], WOOD_DARK, 3, 0.8)
    pen.line([(3, base - 17), (29, base - 17)], WOOD_LIGHT, 2, 0.5)


def crates(pen, base, rng):
    for x, y, w, h in ((2, 0, 30, 22), (32, 0, 26, 18), (12, 22, 28, 18)):
        box(pen, x, base - y - h, x + w, base - y, WOOD)
        pen.line([(x + 3, base - y - 3), (x + w - 3, base - y - h + 3)], WOOD_DARK, 2, 0.8)


def bales(pen, base, rng):
    for x, y, w in ((2, 0, 26), (24, 0, 22), (10, 13, 24)):
        color = rng.choice(((150, 138, 120), (120, 126, 140), (160, 120, 110)))
        pen.oval([x, base - y - 15, x + w, base - y + 1], color)
        pen.line([(x + w // 2, base - y - 14), (x + w // 2 + 1, base - y)], (90, 70, 60), 2, 0.6)


def boiler(pen, base, rng):
    box(pen, 3, base - 62, 41, base, (112, 94, 90), 1.0)
    for y in (base - 52, base - 8):
        pen.line([(3, y), (41, y)], (80, 66, 68), 3, 0.5)
    pen.oval([11, base - 42, 33, base - 20], (60, 44, 44))
    pen.oval([17, base - 36, 27, base - 26], (255, 150, 70))
    pen.oval([28, base - 58, 37, base - 49], (236, 232, 220))


def fan(pen, base, rng):
    pen.line([(22, base), (22, base - 26)], METAL, 4, 0.4)
    pen.oval([10, base - 4, 34, base + 1], (84, 88, 106))
    pen.oval([2, base - 62, 42, base - 22], (84, 88, 106))
    for dx, dy in ((0, -12), (11, 7), (-11, 7)):
        pen.oval([22 + dx - 7, base - 42 + dy - 7, 22 + dx + 7, base - 42 + dy + 7], (168, 190, 214))
    pen.oval([18, base - 46, 26, base - 38], (60, 60, 76))
    for x in (8, 22, 36):
        pen.line([(22, base - 42), (x, base - 62 + abs(x - 22) // 2)], METAL, 1, 0.3)


FURNITURE = {
    "rack_a": (86, 56, rack(6, 0)), "rack_b": (78, 56, rack(5, 2)), "rack_c": (52, 56, rack(3, 4)),
    "counter": (60, 50, counter), "mannequin": (28, 60, mannequin((180, 60, 56))),
    "mannequin2": (28, 60, mannequin((62, 96, 140))), "booth": (48, 76, booth), "table": (48, 44, table),
    "bin": (60, 46, bin_), "crate": (34, 24, crate), "crates": (62, 44, crates), "bales": (50, 32, bales),
    "boiler": (44, 66, boiler), "fan": (44, 66, fan),
    "shelf": (56, 60, rack(3, 1)),
}


# ---------- находки и свет ----------
def paper(name, draw):
    pen = Pen(16, 16)
    draw(pen)
    pen.img.save(f"{OUT}{name}.png")


def flyer(pen):
    pen.shape([(2, 3), (12, 1), (14, 13), (4, 15)], (250, 226, 90), 0.8)
    for y, color in ((5, (200, 60, 60)), (8, INK[:3]), (11, INK[:3])):
        pen.line([(5, y), (11, y - 1)], color, 1, 0.6)


def postcard(pen):
    pen.shape([(1, 4), (15, 3), (15, 13), (1, 14)], (236, 236, 244), 0.6)
    pen.shape([(3, 6), (9, 6), (9, 12), (3, 12)], (50, 80, 130), 0.3)
    pen.shape([(6, 6), (8, 11), (4, 11)], (60, 130, 80), 0.2)
    pen.line([(10, 8), (13, 8)], INK, 1, 0.4)
    pen.line([(10, 11), (13, 11)], INK, 1, 0.4)


def manual(pen):
    pen.shape([(3, 1), (13, 2), (12, 15), (2, 14)], (210, 214, 226), 0.6)
    pen.oval([5, 4, 10, 9], (120, 150, 190))
    pen.line([(5, 11), (10, 11)], INK, 1, 0.5)
    pen.line([(5, 13), (9, 13)], INK, 1, 0.5)


def darkness():
    """Ночь в магазине: тёплые пятна под лампами, между ними темно. Одна картинка на весь уровень."""
    size = WIDTH, TOP - BOTTOM
    dark = Image.new("RGBA", size)
    glow = Image.new("RGBA", size)
    px, gp = dark.load(), glow.load()
    spots = [(x, Y(BASE[floor] + 44)) for x, floor in LAMPS]
    bayer = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    for y in range(size[1]):
        for x in range(size[0]):
            light = max(max(0.0, 1 - math.hypot((x - a) * 0.75, y - b) / 82) for a, b in spots)
            step = min(5, int(min(1.0, light * 1.5) * 5 + (bayer[y % 4][x % 4] + 0.5) / 16))
            px[x, y] = (8, 8, 24, (172, 142, 110, 80, 52, 30)[step])
            gp[x, y] = (255, 196, 120, (0, 0, 8, 16, 24, 30)[step])
    dark.alpha_composite(glow)
    dark.save(OUT + "dark.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    level()
    for name, (width, height, draw) in FURNITURE.items():
        prop(name, width, height, draw)
    for name, draw in (("flyer", flyer), ("postcard", postcard), ("manual", manual)):
        paper(name, draw)
    darkness()


if __name__ == "__main__":
    main()
