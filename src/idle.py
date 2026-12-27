"""Редкие движения стоящих пришельцев: не по кругу, а время от времени, у каждого своё.

Кадры рисует `scripts/make_crew_art.py` в resources/persons/idle/.
"""
import random

import arcade

PATH = "resources/persons/idle/"
PAUSE = (3.5, 7.0)  # сколько секунд стоит спокойно между движениями
# имя -> [(кадр, сколько держать)]; кадр None — обычная стойка
MOVES = {
    "urk": [("left", .2), (None, .08), ("right", .2), (None, .08), ("left", .2)],     # качает головой
    "sor": [("1", .14), ("2", .3), ("1", .14), (None, .2), ("1", .14), ("2", .3), ("1", .14)],  # водит ногой
    "ness": [("1", .6)],                                                             # чуть приседает
}


class Fidget:
    def __init__(self, sprite, name):
        self.sprite, self.name = sprite, name
        self.load(f"{PATH}{name}_", sprite.texture)
        self.queue, self.left = [], random.uniform(1.0, PAUSE[1])  # чтобы не начали разом

    def load(self, prefix, rest):
        """Стойка и кадры движений; у одетых по-людски они свои."""
        self.rest = rest
        frames = {key: arcade.load_texture(f"{prefix}{key}.png") for key, _ in MOVES[self.name] if key}
        self.steps = [(frames.get(key, rest), seconds) for key, seconds in MOVES[self.name]]

    def update(self, delta_time):
        self.left -= delta_time
        if self.left > 0:
            return
        if not self.queue:
            if self.sprite.texture is not self.rest:  # движение кончилось
                self.sprite.texture, self.left = self.rest, random.uniform(*PAUSE)
                return
            self.queue = list(self.steps)
        self.sprite.texture, self.left = self.queue.pop(0)
