"""Два лагеря на поляне: связь (компьютер и антенна) и миссии (бур по ящикам, накрытый мотоцикл).

Манера автора: чёрный контур, плоские тона, объём «перед, бок, крышка», линии чуть неровные.
У всех картинок земля — по нижнему краю, у кадров одной анимации общий размер.

Запуск из корня проекта: .venv/bin/python -m scripts.make_camp_art
"""
import math
import os
import random

from PIL import Image, ImageDraw

OUT = "resources/camps/"
INK = (8, 8, 14, 255)
HULL = [(70, 70, 96), (46, 45, 66), (96, 98, 126)]     # перед, бок, крышка: как у корабля
SAND = [(132, 96, 66), (96, 68, 48), (170, 130, 92)]   # ящики миссии
METAL = [(128, 134, 150), (86, 90, 108), (180, 188, 204)]
TARP = [(92, 104, 78), (66, 76, 58), (122, 134, 100), (48, 56, 44)]
TEAL, TEAL_DIM = (130, 235, 199), (44, 108, 104)       # первый цвет светится сам (light.py)
YELLOW = (232, 214, 61)                                # тоже светится
RED = (172, 50, 50)


class Pen:
    """Рисует «от руки»: у каждой фигуры своя дрожь, одинаковая во всех кадрах."""

    def __init__(self, width, height):
        self.img = Image.new("RGBA", (width, height))
        self.draw = ImageDraw.Draw(self.img)

    def wobble(self, points, amp=0.8, closed=True):
        rng = random.Random(repr([(round(x), round(y)) for x, y in points]))
        out = []
        for i, (x0, y0) in enumerate(points if closed else points[:-1]):
            x1, y1 = points[(i + 1) % len(points)]
            out.append((x0, y0))
            parts = max(1, int(math.dist((x0, y0), (x1, y1)) // 6))
            nx, ny = y0 - y1, x1 - x0
            length = math.hypot(nx, ny) or 1
            for k in range(1, parts):
                bend = rng.uniform(-amp, amp)
                out.append((x0 + (x1 - x0) * k / parts + nx / length * bend,
                            y0 + (y1 - y0) * k / parts + ny / length * bend))
        return out if closed else [*out, points[-1]]

    def shape(self, points, fill, amp=0.8, outline=INK):
        self.draw.polygon(self.wobble(points, amp), fill=(*fill, 255), outline=outline)

    def line(self, points, color=INK, width=1, amp=0.6):
        self.draw.line(self.wobble(points, amp, closed=False), fill=color if len(color) == 4 else (*color, 255),
                       width=width)

    def oval(self, box, fill, outline=INK):
        x0, y0, x1, y1 = box
        cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
        self.shape([(cx + rx * math.cos(a / 16 * math.tau), cy + ry * math.sin(a / 16 * math.tau))
                    for a in range(16)], fill, 0.4, outline)

    def box(self, x, base, w, h, d, tones, taper=1):
        """Ящик: передняя грань, правый бок и крышка уходят вверх и вправо."""
        rise = round(d * 0.6)
        top = base - h
        self.shape([(x + w, base), (x + w + d, base - rise), (x + w + d - taper, top - rise), (x + w - taper, top)],
                   tones[1])
        self.shape([(x + taper, top), (x + w - taper, top), (x + w + d - taper, top - rise), (x + d + taper, top - rise)],
                   tones[2])
        self.shape([(x, base), (x + w, base), (x + w - taper, top), (x + taper, top)], tones[0])

    def save(self, name):
        self.img.save(f"{OUT}{name}.png")


class Scaled:
    """ImageDraw, умножающий координаты: рисунок вырастает, а линии остаются в один пиксель."""

    def __init__(self, draw, k):
        self.real, self.k, self.fontmode = draw, k, "1"
        draw.fontmode = "1"

    def at(self, points):
        if isinstance(points[0], (int, float)):
            return [round(v * self.k) for v in points]
        return [(round(x * self.k), round(y * self.k)) for x, y in points]

    def polygon(self, points, **options):
        self.real.polygon(self.at(points), **options)

    def line(self, points, width=1, **options):
        self.real.line(self.at(points), width=max(1, round(width * self.k)), **options)

    def point(self, xy, **options):
        x, y = self.at(xy)
        size = 1 if self.k > 1 else 0  # при уменьшении точка остаётся точкой
        self.real.rectangle([x, y, x + size, y + size], **options)

    def rectangle(self, box, **options):
        self.real.rectangle(self.at(box), **options)

    def ellipse(self, box, **options):
        self.real.ellipse(self.at(box), **options)

    def text(self, xy, text, font, **options):
        self.real.text(self.at(xy), text, font=font.font_variant(size=round(font.size * self.k / 8) * 8), **options)


def container(pen, x, base, w, h, d):
    """Инопланетный контейнер: тёмный корпус, бирюзовая защёлка, обвязка."""
    pen.box(x, base, w, h, d, HULL)
    pen.line([(x + 3, base - h + 4), (x + w - 3, base - h + 5)], (32, 30, 46))
    pen.line([(x + 3, base - 4), (x + w - 3, base - 3)], (32, 30, 46))
    pen.line([(x + w + 3, base - h + 2), (x + w + d - 3, base - h - 3)], (28, 26, 40))
    cx = x + w // 2
    pen.shape([(cx - 3, base - h + 5), (cx + 3, base - h + 5), (cx + 2, base - h + 10), (cx - 2, base - h + 10)], TEAL_DIM, 0.3)
    pen.draw.point((cx, base - h + 7), fill=(*TEAL, 255))
    pen.line([(x + 2, base - 5), (x + 2, base - h + 3)], HULL[2])


def containers():
    pen = Pen(40, 32)
    container(pen, 1, 31, 28, 20, 10)
    pen.save("container")
    pen = Pen(48, 52)
    container(pen, 1, 51, 34, 22, 12)
    container(pen, 9, 28, 22, 16, 9)
    pen.save("containers")


def console(rise, tick, name):
    """Складной компьютер: чемодан с клавишами, из него на стойке выезжает экран (rise 0..1)."""
    pen = Pen(52, 72)
    base = 71
    lift = round(24 * rise)
    if lift > 1:  # две выдвижные стойки позади клавиш
        for x in (17, 33):
            pen.shape([(x - 1, base - 13), (x + 2, base - 13), (x + 2, base - 22 - lift), (x - 1, base - 22 - lift)], METAL[1], 0.3)
    # ножки и корпус
    for x0, x1 in ((6, 3), (32, 34), (42, 47)):
        pen.line([(x0, base - 6), (x1, base)], INK, 2)
    pen.box(3, base - 4, 34, 9, 12, HULL)
    pen.shape([(7, base - 13), (36, base - 13), (45, base - 19), (16, base - 19)], (26, 26, 40), 0.4)
    rng = random.Random(3)
    for row in range(3):
        for col in range(9):
            x, y = 12 + col * 3 + (2 - row) * 2, base - 18 + row * 2
            lit = lift > 20 and rng.random() < 0.08 + 0.1 * ((tick + col + row) % 4 == 0)
            pen.draw.line([(x, y), (x + 1, y)], fill=(*(TEAL if lit else METAL[1]), 255))
    pen.shape([(8, base - 10), (14, base - 10), (14, base - 7), (8, base - 7)], TEAL_DIM, 0.2)
    pen.draw.point((31, base - 8), fill=(*(YELLOW if tick % 2 else RED), 255))
    # экран: лежит крышкой, пока не выехал
    bottom = base - 20 - lift
    height = 5 + round(17 * rise)
    pen.shape([(9, bottom + 1), (42, bottom - 3), (41, bottom - 3 - height), (10, bottom - height + 1)], HULL[2])
    if rise > 0.35:
        pen.shape([(12, bottom - 1), (39, bottom - 4), (38, bottom - 1 - height), (13, bottom - height + 3)], (14, 40, 48), 0.3)
    else:
        pen.line([(14, bottom - 2), (36, bottom - 5)], TEAL_DIM)
    if rise >= 1:  # строки бегут вверх, по краю — отметка сигнала
        rng = random.Random(9)
        lines = [rng.randint(5, 16) for _ in range(8)]
        for n in range(4):
            y = bottom - height + 6 + n * 4
            length = lines[(n + tick) % 8]
            pen.line([(15, y), (15 + length, y - length // 9)], TEAL if n == 3 else TEAL_DIM, amp=0.2)
        cx, cy, r = 33, bottom - 12, 4
        pen.draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*TEAL_DIM, 255))
        angle = tick / 4 * math.tau / 2 - 1.2
        pen.draw.line([(cx, cy), (cx + r * math.cos(angle), cy + r * math.sin(angle))], fill=(*TEAL, 255))
    pen.save(name)


def antenna(step, steps=12):
    """Мембрана связи на треноге: тугой диск в обойме дрожит, от него расходятся волны.

    Вместо радиоантенны: пришельцы говорят ультразвуком. Смотрит на восток, на город.
    """
    pen = Pen(46, 76)
    base, top = 75, 34
    for foot, shade in (((31, base - 7), METAL[1]), ((8, base - 1), METAL[0]), ((37, base), METAL[0])):
        pen.line([(22, base - 20), foot], INK, 4, 0.5)
        pen.line([(22, base - 20), foot], shade, 2, 0.5)
        pen.oval((foot[0] - 3, foot[1] - 2, foot[0] + 3, foot[1] + 1), HULL[0])
    pen.shape([(20, base - 16), (25, base - 17), (24, top), (21, top)], METAL[0], 0.3)
    pen.line([(22, base - 18), (22, top + 2)], METAL[2], amp=0.2)
    pen.box(16, base - 24, 11, 9, 5, HULL)
    pen.draw.point((20, base - 29), fill=(*TEAL, 255))
    pen.draw.point((23, base - 29), fill=(*(TEAL if step % 4 < 2 else TEAL_DIM), 255))
    cx, cy = 20, 22
    pulse = (0, 1, 1, 0)[step % 4]                      # диск чуть выгибается
    pen.oval((cx - 13, cy - 14, cx + 9, cy + 14), HULL[1])          # обойма
    pen.oval((cx - 8, cy - 13, cx + 12, cy + 13), HULL[2])
    pen.oval((cx - 6 - pulse, cy - 11, cx + 10 + pulse, cy + 11), METAL[2])   # мембрана
    pen.oval((cx - 2 - pulse, cy - 7, cx + 7 + pulse, cy + 7), METAL[1], METAL[0])
    pen.oval((cx + 1, cy - 2, cx + 4 + pulse, cy + 2), TEAL_DIM)
    for x, y in ((cx - 10, cy - 7), (cx - 10, cy + 7)):
        pen.draw.point((x, y), fill=(*METAL[2], 255))
    for n in range(2):                                   # волны бегут в сторону луча
        r = 4 + (step % 4) * 2 + n * 7
        if cx + 8 + r < 45:
            pen.draw.arc([cx + 8 - r, cy - r, cx + 8 + r, cy + r], -38, 38, fill=(*TEAL_DIM, 255))
    pen.line([(cx - 3, cy - 14), (cx - 4, 4)], INK)
    pen.oval((cx - 6, 1, cx - 2, 5), (255, 90, 80) if step in (0, 1) else RED)
    pen.save(f"antenna{step}")


def open_crate(pen, x, base, w, h, d):
    """Ящик без крышки: видно тёмное нутро; крышка прислонена рядом."""
    pen.box(x, base, w, h, d, SAND)
    rise = round(d * 0.6)
    pen.shape([(x + 3, base - h), (x + w - 2, base - h), (x + w + d - 4, base - h - rise + 1), (x + d + 1, base - h - rise + 1)],
              (44, 30, 24), 0.4)


def crate_front(pen, x, base, w, h):
    """Передняя стенка поверх того, что лежит внутри, с косой планкой."""
    pen.shape([(x, base), (x + w, base), (x + w - 1, base - h), (x + 1, base - h)], SAND[0])
    pen.shape([(x + 3, base - 2), (x + 7, base - 2), (x + w - 3, base - h + 3), (x + w - 7, base - h + 3)], SAND[1], 0.5)
    pen.line([(x + 2, base - h + 2), (x + w - 2, base - h + 3)], SAND[2])


def drill_head():
    pen = Pen(48, 58)
    base = 57
    open_crate(pen, 4, base, 28, 20, 12)
    # коронка бура: конус остриём вверх, чуть завален вбок
    pen.shape([(10, base - 18), (31, base - 20), (30, base - 28), (13, base - 27)], METAL[1])
    pen.shape([(12, base - 27), (31, base - 28), (27, base - 54)], METAL[0])
    pen.shape([(20, base - 27), (31, base - 28), (27, base - 54)], METAL[1], 0.4)
    for y, x0, x1 in ((31, 14, 30), (37, 17, 29), (43, 20, 28), (48, 23, 27)):  # винтовые канавки
        pen.line([(x0, base - y + 1), (x1, base - y - 4)], INK)
        pen.line([(x0 + 1, base - y - 1), (x1 - 1, base - y - 5)], METAL[2])
    for x in (15, 21, 27):
        pen.draw.point((x, base - 23), fill=(*YELLOW, 255))
    crate_front(pen, 4, base, 28, 20)
    pen.save("drill_head")


def pipes():
    """Штанги бура торчат из длинного ящика."""
    pen = Pen(66, 40)
    base = 39
    open_crate(pen, 6, base, 44, 13, 12)
    for y, x0, x1 in ((24, 6, 52), (19, 2, 48), (15, 10, 58)):
        top = base - y
        pen.shape([(x0, top), (x1, top - 6), (x1 + 1, top - 1), (x0 + 1, top + 5)], METAL[0])
        pen.line([(x0 + 2, top + 1), (x1 - 2, top - 5)], METAL[2], amp=0.3)
        pen.oval((x1 - 2, top - 7, x1 + 4, top), METAL[1])
        pen.draw.point((x1 + 1, top - 4), fill=(*INK[:3], 255))
        for k in (0.3, 0.62):
            x = x0 + (x1 - x0) * k
            pen.line([(x, top - 6 * k), (x + 1, top - 6 * k + 5)], INK)
    crate_front(pen, 6, base, 44, 13)
    pen.save("pipes")


def motor():
    """Привод бура: шестерня и блок с кабелем."""
    pen = Pen(48, 46)
    base = 45
    open_crate(pen, 3, base, 30, 17, 12)
    cx, cy = 14, base - 24
    teeth = []
    for k in range(20):
        r = 11 if k % 4 < 2 else 8
        a = k / 20 * math.tau + 0.2
        teeth.append((cx + r * math.cos(a), cy + r * 0.95 * math.sin(a)))
    pen.shape(teeth, METAL[0], 0.3)
    pen.oval((cx - 4, cy - 4, cx + 4, cy + 4), METAL[1])
    pen.oval((cx - 1, cy - 1, cx + 1, cy + 1), INK[:3])
    pen.box(22, base - 17, 13, 13, 6, HULL)
    pen.draw.line([(26, base - 26), (30, base - 26)], fill=(*TEAL, 255))
    pen.line([(33, base - 28), (41, base - 31), (44, base - 20), (42, base - 6)], (30, 28, 40), 2, 1.5)
    crate_front(pen, 3, base, 30, 17)
    pen.save("motor")


def bike(step, steps=8):
    """Летающий мотоцикл под тканью: торчат нос и сопло, подол и угол шевелит ветер."""
    pen = Pen(96, 50)
    base = 49
    wind = lambda shift: math.sin(step / steps * math.tau + shift)
    # упоры-бруски, на которых он стоит
    for x in (24, 68):
        pen.box(x, base, 9, 5, 7, SAND)
    # длинные вилки носа и сопло сзади
    for y in (11, 16):
        pen.shape([(2, base - y), (24, base - y - 4), (24, base - y - 1), (3, base - y + 2)], METAL[0], 0.3)
        pen.shape([(1, base - y - 2), (6, base - y - 3), (7, base - y + 2), (2, base - y + 3)], METAL[1], 0.3)
    pen.oval((80, base - 27, 94, base - 11), METAL[1])
    pen.oval((84, base - 23, 92, base - 15), (30, 40, 52))
    # ткань: горбы руля и сиденья, волнистый подол
    ridge = [(16, base - 15), (22, base - 24), (31, base - 27), (37, base - 40), (43, base - 34), (51, base - 29),
             (62, base - 34), (73, base - 32), (82, base - 28), (88, base - 17)]
    hem = []
    for n, x in enumerate(range(88, 13, -6)):
        sag = (n % 2) * 3 + wind(n * 0.9) * 1.6
        hem.append((x + wind(n * 0.7) * 0.8, base - 7 + sag - (3 if x > 80 else 0)))
    pen.shape([*ridge, *hem], TARP[0], 0.7)
    pen.shape([(38, base - 38), (43, base - 34), (51, base - 29), (62, base - 34), (73, base - 32), (60, base - 25),
               (46, base - 22)], TARP[2], 0.9, TARP[0])
    for start, end, shift in (((34, base - 30), (27, base - 7), 0.0), ((50, base - 27), (47, base - 6), 1.3),
                              ((66, base - 29), (70, base - 6), 2.6), ((80, base - 26), (84, base - 11), 3.5)):
        sway = wind(shift) * 1.4
        pen.shape([start, (end[0] + sway - 3, end[1]), (end[0] + sway + 3, end[1] - 1)], TARP[1], 0.6, TARP[1])
        pen.line([start, (end[0] + sway - 3, end[1])], TARP[3], amp=0.9)
    # верёвка крест-накрест и отогнувшийся угол
    pen.line([(24, base - 23), (45, base - 9), (63, base - 6)], (176, 158, 112), amp=1.0)
    pen.line([(75, base - 31), (64, base - 16), (46, base - 8)], (150, 134, 96), amp=1.0)
    flap = round(2 + 2.5 * wind(0.5))
    pen.shape([(17, base - 14), (27, base - 9), (13 - flap, base - 7 - flap)], TARP[2], 0.5)
    pen.save(f"bike{step}")


def work_lamp():
    """Переносной прожектор миссии: тренога и две холодные белые фары."""
    pen = Pen(34, 62)
    base = 61
    for foot in ((5, base - 2), (28, base), (20, base - 8)):
        pen.line([(17, base - 16), foot], INK, 3, 0.5)
        pen.line([(17, base - 16), foot], METAL[1], 1, 0.5)
    pen.shape([(16, base - 14), (19, base - 14), (18, base - 46), (16, base - 46)], METAL[0], 0.3)
    pen.line([(7, base - 45), (27, base - 48)], INK, 3)
    for x, y in ((1, base - 46), (19, base - 49)):
        pen.box(x, y + 1, 10, 9, 4, HULL)
        pen.shape([(x + 2, y - 1), (x + 8, y - 1), (x + 8, y - 6), (x + 2, y - 6)], (206, 244, 255), 0.2)
    pen.line([(17, base - 30), (24, base - 22), (22, base - 6), (31, base - 2)], (30, 28, 40), 1, 1.4)
    pen.save("work_lamp")


def drone(n, view=""):
    """Дрон: летающий диск — это двигатель, а сверху выпирает промышленная камера."""
    pen = Pen(30, 23)
    pen.img = Image.new("RGBA", (23, 18))
    pen.draw = Scaled(ImageDraw.Draw(pen.img), 0.75)
    pen.oval([1, 12, 28, 20], HULL[0])                      # низ диска
    pen.oval([1, 10, 28, 17], HULL[1])                      # верх диска
    pen.oval([6, 11, 23, 16], HULL[0])
    for x, y in ((7, 19), (15, 20), (22, 19)):              # свечение из-под кромки
        pen.draw.line([(x - 1, y), (x + 1, y)], fill=(*TEAL, 255) if (x // 7 + n) % 2 else (*TEAL_DIM, 255))
    pen.shape([(11, 14), (19, 14), (17, 11), (12, 11)], METAL[0], 0.2)     # опора камеры
    pen.box(8, 11, 11, 7, 4, (METAL[0], HULL[0], METAL[1]))                # корпус камеры
    pen.shape([(19, 5), (23, 5), (23, 10), (19, 10)], HULL[1], 0.2)        # объектив торчит вперёд
    pen.shape([(23, 4), (26, 4), (26, 11), (23, 11)], METAL[1], 0.2)
    pen.draw.rectangle([25, 6, 25, 9], fill=(*TEAL, 255))
    pen.draw.point((11, 7), fill=(*RED, 255))
    pen.line([(8, 7), (5, 9), (6, 13)], INK, 1, 0.6)        # кабель
    pen.save(f"drone{view}{n}")  # камера пока одна на все стороны; влево игра зеркалит


def drone_box(opened):
    pen = Pen(40, 34)
    base = 33
    pen.box(1, base, 26, 16, 11, HULL)
    pen.line([(4, base - 11), (24, base - 10)], (32, 30, 46))
    if opened:  # крышка откинута назад, внутри темно
        pen.shape([(3, base - 17), (27, base - 17), (36, base - 23), (12, base - 23)], (20, 18, 30), 0.3)
        pen.shape([(12, base - 23), (36, base - 23), (38, base - 32), (15, base - 31)], HULL[2], 0.6)
    else:
        pen.shape([(12, base - 16), (18, base - 16), (17, base - 12), (13, base - 12)], TEAL_DIM, 0.3)
    pen.save("drone_box_open" if opened else "drone_box")


def drone_pad():
    """Постамент оператора: стойка с наклонным экраном и двумя рычажками."""
    pen = Pen(26, 36)
    pen.shape([(5, 35), (21, 35), (18, 30), (8, 30)], HULL[0], 0.3)
    pen.shape([(11, 31), (15, 31), (15, 16), (11, 16)], METAL[0], 0.3)
    pen.shape([(2, 17), (24, 17), (22, 7), (4, 7)], HULL[1], 0.5)
    pen.shape([(6, 14), (20, 14), (19, 9), (7, 9)], TEAL_DIM, 0.3)
    pen.line([(8, 12), (13, 11), (18, 12)], TEAL, 1, 0.8)
    for x in (6, 19):
        pen.line([(x, 17), (x, 13)], METAL[1], 2, 0.2)
        pen.draw.point((x, 12), fill=(*RED, 255))
    pen.save("drone_pad")


def cable():
    """Кабель на снегу от компьютера к антенне."""
    pen = Pen(96, 40)
    path = [(2, 30), (18, 35), (34, 28), (44, 33), (58, 27), (66, 33), (78, 29), (93, 31)]
    pen.line(path, (34, 34, 52), 2, 1.8)
    pen.line([(x, y - 1) for x, y in path], (108, 112, 140, 150), 1, 1.8)
    pen.save("cable")


def main():
    os.makedirs(OUT, exist_ok=True)
    containers()
    for n in range(8):  # экран выезжает
        t = n / 7
        console(t * t * (3 - 2 * t) if n < 7 else 0.999, 0, f"console_open{n}")
    for n in range(8):
        console(1, n, f"console{n}")
    for n in range(12):
        antenna(n)
    for n in range(8):
        bike(n)
    drill_head()
    pipes()
    motor()
    work_lamp()
    cable()
    for n in range(2):
        for view in ("", "_right", "_back"):
            drone(n, view)
    drone_box(False)
    drone_box(True)
    drone_pad()


if __name__ == "__main__":
    main()
