"""Два лагеря на поляне: связь (компьютер, антенна) и миссии (бур по ящикам, мотоцикл под тканью).

Картинки рисует `scripts/make_camp_art.py`. Координаты — мировые, (x, y) это место на земле.
"""
import math

import arcade

from src.light import Light
from src.pixel import WORLD_SCALE

ART = "resources/camps/"
TECH, MISSION = (-330, 1100), (1700, -330)   # середины лагерей
URK_PLACE = (1640, -330)                     # охрана стоит у лагеря миссии
OPEN_RANGE = 330                             # с какого расстояния выезжает экран
# тёплый свет — людской: у пришельцев холодный, прожектор белее фонариков
TEAL, COLD, RED = (0.45, 1.0, 0.82), (0.84, 0.93, 1.0), (1.0, 0.3, 0.25)

# что где стоит: картинка, x, y, полуширина и полуглубина основания, лежит ли объёмом
PROPS = [
    ("console_open0", -330, 1060, 62, 30, True), ("antenna0", -20, 1068, 50, 26, False),
    ("containers", -600, 1150, 66, 34, True), ("container", -520, 950, 54, 30, True),
    ("bike0", 1850, -290, 135, 40, True), ("drill_head", 1420, -240, 60, 34, True),
    ("pipes", 1560, -500, 92, 30, True), ("motor", 2030, -470, 62, 32, True),
    ("work_lamp", 1600, -250, 30, 20, False),
]


def frames(name, count):
    return [arcade.load_texture(f"{ART}{name}{n}.png") for n in range(count)]


class Camps:
    def __init__(self):
        self.props, self.solids, self.blocks = {}, [], []
        for name, x, y, half_w, half_h, solid in PROPS:
            sprite = arcade.Sprite(arcade.load_texture(f"{ART}{name}.png"), scale=WORLD_SCALE)
            sprite.position = x, y + sprite.height / 2
            self.props[name] = sprite
            self.blocks.append((x, y + half_h / 2, half_w, half_h))
            if solid:
                self.solids.append(sprite)
        cable = arcade.Sprite(f"{ART}cable.png", scale=WORLD_SCALE)
        cable.position = -306 + cable.width / 2, 1045 + cable.height / 2
        self.ground = arcade.SpriteList()  # лежит на снегу, рисуется под всеми
        self.ground.append(cable)

        self.console, self.antenna = self.props["console_open0"], self.props["antenna0"]
        self.bike = self.props["bike0"]
        self.opening, self.working = frames("console_open", 8), frames("console", 8)
        self.turning, self.fluttering = frames("antenna", 12), frames("bike", 8)
        self.time, self.screen = 0.0, 0.0  # screen: 0 сложен .. 1 выехал

        lamp = self.props["work_lamp"]
        self.screen_light = Light(-330, 1050, 55 * WORLD_SCALE, 100, TEAL)
        self.tip = Light(-20, 1066, 72 * WORLD_SCALE, 7 * WORLD_SCALE, RED, 0.0)
        self.work = Light(lamp.center_x, lamp.bottom, 52 * WORLD_SCALE, 520, COLD)

    @property
    def lights(self):
        return [self.screen_light, self.tip, self.work]

    def update(self, delta_time, hero):
        self.time += delta_time
        near = math.dist(hero, self.screen_light[:2]) < OPEN_RANGE
        self.screen = min(1.0, max(0.0, self.screen + delta_time * (1.6 if near else -1.6)))
        if self.screen >= 1.0:
            self.console.texture = self.working[int(self.time * 5) % 8]
        else:
            self.console.texture = self.opening[round(self.screen * 7)]
        step = int(self.time * 3) % 12
        self.antenna.texture = self.turning[step]
        self.bike.texture = self.fluttering[int(self.time * 6) % 8]
        flicker = 1.0 + 0.03 * math.sin(self.time * 11) * math.sin(self.time * 2.3)
        self.screen_light = self.screen_light._replace(radius=110 + 300 * self.screen * flicker)
        self.tip = self.tip._replace(strength=0.9 if step < 2 else 0.0)
        self.work = self.work._replace(radius=520 * flicker)

    def free(self, x, y):
        """Не упирается ли нога в ящик или технику."""
        return all(abs(x - a) > w + 20 or abs(y - b) > h for a, b, w, h in self.blocks)
