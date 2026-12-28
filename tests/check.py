"""Быстрая проверка без окна: .venv/bin/python -m tests.check"""
import os
import tempfile

from src import config

with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "s.json")
    assert config.load(path) == config.DEFAULTS
    for junk in ("не json", "[1, 2]", '{"volume": "громко", "width": 13, "snow": 99}'):
        with open(path, "w", encoding="utf-8") as f:
            f.write(junk)
        loaded = config.load(path)
        assert loaded["volume"] == 7 and loaded["width"] == 1280 and loaded["snow"] in range(4)
    config.save(dict(config.DEFAULTS, volume=3, fullscreen=False), path)
    assert config.load(path)["volume"] == 3 and config.load(path)["fullscreen"] is False

options = config.resolutions_for(2560, 1080)
assert (2560, 1080) in options and (1920, 1080) in options and (2560, 1440) not in options
assert (1234, 777) in config.resolutions_for(1234, 777)
print("OK")

# Scale2x/3x: размер растёт в целое число раз, новых цветов не появляется
from PIL import Image
from src.pixel import scale2x, scale3x

sample = Image.new("RGBA", (3, 3), (0, 0, 0, 255))
for i in range(3):
    sample.putpixel((i, i), (255, 255, 255, 255))
for factor, scale in ((2, scale2x), (3, scale3x)):
    result = scale(sample)
    assert result.size == (3 * factor, 3 * factor)
    assert set(result.getdata()) <= set(sample.getdata())
print("OK pixel")

# сдвиг камеры на целый пиксель не должен менять округление (иначе спрайты дрожат)
from src.light import snap

assert all(snap(v / 2 - k) == snap(v / 2) - k for v in range(-41, 41) for k in range(-7, 8))
print("OK snap")

# редкие движения: пришелец шевелится и возвращается в стойку
import arcade
from src.idle import MOVES, Fidget

for name in MOVES:
    stand = arcade.load_texture({"urk": "resources/persons/alien_urk/small/suit_idle0.png",
                                 "sor": "resources/persons/alien_sor/sor_light.png",
                                 "ness": "resources/persons/alien_ness/ness_small.png"}[name])
    sprite = arcade.Sprite(stand)
    fidget, seen = Fidget(sprite, name), []
    for _ in range(3000):  # 30 секунд
        fidget.update(0.01)
        seen.append(sprite.texture is stand)
    assert not all(seen) and sum(seen) > len(seen) * 0.6, name
print("OK idle")

# квест с картой: Несс просит, компьютер настраивается, стадия запоминается
from types import SimpleNamespace
from src.quest import COMPUTER_AT, SETUP_TIME, MapQuest

view = SimpleNamespace(story_phases={}, save_game=lambda: None)
quest = MapQuest(view)
quest.start()
assert not quest.busy  # без просьбы Несса настраивать нечего
assert "навигационную сетку" in " ".join(quest.talk()) and quest.stage == "asked"
assert quest.near(COMPUTER_AT) and not quest.near((0, 0))
quest.start()
quest.update(SETUP_TIME)
assert view.story_phases == {"map": "done"} and not quest.busy and quest.mapped
assert "сигнал" in " ".join(quest.talk()) and quest.stage == "scout" and quest.mapped
print("OK quest")

# поворот к собеседнику: по шагам туда и обратно
from src.turn import Turner, side_of

assert [side_of(*d) for d in ((100, 0), (-100, 0), (10, 100), (-10, 100), (0, -100))] == [2, -2, 3, -3, 0]
sprite = arcade.Sprite("resources/persons/alien_sor/sor_light.png")
turner = Turner(sprite, "sor", Fidget(sprite, "sor"))
for _ in range(50):
    turner.update(0.02, (sprite.center_x + 10, sprite.center_y + 100))
assert turner.step == 3 and sprite.texture is turner.textures[3]
for _ in range(50):
    turner.update(0.02)
assert turner.step == 0
print("OK turn")

# тропы проходимы от поляны до конца, восточная ведёт к выходу в город
from src.forest import PATHS, clear_depth

assert all(clear_depth(x, y) > 150 for path in PATHS for x, y, _ in path if abs(x - 640) < 5300)
assert clear_depth(5230, 265) > 0 and clear_depth(5190, 480) > 0
print("OK paths")

# русская раскладка: так pyglet на Linux отдаёт «у», «ц» и «ф» — номером клавиши
from pyglet.window.key import user_key
from src.window import RUSSIAN_KEYS

assert [RUSSIAN_KEYS[user_key(code)] for code in (26, 25, 38)] == [arcade.key.E, arcade.key.W, arcade.key.A]
print("OK keys")

# белки: три, то видны, то прячутся в ёлках, сквозь корабль и ящики не бегают
from src.animals import SHIP, Wildlife
from src.camps import Camps
from src.forest import Forest

camps = Camps()
wild = Wildlife(Forest([(0, 0, 500)]), camps.free, seed=1)
assert [a.kind for a in wild.all] == ["squirrel"] * 3
seen, gone = set(), set()
for _ in range(6000):
    wild.update(1 / 30, (640, 360))
    for a in wild.all:
        (gone if a.gone else seen).add(a)
        if not a.gone and a.state == "run" and not a.scared:
            assert abs(a.feet[0]) >= SHIP[0] - 20 or abs(a.feet[1]) >= SHIP[1] - 20
assert len(seen) == len(gone) == 3
print("OK animals")

# Кола в общем мире: по тропе и дороге можно дойти пешком, сцена идёт по порядку
from src.city import BUILDINGS, CHILD, LAMPS, ROAD_Y, OFFSET, FirstVisit, open_depth
from src.forest import clear_depth

assert all(open_depth(x, y) > 0 for _, x, y in BUILDINGS)
road = ROAD_Y + OFFSET[1]
assert all(max(clear_depth(x, road), open_depth(x, road)) > 60 for x in range(4800, int(CHILD[0]), 60))
visit = FirstVisit()
far = (0, 0)
assert visit.update(far, False) is None and not visit.scripted
assert visit.update((LAMPS[0][0] - 100, LAMPS[0][1] + 150), False) and visit.scripted
visit.update(far, True)
assert visit.step == "lamp"
visit.update(far, False)
assert visit.step == "walk2" and visit.update((CHILD[0] - 250, CHILD[1]), False)
visit.update(far, False)
assert visit.step == "done" and not visit.scripted
quest.view.story_phases["map"] = "seen"
assert "дрон" in " ".join(quest.talk()) and quest.stage == "gather" and quest.mapped
print("OK city")

# реплика про свет звучит и после сброса квеста, и без второго разговора с Нессом
from src.city import Town

town = Town()
for stage in ("done", "seen", None, "scout"):
    town.visit.step = "walk" if stage == "done" else "done"
    town.update(0.1, (0, 0), False, stage)
    if stage in ("done", "scout"):
        assert town.update(0.1, LAMPS[0], False, stage) or town.visit.step == "done"
assert town.update(0.1, (0, 0), False, None) is None and town.visit.step == "walk"
assert "Свет" in town.update(0.1, LAMPS[0], False, "scout")[0][1]
print("OK replay")

# сбор: Несс идёт сразу, остальные после предупреждения, в конце дрон достан и взлетает
from src.crew import ALTITUDE, PAD, Crew

mates = {name: arcade.Sprite(path, scale=3) for name, path in (
    ("ness", "resources/persons/alien_ness/ness_small.png"), ("sor", "resources/persons/alien_sor/sor_light.png"),
    ("urk", "resources/persons/alien_urk/small/suit_idle0.png"))}
mates["ness"].position, mates["sor"].position, mates["urk"].position = (740, 240), (490, 750), (1640, -260)
crew = Crew(mates)
for _ in range(600):
    assert not crew.update(1 / 30, "gather", [], None)
assert crew.walkers["ness"].arrived and crew.drone_out and not crew.walkers["sor"].sent
assert any(crew.update(1 / 30, "gather", ["sor", "urk"], None) for _ in range(600))
assert crew.near_pad(PAD)
crew.toggle()
for _ in range(200):
    crew.update(1 / 30, "drone", ["sor", "urk"], None)
assert crew.altitude == ALTITUDE and len(crew.engine_lights()) == 3
crew.update(1 / 30, None, [], None)
assert not crew.walkers["ness"].sent and tuple(mates["sor"].position) == (490, 750)
print("OK crew")

# площадка и сугробы не перегородили дорогу и не легли на крыльца
from src.city import BUILDINGS, ROAD_Y, OFFSET, Town

town = Town()
assert all(town.free(x, ROAD_Y + OFFSET[1] - 60) for x in range(6800, 11500, 40))
assert all(town.free(x + (-80 if name.startswith(("house", "shop", "grocery")) else 0), y - 40)
           for name, x, y in BUILDINGS)
print("OK yard")

# за здание не зайти насквозь: фундамент на всю ширину и глубину
from src.city import footprint, inside

for (name, x, y), sprite in zip(BUILDINGS, town.buildings):
    plan = footprint(name, sprite.left, sprite.bottom)
    assert not town.free((plan[0] + plan[2]) / 2, y + plan[4] - 20)
    assert town.free((plan[0] + plan[2]) / 2, y + plan[4] + 20) or "block" in name or any(
        inside(other, (plan[0] + plan[2]) / 2, y + plan[4] + 20, 20) for other in town.plans)
    assert abs((plan[2] - plan[0]) - sprite.width) < 80
print("OK footprint")

import math

# полёт: высота, пять объектов инфраструктуры, не то — не засчитывается, столкновение, помехи
from src.flight import CLIMB_GOAL, NEEDED, Flight


def aim(flight, place):
    x, y, z = place
    flight.x, flight.y, flight.z, flight.yaw = x, y - 2500, 3600, math.pi / 2
    flight.pitch = math.atan2(z - 3600, 2500)


flight = Flight((-120, 800))
assert flight.shoot() is None and not flight.climbed
flight.update(10, up=1)  # высота копится и за большой шаг
assert flight.climbed and flight.z >= CLIMB_GOAL
aim(flight, flight.targets["house"][0])
assert flight.shoot()[0] == "no" and not flight.photos
for kind in ("road", "lamp", "school", "shop", "grocery"):
    aim(flight, flight.targets[kind][7 if kind == "road" else 0])
    assert flight.shoot() == ("ok", kind), (kind, flight.aimed())
    assert flight.shoot() == ("same", kind)
assert flight.done and len(flight.photos) == NEEDED
name, x0, x1, y0, y1, height, roof = flight.buildings[0]
flight.x, flight.y, flight.z = (x0 + x1) / 2, y0 - 200, height / 2
flight.yaw = 1.5707963
for _ in range(20):
    flight.update(0.05, ahead=1)
assert flight.crashed
assert Flight((0, 0)).jamming() == 0
print("OK flight")

# связь: над всем городом есть, назад и вбок пропадает быстро, и дрон сам возвращается
link = Flight((-120, 800))
for places in link.targets.values():
    for x, y, _ in places:
        link.x, link.y = x, y
        assert link.signal() == 1, (x, y)
for x, y in ((-3600, 1068), (-20, 4700), (-20, -2600)):
    link.x, link.y = x, y
    assert link.signal() == 0
link.x, link.y = -3600, 1068
for _ in range(200):
    link.update(0.05, ahead=1)
assert link.signal() > 0
print("OK signal")

# обучение идёт по шагам, ниже сорока метров не снимают
lesson = Flight((-120, 800))
assert lesson.step == "look"
lesson.turn(400, 200)
assert lesson.step == "climb"
lesson.update(10, up=1)
assert lesson.step == "zoom"
lesson.magnify(1)
assert lesson.step == "photo"
lesson.update(10, up=-1)
assert lesson.low and lesson.shoot() is None
print("OK lesson")

# объёмный корабль со всеми сторонами
from src import voxels

hull, _ = voxels.ship()
assert len(voxels.mesh(hull, 6)) > 3000
print("OK voxels")

# пришельцы в виде с дрона — спрайты: камера видит их с нужной стороны
from src.world3d import alien_views, view_of

assert [view_of(eye, (0, 0)) for eye in ((0, -100), (100, 0), (0, 100), (-100, 0), (70, -70))] == \
    ["front", "left", "back", "right", "q_left"]
assert all(len(alien_views(name)) == 6 for name in ("sor", "ness", "urk", "hero"))
print("OK views")

# под прицелом именно то, на что навёл: и мелкое рядом с крупным
probe = Flight((-120, 800))
for kind, places in probe.targets.items():
    hits = 0
    for place in places:
        aim(probe, place)
        hits += probe.aimed() == kind
    assert hits >= len(places) * 0.7, (kind, hits, len(places))
print("OK aim")

# дрон: вручную садится у пульта; брошенный летит домой по карте сам
manual = Flight((-120, 690))
assert manual.at_home and not manual.landed
manual.update(10, up=1)
for _ in range(100):
    manual.update(0.05, ahead=1)
assert manual.away and not manual.at_home
manual.x, manual.y, manual.z = -120, 700, 150.0
assert manual.landed

from src.crew import LANDING

crew.send_home(9000, 1500, 1800)
steps = 0
while not crew.fly_home(0.05):
    steps += 1
    assert steps < 2000
assert crew.returning is None and crew.altitude == 0 and 300 < steps
crew.update(0.05, "drone", ["sor", "urk"], None)
assert abs(crew.drone.center_x - LANDING[0]) < 1
print("OK return")

# колесо мыши приближает и отдаляет
from src.drone import DroneView

view = type("View", (), {"flight": Flight((0, 0))})()
DroneView.on_mouse_scroll(view, 0, 0, 0, 1)
assert view.flight.zoom == 1
DroneView.on_mouse_scroll(view, 0, 0, 0, -1)
assert view.flight.zoom == 0
print("OK wheel")

# низко у города Несс кричит всё сильнее; вдали и наверху молчит
from src.city import OX, OY

spy = Flight((-120, 800))
spy.x, spy.y, spy.z = OX, OY, 1500.0
heard = [spy.alarm(1.0) for _ in range(12)]
assert heard[0] == 1 and heard == sorted(heard) and heard[-1] == 4
spy.z = 3000.0
assert spy.alarm(1.0) == 0
spy.x, spy.y, spy.z = 0, 1000, 500.0
assert spy.alarm(1.0) == 0
print("OK alarm")

# вылазка: команда тянется следом, дверь вскрывают только вместе, в магазине всё достижимо прыжками
from src.raid import DOOR, Party
from src.shop import ENTRY, HALL, ITEMS, STAIRS, STORE, WARDROBE, Shop

mates = {n: arcade.Sprite("resources/persons/disguise/ness_idle.png", scale=3) for n in ("urk", "sor", "ness")}
walkers = {n: type("W", (), {"frames": {1: [m.texture], -1: [m.texture]}, "front": m.texture, "rate": 10,
                             "feet": lambda self, m=m: (m.center_x, m.center_y - m.height / 2)})()
           for n, m in mates.items()}
party = Party(type("C", (), {"sprites": mates, "walkers": walkers})(), lambda x, y: True)
for n in range(600):
    party.update(1 / 30, (DOOR[0] - 900 + min(n, 300) * 3, DOOR[1]), "march")
assert party.together(DOOR) and party.at_door(DOOR)
# идут все разом и ровно: пока герой идёт, каждый сдвигается каждый кадр примерно на его шаг
steps = {f.name: [] for f in party.followers}
hero_x = DOOR[0]
for _ in range(90):
    before = {f.name: f.sprite.center_x for f in party.followers}
    hero_x += 5
    party.update(1 / 60, (hero_x, DOOR[1]), "march")
    for f in party.followers:
        steps[f.name].append(f.sprite.center_x - before[f.name])
for name, moves in steps.items():
    assert all(2.5 < m < 8 for m in moves[30:]), (name, min(moves[30:]), max(moves[30:]))
for _ in range(120):
    party.update(1 / 60, DOOR, "march")
party.pick_lock(DOOR)
for _ in range(100):
    party.update(1 / 30, DOOR, "march")
assert party.open


def go(shop, floor, x, seconds=30.0):
    """Ногами игрока: по этажу и по лестницам (прыжков нет)."""
    for _ in range(int(seconds * 60)):
        if shop.stair is not None:
            shop.update(1 / 60, 0, -1 if floor > shop.floor else 1)
        elif shop.floor != floor:
            down = floor > shop.floor
            top, top_x, bottom, bottom_x = next(s for s in STAIRS if (s[0] if down else s[2]) == shop.floor)
            at = top_x if down else bottom_x
            if shop.stair_here():
                shop.update(1 / 60, 0, -1 if down else 1)
            else:
                shop.update(1 / 60, 1 if at > shop.x else -1, -1 if shop.d > 12 else 0)
        elif abs(x - shop.x) > 2:
            shop.update(1 / 60, 1 if x > shop.x else -1)
        else:
            return True
    return False


shop = Shop()
assert go(shop, HALL, ITEMS["flyer"][1]) and shop.action() == ("take", "flyer")
shop.use()
assert go(shop, STORE, WARDROBE[1]) and shop.action() == ("dress",), (shop.floor, shop.x, shop.stair)
shop.use()
for _ in range(700):
    shop.update(1 / 60)
assert shop.dressed
for name in ("postcard", "manual"):
    floor, x = ITEMS[name][:2]
    assert go(shop, floor, x) and shop.action() == ("take", name), (name, shop.floor, shop.x)
    shop.use()
assert go(shop, HALL, ENTRY[1]) and shop.action() == ("leave",) and shop.use() == "leave"

# спутники сами расходятся по делам, спускаются по лестницам и после переодевания устраиваются на складе
other = Shop()
spots = set()
for n in range(2400):
    other.update(1 / 60)
    spots |= {(m.name, m.floor, round(m.x), m.pose) for m in other.mates if not m.walking}
assert len(spots) >= 6 and {m.floor for m in other.mates} == {HALL}
other.dressed = True
for n in range(3600):
    other.update(1 / 60)
assert {m.floor for m in other.mates} == {STORE} and next(m for m in other.mates if m.name == "sor").pose == "sit"
print("OK raid")

# съёмка у таблички: разговор, полёт, карта
from src.raid import SCAN_TIME, Scan

scan = Scan()
scan.update(0.1, True)
assert scan.step == "talk"
scan.update(0.1, False)
assert scan.step == "fly"
for _ in range(int(SCAN_TIME * 10) + 2):
    scan.update(0.1, False)
assert scan.step == "map"
print("OK scan")

# дрон-питомец: следует, стоит на точке, прячется, маскируется, сам летает на зарядку
from src.pet import BATTERY, CLOAK_COOLDOWN, CLOAK_TIME, CRITICAL, TRIP, Pet


def fly(pet, seconds, hero=(0.0, 0.0)):
    for _ in range(int(seconds * 20)):
        pet.update(0.05, hero)


pet = Pet((0.0, 0.0))
fly(pet, 3)
assert pet.attached and pet.gives_away and pet.sees()
pet.send((2000.0, 500.0))
fly(pet, 8)
assert (pet.x, pet.y) == (2000.0, 500.0) and not pet.gives_away
pet.high = True
fly(pet, 3)
assert pet.hidden and not pet.spotted and not pet.sees()
pet.high = False
seen = pet.spotted or 700
before = pet.battery
pet.toggle_cloak()
fly(pet, 10)
assert pet.cloaked and 0 < pet.spotted < 700 and before - pet.battery > 25
fly(pet, CLOAK_TIME)
assert not pet.cloaked and pet.cooldown > CLOAK_COOLDOWN - 15
pet.toggle_cloak()
assert not pet.cloaked
pet.battery = CRITICAL + 0.5
fly(pet, 1)
assert pet.away is not None
fly(pet, TRIP)
assert pet.away is None and pet.battery > BATTERY - 2 and (pet.x, pet.y) == (2000.0, 500.0)
assert Pet((0, 0), pet.state()).post == (2000.0, 500.0)
print("OK pet")

# свободный полёт: без задания, заряд тратится, дрон остаётся где отпустили
free = Flight((0, 0), ("shop",) * NEEDED, free=True)
assert free.step == "free" and not free.done and free.climbed
pet = Pet((0.0, 0.0))
assert not pet.piloted(100) and pet.battery == BATTERY - 100
assert pet.piloted(BATTERY)
pet.landed_from_pilot((900.0, 800.0, 400.0), False)
assert pet.post == (900.0, 800.0)
pet.toggle_cloak()
pet.uncloak()
assert not pet.cloaked and pet.cooldown == CLOAK_COOLDOWN
print("OK fpv")

block = Flight((0, 0), free=True, obstacles=[(0, 600, 100, 100, 200)])
block.yaw, block.z = 1.5707963, 100
for _ in range(60):
    block.update(0.05, ahead=1)
assert block.y < 600 - 100 and not block.crashed, block.y
block.x, block.y, block.z, block.speed = 0, 600, 400, [0.0, 0.0, 0.0]
for _ in range(60):
    block.update(0.05, up=-1)
assert (block.x, block.y) == (0, 600) and block.z > 200, block.z
print("OK obstacles")

from src import station
from src.city import LAMPS
from src.mission import ROUTE

here = station.Station()
assert not here.free(*station.WICKET) and not here.free(*station.HOLE)
here.set(wicket=True)
assert here.free(*station.WICKET) and not here.free(*station.HOLE)
here.set(hole=True)
assert here.free(*station.HOLE) and not here.free(*station.WICKET)
# Урк идёт тенями: весь путь мимо фонарей (свет замечают в 0,6 радиуса лампы)
for (ax, ay), (bx, by) in zip(ROUTE, ROUTE[1:]):
    for n in range(21):
        point = ax + (bx - ax) * n / 20, ay + (by - ay) * n / 20
        assert all(math.dist(point, lamp) > 372 for lamp in LAMPS), point
print("OK station")

# X, клик и R/F поднимают дрона с зарядки, если есть на чём лететь
pet = Pet((0.0, 0.0))
pet.recharge()
fly(pet, 15)
assert pet.charging
pet.follow()
assert pet.away is None
pet.recharge()
pet.battery = 1.0
pet.follow()
assert pet.away is not None
print("OK drone lift")

