"""Дрон-питомец: режимы, батарейка, маскировка. Без графики; правила — `docs/drone.md`."""
import math

HOVER, HIGH = 150, 1200            # высота обычная и поднятая (мировые единицы)
HIDDEN = 600                       # выше этого дрона не видно
FLY, CLIMB = 450, 600              # скорость полёта и подъёма
BATTERY, CRITICAL = 600.0, 30.0    # секунд заряда; на этом остатке сам летит на базу
TRIP, LEG = 30.0, 10.0             # вся отлучка на зарядку и самое долгое плечо пути
LAND = 1.8                         # столько садится на базе и столько же взлетает
CLOAK_TIME, CLOAK_COOLDOWN, CLOAK_DRAIN = 40.0, 60.0, 3.0
SIGHT, HERO_SIGHT = 900, 450       # что открывает на карте дрон и сам герой
SEEN, SEEN_CLOAKED = 700, 220      # с какого расстояния дрон замечают
BESIDE = 105, 24                   # где держится, следуя за героем


class Pet:
    def __init__(self, base, saved=None, capacity=BATTERY):
        saved = saved or {}
        self.capacity = capacity        # больше обычной после доработки Урка
        self.base = base
        self.x, self.y, self.z = *base, 0.0
        self.battery = saved.get("battery", capacity)
        self.post = tuple(saved["post"]) if saved.get("post") else None
        self.high, self.cloaked, self.attached = False, False, False
        self.cloak_left, self.cooldown = 0.0, 0.0
        self.away = None               # сколько секунд длится отлучка на зарядку
        self.start, self.leg = None, 0.0

    def state(self):
        return {"battery": round(self.battery, 1), "post": self.post and list(self.post)}

    # ---------- команды ----------
    def lift(self):
        """Прерывает возврат и зарядку: взлетает с того места, где застали (если есть на чём)."""
        if self.away is not None and self.battery > CRITICAL:
            self.away = None

    def follow(self):
        self.lift()
        self.post = None

    def send(self, point):
        self.lift()
        self.post, self.attached = point, False

    def toggle_cloak(self):
        if self.cloaked:
            self.uncloak()
        elif not self.cooldown and self.away is None:
            self.cloaked, self.cloak_left = True, CLOAK_TIME

    def uncloak(self):
        if self.cloaked:
            self.cloaked, self.cooldown = False, CLOAK_COOLDOWN

    def recharge(self):
        """На базу: долетит, зарядится и вернётся."""
        if self.away is None:
            self.uncloak()
            self.away, self.high, self.attached = 0.0, False, False
            self.start = self.x, self.y, self.z
            self.leg = min(LEG, max(1.0, math.dist((self.x, self.y), self.base) / FLY))

    # ---------- что видно ----------
    @property
    def hidden(self):
        return self.z > HIDDEN

    @property
    def charging(self):
        return self.away is not None and self.leg <= self.away < TRIP - self.leg

    @property
    def gives_away(self):
        """Висит над героем на виду: того заметят обязательно."""
        return self.post is None and self.away is None and not self.high

    @property
    def spotted(self):
        """С какого расстояния заметят сам дрон."""
        return 0 if self.high else SEEN_CLOAKED if self.cloaked else SEEN

    def sees(self):
        """Круги, открытые дроном: [(x, y, радиус)]."""
        return [] if self.high or self.away is not None else [(self.x, self.y, SIGHT)]

    # ---------- время ----------
    def update(self, delta_time, hero):
        self._timers(delta_time)
        target = self.post or (hero[0] + BESIDE[0], hero[1] + BESIDE[1])
        if self.away is not None:
            self._trip(delta_time, target)
            return
        if self._drain(delta_time):
            self.recharge()
            return
        dx, dy = target[0] - self.x, target[1] - self.y
        distance, step = math.hypot(dx, dy), FLY * delta_time
        if distance <= step:
            self.x, self.y = target
            self.attached = self.post is None
        else:
            self.x, self.y = self.x + dx / distance * step, self.y + dy / distance * step
            self.attached = False
        want = HIGH if self.high else HOVER
        self.z += max(-CLIMB * delta_time, min(CLIMB * delta_time, want - self.z))

    def _timers(self, delta_time):
        self.cooldown = max(0.0, self.cooldown - delta_time)
        if self.cloaked:
            self.cloak_left -= delta_time
            if self.cloak_left <= 0:
                self.uncloak()

    def _drain(self, delta_time):
        """Тратит заряд; True — пора на базу."""
        self.battery -= delta_time * (CLOAK_DRAIN if self.cloaked else 1.0)
        return self.battery <= CRITICAL

    def piloted(self, delta_time):
        """Шаг полёта от первого лица: заряд и маскировка идут своим чередом. True — пора на базу."""
        self._timers(delta_time)
        return self._drain(delta_time)

    def landed_from_pilot(self, at, home):
        """Управление отпустили: дрон висит там, где оставили (у пульта — снова следует за героем)."""
        self.x, self.y, self.z = at
        self.post, self.high, self.attached = None if home else (at[0], at[1]), False, False

    def _trip(self, delta_time, target):
        self.away += delta_time
        if self.away >= TRIP:
            self.away, self.x, self.y, self.z = None, *target, float(HOVER)
        elif self.away < self.leg:                       # туда
            k = self.away / self.leg
            self.x, self.y = (a + (b - a) * k for a, b in zip(self.start, self.base))
            self.z = self.start[2] + (HOVER - self.start[2]) * min(1.0, k * 3)
        elif self.charging:
            self.x, self.y = self.base
            k = 1 - min(1.0, min(self.away - self.leg, TRIP - self.leg - self.away) / LAND)
            self.z = HOVER * k * k * (3 - 2 * k)         # плавно садится, потом так же взлетает
            self.battery = min(self.capacity, self.battery + self.capacity * delta_time / (TRIP - 2 * self.leg))
        else:                                            # обратно
            k = (self.away - (TRIP - self.leg)) / self.leg
            self.battery = self.capacity
            self.x, self.y = (a + (b - a) * k for a, b in zip(self.base, target))
            self.z = float(HOVER)
