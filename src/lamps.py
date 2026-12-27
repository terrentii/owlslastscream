"""Инопланетные фонарики на поляне: сами стойки и их расстановка.

В `torch.png` круг света нарисован прямо в картинке, поэтому берём только непрозрачные
пиксели, а свет и тени считает шейдер (`light.NightLight`).
"""
import math
import random

import arcade
from PIL import Image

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
    for road in (0, 120, 240):
        dx, dy = math.cos(math.radians(road)), math.sin(math.radians(road))
        distance = 2200 + rng.uniform(0, 400)
        while distance < 4600:
            side = rng.choice((-1, 1)) * rng.uniform(90, 300)
            place(cx + dx * distance - dy * side, cy + dy * distance + dx * side)
            distance += rng.uniform(900, 1500)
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
