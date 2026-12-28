import arcade
from src.animals import Wildlife
from src.city import CITY_EDGE, SPAN, Town, open_depth
from src.drone import takeoff
from src.flight import NEEDED
from src.dialogue import DEBRIEFS, DEBRIEF_AT, LINES, READY, TALK_RANGE, WARN, Dialogue
from src.camps import MISSION, TECH, URK_PLACE, Camps
from src.crew import LANDING, PAD, TO_WARN, Crew
from src.forest import Forest, clear_depth
from src import help
from src.hub import Hub
from src.idle import Fidget
from src.lamps import make_lamps, positions
from src.light import Light
from src.minimap import Minimap
from src.mission import BIKE_LINES, GO_LINES, SOR_LINES, STAGES, Mission
from src.pet import BATTERY, CLOAK_COOLDOWN, CLOAK_TIME, Pet
from src.pixel import ROWS, WORLD_SCALE
from src import station
from src.quest import SIGNAL_PLACE, MapQuest
from src.raid import DISGUISED, DOOR, MARCH, SCAN_AT, SCAN_LINES, SCAN_TIME, Party, Scan
from src.windows.shop_view import ShopView
from src.ui import EDGE, PANEL, TEXT, pixel_panel, pixel_text
from src.turn import Turner
from src.settings import settings
from src.windows.world_view import WorldView
from src.animations.RunningAlien import RunningAlien
import random
import math
import json
import os
import time

BOOST, BOOST_TIME = 1.8, 5.0
HOOD_TIME, HOOD_SPEED = 0.45, 0.6   # сколько надевается капюшон и как замедляет
LAUNCH_TIME = 1.4
DRONE = ("drone", "scouted")  # стадии, когда пульт работает
PET = ("module", "cloak", *STAGES)  # стадии, когда дрон — питомец
CLOAKING = ("cloak", *STAGES)       # и когда у него есть маскировка
CINEMA_ROWS = ROWS * 2    # обзор станции: вдвое больше мира тем же пикселем
MODULE_LINES = [("hero", "Модуль управления снят с **пульта** и закреплён на костюме. Теперь дрон слушается меня."),
                ("hero", "Держать **M** — карта, клик — лететь туда. **X** — ко мне, **R/F** — выше и ниже, "
                         "**B** — на зарядку.")]
CLOAK_LINES = [("urk", "Держи. Прицепил дрону искажатель: воздух вокруг дрожит, и его почти не видно."),
               ("urk", "Почти. И батарею ест, и остывать ему надо. Кнопка **C**.")]


class GameView(WorldView):
    def __init__(self, window, player_position=None):
        super().__init__()
        self.window = window
        self.save_file = "saves/forest_save.json"
        self.last_save_time = 0
        self.save_interval = 20  # seconds
        
        # Позиция игрока
        self.player_position = player_position or self.load_save() or {'x': settings.width // 2, 'y': settings.height // 2}
        
        # Сюжетные фазы
        self.story_phases = self.load_story_phases()

        self.paused = False
        self.quest = MapQuest(self)
        self.dialogue = Dialogue(window)
        self.hub = Hub(window, self.quest)
        self.hub.game = self

        tile = arcade.load_texture('resources/pixel/snow.png')
        self.bg_list = arcade.SpriteList()
        step = tile.width * WORLD_SCALE
        for i in range(-5, 11):
            for j in range(-5, 5):
                snow = arcade.Sprite(tile, scale=WORLD_SCALE)
                snow.center_x, snow.center_y = 639 + (i + 0.5) * step, 360 + (j + 0.5) * step
                self.bg_list.append(snow)

        # Настройка камеры
        self.camera = arcade.camera.Camera2D()
        self.camera.use()
        self.camera.zoom = 0.75

        # Настройка пришельца
        self.alien_list = arcade.SpriteList()
        self.alien = RunningAlien(scale=WORLD_SCALE)
        self.alien.center_x = self.player_position['x']
        self.alien.center_y = self.player_position['y']
        self.alien_list.append(self.alien)
        
        # Стрелка
        self.arrow_list = arcade.SpriteList()
        self.arrow = arcade.Sprite('resources/pixel/arrow.png')
        self.arrow.scale = WORLD_SCALE
        self.arrow.center_x = self.alien.center_x
        self.arrow.center_y = self.alien.center_y + 400
        self.arrow.alpha = 0
        self.arrow_list.append(self.arrow)
        
        # Флаг для отображения стрелки
        self.show_arrow = self.story_phases.get("map") == "scout"
        self.arrow.alpha = 255 if self.show_arrow else 0

        # Настройки spaceship
        spaceship_texture = arcade.load_texture('resources/pixel/spaceship.png')
        self.spaceship = arcade.Sprite(scale=WORLD_SCALE)
        self.buildings_list = arcade.SpriteList()
        self.spaceship.texture = spaceship_texture
        self.spaceship.center_x = 0
        self.spaceship.center_y = 0
        self.buildings_list.append(self.spaceship)

        # Настройка Ness
        self.ness = arcade.Sprite('resources/persons/alien_ness/ness_small.png', scale=WORLD_SCALE)
        ness_center_x = settings.width // 2 + 100
        ness_center_y = settings.height // 4

        self.ness.center_x = ness_center_x
        self.ness.center_y = ness_center_y
        self.npc_list = arcade.SpriteList()
        self.npc_list.append(self.ness)

        # Настройка пришельца sor
        self.sor = arcade.Sprite('resources/persons/alien_sor/sor_light.png', scale=WORLD_SCALE)
        self.sor.center_x = settings.width // 2 - 150
        self.sor.center_y = settings.height // 4 + 500
        self.npc_list.append(self.sor)

        # Урк, охрана: стоит в лагере миссии
        self.urk = arcade.Sprite('resources/persons/alien_urk/small/suit_idle0.png', scale=WORLD_SCALE)
        self.urk.position = URK_PLACE[0], URK_PLACE[1] + 72
        self.npc_list.append(self.urk)
        self.turners = {name: Turner(sprite, name, Fidget(sprite, name))
                        for name, sprite in (("urk", self.urk), ("sor", self.sor), ("ness", self.ness))}

        self.crew = Crew({"ness": self.ness, "sor": self.sor, "urk": self.urk})
        self.boost = 0.0  # сколько секунд ещё длится рывок
        self.launching = 0.0
        self.data_left = 0.0  # сколько ещё показывать «данные получены»
        self.world3d = None  # мир для дрона строится при первом взлёте
        self.party = Party(self.crew, self.walkable)
        self.scan = None  # идёт ли съёмка местности
        self.e_held = False  # E держат: тихо открывают калитку
        self.pet, self.mapping = None, False  # дрон-питомец и открыта ли карта команд
        self.helping = False  # зажат Tab: список клавиш
        self.disguised, self.hood, self.hooding = False, False, 0.0
        self.hood_frames = [arcade.load_texture(f"resources/persons/disguise/hero_hood{n}.png") for n in range(4)]

        # Фонарики
        keep_clear = [(0, 0), (-240, 0), (240, 0), self.ness.position, self.sor.position, (settings.width // 2, settings.height // 2)]
        spots = positions((settings.width // 2, settings.height // 2), keep_clear)
        # у лагерей свой свет: общие фонарики не ставим рядом
        self.torch_list = make_lamps([p for p in spots if min(math.dist(p, TECH), math.dist(p, MISSION)) > 700])
        # Знак у выхода в город и лес вокруг
        self.sign = arcade.Sprite('resources/pixel/sign.png', scale=WORLD_SCALE)
        self.sign.center_x, self.sign.center_y = 5190, 480
        keep = [(0, 0, 500), (0, 800, 520), (*self.ness.position, 300), (*self.sor.position, 300), (*self.urk.position, 300), (*TECH, 600), (*MISSION, 600),
                (settings.width // 2, settings.height // 2, 300),
                *((lamp.center_x, lamp.bottom, 220) for lamp in self.torch_list)]
        self.forest = Forest(keep, more=[SPAN],
                             depth=lambda x, y: max(clear_depth(x, y), open_depth(x, y)))
        self.town = Town()

        self.camps = Camps()
        self.wildlife = Wildlife(self.forest, self.camps.free)
        self.minimap = Minimap(window.ctx, [("ship", (0, 0)), ("tech", TECH), ("mission", MISSION),
                                        ("signal", SIGNAL_PLACE)])
        self.mission = Mission(self)  # зарядка мотоцикла на подстанции
        self.clock = 0.0
        self.torch_lights = [Light(lamp.center_x, lamp.bottom, lamp.height * 0.85) for lamp in self.torch_list]
        self.lighting.lights = [*self.torch_lights, *self.camps.lights, *self.town.lights]
        # корабль, стойки и лагеря заслоняют луну и свет
        self.lighting.casters = [self.spaceship, self.sign, *self.torch_list, *self.camps.props.values(),
                                 *self.town.casters]
        self.lighting.solids = [self.spaceship, *self.camps.solids, *self.town.buildings]

        # коллизия для spaceship
        self.spaceship.width = spaceship_texture.width * WORLD_SCALE
        self.spaceship.height = spaceship_texture.height * WORLD_SCALE


        # сохранение могло остаться в чаще или внутри корабля: вывести игрока на открытое место
        if not self.walkable(self.alien.center_x, self.alien.bottom):
            self.alien.position = settings.width // 2, settings.height // 2
        while arcade.check_for_collision_with_list(self.alien, self.buildings_list):
            self.alien.center_x += 32

        # Управление
        self.left_pressed = False
        self.right_pressed = False
        self.up_pressed = False
        self.down_pressed = False

    def draw_world(self):
        canvas = self.window.pixels
        self.bg_list.draw(pixelated=True)
        self.camps.ground.draw(pixelated=True)
        self.town.ground.draw(pixelated=True)
        self.mission.draw_ground()
        (left, bottom), (width, height) = self._frame()
        right, top = left + width * WORLD_SCALE, bottom + height * WORLD_SCALE
        trees = self.forest.visible(left, bottom, right, top)
        animals = self.wildlife.seen()
        self.draw_night(self.ness, self.sor, self.urk, *animals, *(t for t in self.crew.things(self.quest.stage) if t is not self.crew.drone or not self.crew.altitude), *([self.town.child] if self.town.child.visible else []), *(tree for tree in trees if tree.shadow))
        # всё стоящее по порядку от дальнего к ближнему; кто ниже героя, тот перед ним
        things = [t for t in (self.spaceship, self.ness, self.sor, self.urk, self.sign, *animals, *self.torch_list,
                              *self.camps.props.values(), *(p for p in self.town.props if p.visible),
                              *self.crew.things(self.quest.stage), *self.mission.things())
                  if left - 900 < t.center_x < right + 900 and bottom - 900 < t.center_y < top + 900]
        base = lambda t: getattr(t, "ground", t.bottom)  # летящий дрон встаёт в очередь по земле под ним
        things = sorted(trees + things, key=lambda t: -base(t))
        feet = self.alien.bottom
        things = self.split_moving(things, base, feet)
        self.draw_figures(*(t for t in things if base(t) >= feet))
        canvas.layer("front")
        hero = ((self.alien.center_x - left) / WORLD_SCALE, (self.alien.center_y - bottom) / WORLD_SCALE, 34.0)
        self.draw_figures(*(t for t in things if base(t) < feet), fade=(self.spaceship, *self.town.buildings), hole=hero)
        self.camera.use()           # после света вернуть свой холст и смешивание слоя
        canvas._layer_blend()
        self.crew.touchdown.draw()  # снег из-под садящегося дрона — в воздухе, поверх всего

    def focus(self):
        """Куда смотрит камера: на героя, а во время обзора — на станцию."""
        return (station.CENTER[0], station.CENTER[1] + 80) if self.mission.reveal is not None else self.alien.position

    def zoom_out(self, on):
        canvas = self.window.pixels
        rows = CINEMA_ROWS if on else ROWS
        if canvas.rows != rows:
            canvas.rows = rows
            self.fit_camera()

    def on_hide_view(self):
        self.zoom_out(False)

    def movers(self):
        """Кто сейчас идёт или летит рядом: им нельзя дрожать относительно героя."""
        found = [s for name, s in self.crew.sprites.items()
                 if self.quest.stage in MARCH or self.crew.walking(name)
                 or name in self.crew.held and self.mission.moving]
        found += self.mission.things()
        if self.crew.guard or self.crew.returning or self.pet and self.pet.attached:
            found.append(self.crew.drone)
        return found

    def split_moving(self, things, base, feet):
        """Вынимает идущих из мира в слой героя. Кто заслонён стоящим, остаётся позади него."""
        moving, on_top, rest = [], [], []
        movers = self.movers()

        def covered(sprite, nearer):
            return any(t is not sprite and t not in movers and base(t) < base(sprite) and nearer(base(t))
                       and t.left < sprite.right and t.right > sprite.left
                       and t.bottom < sprite.top and t.top > sprite.bottom for t in things)

        for thing in things:
            if thing not in movers:
                rest.append(thing)
            elif base(thing) >= feet:       # позади героя
                if covered(thing, lambda line: line >= feet):
                    rest.append(thing)
                else:
                    moving.append((thing, base(thing)))
            elif covered(thing, lambda line: line < feet):
                moving.append((thing, base(thing)))  # перед героем, но за чем-то ближним
            else:
                on_top.append(thing)
        self.moving, self.on_top = moving, on_top
        return rest

    def partner(self):
        """Кто из команды стоит рядом (или None)."""
        if self.quest.stage in MARCH:  # на ходу не болтаем: реплики и так звучат
            return None
        distance, name = min(((arcade.get_distance_between_sprites(self.alien, turner.sprite), name)
                              for name, turner in self.turners.items() if not self.crew.walking(name)
                              and (name not in self.crew.held or self.dialogue.who == name)),
                             default=(math.inf, None))
        return name if distance < TALK_RANGE else None

    def interact(self):
        """E: вести разговор дальше, начать его или сесть за компьютер."""
        if self.scan and not self.dialogue.who:
            if self.scan.step == "map":
                self.scan.step = "done"
            return
        if self.dialogue.who:
            who = self.dialogue.who
            self.dialogue.advance()
            if not self.dialogue.who:
                self.after_talk(who)
        elif self.mission.interact(self.feet):
            pass
        elif who := self.partner():
            lines = self.ness_lines() if who == "ness" else self.crew_lines(who)
            self.dialogue.above = self.turners[who].sprite.center_y < self.alien.center_y - 40
            self.dialogue.open(who, lines)
        elif self.quest.stage == "march" and self.party.at_door(self.feet):
            self.party.pick_lock(self.feet)
        elif self.quest.stage == "raid" and self.crew.near_pad(self.alien.position):
            self.quest.move_on("march")  # дрон уходит сторожить сам, команда выдвигается
            self.party.trail = []
            self.party.say("sor", "Дрон молчит — значит, чисто. Пошли.")
        elif self.quest.stage == "raided" and self.crew.near_pad(self.alien.position):
            self.quest.move_on("module")
            self.dialogue.above = False
            self.dialogue.open("hero", MODULE_LINES)
        elif self.quest.stage in DRONE and self.crew.near_pad(self.alien.position):
            if not self.launching:
                self.crew.flying, self.launching = True, LAUNCH_TIME
        elif self.pet and self.crew.near_pad(self.alien.position):
            if self.pet.away is None:  # встать за пульт и лететь самому
                self.left_pressed = self.right_pressed = self.up_pressed = self.down_pressed = False
                self.mapping = self.helping = False
                self.save_game()
                takeoff(self, PAD, pet=self.pet)
        elif self.quest.near(self.alien.position):
            self.hub.show()
            self.left_pressed = self.right_pressed = self.up_pressed = self.down_pressed = False

    def debrief(self, who):
        """Разговор о прошедшей вылазке: один раз с каждым."""
        mission = DEBRIEF_AT.get(self.quest.stage)
        told = self.story_phases.setdefault("told", [])
        if not mission or f"{mission}:{who}" in told:
            return []
        told.append(f"{mission}:{who}")
        return DEBRIEFS[mission][who]

    def crew_lines(self, who):
        """Что скажут Сор и Урк: по стадии квеста."""
        if self.quest.stage == "gather":
            if who not in self.quest.warned:
                self.quest.warn(who)
                return WARN[who]
            return [(who, "Иду-иду.")]
        after = self.debrief(who)          # сперва о вылазке, следом — дело по сюжету
        for stage, name, then, lines in (("cloak", "sor", "fragment", SOR_LINES),
                                          ("fragment", "urk", "bike", BIKE_LINES),
                                          ("found", "urk", "sneak", GO_LINES)):
            if self.quest.stage == stage and who == name:
                self.quest.move_on(then)
                return after + lines
        if self.quest.stage == "bike" and who == "urk":
            return [("urk", "**Компьютер**, вкладка «Разведка». Ищи, где у них ток.")]
        if who == "urk" and self.quest.stage == "module":
            self.quest.move_on("cloak")
            return after + CLOAK_LINES
        if after:
            return after
        return READY[who] if self.quest.stage in DRONE else LINES[who]

    def ness_lines(self):
        report = [("hero", "Несс! Там **живые**. Они строят, жгут свет... и смеются.")] \
            if self.quest.stage == "seen" else []
        if after := self.debrief("ness"):
            return report + after
        return report + [("ness", line) for line in self.quest.talk()]

    def after_talk(self, who):
        if who == "ness" and self.quest.stage == "scout":  # Несс отправил к сигналу
            self.show_arrow = True
            self.arrow.alpha = 255

    def update_talk(self, delta_time):
        """Отошёл — разговор окончен."""
        if self.dialogue.who not in (None, "hero") and self.partner() != self.dialogue.who:
            self.after_talk(self.dialogue.who)
            self.dialogue.close()
        self.dialogue.update(delta_time)

    def on_mouse_motion(self, x, y, dx, dy):
        if self.hub.open and not self.paused:
            self.hub.mouse(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        if self.hub.open and not self.paused and button == arcade.MOUSE_BUTTON_LEFT:
            self.hub.mouse(x, y, pressed=True)
        elif self.mapping and self.pet and not self.paused and button == arcade.MOUSE_BUTTON_LEFT:
            canvas = self.window.pixels
            point = self.minimap.world_at(*canvas.size, self.alien.center_x >= CITY_EDGE, *canvas.to_canvas(x, y))
            if point:
                self.pet.send(point)

    def deliver(self, photos):
        """Дрон дома: снимки переписаны."""
        self.story_phases["photos"] = photos
        self.story_phases.pop("drone_air", None)
        self.data_left = 4.0
        if len(photos) >= NEEDED and self.quest.stage == "drone":
            self.quest.scouted()
        else:
            self.save_game()

    def update_drone(self, delta_time):
        """Дрон летит домой по карте; данные получает тот, кто дождался его у пульта."""
        self.data_left = max(0.0, self.data_left - delta_time)
        air = self.story_phases.get("drone_air")
        if not air:
            return
        if not air["landed"]:
            if not self.crew.returning:  # после загрузки сохранения
                self.crew.send_home(*air["at"])
            air["landed"] = self.crew.fly_home(delta_time)
            if not air["landed"]:
                air["at"] = list(self.crew.returning)
        if air["landed"] and self.crew.near_pad(self.alien.position):
            self.deliver(air["photos"])

    def send_back(self, point):
        """Чуть не попались: назад в тень."""
        self.alien.position = point[0], point[1] + self.alien.height / 2
        self.e_held = False

    @property
    def feet(self):
        return self.alien.center_x, self.alien.bottom

    def leave_shop(self):
        """Вышли из «Жакетов» переодетыми: все у двери, впереди дорога домой."""
        self.quest.move_on("dressed")
        self.alien.position = DOOR[0], DOOR[1] + self.alien.height / 2
        self.party = Party(self.crew, self.walkable)
        self.party.say("urk", "Обратно тем же путём. Спокойно, мы тут «свои».")
        self.window.switch_view("game")

    def toggle_hood(self):
        if self.disguised and not self.hooding:
            self.hood, self.hooding = not self.hood, HOOD_TIME
            if not self.hood:
                self.alien.wear(False)

    def update_raid(self, delta_time):
        """Переодевание, капюшон, команда в пути. True — ушли в магазин."""
        stage = self.quest.stage
        if stage in DISGUISED and not self.disguised:
            self.disguised = True
            self.alien.wear()
            self.crew.wear()
            for name, turner in self.turners.items():
                turner.wear(name)
        elif stage not in DISGUISED and self.disguised:  # квест сбросили: всё заново
            self.disguised = self.hood = False
            self.window.views.pop("game", None)
            self.window.switch_view("game")
            return True
        if self.hooding:  # капюшон поднимается по кадрам
            self.hooding = max(0.0, self.hooding - delta_time)
            if not self.hooding:
                self.alien.wear(self.hood)
        self.crew.guard = self.feet if stage in ("march", "dressed") else None
        if stage == "march":
            self.update_scan(delta_time)
        if stage in ("march", "dressed"):
            self.party.update(delta_time, self.feet, stage)
            if stage == "march" and self.party.open:
                self.party.lock = None
                self.quest.move_on("inside")
                stage = "inside"
        if stage == "inside":
            self.left_pressed = self.right_pressed = self.up_pressed = self.down_pressed = False
            self.window.views["shop"] = ShopView(self.window, self)
            self.window.switch_view("shop")
            return True
        return False

    def update_pet(self, delta_time):
        if self.quest.stage not in PET:
            self.pet, self.crew.pet, self.mapping = None, None, False
            return
        if not self.pet:
            self.pet = self.crew.pet = Pet(LANDING, self.story_phases.get("pet"), self.capacity)
        if self.pet.capacity != self.capacity:       # доработали банку: ставим уже заряженную
            self.pet.capacity = self.pet.battery = self.capacity
        self.pet.update(delta_time, self.feet)
        self.story_phases["pet"] = self.pet.state()

    @property
    def capacity(self):
        return BATTERY * 1.5 if "battery" in self.story_phases.get("mods", ()) else BATTERY

    def command_pet(self, key):
        """Кнопки дрона. True — нажатие было для него."""
        pet, k = self.pet, arcade.key
        if not pet or key not in (k.M, k.X, k.R, k.F, k.B, k.C, k.V):
            return False
        if key == k.M:
            self.mapping = True
        elif key == k.X:
            pet.follow()
        elif key in (k.R, k.F):
            pet.lift()
            if pet.away is None:
                pet.high = key == k.R
        elif key == k.B:
            pet.recharge()
        elif key == k.C and self.quest.stage in CLOAKING:
            pet.toggle_cloak()
        elif key == k.V:
            pet.uncloak()
        return True

    def draw_pet(self, w, h):
        """Дрон в левом нижнем углу: где он, заряд; тонкая черта под зарядом — маскировка или её КД."""
        pet = self.pet
        where = "заряжается" if pet.charging else "на зарядку" if pet.away is not None and pet.away < pet.leg \
            else "возврат" if pet.away is not None else "высоко" if pet.high else \
            "на точке" if pet.post else "за вами"
        pixel_panel(31, 26, 54, 20, PANEL, EDGE)
        pixel_text(where, 31, 29, (255, 160, 130, 255) if pet.gives_away else TEXT).draw()  # рыжим: выдаёт вас
        for i in range(10):
            color = (118, 235, 190, 255) if pet.battery > 120 else (255, 190, 90, 255)
            arcade.draw_lbwh_rectangle_filled(12 + i * 4, 21, 3, 3,
                                              color if i < pet.battery / pet.capacity * 10 else (40, 70, 86, 255))
        if pet.cloaked:
            arcade.draw_lbwh_rectangle_filled(12, 19, round(39 * pet.cloak_left / CLOAK_TIME), 1, (150, 220, 255, 255))
        elif pet.cooldown:
            arcade.draw_lbwh_rectangle_filled(12, 19, round(39 * (1 - pet.cooldown / CLOAK_COOLDOWN)), 1,
                                              (110, 120, 140, 255))

    def update_scan(self, delta_time):
        """У таблички «Кола» все встают, пока дрон снимает местность и собирается карта."""
        if self.scan is None:
            if not self.story_phases.get("city_map") and self.alien.center_x >= SCAN_AT[0]:
                self.scan = Scan()
                self.dialogue.above = False
                self.dialogue.open("hero", SCAN_LINES)
            return
        self.scan.update(delta_time, bool(self.dialogue.who))
        if self.scan.step == "fly":
            east, north = self.scan.drone()
            self.crew.guard = SCAN_AT[0] + east - 105, SCAN_AT[1] + north - 24
        elif self.scan.step == "done":
            self.story_phases["city_map"] = True
            self.scan = None
            self.save_game()
            self.party.say("urk", "Карта есть. До одежды — по дороге и направо. Идём.")

    def draw_bark(self, w, h):
        """Шёпот над головой того, кто говорит."""
        if not (self.party.bark_left and self.quest.stage in ("march", "dressed")):
            return
        who, text = self.party.bark
        sprite = {"urk": self.urk, "sor": self.sor, "ness": self.ness}[who]
        x = (sprite.center_x - self.alien.center_x) / WORLD_SCALE + w / 2
        y = (sprite.top - self.alien.center_y) / WORLD_SCALE + h / 2 + 8
        line = pixel_text(f"{ {'urk': 'Урк', 'sor': 'Сор', 'ness': 'Несс'}[who]}: {text}", 0, 0, TEXT)
        wide = line.content_width + 10
        line.x = round(min(w - wide / 2 - 3, max(wide / 2 + 3, x)))  # не дальше краёв экрана
        line.y = round(min(h - 30, max(34, y)))
        pixel_panel(line.x, line.y, wide, 12, PANEL, EDGE)
        line.draw()

    def walkable(self, x, y):
        return (self.forest.free(x, y) and self.camps.free(x, y) and self.town.free(x, y)
                and self.crew.free(x, y))

    @property
    def scanned(self):
        """Мини-карта есть там, где местность отсканирована: лес — по сетке, посёлок — по снимку дрона."""
        return self.quest.mapped and (self.alien.center_x < CITY_EDGE or bool(self.story_phases.get("city_map")))

    def draw_hud(self, w, h):
        child = self.town.child
        if self.town.laughing:  # смех: буквы всплывают над ребёнком
            x = (child.center_x - self.alien.center_x) / WORLD_SCALE + w / 2
            y = (child.top - self.alien.center_y) / WORLD_SCALE + h / 2 + 4 + int(self.town.time * 6) % 4
            if 0 < x < w and 0 < y < h:
                pixel_text("ха-ха!", x, y, TEXT).draw()
        if self.mission.reveal is not None:
            self.mission.draw_hud(w, h, self.alien.position)
            return
        self.draw_bark(w, h)
        if self.scan and self.scan.step == "fly":
            k = self.scan.time / SCAN_TIME
            if int(self.scan.time * 2.5) != int((self.scan.time - 1 / 30) * 2.5):  # щелчки затвора
                arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (220, 240, 255, 60))
            pixel_panel(w // 2, 24, 150, 22, PANEL, EDGE)
            pixel_text("Дрон снимает местность…", w // 2, 29, TEXT).draw()
            for i in range(24):
                color = (118, 235, 190, 255) if i < k * 24 else (40, 70, 86, 255)
                arcade.draw_lbwh_rectangle_filled(w // 2 - 48 + i * 4, 17, 3, 3, color)
        if self.quest.stage == "march":
            goal = "Урк вскрывает замок…" if self.party.lock is not None else "К «Жакетам», всем вместе"
            pixel_panel(66, h - 13, 124, 15, PANEL, EDGE)
            pixel_text(goal, 66, h - 13, TEXT).draw()
        elif self.quest.stage == "dressed":
            pixel_panel(66, h - 13, 124, 15, PANEL, EDGE)
            pixel_text("Домой, к стенду", 66, h - 13, TEXT).draw()
        self.mission.draw_hud(w, h, self.alien.position)
        pixel_text("Tab — клавиши", w - 34, 8, EDGE).draw()
        if self.quest.stage == "gather":
            done = sum(name in self.quest.warned for name in TO_WARN)
            text = f"Предупредить экипаж: {done}/{len(TO_WARN)}" if done < len(TO_WARN) else "Все идут к стенду"
            pixel_panel(66, h - 13, 124, 15, PANEL, EDGE)
            pixel_text(text, 66, h - 13, TEXT).draw()
        air = self.story_phases.get("drone_air")
        note = None
        if air and air["landed"]:
            note = "Дрон сел. Заберите данные у пульта"
        elif air and self.crew.returning:
            note = f"Дрон летит домой: {self.crew.home_distance() / 85:.0f} м · ждите у пульта"
        elif self.data_left:
            note = f"Данные получены: {len(self.story_phases.get('photos', []))}/{NEEDED}"
        if note:
            pixel_panel(w // 2, h - 13, 210, 15, PANEL, EDGE)
            pixel_text(note, w // 2, h - 13, TEXT).draw()
        if self.launching:
            pixel_panel(w // 2, 24, 108, 15, PANEL, EDGE)
            pixel_text("Дрон взлетает…", w // 2, 24, TEXT).draw()
        if self.dialogue.who == "hero":
            pixel_panel(w // 2, h - 12, 76, 13, PANEL, EDGE)
            pixel_text("E — дальше", w // 2, h - 12, TEXT).draw()
        if self.scan and self.scan.step == "map":
            pass  # на весь экран уже развёрнута новая карта
        elif self.scanned:
            self.minimap.frame(w, h)
        elif self.quest.mapped:
            self.minimap.lost(w, h, self.clock)
        if self.pet:
            self.draw_pet(w, h)
        self.quest.draw(w, h, self.alien.position)
        prompt = None
        if not (self.dialogue.who or self.hub.open or self.quest.notice or self.launching or self.scan):
            prompt = "E — вскрыть дверь" if self.quest.stage == "march" and self.party.at_door(self.feet) \
                and self.party.lock is None else \
                "E — дрон на автономный" if self.quest.stage == "raid" and self.crew.near_pad(self.alien.position) else \
                "E — поговорить" if self.partner() else \
                "E — взять модуль управления" if self.quest.stage == "raided" \
                and self.crew.near_pad(self.alien.position) else \
                ("E — перехватить дрон" if self.crew.returning else "E — запустить дрон") \
                if self.quest.stage in DRONE and self.crew.near_pad(self.alien.position) else \
                ("Дрон на зарядке" if self.pet.away is not None else "E — лететь на дроне (FPV)") \
                if self.pet and self.crew.near_pad(self.alien.position) else \
                "E — компьютер" if self.quest.near(self.alien.position) else None
        if not (self.dialogue.who or self.hub.open or self.mission.menu is not None):
            prompt = self.mission.prompt(self.feet) or prompt
        if prompt:
            pixel_panel(w // 2 + 20, 24, 136, 15, PANEL, EDGE)
            pixel_text(prompt, w // 2 + 20, 24, TEXT).draw()
        if self.helping:
            help.draw(w, h)

    def draw_overlay(self, canvas):
        if self.paused:
            return
        if self.hub.open:
            self.hub.draw()
            return
        if self.mission.reveal is not None:
            return
        if self.helping:  # список клавиш на холсте: окошки поверх холста его бы закрыли
            return
        if self.scanned and not (self.scan and self.scan.step == "map"):
            draw = self.minimap.draw_city if self.alien.center_x >= CITY_EDGE else self.minimap.draw
            draw(canvas, self.alien.position, self.clock, self.pet)
        self.dialogue.draw()
        if self.scan and self.scan.step == "map":  # поверх всех панелей и реплик
            canvas.screen_camera.use()
            self.minimap.big(*canvas.size, self.alien.position, self.clock)
        if self.mapping and self.pet:
            canvas.screen_camera.use()
            self.minimap.command(*canvas.size, self.alien.center_x >= CITY_EDGE, self.alien.position, self.pet,
                                 self.clock)

    def on_update(self, delta_time):
        if self.paused:
            return
            
        # Обновление снежинок
        
        # Автоматическое сохранение
        self.auto_save(delta_time)

        # скорость по оси X
        self.alien.change_x = 0
        if self.left_pressed and not self.right_pressed:
            self.alien.change_x = -settings.PLAYER_SPEED
        elif self.right_pressed and not self.left_pressed:
            self.alien.change_x = settings.PLAYER_SPEED

        # скорость по оси Y
        self.alien.change_y = 0
        if self.up_pressed and not self.down_pressed:
            self.alien.change_y = settings.PLAYER_SPEED
        elif self.down_pressed and not self.up_pressed:
            self.alien.change_y = -settings.PLAYER_SPEED

        if self.boost:  # перепугался: пять секунд ноги несут сами
            self.boost = max(0.0, self.boost - delta_time)
            self.alien.change_x *= BOOST
            self.alien.change_y *= BOOST
        if self.launching:  # дрон поднимается, и камера переходит на него
            self.alien.change_x = self.alien.change_y = 0
            self.launching = max(0.0, self.launching - delta_time)
            if not self.launching:
                self.save_game()
                air = self.story_phases.pop("drone_air", None)
                self.crew.returning = None
                takeoff(self, PAD, air if air and not air["landed"] else None)
                return
        if self.hood or self.hooding:  # в капюшоне не разбежишься; пока надевает — стоит
            k = 0.0 if self.hooding else HOOD_SPEED
            self.alien.change_x *= k
            self.alien.change_y *= k
        self.quest.update(delta_time)
        self.hub.update(delta_time)
        self.crew.held = {"urk"} if self.mission.holds else set()
        self.mission.update(delta_time, self.feet, self.e_held)
        cinema = self.mission.reveal is not None
        self.zoom_out(cinema)
        if cinema:
            self.mapping = self.helping = False
        self.minimap.mark(bool(self.story_phases.get("station")),
                          ("alert" if self.mission.woke else "sleep") if self.story_phases.get("guard_seen")
                          and self.mission.holds else None)
        self.update_drone(delta_time)
        self.update_pet(delta_time)
        if self.update_raid(delta_time):
            return
        if self.hub.open or self.quest.busy or self.scan or cinema or (self.town.visit.scripted and self.dialogue.who):  # герой стоит
            self.alien.change_x = self.alien.change_y = 0

        # Обновление позиций
        self.clock += delta_time
        self.camps.update(delta_time, self.alien.position)
        self.lighting.lights = [*self.torch_lights, *self.camps.lights, *self.town.lights,
                                *self.crew.engine_lights()]
        if self.crew.update(delta_time, self.quest.stage, self.quest.warned, self.dialogue.who):
            self.quest.gathered()
        for name, turner in self.turners.items():  # собеседник смотрит на героя
            if self.crew.walking(name) or self.quest.stage in MARCH or name in self.crew.held:
                turner.step = 0
            else:
                turner.update(delta_time, self.alien.position if self.dialogue.who == name else None)
        start_x, start_y = self.alien.position
        self.alien_list.update()
        self.alien.update_animation(delta_time * (BOOST if self.boost else 1))
        if self.hooding:  # кадры подъёма (или опускания) капюшона
            k = 1 - self.hooding / HOOD_TIME
            step = min(3, int((k if self.hood else 1 - k) * 4))
            self.alien.texture = self.hood_frames[step]
        # лес и стволы: по осям порознь, чтобы вдоль кромки скользить, а не застревать
        feet = self.alien.bottom - self.alien.center_y + 4
        x, y = self.alien.position
        if not self.walkable(x, y + feet):
            if self.walkable(x, start_y + feet):
                self.alien.center_y = start_y
            elif self.walkable(start_x, y + feet):
                self.alien.center_x = start_x
            else:
                self.alien.position = start_x, start_y
        
        lines = self.town.update(delta_time, (self.alien.center_x, self.alien.bottom),
                                 bool(self.dialogue.who), self.quest.stage)
        if lines:
            self.dialogue.above = False
            self.dialogue.open("hero", lines)
        if self.town.visit.step == "done" and self.quest.stage in ("done", "scout"):
            self.quest.saw_people()
            self.boost = BOOST_TIME
            self.show_arrow, self.arrow.alpha = False, 0
        if self.show_arrow:
            self.arrow.alpha = 0 if self.alien.center_x > CITY_EDGE - 600 else 255

        self.update_talk(delta_time)
        self.wildlife.update(delta_time, (self.alien.center_x, self.alien.bottom))

        # коллизия с spaceship
        if arcade.check_for_collision_with_list(self.alien, self.buildings_list):
            self.alien.center_x -= self.alien.change_x
            self.alien.center_y -= self.alien.change_y

        # коллизия с командой: мешает только подходить ближе, чтобы идущий не запер героя
        for mate in () if self.quest.stage in MARCH else (self.ness, self.sor, *(() if self.crew.held else (self.urk,))):
            if arcade.check_for_collision(self.alien, mate):
                after = math.dist(self.alien.position, mate.position)
                before = math.dist((self.alien.center_x - self.alien.change_x,
                                    self.alien.center_y - self.alien.change_y), mate.position)
                if after < before:
                    self.alien.center_x -= self.alien.change_x
                    self.alien.center_y -= self.alien.change_y
        self.window.snow.update(delta_time, self.alien.position, 1 / WORLD_SCALE)

        # обновляем позицию стрелки над головой пришельца
        if self.show_arrow:
            self.arrow.center_x = self.alien.center_x
            self.arrow.center_y = self.alien.center_y + 70

        target_x = 5580
        target_y = 385
        
        # угол между текущей позицией пришельца и целью
        dx = target_x - self.alien.center_x
        dy = target_y - self.alien.center_y
        angle = math.degrees(math.atan2(dy, dx))

        self.arrow.angle = -angle + 90

    def on_key_press(self, key, modifiers):
        """Обработка нажатия клавиш"""
        if key == arcade.key.Q and self.paused:
            self.save_game()
            self.window.switch_view("menu")
        elif self.hub.open and not self.paused:
            self.hub.key(key)
        elif self.mission.menu is not None and not self.paused:
            self.mission.key(key)
        elif key == arcade.key.ESCAPE:
            self.paused = not self.paused
        elif self.mission.reveal is not None and key != arcade.key.E:
            return

        elif key == arcade.key.P:
            self.delete_save()
        elif key == arcade.key.E and not self.paused:
            self.e_held = True
            self.interact()
        elif key == arcade.key.H and not self.paused:
            self.toggle_hood()
        elif not self.paused and self.command_pet(key):
            pass
        elif key == help.KEY:
            self.helping = True

        elif key == arcade.key.LEFT or key == arcade.key.A:
            self.left_pressed = True
        elif key == arcade.key.RIGHT or key == arcade.key.D:
            self.right_pressed = True
        elif key == arcade.key.UP or key == arcade.key.W:
            self.up_pressed = True
        elif key == arcade.key.DOWN or key == arcade.key.S:
            self.down_pressed = True

    def on_key_release(self, key, modifiers):
        """Обработка отпускания клавиш"""
        if key == help.KEY:
            self.helping = False
        if key == arcade.key.M:
            self.mapping = False
        if key == arcade.key.E:
            self.e_held = False
        if key == arcade.key.LEFT or key == arcade.key.A:
            self.left_pressed = False
        elif key == arcade.key.RIGHT or key == arcade.key.D:
            self.right_pressed = False
        elif key == arcade.key.UP or key == arcade.key.W:
            self.up_pressed = False
        elif key == arcade.key.DOWN or key == arcade.key.S:
            self.down_pressed = False
        elif key == arcade.key.P:
            self.delete_save()

    def save_game(self):
        save_data = {
            'player_position': {
                'x': self.alien.center_x,
                'y': self.alien.center_y
            },
            'story_phases': self.story_phases,
            'timestamp': time.time()
        }
        os.makedirs(os.path.dirname(self.save_file), exist_ok=True)
        with open(self.save_file, 'w', encoding='utf-8') as f:
            json.dump(save_data, f, ensure_ascii=False, indent=2)
        print(f"Сохранение создано: X={self.alien.center_x}, Y={self.alien.center_y}")

    def load_save(self):
        try:
            if os.path.exists(self.save_file):
                with open(self.save_file, 'r', encoding='utf-8') as f:
                    save_data = json.load(f)
                    return save_data.get('player_position')
        except Exception as e:
            print(f"Failed to load save: {e}")
        return None
        
    def load_story_phases(self):
        try:
            if os.path.exists(self.save_file):
                with open(self.save_file, 'r', encoding='utf-8') as f:
                    save_data = json.load(f)
                    return save_data.get('story_phases', {})
        except Exception as e:
            print(f"Failed to load story phases: {e}")
        return {}

    def auto_save(self, delta_time):
        self.last_save_time += delta_time
        if self.last_save_time >= self.save_interval:
            self.save_game()
            self.last_save_time = 0

    def delete_save(self):
        if os.path.exists(self.save_file):
            os.remove(self.save_file)

            self.story_phases = {}

            self.alien.center_x = settings.width // 2
            self.alien.center_y = settings.height // 2
