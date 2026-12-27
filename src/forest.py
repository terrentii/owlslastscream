"""Поляна и три тропы в лесу: где можно ходить и где растут ёлки.

Проходимое задано геометрией, а не стенами: проверка стоит одинаково при любом числе
деревьев. Отдельные ёлки на поляне добавляют свои круги у ствола.
"""
import math
import random

import arcade

from src.pixel import WORLD_SCALE

CENTER = 640, 360
CLEARING = 1950          # средний радиус поляны
# тропы нарисованы по точкам: (направление, градусы; [(удаление от центра, увод вбок)])
ROADS = (
    (0, ((1500, 0), (1950, 30), (2500, 300), (3300, 90), (3900, -230), (4600, 0), (5300, 30), (6000, -40))),
    (120, ((1500, 0), (1950, -60), (2450, -360), (3200, -130), (3900, 340), (4700, 250), (5400, -90), (6000, -160))),
    (240, ((1500, 0), (1950, 50), (2500, 260), (3150, 430), (3900, 60), (4600, -290), (5300, -210), (6000, -80))),
)
ROAD_HALF = 235          # средняя полуширина тропы
EDGE = 5600              # до какого удаления от центра растёт лес
TRUNK = 36               # радиус ствола одиночной ёлки
CELL = 384               # клетка для быстрого поиска видимых ёлок
SIDE, BELOW, ABOVE = 700, 900, 500  # запас прорисовки за краями экрана
TREES = "resources/pixel/trees/spruce_{}_{}.png"


def _spline(points, step=8):
    """Плавная кривая (Катмулл — Ром) через все точки."""
    points = [points[0], *points, points[-1]]
    for p0, p1, p2, p3 in zip(points, points[1:], points[2:], points[3:]):
        for n in range(step):
            t = n / step
            yield tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                               + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3))


def _road(angle, points, phase):
    """Тропа в мире: [(x, y, полуширина)]; ширина гуляет, у поляны — раструб."""
    ux, uy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    line = []
    for along, side in _spline(points):
        half = ROAD_HALF + 45 * math.sin(along / 260 + phase) + 30 * math.sin(along / 97 + phase * 3)
        half += 170 * max(0.0, 1 - abs(along - 1900) / 650)
        line.append((CENTER[0] + ux * along - uy * side, CENTER[1] + uy * along + ux * side, half))
    return line


PATHS = [_road(angle, points, phase) for phase, (angle, points) in enumerate(ROADS)]
# отрезки разложены по клеткам: проверка точки не перебирает все тропы
BUCKET, REACH = 600, 500
_segments = {}
for path in PATHS:
    for (ax, ay, ah), (bx, by, bh) in zip(path, path[1:]):
        for i in range(int((min(ax, bx) - REACH) // BUCKET), int((max(ax, bx) + REACH) // BUCKET) + 1):
            for j in range(int((min(ay, by) - REACH) // BUCKET), int((max(ay, by) + REACH) // BUCKET) + 1):
                _segments.setdefault((i, j), []).append((ax, ay, bx - ax, by - ay, ah, bh - ah))


def clear_depth(x, y):
    """Насколько точка внутри открытого места (отрицательно: в чаще)."""
    dx, dy = x - CENTER[0], y - CENTER[1]
    angle = math.atan2(dy, dx)  # край поляны неровный, а не по циркулю
    depth = CLEARING + 110 * math.sin(3 * angle + 1) + 70 * math.sin(7 * angle) - math.hypot(dx, dy)
    for ax, ay, sx, sy, half, grow in _segments.get((int(x // BUCKET), int(y // BUCKET)), ()):
        t = max(0.0, min(1.0, ((x - ax) * sx + (y - ay) * sy) / (sx * sx + sy * sy or 1)))
        depth = max(depth, half + grow * t - math.hypot(x - ax - sx * t, y - ay - sy * t))
    return depth


class Forest:
    def __init__(self, keep_clear, depth=clear_depth, more=(), alone=14):
        """keep_clear: список (x, y, радиус), где одиночные ёлки не растут.

        depth(x, y) — насколько точка на открытом месте; more — ещё прямоугольники (x0, y0, x1, y1),
        где растёт лес сверх круга у поляны.
        """
        self.depth = depth
        rng = random.Random(21)
        textures = {}
        self.cells, self.alone = {}, []

        def plant(x, y, height, shadow):
            key = rng.randint(1, 3), height
            if key not in textures:
                textures[key] = arcade.load_texture(TREES.format(*key))
            texture = textures[key]
            x, y = round(x / 3) * 3, round(y / 3) * 3  # по пиксельной сетке
            tree = arcade.Sprite(texture, scale=WORLD_SCALE)
            tree.center_x, tree.center_y = x, y + texture.height * WORLD_SCALE / 2
            tree.base, tree.shadow = y, shadow
            self.cells.setdefault((x // CELL, y // CELL), []).append(tree)
            return tree

        # чаща: сетка со случайным сдвигом
        spans = [(CENTER[0] - EDGE, CENTER[1] - EDGE, CENTER[0] + EDGE, CENTER[1] + EDGE), *more]
        for x0, y0, x1, y1 in spans:
            row, y = 0, y0
            while y < y1:
                x = x0 + (row % 2) * 70
                while x < x1:
                    px, py = x + rng.uniform(-45, 45), y + rng.uniform(-30, 30)
                    x += 140
                    here = depth(px, py)
                    if here > -40 or rng.random() < 0.06:
                        continue
                    if depth(px, py + 260) > 0:  # южная кромка: низкие, чтобы не прятать проход
                        height = rng.choice((44, 54, 54, 80))
                    else:
                        height = rng.choice((80, 100, 100, 116, 132))
                    plant(px, py, height, here > -170 and rng.random() < 0.35)  # тени только у крайних
                y += 108
                row += 1

        # одиночные ёлки на поляне: их можно обойти кругом
        taken = list(keep_clear)
        for _ in range(600):
            if len(self.alone) >= alone:
                break
            angle, r = rng.uniform(0, math.tau), rng.uniform(550, CLEARING - 200)
            x, y = CENTER[0] + r * math.cos(angle), CENTER[1] + r * math.sin(angle)
            if all(math.hypot(x - a, y - b) > c for a, b, c in taken):
                self.alone.append(plant(x, y, rng.choice((80, 100, 116)), True))
                taken.append((x, y, 330))

    def free(self, x, y):
        """Можно ли стоять ногами в точке."""
        if self.depth(x, y) < 0:
            return False
        return all(math.hypot(x - t.center_x, (y - t.base) * 1.5) > TRUNK for t in self.alone)

    def visible(self, left, bottom, right, top):
        """Ёлки, чьи картинки могут попасть в прямоугольник мира."""
        found = []
        # запас с лихвой: ёлка не должна пропадать, пока виден хоть её краешек или тень
        for cx in range(int((left - SIDE) // CELL), int((right + SIDE) // CELL) + 1):
            for cy in range(int((bottom - BELOW) // CELL), int((top + ABOVE) // CELL) + 1):
                found += [t for t in self.cells.get((cx, cy), ())
                          if left - SIDE < t.center_x < right + SIDE and bottom - BELOW < t.base < top + ABOVE]
        return found
