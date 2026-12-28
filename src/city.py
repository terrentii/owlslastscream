"""Кола: план, спрайты и сцена первого прихода. Город лежит в том же мире, что и поляна:
восточная тропа выходит прямо на дорогу, без смены экрана.

Координаты ниже — от центра города; в мир они сдвигаются на OFFSET. Картинки рисует
`scripts/make_city_art.py`.
"""
import math
import os

import arcade

from src.light import Light
from src.pixel import WORLD_SCALE
from src.station import ART as STATION_ART, Station

ART = "resources/city/"
OFFSET = OX, OY = 9350, 1430
CITY_EDGE = 6200                        # восточнее этого местность не отсканирована: мини-карты нет
WARM = (1.0, 0.8, 0.5)


# размеры зданий в мире по виду: (отступ картинки слева, фасад, боковая стена, подъём боковой
# стены на рисунке, глубина фундамента, высота стен, высота крыши)
SHAPES = {
    "house": (40, 356, 162, 97, 240, 228, 154),
    "block": (25, 713, 146, 87, 320, 600, 40),
    "school": (25, 1053, 146, 87, 320, 535, 40),
    "shop": (25, 608, 122, 73, 240, 300, 30),
    "grocery": (25, 608, 122, 73, 240, 308, 30),
}


def footprint(name, left, base):
    """Фундамент по левому краю картинки: (x0, x фасада, x дальнего угла, подножие, глубина, подъём)."""
    margin, front, side, rise, depth, _, _ = SHAPES[name.split("_")[0]]
    x0 = left + margin
    return x0, x0 + front, x0 + front + side, base, depth, rise


def inside(plan, x, y, around=0.0):
    """Стоит ли точка на фундаменте: перед боковой стеной край уходит наискосок, как на рисунке."""
    x0, corner, x1, base, depth, rise = plan
    if not x0 - around < x < x1 + around:
        return False
    low = base + max(0.0, min(1.0, (x - corner) / (x1 - corner))) * rise
    return low - 10 < y < base + depth


def shift(x, y):
    return x + OX, y + OY


# открытые места: круглые поляны (cx, cy, rx, ry) и прямая просека (x0, y0, x1, y1); остальное — лес
ROUND = [(250, 150, 2950, 2500),        # сам город
         (3200, 500, 1200, 900),        # восточная окраина
         (4100, 1600, 1200, 1050),      # берег озера
         (-3900, 1300, 620, 560),       # поляна со странным кругом: в неё ходу нет
         (3300, -1150, 1100, 550),      # просека к подстанции
         (4750, -750, 1250, 950)]       # подстанция и ЛЭП на восток
CORRIDOR = -4700, -1330, -1900, -820    # просека с дорогой: сюда выходит восточная тропа
SPAN = (CITY_EDGE, -2400, 17800, 5600)  # где достраивается лес вокруг города (в мире)
ROAD_Y = -1090

# (картинка, x, y подножия): x — середина переднего фасада. Дома стоят улицами.
_BUILDINGS = [
    ("house_dark", -900, -1900), ("house_dark_lit", 900, -1880),            # южнее дороги
    ("house_blue", -1650, -890),                                             # первый дом у дороги
    ("house_dark", 750, -830), ("house_xmas", 2050, -810),
    ("house_yellow_dim", -1650, 300), ("shop", -600, 300), ("grocery", 450, 300), ("house_blue", 1500, 280),
    ("school", 2350, 850),
    ("block_olive", -1400, 1500), ("block_dark", 150, 1520), ("block_green", 1400, 1500),
]
BUILDINGS = [(name, *shift(x, y)) for name, x, y in _BUILDINGS]
# фонари; первый — тот, что встречает героя у конца просеки
LAMPS = [shift(*p) for p in [(-2450, -1215), (100, -950), (1400, -950), (-850, -100), (650, -100),
                             (2100, -120), (-600, 1100), (950, 1100), (0, -1980)]]
SNOWMAN = shift(-900, -945)             # снеговика нарисует автор: hand/snowman.png
CHILD = shift(-1270, -900)            # за первым домом
ICE = shift(4150, 1150)                 # подножие картинки озера
CIRCLE = shift(-3900, 1000)
BENCH = shift(3400, 1330)               # скамейка у озера

# натоптанный снег рисуется одной картинкой на этот прямоугольник (от центра города)
YARD = -2350, -2200, 3650, 1800
# площади и поляны: (x, y, полуширина, полувысота)
AREAS = [(-80, 140, 1000, 190),     # площадь перед магазинами
         (-120, 880, 760, 360),     # детская площадка
         (2320, 760, 620, 120),     # школьный двор
         (-1690, -930, 130, 70),    # пятачки у крылец
         (-1270, -930, 170, 80)]    # где возится ребёнок
# тропы: (точки, ширина). К дороге подходят только до обочины: -1000 сверху, -1180 снизу
TRAILS = [
    # от крылец первой улицы к обочине
    ([(-1730, -910), (-1710, -960), (-1640, -1000)], 90),
    ([(-1640, -1000), (-1300, -990), (-960, -1005)], 60),          # вдоль обочины
    ([(670, -850), (650, -930), (700, -1010)], 80),
    ([(1970, -830), (2010, -920), (1940, -1010)], 80),
    # главные дороги пешеходов: от остановки у дороги к площади
    ([(-960, -1005), (-1010, -720), (-1150, -420), (-1060, -140), (-820, 90)], 110),
    ([(1150, -1005), (1110, -760), (1230, -430), (1120, -130), (800, 100)], 110),
    ([(700, -1010), (1000, -960), (1150, -1005)], 60),
    # срезают наискосок от дома с гирляндой к площади
    ([(1970, -830), (1620, -560), (1330, -300), (1120, -130)], 55),
    # от дверей на площадь
    ([(-1730, 270), (-1600, 180), (-1180, 130), (-880, 140)], 90),
    ([(-680, 280), (-640, 200), (-560, 150)], 90),
    ([(370, 280), (330, 200), (260, 150)], 90),
    ([(1420, 250), (1330, 160), (1000, 150), (820, 130)], 80),
    # с площади на площадку и дальше к подъездам
    ([(-560, 230), (-640, 420), (-520, 620)], 100),
    ([(360, 230), (480, 430), (330, 620)], 90),
    ([(-640, 1050), (-900, 1180), (-1250, 1320), (-1400, 1470)], 80),
    ([(-120, 1180), (10, 1330), (150, 1490)], 80),
    ([(450, 1090), (820, 1250), (1200, 1330), (1400, 1470)], 80),
    ([(-1400, 1470), (-800, 1390), (-300, 1450), (150, 1490), (800, 1400), (1400, 1470)], 50),
    # в школу: от площади и напрямик с площадки
    ([(820, 130), (1500, 190), (1950, 420), (2240, 640), (2330, 820)], 100),
    ([(550, 880), (1100, 760), (1700, 640), (2240, 640)], 60),
    # к скамейке у озера ходят редко: тропка узкая
    ([(2600, 700), (3000, 900), (3150, 1150), (3380, 1290)], 45),
    # южные дома: двери смотрят от дороги, поэтому обходят сбоку
    ([(-520, -1180), (-500, -1450), (-540, -1750), (-650, -1960), (-980, -1930)], 75),
    ([(1330, -1180), (1310, -1420), (1270, -1740), (1150, -1950), (820, -1910)], 75),
    ([(-540, -1750), (100, -1810), (700, -1760), (1270, -1740)], 45),
]
# сгребённые сугробы: (номер картинки, x, y). Вдоль дороги их наваливает грейдер
_BANKS = [
    # северная обочина, с прогалами у троп
    (1, -2250, -975), (0, -2000, -970), (2, -740, -975), (1, -420, -980), (0, -130, -975),
    (1, 250, -985), (2, 470, -975), (1, 1420, -975), (0, 1700, -970), (1, 2250, -980), (0, 2550, -975),
    # южная обочина
    (0, -2000, -1235), (1, -1600, -1240), (2, -1250, -1235), (1, -850, -1245), (0, -200, -1240),
    (1, 250, -1235), (0, 700, -1240), (1, 1750, -1245), (2, 2100, -1235), (0, 2450, -1240),
    # по краям площади и у магазинов
    (1, -1130, 300), (2, -100, 330), (0, 930, 300), (2, -1080, 20), (0, 560, -60),
    # вокруг площадки: бортики, чтобы санки не укатились
    (1, -880, 940), (0, -820, 720), (2, 640, 1000), (1, 700, 700), (2, -330, 1230),
    # у школьного крыльца и подъездов
    (0, 1850, 790), (0, 2800, 790), (2, -1010, 1480), (2, 560, 1500), (2, 1790, 1480),
]
BANKS = [(n, *shift(x, y)) for n, x, y in _BANKS]
# детская площадка и мелочи: (картинка, x, y, полуширина и глубина подножия)
_PROPS = [("swing", -480, 960, 130, 50), ("slide", 250, 940, 180, 50), ("fort", -180, 690, 160, 50),
          ("sled", 130, 760, 50, 30), ("sled", -940, -950, 0, 0), ("bench", -620, 1120, 66, 30),
          ("bench", 3400, 1330, 66, 30), ("bench", 700, 40, 66, 30)]
PROPS = [(name, *shift(x, y), half, depth) for name, x, y, half, depth in _PROPS]


def open_depth(x, y):
    """Насколько точка мира внутри открытого места города (отрицательно: в чаще); края неровные."""
    x, y = x - OX, y - OY
    x0, y0, x1, y1 = CORRIDOR
    depth = min(x - x0, x1 - x, y - y0, y1 - y)
    for cx, cy, rx, ry in ROUND:
        depth = max(depth, (1 - math.hypot((x - cx) / rx, (y - cy) / ry)) * min(rx, ry))
    return depth + 50 * math.sin(x / 190) * math.sin(y / 230) + 30 * math.sin((x + y) / 97)


def on_ice(x, y):
    return ((x - ICE[0]) / 560) ** 2 + ((y - ICE[1] - 450) / 390) ** 2 < 1


class FirstVisit:
    """Комментарии первого прихода: фонарь, потом ребёнок. Бежать обратно игрок должен сам.

    step: "walk" → "lamp" (комментарий) → "walk2" → "child" (комментарий) → "done".
    """
    LINES = {
        "lamp": [("hero", "Стоп. **Свет**... на столбе?"),
                 ("hero", "Что-то похожее я видел только на **Марсе**. Но наши строят совсем не так.")],
        "child": [("hero", "Там кто-то есть. Маленький... и он **смеётся**?"),
                  ("hero", "Здесь кто-то **живёт**. Назад. Быстро.")],
    }

    def __init__(self):
        self.step = "walk"

    @property
    def scripted(self):
        """Пока герой говорит сам с собой, он стоит."""
        return self.step in ("lamp", "child")

    def update(self, hero, talking):
        """Возвращает реплики, если пора заговорить."""
        # к фонарю надо подойти вплотную: сначала видно, что это столб, потом слова
        if self.step == "walk" and abs(hero[0] - LAMPS[0][0]) < 150 and abs(hero[1] - LAMPS[0][1]) < 420:
            self.step = "lamp"
            return self.LINES["lamp"]
        if self.step == "walk2" and abs(hero[0] - CHILD[0]) < 300 and abs(hero[1] - CHILD[1]) < 420:
            self.step = "child"
            return self.LINES["child"]
        if not talking and self.scripted:
            self.step = "walk2" if self.step == "lamp" else "done"
        return None


def prop(name, x, y):
    """Спрайт, стоящий подножием в точке (x, y)."""
    sprite = arcade.Sprite(f"{ART}{name}.png", scale=WORLD_SCALE)
    sprite.position = x, y + sprite.height / 2
    return sprite


class Town:
    def __init__(self):
        self.ground = arcade.SpriteList()  # лежит на снегу
        piece = 512 * WORLD_SCALE
        self.ground.append(prop("yard", *shift((YARD[0] + YARD[2]) / 2, YARD[1])))  # под дорогой
        for x in range(shift(-3900, 0)[0], shift(2900, 0)[0], piece):
            name = "road" if len(self.ground) > 1 else "road_start"
            road = prop(name, x + piece / 2, ROAD_Y + OY - 96)
            self.ground.append(road)
        self.ground.append(prop("ice", *ICE))
        self.ground.append(prop("circle", *CIRCLE))
        self.buildings = [prop(name, x, y) for name, x, y in BUILDINGS]
        self.lamps = [prop("lamp", x, y) for x, y in LAMPS]
        snowmen = [prop("hand/snowman", *SNOWMAN)] if os.path.exists(f"{ART}hand/snowman.png") else []
        self.child = prop("child0", *CHILD)
        self.child.visible = False  # в восемь вечера дети уже по домам
        self.frames = [arcade.load_texture(f"{ART}child{n}.png") for n in range(3)]
        banks = [prop(f"bank{n}", x, y) for n, x, y in BANKS]
        things = [prop(name, x, y) for name, x, y, _, _ in PROPS]
        self.props = [*self.buildings, *self.lamps, *snowmen, *banks, *things, self.child]
        # то же самое для вида с дрона: спрайт и его картинка (без домов и ребёнка)
        self.scenery = [*self.lamps, *snowmen, *banks, *things]
        names = ["lamp"] * len(self.lamps) + ["snowman"] * len(snowmen) + [f"bank{n}" for n, _, _ in BANKS] \
            + [name for name, *_ in PROPS]
        self.scenery_art = [(name, f"{ART}{'hand/' if name == 'snowman' else ''}{name}.png") for name in names]
        self.casters = [*self.buildings, *self.lamps, *snowmen, *things]
        self.lights = [Light(x, y, 120 * WORLD_SCALE, 620, WARM) for x, y in LAMPS]
        self.lights += [Light(b.center_x, b.bottom - 40, radius=300, color=WARM) for b in self.buildings]
        # подножия: (x, y, полуширина, глубина) — где ноги не пройдут
        self.plans = [footprint(name, b.left, b.bottom) for (name, _, _), b in zip(BUILDINGS, self.buildings)]
        self.blocks = [(x, y, 24, 24) for x, y in LAMPS] + [(s.center_x, s.bottom, 40, 40) for s in snowmen]
        self.blocks += [(b.center_x, b.bottom, b.width / 2 - 20, 26) for b in banks]
        self.blocks += [(x, y, half, depth) for _, x, y, half, depth in PROPS if half]
        self.station = Station()
        self.ground.append(self.station.road)
        self.props += self.station.sprites
        self.scenery += self.station.sprites
        self.scenery_art += [(name, f"{STATION_ART}{name}.png") for _, name in self.station.art]
        self.casters += self.station.casters
        self.lights += self.station.lights
        self.visit = FirstVisit()
        self.time = 0.0

    def free(self, x, y):
        if on_ice(x, y) or not self.station.free(x, y) or any(inside(plan, x, y, 20) for plan in self.plans):
            return False
        return all(abs(x - a) > w or not b - 10 < y < b + h for a, b, w, h in self.blocks)

    def update(self, delta_time, hero, talking, stage):
        """Ребёнок и комментарии героя; возвращает реплики, если пора заговорить."""
        self.time += delta_time
        self.child.texture = self.frames[(0, 1, 0, 1, 0, 2, 2, 2)[int(self.time * 4) % 8]]
        # ушёл домой только тогда, когда герой уже далеко
        heading = stage in ("done", "scout")  # сигнал найден, людей ещё не видели
        if not heading:
            self.visit = FirstVisit()
        self.child.visible = heading or (self.child.visible and math.dist(hero, CHILD) < 1600)
        return self.visit.update(hero, talking) if heading else None

    @property
    def laughing(self):
        return self.child.visible and int(self.time * 4) % 8 >= 5
