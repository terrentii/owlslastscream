"""Логика полёта дрона без графики: движение, высота, объекты съёмки, столкновения, помехи.

Мир тот же, что на земле: x — восток, y — север, z — высота. 85 единиц мира ≈ метр.
"""
import math

from src.city import BUILDINGS, CIRCLE, LAMPS, OX, OY, PROPS, ROAD_Y, SHAPES, footprint

METRE = 85
SPEED, CLIMB = 450, 450             # единиц в секунду: около пяти метров
INERTIA = 4.0                       # как быстро дрон разгоняется и тормозит
LOOKED = 1.2                        # на сколько радиан надо покрутить камерой в обучении
CEILING, FLOOR = 60 * METRE, 80
CLIMB_GOAL = 20 * METRE             # подняться на двадцать метров и не опускаться (ниже — позже, с маскировкой)
ZOOMS = (1, 2, 4)
FOV = 75                            # по вертикали без приближения
PHOTO_RANGE = 85 * METRE
JAM_RADIUS = 2200                   # вокруг чужого артефакта дрон ловит помехи
# мембрана у стенда смотрит на город: вне её ультразвукового луча связь быстро пропадает
# (перенастроим по сюжету); см. docs/technology.md
ANTENNA = -20, 1068
AIM = math.atan2(OY - ANTENNA[1], OX - ANTENNA[0])
NEAR = 2200                         # у самого стенда связь есть во все стороны
BEAM, EDGE_OF_BEAM = math.radians(22), math.radians(32)
REACH, LOST = 15500, 17000          # дальность по лучу
# что считается инфраструктурой (обычные дома — нет); нужно NEEDED разных. Игроку список не показывают
INFRASTRUCTURE = ("grocery", "shop", "block", "school", "yard", "lamp", "road")
NEEDED = 5
HOME_RADIUS = 500                   # «над пультом»
BODY = 25                           # полуразмах дрона: настолько не подпустят предметы
CITY_NEAR = 4800                    # ближе этого к середине города низкий полёт замечают
# насколько крупным объект «виден» прицелу: радиус в мире (здания берут свой)
SIZE = {"yard": 520, "lamp": 110, "road": 240}


def solids():
    """Здания как коробки: (имя, x0, x1, y0, y1, высота стен, высота крыши)."""
    found = []
    for name, x, y in BUILDINGS:
        margin, front, side, _, depth, height, roof = SHAPES[name.split("_")[0]]
        # фасад стоит там же, где на земле: картинка отцентрована по x, боковая — справа
        x0, _, x1, _, _, _ = footprint(name, x - (margin * 2 + front + side) / 2, y)
        found.append((name, x0, x1, y, y + depth, height, roof))
    return found


def targets():
    """Что может попасть в кадр: {вид: [(x, y, высота середины)]}."""
    found = {}
    for name, x0, x1, y0, y1, height, _ in solids():
        found.setdefault(name.split("_")[0], []).append(((x0 + x1) / 2, (y0 + y1) / 2, height / 2))
    swings = [(x, y) for name, x, y, _, _ in PROPS if name in ("swing", "slide", "fort")]
    found["yard"] = [(sum(x for x, _ in swings) / len(swings), sum(y for _, y in swings) / len(swings), 60)]
    found["lamp"] = [(x, y, 250) for x, y in LAMPS]
    found["road"] = [(OX + x, OY + ROAD_Y, 0) for x in range(-3600, 2900, 450)]
    return found


class Flight:
    def __init__(self, home, photos=(), taught=False, free=False, obstacles=()):
        self.obstacles = obstacles   # (x, y, полуширина, полуглубина, высота): в них не влететь
        self.home, self.free = home, free   # free: полёт без задания, просто осмотреться
        self.x, self.y, self.z = home[0], home[1], 200.0
        self.yaw, self.pitch = 0.0, -0.15      # yaw 0 — на восток, против часовой
        self.zoom = 0
        self.photos = set(photos)
        self.climbed = free
        taught = taught or free or bool(self.photos)    # осмотр и зум показывают только в первый раз
        self.looked, self.zoomed = (LOOKED if taught else 0.0), taught
        self.speed = [0.0, 0.0, 0.0]            # вперёд, вбок, вверх
        self.crashed = False
        self.away = False      # уже отлетал от дома: тогда низко над пультом — это посадка
        self.exposed = 0.0     # сколько секунд уже висим низко у города
        self.buildings, self.targets = solids(), targets()

    @property
    def done(self):
        return not self.free and len(self.photos) >= NEEDED

    @property
    def step(self):
        """Что сейчас делать: осмотреться → подняться → попробовать зум → снимать → вернуться."""
        if self.free:
            return "free"
        if self.looked < LOOKED:
            return "look"
        if not self.climbed:
            return "climb"
        if not self.zoomed:
            return "zoom"
        return "return" if self.done else "photo"

    @property
    def low(self):
        return self.z < CLIMB_GOAL - 60

    def magnify(self, way):
        self.zoom = max(0, min(len(ZOOMS) - 1, self.zoom + way))
        self.zoomed = self.zoomed or (way > 0 and self.climbed)

    @property
    def fov(self):
        return math.degrees(2 * math.atan(math.tan(math.radians(FOV) / 2) / ZOOMS[self.zoom]))

    def turn(self, dx, dy):
        """Мышь: влево-вправо — поворот, вверх-вниз — наклон камеры. С зумом чувствительность меньше."""
        k = 0.0025 / ZOOMS[self.zoom]
        self.looked = min(LOOKED, self.looked + (abs(dx) + abs(dy)) * k)
        self.yaw = (self.yaw - dx * k) % math.tau
        self.pitch = max(-1.35, min(0.5, self.pitch + dy * k))

    def forward(self):
        flat = math.cos(self.pitch)
        return math.cos(self.yaw) * flat, math.sin(self.yaw) * flat, math.sin(self.pitch)

    def update(self, delta_time, ahead=0, right=0, up=0):
        """ahead/right/up: -1, 0 или 1."""
        if self.crashed:
            return
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        was = self.z
        if not self.signal():           # связь пропала: дрон сам тянется обратно к мембране
            back = math.atan2(ANTENNA[1] - self.y, ANTENNA[0] - self.x)
            self.x += math.cos(back) * SPEED * delta_time
            self.y += math.sin(back) * SPEED * delta_time
            return
        k = min(1.0, delta_time * INERTIA)
        for n, want in enumerate((ahead * SPEED, right * SPEED, up * CLIMB)):
            self.speed[n] += (want - self.speed[n]) * k
        forward, side, climb = self.speed
        self.x += (c * forward + s * side) * delta_time
        self.y += (s * forward - c * side) * delta_time
        self.z = max(FLOOR, min(CEILING, self.z + climb * delta_time))
        self.climbed = self.climbed or self.z >= CLIMB_GOAL
        self.away = self.away or math.hypot(self.x - self.home[0], self.y - self.home[1]) > 3 * HOME_RADIUS
        self.bump(was)
        for _, x0, x1, y0, y1, height, roof in self.buildings:
            if x0 - 40 < self.x < x1 + 40 and y0 - 40 < self.y < y1 + 40 and self.z < height + roof:
                self.crashed = True

    def bump(self, was):
        """Персонажи, корабль, ёлки, сугробы: дрон не разбивается, а упирается или садится сверху."""
        # ponytail: перебор всех (около девяти тысяч, в основном ёлки); станет тормозить — разложить по клеткам
        for x, y, rx, ry, top in self.obstacles:
            rx, ry, top = rx + BODY, ry + BODY, top + BODY
            dx, dy = self.x - x, self.y - y
            if abs(dx) >= rx or abs(dy) >= ry or self.z >= top:
                continue
            d = math.hypot(dx / rx, dy / ry)
            if d >= 1:
                continue
            if was >= top:          # опускались сверху
                self.z, self.speed[2] = top, 0.0
            elif d:                 # сбоку: выталкиваем к краю, вдоль него можно скользить
                self.x, self.y = x + dx / d, y + dy / d
            else:
                self.x = x + rx

    def aimed(self):
        """Что под прицелом (или None): тот объект, в чьём пятне на экране центр кадра глубже всего."""
        fx, fy, fz = self.forward()
        slack = math.radians(2.5) / ZOOMS[self.zoom]
        best, found = 1.0, None
        for kind, places in self.targets.items():
            for x, y, z in places:
                dx, dy, dz = x - self.x, y - self.y, z - self.z
                distance = math.sqrt(dx * dx + dy * dy + dz * dz)
                if 0 < distance < PHOTO_RANGE:
                    off = math.acos(max(-1.0, min(1.0, (dx * fx + dy * fy + dz * fz) / distance)))
                    share = off / (math.atan(SIZE.get(kind, 320) / distance) + slack)
                    if share < best:
                        best, found = share, kind
        return found

    def shoot(self):
        """Снимок: ("ok", вид) — засчитан, ("same", вид) — такое уже есть, ("no", …) — данных мало,
        None — снимать ещё нельзя (низко)."""
        if not self.climbed or self.low or self.crashed:
            return None
        kind = self.aimed()
        if kind not in INFRASTRUCTURE:
            return "no", kind
        if kind in self.photos:
            return "same", kind
        self.photos.add(kind)
        return "ok", kind

    @property
    def at_home(self):
        return math.hypot(self.x - self.home[0], self.y - self.home[1]) < HOME_RADIUS

    @property
    def landed(self):
        """Довели вручную и опустили к пульту."""
        return self.away and self.at_home and self.z < 220

    def alarm(self, delta_time):
        """0..4 — насколько сильно Несс уже кричит: чем ниже у города и чем дольше, тем громче."""
        low = self.low and not self.crashed and math.hypot(self.x - OX, self.y - OY) < CITY_NEAR
        self.exposed = self.exposed + delta_time if low else max(0.0, self.exposed - delta_time * 2)
        if not low:
            return 0
        return min(4, 1 + (self.z < 14 * METRE) + (self.z < 9 * METRE) + int(self.exposed // 3))

    def jamming(self):
        """0..1 — насколько забивает помехами артефакт."""
        x, y = CIRCLE[0], CIRCLE[1] + 140
        return max(0.0, 1.0 - math.hypot(self.x - x, self.y - y) / JAM_RADIUS)

    def signal(self):
        """0..1 — связь с мембраной: луч на город; назад и вбок улетать нельзя."""
        dx, dy = self.x - ANTENNA[0], self.y - ANTENNA[1]
        distance = math.hypot(dx, dy)
        off = abs((math.atan2(dy, dx) - AIM + math.pi) % math.tau - math.pi)
        beam = min(1.0, max(0.0, (EDGE_OF_BEAM - off) / (EDGE_OF_BEAM - BEAM)))
        beam *= min(1.0, max(0.0, (LOST - distance) / (LOST - REACH)))
        close = min(1.0, max(0.0, (NEAR + 900 - distance) / 900))
        return max(beam, close)

    def home_bearing(self):
        """(метры до дома, угол на дом относительно носа: 0 — прямо, плюс — влево)."""
        dx, dy = self.home[0] - self.x, self.home[1] - self.y
        return math.hypot(dx, dy) / METRE, (math.atan2(dy, dx) - self.yaw + math.pi) % math.tau - math.pi
