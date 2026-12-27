"""Инопланетные фонарики на поляне: сами стойки и их расстановка.

В `torch.png` круг света нарисован прямо в картинке, поэтому берём только непрозрачные
пиксели, а свет и тени считает шейдер (`light.NightLight`).
"""
import math
import random

import arcade
from PIL import Image

from src.forest import PATHS
from src.pixel import WORLD_SCALE


def positions(center, keep_clear):
    """Разброс фонариков: у лагеря, вокруг поляны и вдоль дорог. Всегда один и тот же."""
    rng = random.Random(7)
    cx, cy = center
    points = []

    def place(x, y, gap=330):
        if all(math.dist((x, y), p) > gap for p in points) and all(math.dist((x, y), p) > 260 for p in keep_clear):
            points.append((x, y))

    for radius, count in ((800, 6), (1700, 11)):  # лагерь, потом вся поляна
        for _ in range(200):
            if len(points) >= count:
                break
            angle, r = rng.uniform(0, math.tau), radius * math.sqrt(rng.uniform(0.04, 1))
            place(cx + r * math.cos(angle), cy + r * math.sin(angle), 520)
    for path in PATHS:  # вдоль троп, то с одной стороны, то с другой
        travelled, next_at = 0.0, rng.uniform(300, 700)
        for (ax, ay, half), (bx, by, _) in zip(path, path[1:]):
            step = math.hypot(bx - ax, by - ay)
            travelled += step
            far = math.dist((bx, by), center)
            if step and 2200 < far < 4600 and travelled >= next_at:
                side = rng.choice((-1, 1)) * half * rng.uniform(0.35, 0.75)
                place(bx - (by - ay) / step * side, by + (bx - ax) / step * side)
                next_at = travelled + rng.uniform(800, 1300)
    return points


def make_lamps(points):
    image = Image.open("resources/buildings/torch.png").convert("RGBA")
    image.putalpha(image.getchannel("A").point(lambda a: 255 if a == 255 else 0))
    box = image.getbbox()
    texture = arcade.Texture(image.crop(box))
    lamps = arcade.SpriteList()
    for x, y in points:  # (x, y) это место, где стойка стоит на земле
        lamp = arcade.Sprite(texture, scale=WORLD_SCALE)
        lamp.center_x, lamp.center_y = x, y + texture.height * WORLD_SCALE / 2
        lamps.append(lamp)
    return lamps
