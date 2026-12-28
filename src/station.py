"""Подстанция на восточной окраине: забор с калиткой и лазом, сторожка, трансформаторы, ЛЭП.

Без логики вылазки (она в `src/mission.py`): где что стоит, где не пройти и что открыто.
"""
import arcade

from src.light import Light
from src.pixel import WORLD_SCALE

ART = "resources/station/"
CENTER = 14050, 680
ROAD_FROM = 13130, 340                       # где кончается дорога из посёлка
X0, X1, Y0, Y1 = 13480, 14620, 330, 1030
PITCH = 114                                  # шаг звеньев забора
HOLE = X0 + PITCH * 6 + 57, Y0               # лаз в южной стороне
WICKET = X0, 520
BOOTH = 13660, 870
BIG, SMALL, PORTAL = (14000, 640), (14420, 520), (14560, 700)
POLES = tuple((14700 + 540 * n, 700) for n in range(6))
WARM = (1.0, 0.8, 0.5)
SIDE = ("fence_side", "gate", "wicket")      # стороны с севера на юг
FLAT = ("fence", "hole", *SIDE)              # в виде с дрона это стенки по `walls()`, а не объёмные модели
STEP = 100                                   # шаг звеньев на боковых сторонах


def prop(name, x, y):
    sprite = arcade.Sprite(f"{ART}{name}.png", scale=WORLD_SCALE)
    sprite.position = x, y + sprite.height / 2
    return sprite


class Station:
    def __init__(self):
        self.art = []                        # (спрайт, картинка) — для вида с дрона
        add = self._add
        for n in range(10):
            x = X0 + 57 + PITCH * n
            add("fence", x, Y1)
            if n == 6:
                self.hole = add("hole", x, Y0)
            else:
                add("fence", x, Y0)
        for y in range(Y0, Y1, STEP):
            add("fence_side", X1, y)
        for y in (Y0, Y0 + 40, 930):         # между ними калитка и ворота
            add("fence_side", X0, y)
        self.wicket = add("wicket", X0, 470)
        add("gate", X0, 570)
        self.booth = add("booth", *BOOTH)
        self.big, self.small = add("transformer_big", *BIG), add("transformer_small", *SMALL)
        add("wire_portal", *PORTAL)
        for x, y in POLES:
            add("wire_pole", x + 258, y)     # опора нарисована у левого края пролёта
        self.textures = {name: arcade.load_texture(f"{ART}{name}.png")
                         for name in ("booth", "booth_awake", "wicket", "wicket_open", "hole", "hole_open")}
        self.road = prop("road", ROAD_FROM[0] + 175, ROAD_FROM[1] - 96)    # подъезд к воротам, лежит на снегу
        self.wicket_open = self.hole_open = self.awake = False
        self.window = Light(BOOTH[0] - 60, BOOTH[1] - 20, radius=330, color=WARM)
        self.lights = [self.window, Light(14200, 900, 260, 520, WARM)]
        self.sprites = [sprite for sprite, _ in self.art]
        self.casters = [self.booth, self.big, self.small]

    def _add(self, name, x, y):
        sprite = prop(name, x, y)
        if name in SIDE:                     # на линии забора — середина полосы, а не картинки
            sprite.center_x += (sprite.texture.width / 2 - 10) * WORLD_SCALE
        self.art.append((sprite, name))
        return sprite

    def set(self, wicket=False, hole=False, awake=False):
        self.wicket_open, self.hole_open, self.awake = wicket, hole, awake
        self.wicket.texture = self.textures["wicket_open" if wicket else "wicket"]
        self.hole.texture = self.textures["hole_open" if hole else "hole"]
        self.booth.texture = self.textures["booth_awake" if awake else "booth"]

    def walls(self):
        """(картинка, начало, конец): забор стенками по своим линиям."""
        for n in range(10):
            x = X0 + PITCH * n
            yield "fence", (x, Y1), (x + PITCH, Y1)
            yield "hole" if n == 6 else "fence", (x, Y0), (x + PITCH, Y0)
        for y in range(Y0, Y1, STEP):
            yield "fence", (X1, y), (X1, y + STEP)
        for a, b in ((Y0, 470), (930, Y1)):
            yield "fence", (X0, a), (X0, b)
        yield "wicket_front", (X0, 470), (X0, 570)
        yield "gate_front", (X0, 570), (X0, 930)

    def blocks(self):
        """(x, y, полуширина, глубина): где ноги не пройдут."""
        for n in range(10):
            x = X0 + 57 + PITCH * n
            yield x, Y1, 57, 24
            if n != 6 or not self.hole_open:
                yield x, Y0, 57, 24
            else:                            # по краям лаза остаётся сетка
                yield x - 46, Y0, 11, 24
                yield x + 46, Y0, 11, 24
        yield X1, Y0, 16, Y1 - Y0
        yield X0, Y0, 16, 140
        yield X0, 570, 16, Y1 - 570
        if not self.wicket_open:
            yield X0, 470, 16, 100
        yield BOOTH[0], BOOTH[1], 130, 90
        yield BIG[0], BIG[1], 170, 80
        yield SMALL[0], SMALL[1], 130, 60
        yield PORTAL[0], PORTAL[1], 60, 30
        for x, y in POLES:
            yield x, y, 16, 16

    def free(self, x, y):
        if not (X0 - 100 < x < POLES[-1][0] + 100 and Y0 - 100 < y < Y1 + 100):
            return True
        return all(abs(x - a) > w or not b - 10 < y < b + h for a, b, w, h in self.blocks())
