"""Снег на пиксельном холсте: постоянный набор хлопьев с глубиной и ветром."""
import math
import random

import arcade

MARGIN = 4


class Snow:
    def __init__(self, width, height, amount):
        self.width, self.height = width, height
        self.amount = amount  # хлопьев на холст 320x180
        self.time = 0.0
        self.last_camera = None
        self.sprites = arcade.SpriteList()
        self.flakes = []  # [x, y, глубина 0..1, фаза покачивания]
        self._fill()

    def _fill(self):
        """Держит одинаковую плотность снега на любом размере холста."""
        target = min(1200, int(self.amount * self.width * self.height / (320 * 180)))
        while len(self.flakes) > target:
            self.flakes.pop()
            self.sprites.pop()
        while len(self.flakes) < target:  # сразу по всему экрану, а не только сверху
            depth = random.random() ** 2
            self.flakes.append([random.uniform(0, self.width), random.uniform(0, self.height),
                                depth, random.uniform(0, math.tau)])
            size = 2 if depth > 0.85 else 1  # только целые пиксели
            self.sprites.append(arcade.SpriteSolidColor(
                size, size, color=(255, 255, 255, int(90 + 150 * depth))))

    def set_amount(self, amount):
        self.amount = amount
        self._fill()

    def resize(self, width, height):
        for flake in self.flakes:
            flake[0] *= width / self.width
            flake[1] *= height / self.height
        self.width, self.height = width, height
        self._fill()

    def update(self, delta_time, camera=None, zoom=1.0):
        """camera: позиция игровой камеры, чтобы снег оставался в мире, а не на стекле."""
        dt = min(delta_time, 0.05)  # после подвисания снег не должен прыгать
        self.time += dt
        wind = -5 + 5 * math.sin(self.time * 0.13) + 3 * math.sin(self.time * 0.37 + 1.3)
        shift_x = shift_y = 0.0
        if camera is not None:
            if self.last_camera is not None:
                shift_x = (camera[0] - self.last_camera[0]) * zoom
                shift_y = (camera[1] - self.last_camera[1]) * zoom
            self.last_camera = (camera[0], camera[1])
        span_x, span_y = self.width + 2 * MARGIN, self.height + 2 * MARGIN
        for flake, sprite in zip(self.flakes, self.sprites):
            depth = flake[2]
            near = 0.4 + 0.6 * depth  # ближние хлопья быстрее: получается объём
            flake[0] += wind * near * dt - shift_x * near
            flake[1] -= (7 + 15 * depth) * dt + shift_y * near
            flake[0] = (flake[0] + MARGIN) % span_x - MARGIN
            flake[1] = (flake[1] + MARGIN) % span_y - MARGIN
            sway = math.sin(self.time * 1.4 + flake[3]) * (1 + 2 * depth)
            half = sprite.width / 2
            sprite.position = math.floor(flake[0] + sway) + half, math.floor(flake[1]) + half

    def draw(self):
        self.sprites.draw(pixelated=True)
