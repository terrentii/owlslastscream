"""Подстанция на восточной окраине: забор, ворота, сторожка, два трансформатора, ЛЭП — и аккумулятор.

Людские вещи — «от руки» (`hand`, `lump`), аккумулятор — в манере лагерей пришельцев.
Запуск из корня проекта: .venv/bin/python -m scripts.make_station_art
"""
import math
import os
import random

from PIL import Image

from scripts.make_camp_art import HULL, INK, TEAL, TEAL_DIM, Pen
from scripts.make_city_art import FRAME, GLOW, SNOW, SNOW_SHADE, hand, lump, window

OUT = "resources/station/"
STEEL = (112, 122, 140)
STEEL_DARK = (72, 80, 100)
STEEL_LIGHT = (152, 162, 180)
WIRE = (40, 44, 60)
BRICK, BRICK_SIDE = (128, 82, 76), (94, 60, 62)
CERAMIC = (170, 92, 60)
CONCRETE, CONCRETE_DARK = (120, 118, 128), (86, 84, 98)


def save(pen, name, amp=1.0):
    hand(pen.img, amp=amp, wave=30, seed=len(name)).save(f"{OUT}{name}.png")


def mesh(pen, x0, x1, top, base):
    """Сетка-рабица: косая клетка, сквозь неё всё видно."""
    for n in range(x0 - (base - top), x1, 11):
        for a, b in (((n, base), (n + base - top, top)), ((n, top), (n + base - top, base))):
            points = [(a[0] + (b[0] - a[0]) * k / 40, a[1] + (b[1] - a[1]) * k / 40) for k in range(41)]
            for x, y in points:
                if x0 <= x <= x1:
                    pen.draw.point((x, y), fill=(*STEEL_DARK, 255))


def post(pen, x, top, base):
    pen.shape([(x, base), (x + 4, base), (x + 4, top), (x, top)], STEEL, 0.3)
    pen.line([(x - 1, top - 1), (x + 5, top - 1)], SNOW, 2)


def fence():
    """Звено забора вдоль (с запада на восток): 40 точек холста, высотой около двух метров."""
    pen = Pen(48, 66)
    mesh(pen, 6, 42, 14, 60)
    for y in (13, 36, 59):
        pen.line([(5, y), (43, y + 1)], STEEL)
    pen.line([(5, 9), (14, 6), (24, 10), (34, 6), (43, 9)], WIRE)    # колючка поверху
    for x in (3, 41):
        post(pen, x, 10, 63)
    save(pen, "fence", 0.8)

    for name, gap in (("hole", 7), ("hole_open", 13)):   # лаз: нижний край отогнут зверьками
        pen = Pen(48, 66)
        mesh(pen, 6, 42, 14, 60)
        for y in (13, 36):
            pen.line([(5, y), (43, y + 1)], STEEL)
        hole = [(24 - gap, 61), (24 - gap + 2, 60 - gap * 2), (25, 57 - gap * 2), (24 + gap, 60 - gap), (24 + gap + 1, 61)]
        pen.draw.polygon(pen.wobble(hole, 1.6), fill=(0, 0, 0, 0))
        pen.line(hole, STEEL_LIGHT, 1, 1.6)
        pen.line([(5, 59), (24 - gap, 60)], STEEL)
        pen.line([(24 + gap, 60), (43, 59)], STEEL)
        for x in (3, 41):
            post(pen, x, 10, 63)
        save(pen, name, 0.8)


DOOR, DOOR_DARK = (104, 130, 112), (72, 94, 84)


# Стороны с севера на юг видны вполоборота: низ идёт по земле вверх, верх сдвинут вправо на LEAN.
# Куски стыкуются без зазоров, поэтому длина по земле совпадает с шагом в `src/station.py`.
X, LEAN, HIGH = 4, 12, 50


def strip(pen, base, deep, y, color, width=1):
    """Линия вдоль стороны на доле высоты y (0 — у земли, 1 — поверху)."""
    x, low = X + LEAN * y, base - HIGH * y
    pen.line([(x, low), (x, low - deep)], color, width, 0.3)


def upright(pen, base, color, width=1):
    pen.line([(X, base), (X + LEAN, base - HIGH)], color, width, 0.2)


def side_post(pen, base):
    upright(pen, base, INK, 3)
    upright(pen, base, STEEL, 1)
    pen.line([(X + LEAN - 2, base - HIGH - 1), (X + LEAN + 2, base - HIGH - 1)], SNOW, 2, 0.1)


def side_fence():
    pen, base, deep = Pen(22, 92), 90, 34                     # 34 точки — 100 единиц мира
    for k in range(-3, 5):                                    # клетка: косые в обе стороны
        for turn in (1, -1):
            a, b = base - k * 11, base - k * 11 - turn * 22
            points = [(X + LEAN * t / 30, a + (b - a) * t / 30 - HIGH * t / 30) for t in range(31)]
            for x, y in points:
                t = (x - X) / LEAN
                if base - deep - HIGH * t <= y <= base - HIGH * t:
                    pen.draw.point((x, y), fill=(*STEEL_DARK, 255))
    for y in (0.08, 0.5, 0.94):
        strip(pen, base, deep, y, STEEL)
    strip(pen, base, deep, 1.0, SNOW, 2)
    side_post(pen, base)
    pen.img.save(f"{OUT}fence_side.png")


def leaf(pen, base, deep, solid):
    """Створка ворот или калитки вдоль стороны."""
    corners = [(X, base), (X, base - deep), (X + LEAN, base - deep - HIGH), (X + LEAN, base - HIGH)]
    if solid:
        pen.shape(corners, DOOR, 0.3)
    for low in range(base - 5, base - deep, -7):              # прутья
        upright(pen, low, DOOR_DARK if solid else DOOR, 2)
    for y in (0.05, 0.5, 0.95):
        strip(pen, base, deep, y, DOOR_DARK, 2)
    pen.line([*corners, corners[0]], INK, 1, 0.3)


def handle(pen, y):
    pen.shape([(X + 3, y), (X + 7, y - 2), (X + 7, y + 3), (X + 3, y + 5)], (232, 214, 61), 0.1)


def gates():
    for name in ("wicket", "wicket_open"):                    # один размер: картинки меняются на месте
        pen, base, deep = Pen(38, 92), 90, 34
        if name == "wicket":
            leaf(pen, base, deep, True)
            handle(pen, base - deep + 6 - HIGH // 2)
        else:                                                 # створка откинута внутрь, в проёме пусто
            pen.shape([(X + 2, base), (X + 20, base - 4), (X + 20 + LEAN, base - 4 - HIGH), (X + 2 + LEAN, base - HIGH)],
                      DOOR, 0.3)
            for k in (7, 11, 15):
                pen.line([(X + k, base - k // 5 - 3), (X + k + LEAN - 1, base - k // 5 - HIGH + 3)], DOOR_DARK, 2)
        side_post(pen, base - deep)
        side_post(pen, base)
        pen.img.save(f"{OUT}{name}.png")

    pen, base, deep = Pen(22, 178), 176, 120                  # ворота: две створки, заперты
    leaf(pen, base, 60, False)
    leaf(pen, base - 60, 60, False)
    handle(pen, base - deep // 2 - HIGH // 2)
    for y in (base - deep, base):
        side_post(pen, y)
    pen.img.save(f"{OUT}gate.png")

    for name, wide in (("wicket_front", 34), ("gate_front", 120)):   # те же створки для вида с дрона
        pen = Pen(wide, 54)
        for x in range(2, wide - 2, (wide - 4) // (2 if wide > 60 else 1)):
            w = min(wide - 4, (wide - 4) // (2 if wide > 60 else 1))
            pen.shape([(x, 52), (x + w, 52), (x + w, 4), (x, 4)], DOOR if wide < 60 else DOOR_DARK, 0.3)
            for k in range(x + 5, x + w - 2, 7):
                pen.line([(k, 7), (k, 49)], DOOR_DARK if wide < 60 else DOOR, 2)
        pen.shape([(wide // 2 - 3, 26), (wide // 2 + 3, 26), (wide // 2 + 3, 32), (wide // 2 - 3, 32)], (232, 214, 61), 0.1)
        pen.img.save(f"{OUT}{name}.png")


def booth(name, awake):
    pen = Pen(96, 92)
    pen.shape([(62, 86), (86, 72), (86, 32), (62, 44)], BRICK_SIDE)
    pen.shape([(8, 86), (62, 86), (62, 44), (8, 44)], BRICK)
    for y in range(52, 86, 7):
        pen.line([(9, y), (61, y)], BRICK_SIDE)
    window(pen, 14, 52, 24, 20, lit=True)
    # сторож за стеклом: спит, уронив голову; проснувшись, сидит прямо
    cx, cy = (26, 62) if awake else (29, 66)
    lump(pen, cx, cy + 9, 9, 5, (58, 62, 84), 3)
    lump(pen, cx, cy, 5, 5, (196, 150, 120), 4)
    lump(pen, cx, cy - 4, 6, 3, (70, 60, 54), 5)
    if awake:
        for ex in (cx - 2, cx + 2):
            pen.draw.point((ex, cy), fill=INK)
    else:
        pen.line([(cx - 3, cy + 1), (cx - 1, cy + 1)], INK)
        pen.line([(cx + 1, cy + 1), (cx + 3, cy + 1)], INK)
    pen.shape([(44, 86), (57, 86), (57, 54), (44, 54)], (82, 66, 58))
    pen.draw.point((54, 71), fill=(232, 214, 61, 255))
    pen.shape([(2, 46), (68, 46), (92, 31), (30, 31)], (66, 62, 80))
    pen.shape([(5, 42), (66, 43), (88, 29), (32, 27)], SNOW, 1.6)
    pen.line([(6, 45), (66, 46)], SNOW_SHADE, 2)
    pen.shape([(66, 30), (72, 30), (72, 12), (66, 12)], STEEL_DARK)     # труба
    lump(pen, 69, 11, 5, 3, SNOW, 6)
    if awake:
        pen.shape([(46, 4), (53, 4), (51, 18), (48, 18)], GLOW, 0.3)
        lump(pen, 49.5, 23, 3, 3, GLOW, 8)
    save(pen, name, 1.6)


def insulator(pen, x, base, h):
    """Высоковольтный ввод: рёбра-тарелки на стержне."""
    pen.line([(x, base), (x, base - h)], STEEL_LIGHT, 2)
    for y in range(base - 3, base - h, -4):
        lump(pen, x, y, 4, 1.8, CERAMIC, x + y, 0.08)
    pen.draw.point((x, base - h - 1), fill=(*STEEL_LIGHT, 255))


def transformer_big():
    """Силовой трансформатор: бак с радиаторами, три ввода, расширитель наверху."""
    pen = Pen(132, 122)
    pen.shape([(8, 116), (102, 116), (120, 104), (26, 104)], CONCRETE_DARK)      # плита
    pen.box(24, 110, 62, 50, 22, [STEEL, STEEL_DARK, STEEL_LIGHT])
    for x in (8, 13, 18):                                                        # радиаторы слева
        pen.shape([(x, 106), (x + 4, 106), (x + 4, 66), (x, 66)], STEEL_DARK, 0.4)
    for x in range(30, 84, 7):
        pen.line([(x, 66), (x, 104)], STEEL_DARK)
    for x in (34, 56, 78):
        insulator(pen, x, 54, 30)
    pen.line([(92, 52), (92, 34)], STEEL_DARK, 3)
    pen.oval([74, 22, 112, 38], STEEL)                                           # расширитель
    pen.shape([(36, 92), (62, 92), (49, 70)], (232, 214, 61), 0.3)               # щиток опасности
    pen.draw.polygon([(51, 76), (45, 85), (49, 84), (47, 90), (54, 81), (50, 82), (53, 76)], fill=INK)
    pen.shape([(68, 92), (80, 92), (80, 78), (68, 78)], (40, 44, 60), 0.4)       # клеммный ящик
    lump(pen, 93, 22, 14, 3, SNOW, 2)
    save(pen, "transformer_big", 0.9)


def transformer_small():
    """Поменьше и круглый: бочка на ногах из швеллера, два ввода и щит."""
    pen = Pen(96, 108)
    for x in (22, 58):
        pen.shape([(x, 102), (x + 6, 102), (x + 6, 78), (x, 78)], STEEL_DARK)
    pen.line([(18, 90), (68, 90)], STEEL, 3)
    pen.shape([(14, 80), (70, 80), (74, 66), (74, 46), (68, 36), (16, 36), (10, 46), (10, 66)], (96, 116, 110))
    pen.oval([12, 30, 72, 44], (124, 146, 138))
    for x in (22, 62):
        pen.line([(x, 42), (x, 76)], (70, 88, 86))
    for x in (30, 54):
        insulator(pen, x, 34, 24)
    pen.box(72, 102, 14, 34, 8, [CONCRETE, CONCRETE_DARK, STEEL_LIGHT])          # шкаф управления
    pen.draw.point((78, 76), fill=(172, 50, 50, 255))
    lump(pen, 42, 32, 16, 3, SNOW, 9)
    save(pen, "transformer_small", 0.9)


def wires(pen, x0, x1, ys, sag=9):
    for y in ys:
        pen.line([(x0 + (x1 - x0) * k / 16, y + sag * 4 * (k / 16) * (1 - k / 16)) for k in range(17)], WIRE, 1, 0.2)


def pole():
    """Опора ЛЭП с пролётом проводов до следующей (на восток): шаг опор — 180 точек холста."""
    pen = Pen(192, 150)
    wires(pen, 9, 189, (13, 25))
    pen.shape([(7, 146), (13, 146), (11, 8), (9, 8)], CONCRETE, 0.4)
    for y, half in ((14, 9), (26, 7)):
        pen.line([(10 - half, y), (10 + half, y)], STEEL_DARK, 2)
        for x in (10 - half, 10 + half):
            lump(pen, x, y - 2, 2, 2, CERAMIC, x, 0.05)
    lump(pen, 10, 146, 9, 3, SNOW, 7)
    save(pen, "wire_pole", 0.7)

    pen = Pen(100, 150)          # портал у забора: провода от трансформаторов уходят на опоры
    wires(pen, 46, 98, (13, 25), 5)
    wires(pen, 4, 44, (30, 40), 4)
    for x in (30, 58):
        pen.shape([(x, 146), (x + 5, 146), (x + 4, 12), (x + 1, 12)], STEEL, 0.4)
        for y in range(30, 140, 18):
            pen.line([(x, y), (x + 5, y + 9)], STEEL_DARK)
    for y in (13, 26):
        pen.line([(28, y), (65, y)], STEEL_DARK, 3)
    save(pen, "wire_portal", 0.7)


def battery():
    """Аккумулятор спидстера: инопланетный, в тёмном корпусе, три окошка заряда."""
    for name, lit in (("battery", 0), ("battery_full", 3)):
        pen = Pen(17, 21)
        pen.box(2, 19, 10, 15, 4, HULL)
        for n in range(3):
            y = 16 - n * 4
            pen.shape([(4, y), (10, y), (10, y - 2), (4, y - 2)], TEAL if n < lit else TEAL_DIM, 0.2)
        pen.line([(5, 2), (7, 0), (10, 0), (12, 2)], HULL[2], 1)
        pen.img.save(f"{OUT}{name}.png")


def road():
    """Подъезд к воротам: дорога из посёлка в две колеи плавно сворачивает и упирается в подстанцию."""
    wide, rise = 117, 137                       # точек холста: от конца дороги до ворот (`src/station.py`)
    high = rise + 66
    start = high - 32
    path = []
    for n in range(801):                        # кривая Безье: выезжает и въезжает горизонтально
        t = n / 800
        x = 3 * (1 - t) ** 2 * t * wide * 0.6 + 3 * (1 - t) * t ** 2 * wide * 0.4 + t ** 3 * wide
        path.append((x, start - rise * t * t * (3 - 2 * t)))
    length = [0.0]
    for a, b in zip(path, path[1:]):
        length.append(length[-1] + math.dist(a, b))
    image = Image.new("RGBA", (wide, high))
    px, rng = image.load(), random.Random(8)
    for x in range(wide):
        for y in range(high):
            n = min(range(801), key=lambda k: (path[k][0] - x) ** 2 + (path[k][1] - y) ** 2)
            off = math.dist(path[n], (x, y))
            if off > 29 or (x == 0 and abs(y - start) > 29):
                continue
            px[x, y] = (178, 188, 214, 255)
            edge = abs(off - 13)
            if edge <= 6:
                tread = (int(length[n]) + 2 * int(edge)) % 9 < 2
                px[x, y] = (146, 154, 184, 255) if edge > 4 else (98, 102, 130, 255) if tread else (116, 122, 150, 255)
    for _ in range(500):                        # пороша
        x, y = rng.randrange(wide - 2), rng.randrange(high)
        for dx in range(rng.choice((1, 1, 2, 3))):
            if x + dx < wide and px[x + dx, y][3]:
                px[x + dx, y] = (*SNOW, 255)
    image.save(f"{OUT}road.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    fence()
    side_fence()
    road()
    gates()
    booth("booth", False)
    booth("booth_awake", True)
    transformer_big()
    transformer_small()
    pole()
    battery()


if __name__ == "__main__":
    main()
