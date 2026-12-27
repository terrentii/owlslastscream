"""Сбор команды у научного стенда, дрон из ящика и пульт оператора.

Стадии квеста: "gather" (Несс идёт за дроном, остальных надо предупредить) → "drone" (все
пришли, дрон достан, у стенда стоит пульт). Управление дроном в полёте ещё не сделано.
"""
import math

import arcade

from src.light import Light
from src.pixel import WORLD_SCALE

CAMPS, PERSONS = "resources/camps/", "resources/persons/"
TO_WARN = ("sor", "urk")
WALK_SPEED = 230
BOX = -190, 900                      # ящик с дроном
PAD = -120, 690                      # пульт оператора
LANDING = -60, 800                   # где дрон стоит на земле
SPOTS = {"ness": (-300, 890), "sor": (60, 830), "urk": (-460, 800)}
ROUTES = {"urk": [(1000, 430)]}      # промежуточные точки, чтобы не идти сквозь корабль
UNPACK_TIME, ALTITUDE = 2.5, 90
RETURN_SPEED = 450                   # как летит сам домой
GUARD_HEIGHT = 150                   # на этой высоте автономный дрон висит над героем
SHOWN = 170                          # выше этого над землёй на плоской карте не рисуем: уйдёт за экран
ENGINES = (-6, 3), (0, 2), (5, 3)    # свечение: сдвиг в пикселях холста от середины низа
GLOW = (0.45, 1.0, 0.82)


def walk_textures(name, dressed=False):
    count = 18 if name == "urk" else 8
    prefix = f"{PERSONS}disguise/{name}_walk_" if dressed else f"{PERSONS}walk/{name}_"
    return {side: [arcade.load_texture(f"{prefix}{way}{n}.png") for n in range(count)]
            for side, way in ((1, "right"), (-1, "left"))}


class Walker:
    def __init__(self, name, sprite):
        self.sprite, self.front = sprite, sprite.texture
        self.frames = walk_textures(name)
        self.rate = 18 if name == "urk" else 8   # кадров в секунду: около шага в полсекунды
        self.spot, self.route = SPOTS[name], [*ROUTES.get(name, []), SPOTS[name]]
        self.sent, self.clock, self.side = False, 0.0, 1
        self.home = sprite.position

    @property
    def walking(self):
        return self.sent and bool(self.route)

    @property
    def arrived(self):
        return not self.route

    def feet(self):
        return self.sprite.center_x, self.sprite.bottom

    def place(self, point):
        self.sprite.position = point[0], point[1] + self.sprite.height / 2

    def finish(self):
        """Сразу на место: после загрузки сохранения."""
        self.sent, self.route = True, []
        self.place(self.spot)
        self.sprite.texture = self.front

    def update(self, delta_time):
        if not self.walking:
            return
        x, y = self.feet()
        dx, dy = self.route[0][0] - x, self.route[0][1] - y
        distance, step = math.hypot(dx, dy), WALK_SPEED * delta_time
        if distance <= step:
            self.place(self.route.pop(0))
            if not self.route:
                self.sprite.texture = self.front
            return
        self.side = 1 if dx >= 0 else -1
        self.clock += delta_time
        self.sprite.texture = self.frames[self.side][int(self.clock * self.rate) % len(self.frames[self.side])]
        self.place((x + dx / distance * step, y + dy / distance * step))


def prop(name, x, y):
    sprite = arcade.Sprite(f"{CAMPS}{name}.png", scale=WORLD_SCALE)
    sprite.position = x, y + sprite.height / 2
    return sprite


class Crew:
    def __init__(self, sprites):
        """sprites: {"ness": спрайт, "sor": ..., "urk": ...}, уже стоящие на своих местах."""
        self.sprites = sprites
        self.walkers = {name: Walker(name, sprite) for name, sprite in sprites.items()}
        self.box = prop("drone_box", *BOX)
        self.closed, self.opened = self.box.texture, arcade.load_texture(f"{CAMPS}drone_box_open.png")
        self.drone = prop("drone0", *BOX)
        self.drone_frames = [arcade.load_texture(f"{CAMPS}drone{n}.png") for n in range(2)]
        self.pad = prop("drone_pad", *PAD)
        self.unpacked = 0.0      # сколько секунд Несс уже достаёт дрон
        self.altitude, self.flying, self.time = 0.0, False, 0.0
        self.drone.ground = LANDING[1]  # по этой линии дрон встаёт в очередь отрисовки
        self.returning = None           # [x, y, высота] дрона, который сам летит домой
        self.guard = None               # (x, y) героя, над которым дрон сторожит сам
        self.dressed = False

    def wear(self):
        """Переоделись: ходьба и стойка — в людском."""
        self.dressed = True
        for name, walker in self.walkers.items():
            walker.frames = walk_textures(name, True)
            walker.front = arcade.load_texture(f"{PERSONS}disguise/{name}_idle.png")
            walker.sprite.texture = walker.front

    def send_home(self, x, y, z):
        self.returning, self.flying, self.unpacked = [x, y, z], False, UNPACK_TIME

    def home_distance(self):
        return math.dist(self.returning[:2], LANDING)

    def fly_home(self, delta_time):
        """Шаг пути домой по карте; True в тот момент, когда дрон сел."""
        x, y, z = self.returning
        distance, step = self.home_distance(), RETURN_SPEED * delta_time
        if distance > step:
            x, y = x + (LANDING[0] - x) / distance * step, y + (LANDING[1] - y) / distance * step
            z = max(z - delta_time * 200, min(z, distance))       # издалека высоко, у стенда снижается
            z = max(z, 60.0)
        else:
            x, y = LANDING
            z = max(0.0, z - delta_time * 220)
        self.returning = [x, y, z]
        self.altitude = min(SHOWN, z * 0.12) if z > 60 else z
        if (x, y) == LANDING and not z:
            self.returning, self.altitude = None, 0.0
            return True
        return False

    def walking(self, name):
        return self.walkers[name].walking

    def update(self, delta_time, stage, warned, talking):
        """Возвращает True в тот момент, когда все собрались и дрон достан."""
        self.time += delta_time
        if stage in ("march", "inside", "dressed"):  # команда в пути: ею управляет `src/raid.py`
            self.unpacked = UNPACK_TIME
            self._drone(delta_time)
            return False
        if stage not in ("gather", "drone", "scouted", "raid", "raided"):
            if self.walkers["ness"].sent:  # квест сбросили: всё по местам
                for walker in self.walkers.values():
                    walker.sprite.position, walker.sprite.texture = walker.home, walker.front
                self.__init__(self.sprites)
            return False
        for name in ("ness", *TO_WARN):
            walker = self.walkers[name]
            if stage != "gather" and (not walker.arrived or stage == "raided" and walker.sprite.position !=
                                      (walker.spot[0], walker.spot[1] + walker.sprite.height / 2)):
                walker.finish()
            elif (name == "ness" or name in warned) and talking != name:
                walker.sent = True
            walker.update(delta_time)
        if stage != "gather":
            self.unpacked = UNPACK_TIME
        elif self.walkers["ness"].arrived:
            self.unpacked = min(UNPACK_TIME, self.unpacked + delta_time)
        self._drone(delta_time)
        return (stage == "gather" and self.unpacked >= UNPACK_TIME
                and all(w.arrived for w in self.walkers.values()))

    def _drone(self, delta_time):
        k = self.unpacked / UNPACK_TIME
        self.box.texture = self.opened if self.unpacked else self.closed
        if self.guard:
            self.altitude = min(GUARD_HEIGHT, self.altitude + delta_time * 90)
        elif not self.returning:
            self.altitude = min(ALTITUDE, max(0.0, self.altitude + delta_time * (90 if self.flying else -90)))
        # из ящика вверх и по дуге на землю рядом
        x = BOX[0] + (LANDING[0] - BOX[0]) * k
        ground = BOX[1] + (LANDING[1] - BOX[1]) * k
        hop = math.sin(math.pi * k) * 110
        if self.returning:
            x, ground = self.returning[:2]
        elif self.guard:
            x, ground = self.guard[0] + 105, self.guard[1] + 24  # висит рядом, без болтанки
        bob = math.sin(self.time * 2.4) * 2 * WORLD_SCALE if self.altitude else 0
        self.drone.ground = ground
        self.drone.texture = self.drone_frames[int(self.time * (10 if self.altitude else 2)) % 2]
        self.drone.position = x, ground + self.altitude + hop + bob + self.drone.height / 2

    @property
    def drone_out(self):
        return self.unpacked > 0

    def engine_lights(self):
        """Свечение у сопел в полёте: пятнышки по 5 пикселей."""
        if not (self.altitude or 0 < self.unpacked < UNPACK_TIME):
            return []
        bottom = self.drone.bottom
        return [Light(self.drone.center_x + dx * WORLD_SCALE, self.drone.ground, bottom - self.drone.ground + dy,
                      5 * WORLD_SCALE, GLOW, 0.9) for dx, dy in ENGINES]

    def things(self, stage):
        """Что рисовать из своего: ящик всегда, дрон и пульт — когда появились."""
        found = [self.box]
        if self.drone_out:
            found.append(self.drone)
        if stage not in (None, "asked", "done", "scout", "seen", "gather"):
            found.append(self.pad)
        return found

    def near_pad(self, hero):
        return math.dist(hero, PAD) < 170

    def toggle(self):
        """E у пульта: взлёт или посадка."""
        self.flying = not self.flying

    def free(self, x, y):
        return all(abs(x - a) > w or abs(y - b) > 40 for a, b, w in ((BOX[0] + 6, BOX[1] + 20, 66), (PAD[0], PAD[1] + 20, 40)))
