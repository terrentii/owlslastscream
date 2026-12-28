"""Вторая микромиссия: зарядить аккумуляторы мотоцикла на подстанции (`src/station.py`).

Стадии квеста: "fragment" (Сор рассчитал место обломка) → "bike" (Урк: нужен мотоцикл, а ему — заряд) →
"found" (разведка с компьютера нашла подстанцию) → "sneak" (Урк с аккумулятором идёт тенями) → "lookout"
(показать дрону сторожа) → "enter" (калитка или лаз) → "charge" → "return" → "charged".
"""
import math

import arcade
from PIL import Image, ImageDraw

from src import station
from src.camps import URK_PLACE
from src.city import OX, OY
from src.pixel import WORLD_SCALE
from src.ui import ACCENT, EDGE, PANEL, TEXT, pixel_panel, pixel_text

STAGES = ("fragment", "bike", "found", "sneak", "lookout", "enter", "charge", "return", "charged")
HOLDS = ("sneak", "lookout", "enter", "charge", "return")    # Урк занят делом
SPEED, CYCLE = 170, 240
WAIT = 600                  # отстали сильнее — Урк ждёт
LIFT_TIME, CABLE_TIME, CHARGE_TIME, WIDEN_TIME = 1.2, 1.5, 90.0, 4.0
HOOD_TIME, REVEAL_TIME = 0.6, 5.0       # капюшон Урка и обзор станции
RED = (240, 120, 110, 255)


def city(x, y):
    return x + OX, y + OY


# путь тенями: восточная тропа, потом посёлок южнее дороги, между фонарями и южными домами
ROUTE = [(1640, -330), (1640, -60), (2140, 360), (2590, 390), (3140, 660), (3940, 450), (4540, 140), (5240, 370),
         city(-3700, -1080), city(-2800, -860), city(-2300, -830), city(-2000, -1060), city(-1900, -1330), city(-1100, -1440), city(-250, -1470),
         city(500, -1450), city(1300, -1420), city(2100, -1430), city(2800, -1280), city(3400, -1100)]
LOOKOUT = ROUTE[-1]
SPOT = 13880, 560                                    # где заряжают
BATTERY_AT = SPOT[0] - 90, SPOT[1] - 10
SOCKET = 13850, 650                                  # откуда Урк тянет провода
LEAN = 13806, 636                                    # плечом к радиаторам большого трансформатора
HOLE_OUT = station.HOLE[0], station.HOLE[1] - 90
HOLE_IN = station.HOLE[0], station.HOLE[1] + 100
WICKET_OUT = station.WICKET[0] - 80, station.WICKET[1]
WICKET_IN = station.WICKET[0] + 120, station.WICKET[1]
WAYS = {"hole": [HOLE_OUT, HOLE_IN], "wicket": [WICKET_OUT, WICKET_IN]}

SOR_LINES = [
    ("sor", "Я посчитал, где упал первый **обломок**. Примерно, но круг небольшой."),
    ("sor", "Забрать его надо, пока не замело. Без него корабль не поднять."),
    ("hero", "Подойду к **Урку**. За безопасность отвечает он."),
]
BIKE_LINES = [
    ("urk", "Обломок? Руками не донесём. Он весит как мы все вместе."),
    ("urk", "Нужен **мотоцикл**. Он под тканью, целый. Только пустой."),
    ("urk", "Чтобы **мотоцикл** полетел, надо зарядить **аккумуляторы**. Наших генераторов на это не хватит."),
    ("urk", "У местных должно быть **электричество**. Сядь за **компьютер** и отправь **разведку**: пусть поищет."),
]
GO_LINES = [
    ("hero", "Нашлась **электростанция**. Но она под охраной, надо осторожнее."),
    ("urk", "По-другому мы отсюда не улетим. Давай сюда **аккумулятор**."),
    ("urk", "Я пойду тенями. Не отставай. А выйдешь на **свет** — накинь **капюшон** (**H**), иначе спалят."),
]
LOOKOUT_LINES = [
    ("urk", "Стоп. Дальше вслепую нельзя. Запускай **дрон**, пусть приглядит за сторожем."),
    ("urk", "Открой карту (**M**) и поставь его прямо над **сторожкой**."),
    ("urk", "Только сначала включи **маскировку** (**C**). Увидит дрон — проснётся."),
]
ENTER_LINES = [
    ("urk", "Вот он. Спит. Пусть спит и дальше."),
    ("urk", "Всё разглядел? Теперь внутрь. Тихо."),
]
CHARGE_LINES = [
    ("urk", "Сейчас зарядим. Стой рядом и ничего не трогай."),
    ("hero", "Ты правда понимаешь, как это устроено?"),
    ("urk", "Почти. Их техника — это наша, древняя, только сильно перекрученная. Провода я узнаю."),
    ("urk", "Это надолго. **Дрон** пока отправь на зарядку (**B**). Захочешь поговорить — я тут."),
]
DONE_LINES = [("urk", "Полный. Цепляю обратно. Уходим тем же путём, без геройства.")]
REWARD_LINES = [
    ("urk", "Дотащили. Теперь **мотоцикл** полетит."),
    ("urk", "И держи: пока заряжал, перебрал банку для **дрона**. Заряда хватит в полтора раза дольше."),
    ("urk", "**Осколок** ждать не будет. Я готовлю мотоцикл, а ты посчитай **маршрут** по данным Сора."),
    ("hero", "Все доработки теперь видно на **компьютере**, в разделе **модификаций**."),
]
TOPICS = [
    ("О подготовке", [
        ("hero", "Где ты научился ходить так, что тебя не слышно?"),
        ("urk", "В охране дальних экспедиций. Учат в основном ждать и слушать."),
        ("urk", "Смотреть, куда ступаешь. Считать своих. Не пугать то, чего не знаешь."),
        ("urk", "Однажды заторопился и спугнул стаю. Гнёзда бросили. С тех пор хожу медленнее.")]),
    ("О живой Прародине", [
        ("hero", "Что думаешь о том, что здесь живут?"),
        ("urk", "Нам говорили: пустой мир, лёд и камни. Выходит, говорили плохо."),
        ("urk", "Если нас увидят, у них перевернётся всё. А у нас тогда не будет дороги домой."),
        ("urk", "Значит так: никого не трогаем, ничего заметного не берём. Немного тока они переживут.")]),
    ("Об их технике", [
        ("hero", "Откуда у них наши провода?"),
        ("urk", "От предков. Когда уходили, всё с собой не увезли."),
        ("urk", "Люди это откопали и переделали по-своему. Грубо, но работает."),
        ("urk", "Нам это на руку: где плюс, я знаю и без их букв.")]),
]


def loaded(path, side, battery):
    """Кадр Урка с аккумулятором за спиной; side: 1 вправо, -1 влево, 0 анфас."""
    image = Image.open(path).convert("RGBA")
    out = Image.new("RGBA", (image.width + 24, image.height))
    top = image.getbbox()[1]
    pack = battery if side >= 0 else battery.transpose(Image.FLIP_LEFT_RIGHT)
    middle = out.width // 2
    x = middle - pack.width + 1 if side > 0 else middle - 1 if side < 0 else middle - pack.width // 2
    out.alpha_composite(pack, (max(0, x), top + 14))     # на спине, над поясом: по земле не волочится
    out.alpha_composite(image, (12, 0))
    if not side:                                         # анфас видны лямки
        draw = ImageDraw.Draw(out)
        for dx in (-5, 5):
            draw.line([(middle + dx, top + 19), (middle + dx, top + 23)], fill=(58, 44, 36, 255))
    return arcade.Texture(out)


def leaning(path):
    """Стоит, облокотившись: верх заваливается набок, ноги на месте."""
    image = Image.open(path).convert("RGBA")
    out = Image.new("RGBA", (image.width + 14, image.height))
    for y in range(image.height):
        shift = round(6 * max(0.0, 1 - y / (image.height * 0.8)))
        out.alpha_composite(image.crop((0, y, image.width, y + 1)), (7 + shift, y))
    return arcade.Texture(out)


class Mission:
    def __init__(self, game):
        self.game = game
        battery = Image.open(f"{station.ART}battery.png").convert("RGBA")
        self.looks = {hood: self.wardrobe("resources/persons/disguise/urk_" + ("hood_" if hood else ""), battery)
                      for hood in (False, True)}
        raise_ = [f"resources/persons/disguise/urk_hood{n}.png" for n in range(3)]
        self.raising = [loaded(p, 0, battery) for p in raise_]
        self.battery = arcade.Sprite(f"{station.ART}battery.png", scale=WORLD_SCALE)
        self.empty, self.full = self.battery.texture, arcade.load_texture(f"{station.ART}battery_full.png")
        self.active = False
        self.reset()

    @staticmethod
    def wardrobe(path, battery):
        """Кадры Урка: без капюшона или в нём."""
        walk = {side: [f"{path}walk_{way}{n}.png" for n in range(18)] for side, way in ((1, "right"), (-1, "left"))}
        return {"plain": {side: [arcade.load_texture(p) for p in frames] for side, frames in walk.items()},
                "carry": {side: [loaded(p, side, battery) for p in frames] for side, frames in walk.items()},
                "stand": arcade.load_texture(f"{path}idle.png"),
                "loaded": loaded(f"{path}idle.png", 0, battery),
                "kneel": [arcade.load_texture(f"{path}{name}.png") for name in ("idle", "fidget_left", "q_left")],
                "lean": leaning(f"{path}q_left.png")}

    def reset(self):
        self.at, self.path, self.moving, self.way, self.travel = URK_PLACE, [], False, 1, 0.0
        self.lift, self.packed = None, False      # подъём аккумулятора (секунды, надеваем ли) и за спиной ли он
        self.time, self.widen, self.noise, self.progress = 0.0, None, 0.0, 0.0
        self.suspicion, self.woke = 0.0, 0.0
        self.menu = None
        self.hood, self.dressing = False, 0.0
        self.reveal = None                       # сколько секунд идёт обзор станции
        self.note, self.note_left = "", 0.0

    @property
    def stage(self):
        return self.game.quest.stage

    @property
    def phases(self):
        return self.game.story_phases

    @property
    def holds(self):
        return self.stage in HOLDS

    def say(self, text):
        self.note, self.note_left = text, 3.5

    def talk(self, lines):
        self.game.dialogue.above = False
        self.game.dialogue.open("hero", lines)

    def move(self, stage):
        self.game.quest.move_on(stage)

    # ---------- начало и конец участия Урка ----------
    def begin(self):
        """Урк берётся за дело; после загрузки сохранения встаёт туда, где был."""
        self.reset()
        self.active, self.packed = True, True
        stage, urk = self.stage, self.game.crew.walkers["urk"]
        urk.sent, urk.route = False, []
        self.hood = True
        if stage == "sneak":
            leg = min(self.phases.get("urk_leg", 0), len(ROUTE) - 1)
            self.at, self.path = ROUTE[leg], ROUTE[leg + 1:]
            if not leg:                              # только что взял аккумулятор
                self.lift, self.packed, self.hood = [0.0, True], False, False
                self.at = urk.feet()
                self.path = ROUTE[1:]
        elif stage in ("lookout", "enter"):
            self.at = LOOKOUT
        elif stage == "charge":
            self.at, self.packed, self.time = LEAN, False, LIFT_TIME + CABLE_TIME
        elif stage == "return":
            self.at, self.path = SPOT, self.way_back()

    def release(self):
        self.active = False
        sprite, walker = self.game.urk, self.game.crew.walkers["urk"]
        sprite.texture = walker.front
        walker.place(walker.home_feet)
        walker.sent, walker.route, walker.homed = False, [], False
        self.game.turners["urk"].step = 0

    def way_back(self):
        way = WAYS[self.phases.get("entry", "hole")]
        return [SPOT, way[1], way[0], LOOKOUT, *ROUTE[::-1][1:-1], URK_PLACE]

    # ---------- ход ----------
    def update(self, delta_time, hero, e_held):
        self.note_left = max(0.0, self.note_left - delta_time)
        stage = self.stage
        here = self.game.town.station
        entry = self.phases.get("entry") if stage in STAGES else None
        self.woke = max(0.0, self.woke - delta_time)
        here.set(entry == "wicket", entry == "hole", self.woke > 0)
        if stage not in HOLDS:
            if self.active:
                self.release()
            return
        if not self.active:
            self.begin()
        self.moving = False
        talking = bool(self.game.dialogue.who)
        if self.reveal is not None:                  # обзор станции: все замерли
            self.reveal += delta_time
            if self.reveal >= REVEAL_TIME:
                self.end_reveal()
        elif self.lift:                              # за аккумулятор берётся, когда договорили
            if not talking:
                self.lift[0] += delta_time
                if self.lift[0] >= LIFT_TIME:
                    self.packed, self.lift = self.lift[1], None
        elif not self.hood:                          # и только потом накидывает капюшон
            if not talking:
                self.dressing += delta_time
                self.hood = self.dressing >= HOOD_TIME
        elif stage in ("sneak", "return"):
            self.follow(delta_time, hero, stage)
        elif stage == "lookout":
            self.watch()
        elif stage == "enter":
            self.enter(delta_time, hero, e_held)
        elif stage == "charge":
            self.charge(delta_time)
        self.spot(delta_time, hero)
        self.pose()

    def walk(self, delta_time, speed=SPEED):
        """Шаг по self.path; True, когда пришёл."""
        if not self.path:
            return True
        x, y = self.at
        dx, dy = self.path[0][0] - x, self.path[0][1] - y
        distance, step = math.hypot(dx, dy), speed * delta_time
        self.moving = True
        self.travel += min(step, distance)
        if abs(dx) > distance * 0.3:
            self.way = 1 if dx > 0 else -1
        if distance <= step:
            self.at = self.path.pop(0)
        else:
            self.at = x + dx / distance * step, y + dy / distance * step
        return not self.path

    def follow(self, delta_time, hero, stage):
        """Урк идёт своим маршрутом и только ждёт отставшего."""
        goal = self.path[-1] if self.path else self.at
        behind = math.dist(hero, self.at) > WAIT and math.dist(hero, goal) > math.dist(self.at, goal)
        if behind:
            if self.note_left == 0:
                self.say("Урк ждёт вас")
            return
        arrived = self.walk(delta_time)
        if stage == "sneak":
            self.phases["urk_leg"] = len(ROUTE) - len(self.path) - 1
            if arrived and math.dist(hero, self.at) < 500:
                self.move("lookout")
                self.talk(LOOKOUT_LINES)
        elif arrived and math.dist(hero, self.at) < 600:
            self.phases["mods"] = ["battery"]
            self.phases.pop("urk_leg", None)
            self.move("charged")
            self.talk(REWARD_LINES)

    def watch(self):
        """Дрон над сторожкой — но только под маскировкой, иначе сторож его увидит."""
        pet = self.game.pet
        if not pet or pet.away is not None or self.woke:
            return
        near = math.dist((pet.x, pet.y), station.BOOTH)
        if not pet.cloaked and near < pet.spotted:
            self.woke = 4.0
            pet.follow()
            self.say("Сторож заметил дрон! Включите маскировку (C)")
        elif pet.cloaked and pet.post and not pet.high and near < 600:
            self.phases["guard_seen"] = True
            self.move("enter")
            self.reveal = 0.0

    def end_reveal(self):
        self.reveal = None
        self.talk(ENTER_LINES)

    def near_wicket(self, hero):
        return not self.phases.get("entry") and math.dist(hero, station.WICKET) < 160

    def near_hole(self, hero):
        return not self.phases.get("entry") and self.widen is None and math.dist(hero, station.HOLE) < 190

    def enter(self, delta_time, hero, e_held):
        if self.phases.get("entry"):                 # проход есть: Урк идёт к трансформатору
            if self.walk(delta_time):
                self.move("charge")
                self.time = 0.0
                self.talk(CHARGE_LINES)
            return
        if self.widen is not None:                   # расширяет лаз
            if self.walk(delta_time):
                self.widen += delta_time
                if self.widen >= WIDEN_TIME:
                    self.open_way("hole")
            return
        opening = e_held and self.near_wicket(hero) and not self.woke
        if opening:
            self.progress += delta_time / 5
            self.noise += delta_time * 0.45
        else:
            self.noise = max(0.0, self.noise - delta_time * 0.35)
        if self.noise >= 1:                          # слишком шумели
            self.noise, self.progress, self.woke = 0.0, self.progress / 2, 6.0
            self.say("«Кто там?!» Сторож проснулся")
            self.game.send_back(LOOKOUT)
        elif self.progress >= 1:
            self.open_way("wicket")

    def open_way(self, way):
        self.phases["entry"] = way
        self.widen = None
        path = WAYS[way]
        self.path = ([] if way == "hole" else [path[0]]) + [path[1], SPOT]
        self.game.save_game()

    def charge(self, delta_time):
        before = self.time
        self.time += delta_time
        if before < LIFT_TIME:                       # снимает аккумулятор
            self.packed = False
        elif self.time >= LIFT_TIME + CABLE_TIME and self.at != LEAN:   # подключил — идёт прислониться
            self.path = self.path or [LEAN]
            self.walk(delta_time, 90)
        if self.time >= LIFT_TIME + CABLE_TIME + CHARGE_TIME and not self.game.dialogue.who and self.menu is None:
            self.lift, self.path = [0.0, True], self.way_back()
            self.move("return")
            self.talk(DONE_LINES)

    @property
    def charged(self):
        """0..1 — насколько заряжено."""
        return min(1.0, max(0.0, (self.time - LIFT_TIME - CABLE_TIME) / CHARGE_TIME))

    def lit(self, hero):
        return any(math.dist(hero, (light.x, light.y)) < light.radius * 0.6 for light in self.game.town.lights)

    def spot(self, delta_time, hero):
        """На свету без капюшона нас замечают: дают пару секунд, потом отход."""
        exposed = hero[0] > 6000 and not self.game.hood and self.lit(hero)
        self.suspicion = max(0.0, self.suspicion + (delta_time / 2.5 if exposed else -delta_time / 1.5))
        if self.suspicion >= 1:
            self.suspicion = 0.0
            self.say("Вас чуть не заметили! Отходим в тень")
            passed = ROUTE[:self.phases.get("urk_leg", len(ROUTE) - 1) + 1] if self.stage == "sneak" else ROUTE
            safe = [p for p in passed if not self.lit(p)]
            self.game.send_back(safe[-1] if safe else ROUTE[0])

    # ---------- вид ----------
    def pose(self):
        sprite = self.game.urk
        look = self.looks[self.hood]
        if self.moving:
            frames = look["carry" if self.packed else "plain"][self.way]
            texture = frames[int(self.travel / CYCLE * len(frames)) % len(frames)]
        elif self.widen is not None:
            texture = look["kneel"][int(self.widen * 5) % 3]
        elif self.stage == "charge" and self.time > LIFT_TIME:
            texture = look["lean"] if self.at == LEAN else look["kneel"][int(self.time * 5) % 3]
        elif not self.hood and self.dressing:
            texture = self.raising[min(2, int(self.dressing / HOOD_TIME * 3))]
        else:
            texture = look["loaded" if self.packed else "stand"]
        sprite.texture = texture
        sprite.position = self.at[0], self.at[1] + sprite.height / 2
        self.place_battery()

    def place_battery(self):
        """Отдельный аккумулятор виден, пока его поднимают, снимают или он стоит на зарядке."""
        high = self.battery.height / 2
        back = self.at[0], self.at[1] + 40
        ground = BATTERY_AT if self.stage in ("charge", "return") else (self.at[0] - 90, self.at[1] - 10)
        k = None
        if self.lift:
            k = self.lift[0] / LIFT_TIME             # с земли на спину
        elif self.stage == "charge":
            k = 1 - min(1.0, self.time / LIFT_TIME)  # со спины на землю
        if k is None:
            self.battery.visible = False
            return
        x = ground[0] + (back[0] - ground[0]) * k
        y = ground[1] + (back[1] - ground[1]) * k + math.sin(math.pi * k) * 70
        self.battery.position = x, y + high
        self.battery.visible = True
        filled = self.charged >= 1 or (self.charged > 0 and self.time % 1.0 < self.charged)
        self.battery.texture = self.full if filled else self.empty

    def things(self):
        return [self.battery] if self.active and self.battery.visible else []

    def draw_ground(self):
        """Провода от трансформатора к аккумулятору."""
        if self.stage != "charge" or self.time <= LIFT_TIME:
            return
        k = min(1.0, (self.time - LIFT_TIME) / CABLE_TIME)
        for n, color in enumerate(((150, 60, 56, 255), (30, 30, 44, 255))):
            end = BATTERY_AT[0] + 8 + n * 18, BATTERY_AT[1] + 30
            points = []
            for i in range(int(20 * k) + 1):
                t = i / 20
                points.append((SOCKET[0] + (end[0] - SOCKET[0]) * t,
                               SOCKET[1] + (end[1] - SOCKET[1]) * t - math.sin(math.pi * t) * (50 + n * 26)))
            if len(points) > 1:
                arcade.draw_line_strip(points, color, WORLD_SCALE)
                if self.time > LIFT_TIME + CABLE_TIME:       # по проводу бежит заряд
                    x, y = points[int(self.time * 14 + n * 7) % len(points)]
                    arcade.draw_lbwh_rectangle_filled(x - 3, y - 3, 6, 6, (130, 235, 199, 255))

    # ---------- разговоры и подсказки ----------
    def interact(self, hero):
        """E во время вылазки. True — нажатие было для неё."""
        if self.reveal is not None:
            self.end_reveal()
            return True
        if self.stage == "enter":
            if self.near_hole(hero):
                self.widen, self.path = 0.0, [HOLE_OUT]
                self.say("Урк: сейчас расширю")
                return True
            if self.near_wicket(hero):
                return True                          # калитку открывают, удерживая E
        if self.stage == "charge" and math.dist(hero, self.at) < 190:
            self.menu = 0
            return True
        return False

    def key(self, key):
        """Выбор темы разговора."""
        k = arcade.key
        rows = len(TOPICS) + 1
        if key in (k.UP, k.W):
            self.menu = (self.menu - 1) % rows
        elif key in (k.DOWN, k.S):
            self.menu = (self.menu + 1) % rows
        elif key == k.ESCAPE:
            self.menu = None
        elif key in (k.E, k.ENTER, k.RETURN):
            if self.menu < len(TOPICS):
                self.talk(TOPICS[self.menu][1])
            self.menu = None

    def prompt(self, hero):
        if self.stage == "enter":
            if self.near_hole(hero):
                return "E — показать дыру Урку"
            if self.near_wicket(hero):
                return "Держать E — открывать тихо"
        if self.stage == "charge" and math.dist(hero, self.at) < 190:
            return "E — поговорить с Урком"
        return None

    def goal(self):
        return {"fragment": "Подойти к Урку", "bike": "Компьютер: разведка", "found": "Рассказать Урку",
                "sneak": "За Урком, тенями", "lookout": "Дрон над сторожкой",
                "enter": "Проберитесь на станцию", "charge": f"Зарядка: {self.charged:.0%}",
                "return": "Домой, за Урком", "cloak": "Сор что-то нашёл",
                "charged": "Мотоцикл готовят" if self.phases.get("route") else "Компьютер: маршрут"}.get(self.stage)

    def draw_hud(self, w, h, hero):
        def meter(y, title, value, color):
            pixel_panel(w // 2, y, 112, 20, PANEL, EDGE)
            pixel_text(title, w // 2, y + 3, TEXT).draw()
            for i in range(24):
                arcade.draw_lbwh_rectangle_filled(w // 2 - 48 + i * 4, y - 7, 3, 3,
                                                  color if i < value * 24 else (40, 70, 86, 255))

        def over(point, text, color):
            x = (point[0] - hero[0]) / WORLD_SCALE + w / 2
            y = (point[1] - self.game.alien.center_y) / WORLD_SCALE + h / 2
            if 0 < x < w and 0 < y < h:
                pixel_text(text, x, y, color).draw()

        if self.reveal is not None:                  # кино: только полосы и плавное затемнение
            for y in (0, h - h // 10):
                arcade.draw_lbwh_rectangle_filled(0, y, w, h // 10, (4, 6, 14, 255))
            dark = max(0.0, 1 - self.reveal / 0.5, 1 - (REVEAL_TIME - self.reveal) / 0.5)
            if dark:
                arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (4, 6, 14, int(255 * min(1.0, dark))))
            pixel_text("Дрон: вид на станцию   ·   E — дальше", w // 2, h // 20, TEXT).draw()
            return
        if (goal := self.goal()) and self.stage not in ("march", "dressed"):
            pixel_panel(66, h - 13, 124, 15, PANEL, EDGE)
            pixel_text(goal, 66, h - 13, TEXT).draw()
        if not self.holds:
            return
        clock = self.game.clock
        if self.stage != "sneak" and not self.woke:          # сторож посапывает
            for n in range(3):
                k = (clock * 0.5 + n / 3) % 1
                over((station.BOOTH[0] - 40 + k * 70, station.BOOTH[1] + 260 + k * 110), "z", EDGE)
        if self.suspicion > 0.02:
            meter(46, "Вы на свету! H — капюшон", self.suspicion, RED)
        elif self.stage == "enter" and (self.noise or self.progress and not self.phases.get("entry")):
            meter(46, f"Шум · калитка {min(1, self.progress):.0%}", self.noise,
                  RED if self.noise > 0.65 else (255, 190, 90, 255))
        if self.note_left:
            pixel_panel(w // 2, h - 30, len(self.note) * 5 + 20, 13, PANEL, EDGE)
            pixel_text(self.note, w // 2, h - 30, TEXT).draw()
        if self.menu is not None:
            names = [name for name, _ in TOPICS] + ["Хватит"]
            pixel_panel(w // 2, h // 2, 120, len(names) * 12 + 14, PANEL, EDGE, cut=4)
            top = h // 2 + len(names) * 6 - 6
            for i, name in enumerate(names):
                pixel_text(name, w // 2, top - i * 12, ACCENT if i == self.menu else EDGE).draw()
