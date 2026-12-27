"""Поляна и три дороги в лесу: где можно ходить и где растут ёлки.

Проходимое задано геометрией, а не стенами: проверка стоит одинаково при любом числе
деревьев. Отдельные ёлки на поляне добавляют свои круги у ствола.
"""
import math
import random

import arcade

from src.pixel import WORLD_SCALE

CENTER = 640, 360
CLEARING = 1950          # радиус поляны
ROADS = (0, 120, 240)    # направления дорог, градусы
ROAD_HALF, ROAD_LENGTH = 340, 6000
EDGE = 5600              # до какого удаления от центра растёт лес
TRUNK = 36               # радиус ствола одиночной ёлки
CELL = 384               # клетка для быстрого поиска видимых ёлок
TREES = "resources/pixel/trees/spruce_{}_{}.png"


def clear_depth(x, y):
    """Насколько точка внутри открытого места (отрицательно: в чаще)."""
    dx, dy = x - CENTER[0], y - CENTER[1]
    depth = CLEARING - math.hypot(dx, dy)
    for road in ROADS:
        ux, uy = math.cos(math.radians(road)), math.sin(math.radians(road))
        along = dx * ux + dy * uy
        if 0 < along < ROAD_LENGTH:
            depth = max(depth, ROAD_HALF - abs(dy * ux - dx * uy))
    return depth


class Forest:
    def __init__(self, keep_clear):
        """keep_clear: список (x, y, радиус), где одиночные ёлки не растут."""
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
        row, y = 0, CENTER[1] - EDGE
        while y < CENTER[1] + EDGE:
            x = CENTER[0] - EDGE + (row % 2) * 70
            while x < CENTER[0] + EDGE:
                px, py = x + rng.uniform(-45, 45), y + rng.uniform(-30, 30)
                x += 140
                depth = clear_depth(px, py)
                if depth > -40 or rng.random() < 0.06:
                    continue
                if clear_depth(px, py + 260) > 0:  # южная кромка: низкие, чтобы не прятать проход
                    height = rng.choice((44, 54, 54, 80))
                else:
                    height = rng.choice((80, 100, 100, 116, 132))
                plant(px, py, height, depth > -170 and rng.random() < 0.35)  # тени только у крайних
            y += 108
            row += 1

        # одиночные ёлки на поляне: их можно обойти кругом
        taken = list(keep_clear)
        for _ in range(600):
            if len(self.alone) >= 14:
                break
            angle, r = rng.uniform(0, math.tau), rng.uniform(550, CLEARING - 200)
            x, y = CENTER[0] + r * math.cos(angle), CENTER[1] + r * math.sin(angle)
            if all(math.hypot(x - a, y - b) > c for a, b, c in taken):
                self.alone.append(plant(x, y, rng.choice((80, 100, 116)), True))
                taken.append((x, y, 330))

    def free(self, x, y):
        """Можно ли стоять ногами в точке."""
        if clear_depth(x, y) < 0:
            return False
        return all(math.hypot(x - t.center_x, (y - t.base) * 1.5) > TRUNK for t in self.alone)

    def visible(self, left, bottom, right, top):
        """Ёлки, чьи картинки могут попасть в прямоугольник мира."""
        found = []
        for cx in range(int((left - 180) // CELL), int((right + 180) // CELL) + 1):
            for cy in range(int((bottom - 420) // CELL), int(top // CELL) + 1):
                found += [t for t in self.cells.get((cx, cy), ())
                          if left - 180 < t.center_x < right + 180 and bottom - 420 < t.base < top + 30]
        return found
