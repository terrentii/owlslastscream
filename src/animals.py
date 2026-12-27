"""Белки: выбегают из ёлки, сидят на поляне и убегают обратно; от героя удирают.

В ёлке и в чаще зверька не видно. Герою туда хода нет, а им можно.
"""
import math
import random

import arcade

from src.forest import CENTER, CLEARING, clear_depth
from src.pixel import WORLD_SCALE

ART = "resources/animals/"
THICKET = -90          # глубже этого в лесу зверёк скрыт за ёлками
SHIP = 330, 230        # полуширина и полувысота корабля: его обегают
# вид: сколько их, кадров бега и отдыха, скорость, скорость бегства, с какого расстояния пугается
KINDS = {"squirrel": (3, 8, 2, 250, 370, 200)}


class Animal(arcade.Sprite):
    def __init__(self, kind, trees, free, rng):
        """trees: [(x, y)] подножия ёлок; free(x, y) — нет ли там техники и ящиков."""
        _, run, sit, self.speed, self.scared_speed, self.fear = KINDS[kind]
        load = lambda state, count: [arcade.load_texture(f"{ART}{kind}_{state}{n}.png") for n in range(count)]
        right = {"run": load("run", run), "sit": load("sit", sit)}
        self.frames = {1: right, -1: {k: [t.flip_left_right() for t in v] for k, v in right.items()}}
        super().__init__(right["sit"][0], scale=WORLD_SCALE)
        self.kind, self.trees, self.free, self.rng = kind, trees, free, rng
        self.feet = rng.choice(trees)
        self.target, self.state, self.wait = self.feet, "hidden", rng.uniform(0, 5)
        self.side, self.clock, self.scared = 1, 0.0, False
        self.gone = True
        self._place()

    def _place(self):
        x, y = self.feet
        self.position = x, y + self.height / 2

    def clear_way(self, a, b):
        steps = max(1, int(math.dist(a, b) // 40))
        for n in range(steps + 1):
            x, y = (p + (q - p) * n / steps for p, q in zip(a, b))
            if not self.free(x, y) or (abs(x) < SHIP[0] and abs(y) < SHIP[1]):
                return False
        return True

    def tree(self, near, away_from=None):
        """Ближняя ёлка, до которой можно добежать; away_from — только прочь от этой точки."""
        options = sorted(self.trees, key=lambda t: math.dist(t, near))
        if away_from:
            gap = math.dist(near, away_from)
            options = [t for t in options if math.dist(t, away_from) > gap + 100]
        options = [t for t in options[:12] if self.clear_way(near, t)]
        return self.rng.choice(options[:4]) if options else self.rng.choice(self.trees)

    def spot(self):
        """Случайное место на поляне, до которого можно добежать."""
        for _ in range(12):
            angle = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(150, 800)
            point = self.feet[0] + r * math.cos(angle), self.feet[1] + r * math.sin(angle)
            if math.dist(point, CENTER) < CLEARING - 150 and self.clear_way(self.feet, point):
                return point
        return None

    def go(self, target, scared=False):
        self.target, self.state, self.scared = target, "run", scared

    def update(self, delta_time, hero):
        self.clock += delta_time
        self.wait -= delta_time
        if self.state != "hidden" and not self.scared and math.dist(self.feet, hero) < self.fear:
            self.go(self.tree(self.feet, away_from=hero), scared=True)

        if self.state == "hidden":
            if self.wait <= 0:  # выглянуть; чаще там, где герой может это увидеть
                if self.rng.random() < 0.6:
                    around = [t for t in self.trees if 500 < math.dist(t, hero) < 1300]
                    self.feet = self.rng.choice(around or self.trees)
                point = self.spot()
                if point and math.dist(self.feet, hero) > self.fear:
                    self.go(point)
                else:
                    self.wait, self.feet = 1.0, self.rng.choice(self.trees)  # отсюда не выбраться: другая ёлка
        elif self.state == "sit":
            if self.wait <= 0:
                point = self.spot() if self.rng.random() < 0.4 else None
                self.go(point or self.tree(self.feet))
        else:
            dx, dy = self.target[0] - self.feet[0], self.target[1] - self.feet[1]
            left = math.hypot(dx, dy)
            step = (self.scared_speed if self.scared else self.speed) * delta_time
            if abs(dx) > 8:
                self.side = 1 if dx > 0 else -1
            if step >= left:
                self.feet = self.target
                if self.scared or self.target in self.trees:
                    self.state, self.wait, self.scared = "hidden", self.rng.uniform(2, 9), False
                else:
                    self.state, self.wait = "sit", self.rng.uniform(1.5, 5)
            else:
                self.feet = self.feet[0] + dx / left * step, self.feet[1] + dy / left * step

        self.gone = self.state == "hidden" or clear_depth(*self.feet) < THICKET
        frames = self.frames[self.side]["run" if self.state == "run" else "sit"]
        speed = 18 if self.state == "run" else 2.5
        self.texture = frames[int(self.clock * speed) % len(frames)]
        self._place()

class Wildlife:
    def __init__(self, forest, free, seed=None):
        rng = random.Random(seed)
        # одиночные ёлки и кромка леса
        trees = [(t.center_x, t.base) for t in forest.alone]
        trees += [(t.center_x, t.base) for cell in forest.cells.values() for t in cell
                  if t not in forest.alone and -200 < clear_depth(t.center_x, t.base)
                  and math.dist((t.center_x, t.base), CENTER) < CLEARING + 900]
        self.all = [Animal(kind, trees, free, rng) for kind, spec in KINDS.items() for _ in range(spec[0])]

    def update(self, delta_time, hero):
        for animal in self.all:
            animal.update(delta_time, hero)

    def seen(self):
        return [a for a in self.all if not a.gone]
