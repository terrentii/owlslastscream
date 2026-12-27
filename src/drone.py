"""Полёт на дроне: управление, экран оператора и разговоры по ультразвуковой связи. Логика — `src/flight.py`."""
import math
import random

import arcade
from PIL import ImageDraw

from src import help
from src.mission import STAGES
from src.city import OX, OY
from src.flight import CLIMB_GOAL, METRE, NEEDED, Flight, solids
from src.pixel import Canvas, draw_texture
from src.ui import ACCENT, EDGE, PANEL, TEXT, pixel_panel, pixel_text
from src.world3d import GROUND_STEP, X0, Y1, World3D

RED = (240, 120, 110, 255)
FAINT = (196, 214, 224, 150)
MAP = 72, 52                  # окошко карты в пикселях холста
MAP_STEP = 110                # единиц мира в пикселе карты
RADIO_TIME = 6.0
HINT_TIME = 18.0              # сколько после взлёта видны клавиши
LOST_TIME = 1.5               # без сигнала: столько видны помехи, потом пилота выбрасывает
TAUGHT = {  # что говорит Несс, когда начинается шаг обучения
    "climb": "Хорошо. Теперь поднимайся: пробел. Нужно метров двадцать: без маскировки ниже нас заметят.",
    "zoom": "Высота отличная, держись не ниже. Приближай колесом мыши: крутни вперёд, потом обратно.",
    "photo": "Умеешь! Теперь нужно пять объектов их инфраструктуры. Что снимать — смотри сам. Издалека приближай колесом.",
}
GOALS = {"free": "Свободный полёт · Esc — отпустить",
         
    "look": "Осмотрись: поводи мышью", "climb": "Пробел — подняться на 20 м",
    "zoom": "Приблизь: колесо мыши", "return": "Домой: сядь у пульта или Esc",
}
SHOUTS = {  # (что кричит, как часто, громкость, высота голоса)
    1: ("Эй, низковато. Подними дрон.", 3.0, 0.5, 1.1),
    2: ("Ты слышишь? Выше! Заметят же!", 2.3, 0.7, 1.25),
    3: ("ВЫШЕ! ОНИ ЖЕ УВИДЯТ!", 1.6, 0.85, 1.4),
    4: ("ПОДНИМАЙ!!! СЕЙЧАС ЖЕ!!!", 1.1, 1.0, 1.55),
}
VOICE = "resources/audio/prologue/"
ON_PHOTO = {
    "grocery": "Это что у них, склад еды? Интересно.",
    "shop": "Фигуры в витрине... одежда! Запомним это место.",
    "block": "Они живут друг над другом. Ничего себе.",
    "school": "Большое здание. Штаб? Разберёмся.",
    "yard": "Тут явно бывают дети. Осторожнее с этим местом.",
    "lamp": "Свет на столбах по всему посёлку. Значит, есть и сеть.",
    "road": "Накатанная дорога. Что-то тяжёлое по ней ездит.",
}


def takeoff(game, *args, **kwargs):
    """Переход в вид с дрона; в первый раз — через шкалу загрузки, пока строится 3D-мир."""
    window = game.window

    def show():
        window.views["drone"] = DroneView(window, game, *args, **kwargs)
        window.switch_view("drone")

    if game.world3d is not None:  # всё в нём неподвижно: второй взлёт мгновенный
        show()
    else:
        window.views["drone"] = DroneLoading(window, game, show)
        window.switch_view("drone")


class DroneLoading(arcade.View):
    def __init__(self, window, game, done):
        super().__init__(window)
        self.game, self.done = game, done
        self.hud = Canvas(window)
        self.world = World3D(window)
        self.steps = self.world.build(game)
        self.progress, self.drawn = 0.0, False

    def on_update(self, delta_time):
        if not self.drawn:  # сначала показать шкалу, потом занимать кадр работой
            return
        self.drawn = False
        step = next(self.steps, None)
        if step is None:
            self.game.world3d = self.world
            self.done()
        else:
            self.progress = step

    def on_draw(self):
        self.window.clear(color=(5, 10, 18, 255))
        self.hud.fit()
        with self.hud.transparent():
            w, h = self.hud.size
            pixel_text("Подключение к дрону…", w // 2, h // 2 + 10, ACCENT).draw()
            for n in range(30):
                color = ACCENT if n < self.progress * 30 else (40, 70, 86, 255)
                arcade.draw_lbwh_rectangle_filled(w // 2 - 60 + n * 4, h // 2 - 6, 3, 5, color)
        self.drawn = True


class DroneView(arcade.View):
    def __init__(self, window, game, home, air=None, pet=None):
        """air: {"at": [x, y, высота], "photos": [...]} — перехватываем дрон, уже летящий домой."""
        super().__init__(window)
        self.game, self.home = game, home
        self.pet = pet      # дрон-питомец: свободный полёт с того места, где он сейчас
        if game.world3d is None:  # всё в нём неподвижно: второй взлёт мгновенный
            game.world3d = World3D(window)
            list(game.world3d.build(game))
        self.world = game.world3d
        self.hud = Canvas(window)
        k = GROUND_STEP / MAP_STEP
        image = self.world.land.resize((round(self.world.land.width * k), round(self.world.land.height * k)))
        draw = ImageDraw.Draw(image)
        for tree in self.world.trees:  # на карте видно, где лес
            x, y = (tree.center_x - X0) / MAP_STEP, (Y1 - tree.base) / MAP_STEP
            draw.point((x, y), fill=(30, 58, 62, 255))
        for _, x0, x1, y0, y1, _, _ in solids():
            draw.rectangle([(x0 - X0) / MAP_STEP, (Y1 - y1) / MAP_STEP, (x1 - X0) / MAP_STEP, (Y1 - y0) / MAP_STEP],
                           fill=(110, 100, 130, 255))
        self.map = arcade.Texture(image)
        self.voices = [arcade.load_sound(f"{VOICE}{name}.wav") for name in ("space_0", "earth_1", "moon_0")]
        self.player = None
        self.restart()
        if air:
            self.resume(air)
        if pet:
            f = self.flight
            f.x, f.y, f.z = pet.x, pet.y, max(200.0, pet.z)
            f.yaw = math.atan2(OY - f.y, OX - f.x)
            self.say("Картинка есть. Летай, смотри. Esc — дрон останется где был.")

    def resume(self, air):
        f = self.flight
        f.x, f.y, f.z = air["at"]
        f.photos = set(air["photos"])
        f.looked, f.zoomed, f.away = 9.0, True, True
        f.climbed = True
        f.yaw = math.atan2(self.home[1] - f.y, self.home[0] - f.x)
        self.stage = f.step
        self.say("Управление снова у тебя. Веди домой.")

    def restart(self):
        """Взлёт или загрузка сохранения: снимки — те, что были до полёта."""
        self.flight = Flight(self.home, self.game.story_phases.get("photos", ()), self.game.story_phases.get("flew", False), free=bool(self.pet),
                             obstacles=self.world.obstacles)
        self.lost = 0.0
        self.keys = set()
        self.time, self.flash, self.fall = 0.0, 0.0, 0.0
        self.verdict, self.verdict_color, self.verdict_left = "", ACCENT, 0.0
        self.weak = False  # уже предупредили о слабой связи
        self.alarm, self.shout_left = 0, 0.0
        self.radio, self.radio_left = "", 0.0
        self.told = set()
        self.stage = self.flight.step
        self.say("Связь есть. Для начала осмотрись: поводи мышью." if self.stage == "look" else "Связь есть. Поднимайся на двадцать метров.")

    def say(self, text):
        self.radio, self.radio_left = text, RADIO_TIME

    def once(self, key, text):
        if key not in self.told:
            self.told.add(key)
            self.say(text)

    def on_show_view(self):
        self.window.set_exclusive_mouse(True)

    def on_hide_view(self):
        self.hush()
        self.window.set_exclusive_mouse(False)

    def hush(self):
        if self.player:
            self.player.pause()
            self.player = None

    def shout(self, delta_time):
        """Низко у города: Несс кричит всё чаще, громче и тоньше."""
        level = self.flight.alarm(delta_time)
        if not level:
            if self.alarm:
                self.hush()
                self.say("Фух. Вот так и держи.")
            self.alarm, self.shout_left = 0, 0.0
            return
        self.shout_left -= delta_time
        if level > self.alarm or self.shout_left <= 0:
            _, pause, loud, pitch = SHOUTS[level]
            self.shout_left = pause
            self.hush()
            voice = self.voices[(level + int(self.time)) % len(self.voices)]
            self.player = voice.play(volume=loud * self.window.cfg["volume"] / 10, speed=pitch)
        self.alarm = level

    def leave(self):
        """Выйти из полёта. Данные — только когда дрон дома: над пультом сразу, издалека — долетит сам."""
        f, game = self.flight, self.game
        if self.pet:
            if not f.crashed and not f.signal():    # связи нет: сам на базу, не зависает там
                self.pet.landed_from_pilot((f.x, f.y, f.z), True)
                self.pet.recharge()
            elif not f.crashed:
                self.pet.landed_from_pilot((f.x, f.y, f.z), f.at_home)
        elif not f.crashed:
            if f.at_home:
                game.deliver(sorted(f.photos))
            else:
                game.story_phases["drone_air"] = {"at": [f.x, f.y, f.z], "photos": sorted(f.photos), "landed": False}
                game.crew.send_home(f.x, f.y, f.z)
                game.save_game()
        game.crew.flying = False
        self.window.switch_view("game")

    def on_update(self, delta_time):
        delta_time = min(delta_time, 0.05)
        self.time += delta_time
        self.flash = max(0.0, self.flash - delta_time * 5)
        self.verdict_left = max(0.0, self.verdict_left - delta_time)
        self.radio_left = max(0.0, self.radio_left - delta_time)
        f, held = self.flight, self.keys
        if self.pet and not f.crashed and self.pet.piloted(delta_time):
            self.pet.landed_from_pilot((f.x, f.y, f.z), False)
            self.pet.recharge()
            self.hush()
            self.window.switch_view("game")
            return
        if f.crashed:
            self.fall += delta_time
            f.z = max(40.0, f.z - delta_time * 1800)
            f.pitch = max(-1.2, f.pitch - delta_time * 1.5)
            f.yaw += delta_time * 3 * max(0.0, 1 - self.fall)
            return
        key = arcade.key
        turn = (key.RIGHT in held) - (key.LEFT in held)
        tilt = (key.UP in held) - (key.DOWN in held)
        if turn or tilt:
            f.turn(turn * 700 * delta_time, tilt * 500 * delta_time)
        f.update(delta_time, (key.W in held) - (key.S in held), (key.D in held) - (key.A in held),
                 (key.SPACE in held) - (key.LSHIFT in held or key.RSHIFT in held))
        self.lost = 0.0 if f.signal() else self.lost + delta_time
        if f.landed or self.lost >= LOST_TIME:  # долетели и сели сами: данные сразу
            self.leave()
            return
        if f.step != self.stage:
            self.stage = f.step
            if self.stage in TAUGHT:
                self.say(TAUGHT[self.stage])
            if self.stage == "photo":
                self.game.story_phases["flew"] = True
        if not (self.pet and self.pet.cloaked):
            self.shout(delta_time)
        weak = f.signal() < 0.75
        if weak and not self.weak:  # один раз на каждый выход из луча
            self.say("Связь сыплется! Мембрана смотрит на город, не уходи из луча.")
        self.weak = weak
        if f.jamming() > 0.15:
            self.once("jam", "Помехи?.. Там что-то странное. Не наше, но и на этих живых не похоже.")

    def shoot(self):
        if self.pet:
            return
        result = self.flight.shoot()
        if result is None:
            self.stamp("СЛИШКОМ НИЗКО", RED)
            self.say("Поднимись выше двадцати метров.")
            return
        self.flash = 1.0
        verdict, kind = result
        if verdict == "no":
            self.stamp("НЕ ТО · ДАННЫХ НЕДОСТАТОЧНО", RED)
        elif verdict == "same":
            self.stamp("ЭТО УЖЕ ЕСТЬ", TEXT)
        else:
            self.stamp(f"ЗАСЧИТАНО {len(self.flight.photos)}/{NEEDED}", ACCENT)
            self.say("Всё есть! Веди домой и сажай, или жми Esc: долетит сам." if self.flight.done else ON_PHOTO[kind])

    def stamp(self, text, color):
        """Крупный ответ на снимок под прицелом."""
        self.verdict, self.verdict_color, self.verdict_left = text, color, 2.2

    def on_key_press(self, key, modifiers):
        k = arcade.key
        if key == k.ESCAPE:
            self.leave()
        elif self.flight.crashed:
            if key in (k.ENTER, k.RETURN):
                self.restart()
        elif key in (k.EQUAL, k.PLUS, k.NUM_ADD):
            self.flight.magnify(1)
        elif key in (k.MINUS, k.NUM_SUBTRACT):
            self.flight.magnify(-1)
        elif self.pet and key == k.C and self.game.quest.stage in ("cloak", *STAGES):
            self.pet.toggle_cloak()
        elif self.pet and key == k.V:
            self.pet.uncloak()
        elif key in (k.F, k.E, k.ENTER):
            self.shoot()
        else:
            self.keys.add(key)

    def on_key_release(self, key, modifiers):
        self.keys.discard(key)

    def on_mouse_motion(self, x, y, dx, dy):
        if not self.flight.crashed:
            self.flight.turn(dx, dy)

    def on_mouse_scroll(self, x, y, scroll_x, scroll_y):
        if scroll_y and not self.flight.crashed:
            self.flight.magnify(1 if scroll_y > 0 else -1)

    def on_mouse_press(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT and not self.flight.crashed:
            self.shoot()

    # ---------- экран оператора ----------
    def on_draw(self):
        self.window.clear()
        link = max(1 - self.flight.signal(), self.flight.jamming())
        self.world.draw(self.flight, self.time, 1.0 if self.flight.crashed else link)
        self.hud.fit()
        with self.hud.transparent():
            self.draw_hud(*self.hud.size)
            if help.KEY in self.keys:
                help.draw(*self.hud.size)

    def noise(self, w, h, amount):
        rng = random.Random(int(self.time * 24))
        for _ in range(int(w * h * 0.02 * amount)):
            shade = rng.choice((40, 90, 160, 220, 255))
            arcade.draw_lbwh_rectangle_filled(rng.randrange(w), rng.randrange(h), rng.randint(1, 5), 1,
                                              (shade, shade, shade, 210))
        for _ in range(int(amount * 6)):
            arcade.draw_lbwh_rectangle_filled(0, rng.randrange(h), w, rng.randint(1, 3), (200, 210, 230, 70))

    def draw_hud(self, w, h):
        f = self.flight
        rng = random.Random(9)
        for n in range(90):  # снег перед объективом
            x = (rng.random() * w + math.sin(self.time + n) * 6) % w
            y = (rng.random() * h - self.time * (14 + n % 5 * 6)) % h
            arcade.draw_lbwh_rectangle_filled(x, y, 1, 1, (255, 255, 255, 90 + n % 4 * 30))
        jam, link = f.jamming(), f.signal()
        static = max(jam, (1 - link) * 1.3)
        if static:
            self.noise(w, h, static)
        if f.crashed:
            self.noise(w, h, min(1.5, self.fall * 2))
            if self.fall > 0.9:
                pixel_panel(w // 2, h // 2, 190, 44, PANEL, EDGE, cut=4)
                pixel_text("ДРОН РАЗБИЛСЯ", w // 2, h // 2 + 10, RED).draw()
                pixel_text("Enter — загрузить сохранение", w // 2, h // 2 - 4, TEXT).draw()
                pixel_text("Esc — вернуться", w // 2, h // 2 - 15, EDGE).draw()
            return

        cx, cy = w // 2, h // 2
        kind = f.aimed() if f.climbed and not f.low and not f.free else None
        color = ACCENT if f.climbed and not f.low else FAINT  # что это за объект, экран не подсказывает
        for dx, dy, bw, bh in ((-10, 0, 6, 1), (5, 0, 6, 1), (0, 5, 1, 6), (0, -10, 1, 6), (0, 0, 1, 1)):
            arcade.draw_lbwh_rectangle_filled(cx + dx, cy + dy, bw, bh, color)
        for sx in (-1, 1):  # рамка кадра
            for sy in (-1, 1):
                x, y = cx + sx * 46, cy + sy * 32
                arcade.draw_lbwh_rectangle_filled(x - (10 if sx > 0 else 0), y, 11, 1, color)
                arcade.draw_lbwh_rectangle_filled(x, y - (8 if sy > 0 else 0), 1, 9, color)
        if kind:
            pixel_text("ЛКМ — снимок · колесо — зум", cx, cy - 42, color).draw()
        distance, bearing = f.home_bearing()
        if distance > 8 and (f.done or link < 1):  # дорога домой нужна только на обратном пути
            x, y = cx - math.sin(bearing) * 24, cy + math.cos(bearing) * 24
            pixel_text("H", x, y, FAINT).draw()

        goal = GOALS.get(f.step) or f"Объекты инфраструктуры: {len(f.photos)}/{NEEDED}"
        if f.climbed and f.low and not f.done and not f.free and not self.alarm:
            pixel_text("Низко! Пробел — вверх", cx, cy + 40, RED).draw()
        pixel_panel(cx, h - 10, 170, 14, PANEL, EDGE)
        pixel_text(goal, cx, h - 10, ACCENT).draw()
        self.draw_bearing(w, h, f)
        if self.verdict_left:
            pixel_panel(cx, cy - 56, len(self.verdict) * 5 + 22, 15, PANEL, EDGE)
            pixel_text(self.verdict, cx, cy - 56, self.verdict_color).draw()
        if self.alarm:
            self.draw_shout(w, h)
        elif self.radio_left:
            text = pixel_text(f"Несс: {self.radio}", cx, h - 24, TEXT, multiline=True, width=min(250, w - 20),
                              align="center")
            text.anchor_y = "top"
            arcade.draw_lbwh_rectangle_filled(cx - min(250, w - 20) // 2 - 3, h - 22 - text.content_height - 3,
                                              min(250, w - 20) + 6, text.content_height + 4, (5, 10, 18, 150))
            text.draw()

        pixel_panel(47, cy + 8, 86, 52, PANEL, EDGE)
        pixel_text(f"ВЫС {f.z / METRE:4.1f} м", 47, cy + 26, ACCENT if not f.low else TEXT).draw()
        pixel_text(f"дом {distance:3.0f} м", 47, cy + 14, TEXT).draw()
        pixel_text(f"зум x{(1, 2, 4)[f.zoom]}", 47, cy + 2, TEXT).draw()
        if self.pet and self.pet.cloaked:
            pixel_text(f"МАСКИРОВКА: {self.pet.cloak_left:.0f} с", 47, cy - 10, ACCENT).draw()
        elif int(self.time * 2) % 4:
            pixel_text("МАСКИРОВКА: НЕТ", 47, cy - 10, RED).draw()
        if self.pet:
            pixel_text(f"заряд {self.pet.battery / self.pet.capacity:.0%}", 47, cy - 30, TEXT).draw()
        signal = max(0, min(5, round((link - jam) * 5)))
        pixel_text("УЗ", 14, 20, TEXT).draw()
        for n in range(5):
            arcade.draw_lbwh_rectangle_filled(26 + n * 4, 16, 3, 3 + n * 2, ACCENT if n < signal else (40, 70, 86, 255))

        top = cy + 34
        if not f.free:
            pixel_panel(w - 40, top - 26, 66, 62, PANEL, EDGE)
        for n in range(0 if f.free else NEEDED):
            got = n < len(f.photos)
            pixel_text(f"{n + 1}  {'есть' if got else '— — —'}", w - 66, top - 4 - n * 11, ACCENT if got else TEXT,
                       anchor_x="left").draw()
        self.draw_map(w, f, jam)
        if self.time < HINT_TIME:
            for n, hint in enumerate(("WASD — лететь · Пробел/Shift — выше/ниже",
                                      "мышь — обзор · колесо — зум · Esc — " + ("отпустить" if f.free else "домой сам"))):
                arcade.draw_lbwh_rectangle_filled(cx - 96, 17 - n * 11, 192, 11, (5, 10, 18, 190))
                pixel_text(hint, cx, 22 - n * 11, TEXT).draw()
        if not link:
            pixel_panel(cx, cy + 24, 150, 26, PANEL, EDGE, cut=4)
            pixel_text("НЕТ СИГНАЛА", cx, cy + 29, RED).draw()
            pixel_text("дрон возвращается на базу", cx, cy + 18, TEXT).draw()
        if self.flash:
            arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (255, 255, 255, int(90 * self.flash)))

    def draw_shout(self, w, h):
        """Крик вместо обычной реплики: крупнее, краснее и с тряской; на пике краснеют края."""
        level = self.alarm
        rng = random.Random(int(self.time * 30))
        jitter = level - 1
        x, y = w // 2 + rng.randint(-jitter, jitter), h - 30 + rng.randint(-jitter, jitter)
        text = pixel_text(f"Несс: {SHOUTS[level][0]}", x, y, RED)
        if level >= 3:
            text.font_size *= 2
        arcade.draw_lbwh_rectangle_filled(x - text.content_width // 2 - 4, y - text.content_height // 2 - 1,
                                          text.content_width + 8, text.content_height + 2, (20, 4, 8, 200))
        text.draw()
        # заклинание под криком: чем хуже дела, тем крупнее, а на пике — в две строки
        for row in range(2 if level == 4 else 1):
            chant = pixel_text("Поднимись, поднимись, поднимись, поднимись",
                               w // 2 + rng.randint(-jitter, jitter), h - 48 - row * 19 + rng.randint(-jitter, jitter), RED)
            if level >= 3:
                chant.font_size *= 1.5
            arcade.draw_lbwh_rectangle_filled(chant.x - chant.content_width // 2 - 3,
                                              chant.y - chant.content_height // 2,
                                              chant.content_width + 6, chant.content_height, (20, 4, 8, 150))
            chant.draw()
        if level >= 3:
            pulse = int(40 + 50 * level / 4 * abs(math.sin(self.time * 6)))
            for n in range(6):
                color = (220, 40, 40, max(0, pulse - n * 12))
                for box in ((0, n * 2, w, 2), (0, h - 2 - n * 2, w, 2), (n * 2, 0, 2, h), (w - 2 - n * 2, 0, 2, h)):
                    arcade.draw_lbwh_rectangle_filled(*box, color)

    def draw_bearing(self, w, h, f):
        """Где пойманный сигнал: метка по направлению на город, чтобы не потерять его после разворота."""
        dx, dy = OX - f.x, OY - f.y
        distance = math.hypot(dx, dy) / METRE
        if f.done or distance < 45:
            return
        bearing = (math.atan2(dy, dx) - f.yaw + math.pi) % math.tau - math.pi
        half = math.atan(math.tan(math.radians(f.fov) / 2) * w / h)
        if abs(bearing) < half:
            x = min(w - 100, max(100, w / 2 - math.tan(bearing) / math.tan(half) * w / 2))
            pixel_text(f"▼ сигнал {distance:.0f} м", x, h // 2 + 42, FAINT).draw()
        else:
            text = "‹ сигнал" if bearing > 0 else "сигнал ›"
            pixel_text(text, 112 if bearing > 0 else w - 112, h // 2, ACCENT).draw()

    def draw_map(self, w, f, jam):
        """Мини-карта дрона: местность вокруг, дом и куда смотрит камера."""
        left, bottom = w - MAP[0] - 6, 14
        pixel_panel(left + MAP[0] // 2, bottom + MAP[1] // 2, MAP[0] + 4, MAP[1] + 4, PANEL, EDGE, cut=3)
        px, py = (f.x - X0) / MAP_STEP, (Y1 - f.y) / MAP_STEP
        image = self.map.image
        box = (round(px) - MAP[0] // 2, round(py) - MAP[1] // 2)
        crop = image.crop((*box, box[0] + MAP[0], box[1] + MAP[1]))
        draw_texture(arcade.Texture(crop, hash=f"dronemap{box}"), left + MAP[0] / 2, bottom + MAP[1] / 2,
                     alpha=int(230 * (1 - jam)))
        middle = left + MAP[0] // 2, bottom + MAP[1] // 2
        hx = middle[0] + (self.home[0] - f.x) / MAP_STEP
        hy = middle[1] + (self.home[1] - f.y) / MAP_STEP
        hx, hy = min(left + MAP[0] - 3, max(left + 3, hx)), min(bottom + MAP[1] - 3, max(bottom + 3, hy))
        pixel_text("H", hx, hy, ACCENT).draw()
        arcade.draw_lbwh_rectangle_filled(middle[0] - 1, middle[1] - 1, 3, 3, RED)
        for n in range(2, 7):
            arcade.draw_lbwh_rectangle_filled(middle[0] + math.cos(f.yaw) * n, middle[1] + math.sin(f.yaw) * n,
                                              1, 1, RED)
