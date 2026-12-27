"""Объёмные модели из плоских картинок: кубик на пиксель. Их можно облететь со всех сторон.

Предметы «надуваются» из одной картинки, корабль строится из тех же шаров, что и в прологе. Модель — {(x, y, z): цвета граней}:
x — вправо, y — вглубь (лицо смотрит в -y), z — вверх.
"""
import math
from functools import lru_cache

from PIL import Image

from src.ship3d import BODY, FLAT, GLASS, LIGHTS, OUTLINE, PARTS, SEAM, YELLOW

# направление грани -> во сколько раз темнее (свет сверху спереди); порядок: -x, +x, -y, +y, -z, +z
# спереди и сзади цвета ровно как в рисунке; бока и низ чуть темнее, чтобы читался объём
FACES = (((-1, 0, 0), 0.9), ((1, 0, 0), 0.86), ((0, -1, 0), 1.0), ((0, 1, 0), 1.0), ((0, 0, -1), 0.75),
         ((0, 0, 1), 1.0))
GLOWING = ((255, 252, 150), (130, 235, 200), (232, 214, 60), (255, 0, 0), (251, 255, 0), (240, 255, 53))


def _near(value):
    """Не round(): тот округляет половинки к чётному, и столбцы кубиков слипаются со щелями."""
    return math.floor(value + 0.5)


def _load(path):
    return Image.open(path).convert("RGBA")


def _solid(image):
    px = image.load()
    return {(x, y): px[x, y][:3] for y in range(image.height) for x in range(image.width) if px[x, y][3] > 200}


def _soft(solid):
    """Для боков и верха: чёрный контур рисунка заменяется соседним цветом, иначе бока полосатые."""
    found = {}
    near = sorted(((i, j) for i in range(-2, 3) for j in range(-2, 3) if i or j), key=lambda d: d[0] ** 2 + d[1] ** 2)
    for (x, y), color in solid.items():
        if sum(color) < 80:
            color = next((c for i, j in near if (c := solid.get((x + i, y + j))) and sum(c) >= 80), color)
        found[x, y] = color
    return found


def puffy(image, depth, flat=False):
    """Предмет из одной картинки: flat — ровный брусок толщиной 2*depth, иначе округлый к краям."""
    solid = _solid(image)
    left, _, right, bottom = image.getbbox()
    axis = (left + right - 1) / 2
    reach = {p: depth for p in solid}
    if not flat:
        edge = [p for p in solid if any((p[0] + i, p[1] + j) not in solid for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        reach = {p: 1 for p in edge}
        front = edge
        for level in range(2, depth + 1):
            front = [q for p in front for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))
                     if (q := (p[0] + i, p[1] + j)) in solid and q not in reach]
            reach.update({p: level for p in front})
    soft = _soft(solid)
    return {(_near(x - axis), y, bottom - 1 - py): (soft[x, py], soft[x, py], color, color, soft[x, py], soft[x, py])
            for (x, py), color in solid.items() for y in range(-reach.get((x, py), depth), reach.get((x, py), depth))}


@lru_cache(maxsize=1)
def ship(length=170, step=2, yaw=35):
    """Корабль на поляне из своих шаров; шаг — сколько пикселей в кубике."""
    unit = length / 2
    cos, sin = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    sun = (0.45, 0.72, 0.53)

    def inside(x, y, z):
        for material, c, r in PARTS:
            if ((x - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2 <= 1:
                return material, c, r
        return None

    def color(x, y, z, material, c, r):
        normal = [(v - o) / e ** 2 for v, o, e in zip((x, y, z), c, r)]
        lit = sum(n * s for n, s in zip(normal, sun)) / math.sqrt(sum(n * n for n in normal) or 1)
        if material == "glass":
            return GLASS[0 if lit < 0.05 else 1 if lit < 0.5 else 2 if lit < 0.86 else 3]
        if any((x - a) ** 2 + (y - b) ** 2 + (z - d) ** 2 < 0.016 for a, b, d in LIGHTS):
            return YELLOW
        if x < -0.97 and abs(y) < 0.13:
            return (130, 235, 200)
        if z > 0 and -0.46 < x < 0.26 and -0.52 < y < 0.24 and min(x + 0.46, 0.26 - x, 0.24 - y) < 0.035:
            return OUTLINE
        level = int(lit > 0.35)
        return SEAM[level] if abs(z) < 0.08 and y > 0 else BODY[level]

    half = int(unit * 1.2 / step)
    lowest = min(c[1] - r[1] for _, c, r in PARTS) * FLAT
    model = {}
    for i in range(-half, half):
        for j in range(-half, half):
            for k in range(0, half):
                # кубик мира -> координаты корабля: поворот на yaw, x нос, y верх, z борт к зрителю
                wx, wy, height = (i + 0.5) * step / unit, (j + 0.5) * step / unit, (k + 0.5) * step / unit
                x, z = wx * cos + wy * sin, wx * sin - wy * cos
                y = (height + lowest * 0.85) / FLAT  # чуть осел в снег
                found = inside(x, y, z)
                if found:
                    model[i, j, k] = (color(x, y, z, *found),) * 6
    return model, step


def mesh(model, size):
    """Только наружные грани, соседние одного цвета склеены: [(четыре угла, цвет)] от основания модели."""
    planes = {}  # (направление, слой) -> {(a, b): цвет}
    for cell, colors in model.items():
        x, y, z = cell
        for index, ((dx, dy, dz), shade) in enumerate(FACES):
            if (x + dx, y + dy, z + dz) in model:
                continue
            color = colors[index]
            if color not in GLOWING:  # огни не темнеют
                color = tuple(min(255, round(v * shade)) for v in color)
            axis = index // 2
            a, b = (cell[n] for n in range(3) if n != axis)
            planes.setdefault((index, cell[axis]), {})[a, b] = color

    faces = []
    for (index, layer), cells in planes.items():
        axis, positive = index // 2, index % 2
        first, second = (n for n in range(3) if n != axis)
        low = lambda n, value: value - (0.5 if n < 2 else 0)  # по x и y кубик центрован, по z стоит
        used = set()
        for a, b in sorted(cells, key=lambda k: (k[1], k[0])):
            if (a, b) in used:
                continue
            color, width, height = cells[a, b], 1, 1
            while cells.get((a + width, b)) == color and (a + width, b) not in used:
                width += 1
            while all(cells.get((a + i, b + height)) == color and (a + i, b + height) not in used
                      for i in range(width)):
                height += 1
            used.update((a + i, b + j) for i in range(width) for j in range(height))
            corners = []
            for across, up in ((0, 0), (1, 0), (1, 1), (0, 1)):
                point = [0.0, 0.0, 0.0]
                point[axis] = (low(axis, layer) + positive) * size
                point[first] = (low(first, a) + across * width) * size
                point[second] = (low(second, b) + up * height) * size
                corners.append(tuple(point))
            faces.append((corners, color))
    return faces
