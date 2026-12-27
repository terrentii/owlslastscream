"""Вступление с совой, загрузочный экран, главное меню и настройки."""
import glob
import math

import arcade

from src import config
from src.earth import Earth
from src.pixel import big_text, draw_texture
from src.ui import ACCENT, PANEL, TEXT, EDGE, Item, Menu, pixel_panel, pixel_text

TITLE = "OWL'S LAST SCREAM"


class Screen(arcade.View):
    """Общее для экранов: фон по ходу сюжета, снег, затемнение при появлении.

    До пролога за меню вращается Земля, после крушения — поляна с кораблём и командой.
    """

    dim = 0  # насколько приглушить картинку, 0..255
    art_path = "resources/UI/title.png"

    def __init__(self):
        super().__init__()
        self.art = arcade.load_texture(self.art_path)
        self.fade = 1.0
        self.space = arcade.load_texture("resources/cutscene/space.png")
        self.earth = None
        self.spin = 0.0

    def in_space(self):
        # ponytail: две стадии по флагу пролога; новые стадии — вместе с сохранением сюжета
        return self.art_path == Screen.art_path and not self.window.cfg["cutscene_seen"]

    def backdrop(self, art, w, h):
        # без растяжения: центр по ширине, низ картинки внизу экрана
        arcade.draw_texture_rect(art, arcade.LBWH((w - art.width) // 2, 0, art.width, art.height),
                                 pixelated=True)

    def on_show_view(self):
        self.fade = 1.0
        self.window.snow.last_camera = None
        self.refit()

    def on_resize(self, width, height):
        super().on_resize(width, height)
        self.refit()

    def refit(self):
        canvas = self.window.pixels
        canvas.fit()
        self.window.snow.resize(canvas.width, canvas.height)
        self.layout()

    def layout(self):
        pass

    def on_draw(self):
        canvas = self.window.pixels
        with canvas.frame():
            w, h = canvas.width, canvas.height
            space = self.in_space()
            if space:
                self.backdrop(self.space, w, h)
                self.earth = self.earth or Earth(self.window.ctx)
                spin = self.spin  # горизонт планеты под кнопками меню
                canvas.custom(lambda f: self.earth.draw((w / 2 * f, -52 * f), 108, f, spin,
                                                        drift=spin * 0.25))
                canvas.overlay()
            else:
                self.backdrop(self.art, w, h)
            if self.dim:
                arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (4, 8, 18, self.dim))
            if not space:  # в космосе снега нет
                self.window.snow.draw()
            self.draw_content(w, h)
            if self.fade > 0:
                arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (0, 0, 0, int(255 * self.fade)))
            self.window.draw_fps()

    def draw_content(self, w, h):
        pass

    def on_update(self, delta_time):
        self.fade = max(0.0, self.fade - delta_time * 2)
        self.spin += delta_time * 0.06
        self.window.snow.update(delta_time)

    def draw_title(self, w, h):
        draw_texture(big_text(TITLE, (0, 0, 0, 190)), w / 2 + 1, h * 0.79 - 1)
        draw_texture(big_text(TITLE, (222, 250, 240, 255)), w / 2, h * 0.79)


class IntroScreen(Screen):
    """Прежний стартовый экран: сова летит над лесом, пока игра ещё в окне."""

    TIME = 5.0
    FADE = 0.5
    art_path = "resources/UI/intro.png"

    def __init__(self):
        super().__init__()
        self.frames = [arcade.load_texture(f"resources/UI/Owl/Sprite-{n:04d}.png")
                       for n in range(4, 12)]
        self.owl = arcade.Sprite(self.frames[0])
        self.owls = arcade.SpriteList()
        self.owls.append(self.owl)
        self.time = 0.0

    def on_update(self, delta_time):
        super().on_update(delta_time)
        self.time += delta_time
        if self.time > 0.1:  # сначала показываем кадр, потом читаем тяжёлый файл
            self.window.start_music()
        w, h = self.window.pixels.size
        # от левого края за правый за всё вступление
        self.owl.position = round(-20 + (w + 40) * self.time / self.TIME), round(h * 0.7)
        self.owl.texture = self.frames[int(self.time * 12) % len(self.frames)]
        if self.time >= self.TIME:
            self.window.apply_display()  # теперь на весь экран (если так в настройках)
            self.window.switch_view("loading")

    def skip(self):
        self.time = max(self.time, self.TIME - self.FADE)

    def on_key_press(self, key, modifiers):
        self.skip()

    def on_mouse_press(self, x, y, button, modifiers):
        self.skip()

    def draw_content(self, w, h):
        self.owls.draw(pixelated=True)
        title = big_text("Owl`s last scream", (255, 250, 250, 255))
        pixel_panel(w // 2, h // 2, title.width + 12, title.height + 8, PANEL, EDGE, cut=3)
        draw_texture(title, w / 2, h / 2)
        left = self.TIME - self.time
        if left < self.FADE:  # уходим в чёрный перед сменой режима экрана
            self.fade = 1 - max(0.0, left) / self.FADE


class LoadingScreen(Screen):
    MIN_TIME = 2.5

    def __init__(self):
        super().__init__()
        self.files = [p for folder in ("persons", "buildings", "UI", "pixel", "cutscene")
                      for p in sorted(glob.glob(f"resources/{folder}/**/*.png", recursive=True))]
        self.total = len(self.files) + 1  # плюс музыка
        self.done = 0
        self.time = 0.0
        self.music_loaded = False

    def layout(self):
        w, h = self.window.pixels.size
        self.status = pixel_text("", w / 2, h * 0.57, TEXT)

    def on_update(self, delta_time):
        super().on_update(delta_time)
        self.time += delta_time
        if self.files:
            for _ in range(min(3, len(self.files))):
                arcade.load_texture(self.files.pop())  # попадает в кэш Arcade
                self.done += 1
        elif not self.music_loaded and self.time > 0.4:
            self.window.start_music()
            self.music_loaded = True
            self.done += 1
        elif self.music_loaded and self.time >= self.MIN_TIME:
            self.window.switch_view("menu")

    def draw_content(self, w, h):
        self.draw_title(w, h)
        progress = min(self.done / self.total, self.time / self.MIN_TIME)
        cells = 24
        left = w // 2 - cells * 4 // 2
        for i in range(cells):
            color = ACCENT if i < progress * cells else (40, 70, 86, 255)
            arcade.draw_lbwh_rectangle_filled(left + i * 4, round(h * 0.65), 3, 2, color)
        self.status.text = ("Системы корабля восстановлены" if progress >= 1
                            else "Восстанавливаем системы корабля…")
        self.status.draw()


class MainMenu(Screen):
    def __init__(self):
        super().__init__()
        self.menu = Menu([
            Item("Играть", lambda: self.window.switch_view(
                "game" if self.window.cfg["cutscene_seen"] else "cutscene")),
            Item("Пролог", lambda: self.window.switch_view("cutscene")),
            Item("Настройки", lambda: self.window.switch_view("settings")),
            Item("Выйти", arcade.exit),
        ])

    def layout(self):
        w, h = self.window.pixels.size
        self.menu.layout(w / 2, h * 0.57, 88)

    def draw_content(self, w, h):
        self.draw_title(w, h)
        self.menu.draw()

    def on_key_press(self, key, modifiers):
        self.menu.on_key_press(key)

    def on_mouse_motion(self, x, y, dx, dy):
        self.menu.on_mouse_motion(*self.window.pixels.to_canvas(x, y))

    def on_mouse_press(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.menu.on_mouse_press(*self.window.pixels.to_canvas(x, y))


class SettingsScreen(MainMenu):
    dim = 130

    def __init__(self):
        super().__init__()
        cfg = self.window.cfg
        onoff = lambda key: "вкл" if cfg[key] else "выкл"
        self.menu = Menu([
            Item("Громкость музыки", step=self.step_volume, bar=True,
                 value=lambda: cfg["volume"]),
            Item("На весь экран", step=lambda _: self.toggle("fullscreen"),
                 value=lambda: onoff("fullscreen")),
            Item("Размер окна", step=self.step_resolution, value=self.resolution_label),
            Item("Верт. синхр.", step=lambda _: self.toggle("vsync"),
                 value=lambda: onoff("vsync")),
            Item("Снег", step=self.step_snow,
                 value=lambda: config.SNOW_LEVELS[cfg["snow"]][0]),
            Item("Счётчик FPS", step=lambda _: self.toggle("show_fps"),
                 value=lambda: onoff("show_fps")),
            Item("Назад", lambda: self.window.switch_view("menu")),
        ])

    def resolution_label(self):
        if self.window.cfg["fullscreen"]:  # на весь экран всегда родное разрешение
            return f"{self.window.width}×{self.window.height}"
        return f"{self.window.cfg['width']}×{self.window.cfg['height']}"

    def step_volume(self, direction):
        self.window.cfg["volume"] = min(10, max(0, self.window.cfg["volume"] + direction))
        self.window.apply_volume()
        config.save(self.window.cfg)

    def step_snow(self, direction):
        cfg = self.window.cfg
        cfg["snow"] = (cfg["snow"] + direction) % len(config.SNOW_LEVELS)
        self.window.snow.set_amount(config.SNOW_LEVELS[cfg["snow"]][1])
        config.save(cfg)

    def step_resolution(self, direction):
        cfg = self.window.cfg
        if cfg["fullscreen"]:
            return
        options = config.resolutions_for(*arcade.get_display_size())
        current = (cfg["width"], cfg["height"])
        index = options.index(current) if current in options else 0
        cfg["width"], cfg["height"] = options[(index + direction) % len(options)]
        self.window.apply_display()
        config.save(cfg)

    def toggle(self, key):
        self.window.cfg[key] = not self.window.cfg[key]
        if key == "fullscreen":
            self.window.apply_display()
        elif key == "vsync":
            self.window.set_vsync(self.window.cfg["vsync"])
        config.save(self.window.cfg)

    def layout(self):
        w, h = self.window.pixels.size
        self.heading = pixel_text("Настройки", w / 2, h / 2 + 66, TEXT)
        self.hint = pixel_text("↑↓ выбор   ←→ изменить   Esc назад", w / 2, h / 2 - 66, TEXT)
        self.menu.layout(w / 2, h // 2 + 48, 204)

    def draw_content(self, w, h):
        pixel_panel(w // 2, h // 2, 224, 148, PANEL, EDGE, cut=7)
        self.heading.draw()
        self.hint.draw()
        self.menu.draw()

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self.window.switch_view("menu")
        else:
            self.menu.on_key_press(key)
