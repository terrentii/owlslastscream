"""Подстанция на восточной окраине: забор, ворота, сторожка, два трансформатора, ЛЭП — и аккумулятор.

Людские вещи — «от руки» (`hand`, `lump`), аккумулятор — в манере лагерей пришельцев.
Запуск из корня проекта: .venv/bin/python -m scripts.make_station_art
"""
import os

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

    pen = Pen(22, 74)           # боковая сторона: сетка вполоборота, уходит вверх
    for y in range(10, 66, 6):
        pen.line([(5, y + 8), (17, y)], STEEL_DARK)
        pen.line([(5, y), (17, y + 8)], STEEL_DARK)
    pen.line([(5, 17), (17, 9)], STEEL, 2)
    pen.line([(5, 68), (17, 60)], STEEL, 2)
    post(pen, 3, 12, 71)
    save(pen, "fence_side", 0.6)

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


def door(pen, x, base, w, h, slant, solid=True):
    """Створка в боковой стороне забора, видна вполоборота: рама, прутья и ручка."""
    corners = [(x, base), (x + w, base - slant), (x + w, base - slant - h), (x, base - h)]
    if solid:
        pen.shape(corners, DOOR, 0.5)
    else:                                                    # ворота решётчатые: сквозь них видно
        pen.line([*corners, corners[0]], DOOR, 2)
        for k in (1, 3, 5, 7):
            px, low = x + w * k / 8, base - slant * k / 8
            pen.line([(px, low - 2), (px, low - h + 2)], DOOR_DARK)
    for k in range(1, 4):
        px = x + w * k / 4
        pen.line([(px, base - slant * k / 4 - 3), (px, base - slant * k / 4 - h + 3)], DOOR_DARK, 2)
    pen.line([(x + 1, base - h // 2), (x + w - 1, base - slant - h // 2)], DOOR_DARK, 2)
    pen.shape([(x + w - 7, base - h // 2 - slant + 2), (x + w - 3, base - h // 2 - slant),
               (x + w - 3, base - h // 2 - slant + 5), (x + w - 7, base - h // 2 - slant + 7)], (232, 214, 61), 0.2)


def gates():
    pen = Pen(34, 82)
    door(pen, 6, 76, 22, 52, 14)
    post(pen, 2, 14, 79)
    post(pen, 27, 1, 64)
    save(pen, "wicket", 0.5)

    pen = Pen(34, 82)           # открытая: створка ушла внутрь, в проёме пусто
    door(pen, 28, 62, 5, 50, 1)
    post(pen, 2, 14, 79)
    post(pen, 27, 1, 64)
    save(pen, "wicket_open", 0.5)

    pen = Pen(40, 134)          # ворота: две тяжёлые створки, заперты
    door(pen, 6, 128, 26, 46, 16, solid=False)
    door(pen, 6, 72, 26, 46, 16, solid=False)
    pen.line([(20, 64), (26, 61)], (232, 214, 61), 3)
    post(pen, 2, 66, 131)
    post(pen, 31, 1, 56)
    save(pen, "gate", 0.6)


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
        pen = Pen(26, 32)
        pen.box(3, 30, 16, 24, 6, HULL)
        for n in range(3):
            y = 24 - n * 6
            pen.shape([(6, y), (16, y), (16, y - 4), (6, y - 4)], TEAL if n < lit else TEAL_DIM, 0.2)
        pen.line([(6, 4), (9, 1), (15, 1), (18, 3)], HULL[2], 2)
        pen.line([(4, 9), (2, 14), (2, 22), (4, 27)], (58, 44, 36), 2)      # лямка
        pen.img.save(f"{OUT}{name}.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    fence()
    gates()
    booth("booth", False)
    booth("booth_awake", True)
    transformer_big()
    transformer_small()
    pole()
    battery()


if __name__ == "__main__":
    main()
