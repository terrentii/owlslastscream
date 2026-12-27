"""Окно игры: настройки экрана, музыка, общий снег и переключение экранов."""
import arcade
import pyglet

from src import config
from src.pixel import Canvas
from src.snow import Snow

ICON = "resources/program_needz/logo.png"


def _russian_keys():
    """Коды русских букв -> латинская клавиша на том же месте клавиатуры."""
    place = dict(zip("йцукенгшщзфывапролдячсмить", "qwertyuiopasdfghjklzxcvbnm"))
    koi = "юабцдефгхийклмнопярстужвьызшэщчъ"  # в этом порядке идут кириллические коды X11
    table = {}
    for russian, latin in place.items():
        for code in (0x6C0 + koi.index(russian), 0x6E0 + koi.index(russian),  # X11, обе высоты
                     ord(russian), ord(russian.upper())):                    # Windows, macOS
            table[code] = table[0x01000000 + code] = ord(latin)
    # Linux: незнакомую pyglet букву он отдаёт не символом, а номером самой клавиши
    for first, row in ((24, "qwertyuiop"), (38, "asdfghjkl"), (52, "zxcvbnm")):
        for keycode, latin in enumerate(row, first):
            table[pyglet.window.key.user_key(keycode)] = ord(latin)
    return table


RUSSIAN_KEYS = _russian_keys()


class GameWindow(arcade.Window):
    def __init__(self):
        self.cfg = config.load()
        super().__init__(self.cfg["width"], self.cfg["height"], "Owl's Last Scream",
                         resizable=True, fullscreen=False,  # на весь экран после вступления
                         vsync=self.cfg["vsync"])
        self.set_minimum_size(800, 600)
        arcade.load_font("resources/fonts/Tiny5-Regular.ttf")
        try:
            self.set_icon(pyglet.image.load(ICON))
        except Exception as e:
            print(f"Не удалось поставить значок: {e}")
        self.center_window()
        self.pixels = Canvas(self)
        self.snow = Snow(*self.pixels.size, config.SNOW_LEVELS[self.cfg["snow"]][1])
        self.music_player = None
        self.views = {}
        self.fps_text = arcade.Text("", 3, 3, (160, 200, 190, 255), 6, font_name="Tiny5")
        self.fps = 0.0
        self.last_frame = None

    def dispatch_event(self, event_type, *args):
        # управление не зависит от раскладки: экраны получают латинские коды
        if event_type in ("on_key_press", "on_key_release"):
            args = (RUSSIAN_KEYS.get(args[0], args[0]), *args[1:])
        return super().dispatch_event(event_type, *args)

    def apply_display(self):
        if self.cfg["fullscreen"]:
            self.set_fullscreen(True)
        else:
            self.set_fullscreen(False, width=self.cfg["width"], height=self.cfg["height"])
            self.set_size(self.cfg["width"], self.cfg["height"])
            self.center_window()

    def start_music(self):
        if self.music_player:
            return
        try:
            self.music_player = arcade.Sound("sound/music/OutOfSpace.wav").play(
                volume=self.cfg["volume"] / 10, loop=True)
        except Exception as e:
            print(f"Failed to load music: {e}")

    def apply_volume(self):
        pyglet.clock.unschedule(self._fade)
        if self.music_player:
            self.music_player.volume = self.cfg["volume"] / 10

    def fade_music(self, level, seconds):
        """Плавно меняет громкость музыки; level — доля от громкости в настройках."""
        pyglet.clock.unschedule(self._fade)
        if self.music_player:
            start, self.faded = self.music_player.volume, 0.0
            self.fade = start, self.cfg["volume"] / 10 * level, seconds
            pyglet.clock.schedule_interval(self._fade, 1 / 60)

    def _fade(self, dt):
        start, end, seconds = self.fade
        self.faded += min(dt, 0.05)  # долгий кадр (загрузка игры) не съедает переход
        k = min(1.0, self.faded / seconds)
        self.music_player.volume = start + (end - start) * k * k * (3 - 2 * k)
        if k >= 1.0:
            pyglet.clock.unschedule(self._fade)

    def draw_fps(self):
        """Вызывается в конце кадра каждого экрана, внутри canvas.frame()."""
        import time
        now = time.perf_counter()
        if self.last_frame:
            self.fps += (1 / max(now - self.last_frame, 1e-6) - self.fps) * 0.05
        self.last_frame = now
        if self.cfg["show_fps"]:
            self.pixels.camera.use()
            self.fps_text.text = f"{self.fps:.0f} FPS"
            self.fps_text.draw()

    def switch_view(self, name):
        if name not in self.views:
            # игровые миры пока старые, подключаются по требованию
            if name == "game":
                from src.windows.game_view import GameView
                self.views[name] = GameView(self)
            elif name == "cutscene":
                from src.cutscene import Cutscene
                self.views[name] = Cutscene()
            elif name == "city":
                from src.windows.city_view import CityView
                self.views[name] = CityView(self)
            else:
                from src import screens
                cls = {"intro": screens.IntroScreen, "loading": screens.LoadingScreen, "menu": screens.MainMenu,
                       "settings": screens.SettingsScreen}[name]
                self.views[name] = cls()
        self.show_view(self.views[name])
