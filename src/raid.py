"""Первая миссия: вылазка за одеждой. Команда идёт за героем, каждый по-своему, и шёпотом
перебрасывается предостережениями; дрон в это время молча сторожит сверху.

Стадии: "raid" (решили идти, дрон ещё не запущен) → "march" (идём к «Жакетам») → "inside"
(в магазине, `src/shop.py`) → "dressed" (переоделись, идём домой) → "raided" (разобрали находки).
"""
import math
import random

import arcade

from src.city import BUILDINGS

MARCH = ("march", "inside", "dressed")  # команда в пути, не у стенда
DISGUISED = ("dressed", "raided", "module", "cloak", "fragment", "bike", "found", "sneak", "lookout", "enter",
             "charge", "return", "charged")
DOOR = next((x - 80, y - 45) for name, x, y in BUILDINGS if name == "shop")  # у двери «Жакетов»
NEAR_DOOR, GATHERED = 170, 520
LOCK_TIME = 2.6
SCAN_AT = 5150, 340          # табличка «Кола»: тут останавливаются и дрон снимает местность
SCAN_TIME = 4.5              # сколько идёт съёмка
SCAN_LINES = [
    ("urk", "Стоп. Табличка. Дальше их посёлок."),
    ("sor", "Вслепую не пойдём. Пусть дрон снимет **местность**, по снимку соберём **карту**."),
]
# на сколько отстаёт по следу героя и на сколько держится в стороне
STYLES = {"urk": (140, -60), "sor": (250, 65), "ness": (350, -25)}
JOIN_SPEED = 520        # как догоняют строй, пока в него не встали
CYCLE = 240             # сколько мира проходят за полный цикл шага (два шага)

BARKS = {  # (кто, что): шёпотом, по очереди
    "march": [("urk", "Держимся вместе. Не растягиваться."), ("sor", "Тропа чистая. Пока."),
              ("ness", "Тише топай, снег скрипит."), ("urk", "Смотрю назад. Никого."),
              ("sor", "Ветер от города. Нас не услышат."), ("ness", "Если что — все в ёлки. Сразу.")],
    "city": [("urk", "Свет обходим. Только по тени."), ("ness", "В окне горит. Пригнись."),
             ("sor", "Перебегаю. Прикройте."), ("urk", "Стой. ...Показалось."),
             ("ness", "Дрон молчит. Значит, спокойно."), ("sor", "По одному. Не кучей."),
             ("urk", "Рот на замок. Тут живут.")],
    "home": [("ness", "Не беги. Бегущих замечают."), ("urk", "В этой куртке жарко. Терплю."),
             ("sor", "Капюшон ниже, и никто не разберёт."), ("ness", "Я теперь мелкий местный. Не смейтесь."),
             ("urk", "До леса немного. Не расслабляться.")],
}
PLACES = {  # метка -> (точка, радиус, кто, что): срабатывают один раз
    "sign": ((5190, 340), 300, "ness", "Дальше их земля. С этой минуты — осторожно."),
    "lamp": ((6900, 390), 350, "urk", "Фонарь. Под ним не стоим: обходим по темноте."),
    "house": ((7700, 420), 330, "sor", "Дом с огнями. Там кто-то есть. Мимо — тихо."),
    "square": ((8900, 1500), 420, "urk", "Открытое место. Перебежками, по одному."),
}


class Follower:
    """Держится на следу героя: идёт ровно тогда же и так же быстро, что и он."""

    def __init__(self, name, sprite, walker):
        self.name, self.sprite, self.walker = name, sprite, walker
        self.gap, self.side = STYLES[name]
        self.joined, self.travel, self.still, self.way = False, 0.0, 0.0, 1

    def update(self, delta_time, target):
        x, y = self.walker.feet()
        dx, dy = target[0] - x, target[1] - y
        distance = math.hypot(dx, dy)
        if distance > 1500:                       # потерялся (после загрузки): сразу на место
            self.place(target)
            return
        if not self.joined:                       # сначала подходит к своему месту в строю
            step = JOIN_SPEED * delta_time
            if distance <= step:
                self.joined = True
            else:
                dx, dy = dx / distance * step, dy / distance * step
        else:                                     # в строю: мягко держит место, без рывков на углах
            k = min(1.0, delta_time * 18)
            dx, dy = dx * k, dy * k
        moved = math.hypot(dx, dy)
        self.place((x + dx, y + dy))
        self.still = 0.0 if moved > 0.6 else self.still + delta_time
        if self.still < 0.08:
            self.travel += moved
            if abs(dx) > moved * 0.3:             # идя вверх или вниз, не вертится из стороны в сторону
                self.way = 1 if dx > 0 else -1
            frames = self.walker.frames[self.way]  # у всех один темп шага, сколько бы кадров ни было
            self.sprite.texture = frames[int(self.travel / CYCLE * len(frames)) % len(frames)]
        else:
            self.sprite.texture = self.walker.front

    def place(self, point):
        self.sprite.position = point[0], point[1] + self.sprite.height / 2


class Scan:
    """Съёмка с дрона: сначала разговор у таблички, потом полёт, потом карта на весь экран.

    step: "talk" → "fly" → "map" → "done".
    """

    def __init__(self):
        self.step, self.time = "talk", 0.0

    def update(self, delta_time, talking):
        if self.step == "talk" and not talking:
            self.step = "fly"
        elif self.step == "fly":
            self.time += delta_time
            if self.time >= SCAN_TIME:
                self.step = "map"

    def drone(self):
        """Где дрон во время съёмки: (сдвиг на восток, на север) от таблички — галсами над посёлком."""
        k = min(1.0, self.time / SCAN_TIME)
        return 250 + 520 * math.sin(k * math.pi), 40 + 130 * math.sin(k * math.tau * 1.5)


class Party:
    def __init__(self, crew, walkable):
        self.walkable = walkable
        self.followers = [Follower(name, crew.sprites[name], crew.walkers[name]) for name in STYLES]
        self.trail = []              # где прошёл герой, от свежего к старому
        self.bark, self.bark_left, self.next_bark = None, 0.0, 3.0
        self.told = set()
        self.lock = None             # сколько секунд Урк возится с замком

    def say(self, who, text):
        self.bark, self.bark_left = (who, text), 3.6

    def behind(self, gap, side):
        """Точка на следе героя в gap позади, смещённая вбок (если там можно стоять)."""
        walked, previous = 0.0, self.trail[0]
        for point in self.trail[1:]:
            step = math.dist(previous, point)
            if step and walked + step >= gap:       # точка ровно на нужном расстоянии, между отметками
                k = (gap - walked) / step
                point = previous[0] + (point[0] - previous[0]) * k, previous[1] + (point[1] - previous[1]) * k
                break
            walked, previous = walked + step, point
        else:
            point = previous
        ahead = previous[0] - point[0], previous[1] - point[1]
        length = math.hypot(*ahead) or 1
        aside = point[0] - ahead[1] / length * side, point[1] + ahead[0] / length * side
        return aside if self.walkable(*aside) else point

    def update(self, delta_time, hero, stage):
        """hero — точка под ногами героя."""
        if not self.trail:  # начало пути: хвост тянется влево, чтобы не стояли в куче
            self.trail = [(hero[0] - n * 20, hero[1] - n * 4) for n in range(40)]
        if math.dist(hero, self.trail[0]) > 4:
            self.trail.insert(0, hero)
            del self.trail[200:]
        for follower in self.followers:
            if self.lock is not None and follower.name == "urk":
                follower.update(delta_time, (DOOR[0] - 30, DOOR[1] + 20))
            else:
                follower.update(delta_time, self.behind(follower.gap, follower.side))
        if self.lock is not None:
            self.lock += delta_time
        self.bark_left = max(0.0, self.bark_left - delta_time)
        self._chatter(delta_time, hero, "home" if stage == "dressed" else "city" if hero[0] > 5300 else "march")

    def _chatter(self, delta_time, hero, mood):
        for key, (point, radius, who, text) in PLACES.items():
            if mood != "home" and key not in self.told and math.dist(hero, point) < radius:
                self.told.add(key)
                self.say(who, text)
                self.next_bark = 6.0
                return
        self.next_bark -= delta_time
        if self.next_bark <= 0:
            fresh = [b for b in BARKS[mood] if b != self.bark]
            self.say(*random.choice(fresh))
            self.next_bark = random.uniform(5.0, 8.0)

    def together(self, hero):
        return all(math.dist(hero, (f.sprite.center_x, f.sprite.bottom)) < GATHERED for f in self.followers)

    def at_door(self, hero):
        return math.dist(hero, DOOR) < NEAR_DOOR

    def pick_lock(self, hero):
        """E у двери: если все подтянулись, Урк берётся за замок."""
        if self.lock is not None:
            return
        if not self.together(hero):
            self.say("urk", "Подожди остальных. Поодиночке не лезем.")
            return
        self.lock = 0.0
        self.say("urk", "Замок простой. Секунду... не шумите.")

    @property
    def open(self):
        return self.lock is not None and self.lock >= LOCK_TIME
