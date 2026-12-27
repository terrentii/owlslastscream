"""Магазин «Жакеты» внутри: этажи с глубиной, лестницы, спутники по своим делам. Без графики.

Как на поляне: ходят в четыре стороны и не прыгают. Координаты — пиксели холста: x вправо,
этаж задаёт высоту пола, d — насколько далеко от переднего края (0..DEPTH).
"""
import math
import random

WIDTH, DEPTH = 560, 30
HALL, STORE, UTILITY = 0, 1, 2
BASE = {HALL: 200, STORE: 56, UTILITY: -88}       # передний край пола
SPAN = {HALL: (14, 546), STORE: (14, 546), UTILITY: (14, 286)}
SPEED, MATE_SPEED = 80.0, 60.0
STAIR_D = 10
# лестницы: (верхний этаж, x вверху, нижний этаж, x внизу)
STAIRS = [(HALL, 520, STORE, 404), (STORE, 52, UTILITY, 168)]
ENTRY = HALL, 46
WARDROBE = STORE, 312
ITEMS = {  # находка: (этаж, x, на какой высоте лежит, название)
    "flyer": (HALL, 286, 22, "флаер"),
    "postcard": (STORE, 196, 20, "открытка"),
    "manual": (UTILITY, 244, 4, "инструкция к вентилятору"),
}
# мебель: (картинка, этаж, x, d)
PROPS = [
    ("rack_a", HALL, 148, 28), ("rack_b", HALL, 372, 28), ("counter", HALL, 286, 24), ("mannequin", HALL, 98, 22),
    ("mannequin2", HALL, 448, 26), ("booth", HALL, 224, 30), ("rack_c", HALL, 446, 6),
    ("shelf", STORE, 120, 30), ("table", STORE, 196, 22), ("bin", STORE, 312, 20), ("crates", STORE, 476, 24),
    ("crate", STORE, 258, 28), ("bales", STORE, 90, 8), ("crate", STORE, 368, 6),
    ("boiler", UTILITY, 262, 24), ("fan", UTILITY, 206, 26), ("bales", UTILITY, 96, 22),
]
LAMPS = [(70, HALL), (210, HALL), (360, HALL), (490, HALL), (100, STORE), (312, STORE), (470, STORE),
         (90, UTILITY), (230, UTILITY)]

DRESS = [  # кат-сцена переодевания: (кто, подпись)
    ("hero", "Вы: тёплая куртка с капюшоном"), ("urk", "Урк: тоже куртка"),
    ("sor", "Сор: шапка и шарф"), ("ness", "Несс: детский комбинезон. Молчите."),
]
DRESS_TIME = 2.0

SCRIPT = {  # реплики по ходу: (кто, что)
    "enter": [("urk", "Вошли. Дверь прикрыл. Свет не трогать."), ("sor", "Сколько тут всего...")],
    "racks": [("ness", "**Куртки**! Берём и уходим?"),
              ("urk", "Нет. Пустые вешалки заметят сразу. Пропажу не скрыть."),
              ("hero", "Значит, ищем там, где не считают. Внизу должна быть **кладовая**.")],
    "store": [("sor", "Тюки, коробки... Одежда без ярлыков. То, что нужно."),
              ("ness", "Переодеваемся по очереди. Я не смотрю.")],
    "dressed": [("urk", "Теперь мы как они. Издалека."),
                ("hero", "Перед уходом соберём всё с буквами: пригодится разобрать их **язык**.")],
    "leave_early": [("ness", "Погоди. Без бумажек с их буквами мы так и будем немыми.")],
}

# чем занят каждый: (этаж, x, d, поза). Позы: rummage — роется спиной к нам, left/right — смотрит вбок,
# front — стоит лицом, sit — сидит на ящике
TASKS = {
    "browse": {"urk": [(HALL, 76, 8, "right"), (HALL, 120, 4, "front"), (HALL, 70, 18, "left")],
               "sor": [(HALL, 152, 22, "rummage"), (HALL, 372, 22, "rummage"), (HALL, 420, 8, "left")],
               "ness": [(HALL, 248, 16, "right"), (HALL, 224, 24, "rummage"), (HALL, 330, 6, "front")]},
    "store": {"urk": [(STORE, 452, 16, "rummage"), (STORE, 390, 14, "left")],
              "sor": [(STORE, 120, 22, "rummage"), (STORE, 196, 12, "rummage"), (STORE, 90, 14, "front")],
              "ness": [(STORE, 258, 20, "rummage"), (STORE, 350, 4, "right")]},
    "dressed": {"urk": [(STORE, 430, 6, "left"), (STORE, 430, 6, "right")],  # сторожит лестницу
                "sor": [(STORE, 368, 5, "sit")],
                "ness": [(STORE, 236, 4, "front"), (STORE, 258, 20, "rummage")]},
}


def level(floor, x, d):
    return x, BASE[floor] + d


class Mate:
    def __init__(self, name, x, d):
        self.name, self.floor = name, HALL
        self.x, self.y = level(HALL, x, d)
        self.path, self.pose, self.facing = [], "front", 1
        self.phase, self.task, self.wait = None, 0, random.uniform(0.2, 1.5)

    def route(self, floor, x, d):
        """Путь до места: по этажу напрямик, между этажами — по лестницам."""
        path, here = [], self.floor
        while here != floor:
            for top, top_x, bottom, bottom_x in STAIRS:
                if floor > here == top:
                    path += [level(top, top_x, STAIR_D), level(bottom, bottom_x, STAIR_D)]
                    here = bottom
                    break
                if floor < here == bottom:
                    path += [level(bottom, bottom_x, STAIR_D), level(top, top_x, STAIR_D)]
                    here = top
                    break
        self.floor = floor
        return [*path, level(floor, x, d)]

    def update(self, delta_time, phase):
        tasks = TASKS[phase][self.name]
        if phase != self.phase:
            if self.path:            # сначала дойти, куда шёл (не срезать с лестницы)
                pass
            else:
                self.phase, self.task, self.wait = phase, -1, random.uniform(0.0, 0.8)
        if self.path:
            tx, ty = self.path[0]
            dx, dy = tx - self.x, ty - self.y
            distance, step = math.hypot(dx, dy), MATE_SPEED * delta_time
            if abs(dx) > 1:
                self.facing = 1 if dx > 0 else -1
            if distance <= step:
                self.x, self.y = self.path.pop(0)
                if not self.path:
                    self.pose, self.wait = tasks[self.task % len(tasks)][3], random.uniform(4.0, 8.0)
            else:
                self.x, self.y = self.x + dx / distance * step, self.y + dy / distance * step
            return
        self.wait -= delta_time
        if self.wait <= 0:
            self.task = (self.task + 1) % len(tasks)
            floor, x, d, pose = tasks[self.task]
            if math.dist((self.x, self.y), level(floor, x, d)) < 2:
                self.pose, self.wait = pose, random.uniform(4.0, 8.0)
            else:
                self.path = self.route(floor, x, d)

    @property
    def walking(self):
        return bool(self.path)


class Shop:
    def __init__(self, dressed=False, found=()):
        self.floor, self.x, self.d = ENTRY[0], float(ENTRY[1]), 12.0
        self.stair, self.t = None, 0.0      # на какой лестнице и где на ней (0 — верх, 1 — низ)
        self.facing, self.moving = 1, False
        self.dressed = dressed
        self.found = set(found)
        self.said = {"enter", "racks", "store", "dressed"} if dressed else set()
        self.dressing = None                # секунды кат-сцены
        self.been_below = dressed
        self.mates = [Mate("urk", 60, 6), Mate("sor", 84, 20), Mate("ness", 96, 4)]

    @property
    def phase(self):
        return "dressed" if self.dressed else "store" if self.been_below else "browse"

    def position(self):
        if self.stair is None:
            return level(self.floor, self.x, self.d)
        top, top_x, bottom, bottom_x = STAIRS[self.stair]
        a, b = level(top, top_x, STAIR_D), level(bottom, bottom_x, STAIR_D)
        return a[0] + (b[0] - a[0]) * self.t, a[1] + (b[1] - a[1]) * self.t

    def stair_here(self):
        """Лестница под ногами: (номер, "down" или "up") или None."""
        for n, (top, top_x, bottom, bottom_x) in enumerate(STAIRS):
            for floor, x, way in ((top, top_x, "down"), (bottom, bottom_x, "up")):
                if self.stair is None and self.floor == floor and abs(self.x - x) < 18 and self.d < 20:
                    return n, way
        return None

    def update(self, delta_time, mx=0, my=0):
        """mx, my: -1, 0, 1. Возвращает ключ реплик, если пора заговорить."""
        if self.dressing is not None:
            self.dressing += delta_time
            if self.dressing >= DRESS_TIME * len(DRESS):
                self.dressing, self.dressed = None, True
            return None
        before = self.position()
        if self.stair is None:
            found = self.stair_here()
            if found and (my < 0 if found[1] == "down" else my > 0):
                self.stair, self.t = found[0], 0.001 if found[1] == "down" else 0.999
        if self.stair is not None:
            top, top_x, bottom, bottom_x = STAIRS[self.stair]
            downhill = 1 if bottom_x > top_x else -1
            along = mx * downhill - my if mx or my else 0
            length = math.dist(level(top, top_x, 0), level(bottom, bottom_x, 0))
            self.t += max(-1, min(1, along)) * SPEED * delta_time / length
            if self.t <= 0:
                self.stair, self.floor, self.x, self.d = None, top, float(top_x), float(STAIR_D)
            elif self.t >= 1:
                self.stair, self.floor, self.x, self.d = None, bottom, float(bottom_x), float(STAIR_D)
        else:
            left, right = SPAN[self.floor]
            self.x = max(left, min(right, self.x + mx * SPEED * delta_time))
            self.d = max(0.0, min(DEPTH, self.d + my * SPEED * 0.6 * delta_time))
        x, y = self.position()
        self.moving = math.dist(before, (x, y)) > 0.1
        if abs(x - before[0]) > 0.1:
            self.facing = 1 if x > before[0] else -1
        if self.stair is None and self.floor != HALL:
            self.been_below = True
        for mate in self.mates:
            mate.update(delta_time, self.phase)
        return self._speak()

    def _speak(self):
        on_floor = self.stair is None
        for key, ready in (("enter", True),
                           ("racks", on_floor and self.floor == HALL and self.x > 130),
                           ("store", on_floor and self.floor == STORE),
                           ("dressed", self.dressed)):
            if ready and key not in self.said:
                self.said.add(key)
                return key
        return None

    def near(self, floor, x, reach=26):
        return self.stair is None and self.floor == floor and abs(self.x - x) < reach

    def action(self):
        """Что сделает E: ("dress",), ("take", вещь), ("leave",) или None."""
        if self.dressing is not None:
            return None
        if not self.dressed and self.near(*WARDROBE, 36):
            return ("dress",)
        for name, (floor, x, _, _) in ITEMS.items():
            if name not in self.found and self.near(floor, x):
                return ("take", name)
        if self.dressed and self.near(*ENTRY, 30):
            return ("leave",)
        return None

    def use(self):
        """Возвращает "leave", "leave_early" или None."""
        action = self.action()
        if not action:
            return None
        if action[0] == "dress":
            self.dressing = 0.0
        elif action[0] == "take":
            self.found.add(action[1])
        elif len(self.found) < len(ITEMS):
            return "leave_early"
        else:
            return "leave"
        return None
