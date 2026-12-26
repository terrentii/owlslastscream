"""Общая обвязка игровых локаций: пиксельный холст, снег, диалог и пауза."""
import arcade

from src.pixel import WORLD_SCALE, big_text, draw_texture
from src.ui import EDGE, PANEL, TEXT, pixel_panel, pixel_text


class WorldView(arcade.View):
    def fit_camera(self):
        self.window.pixels.fit()
        self.window.pixels.setup(self.camera, zoom=1 / WORLD_SCALE)
        self.window.snow.resize(*self.window.pixels.size)

    def on_show_view(self):
        self.left_pressed = self.right_pressed = False
        self.up_pressed = self.down_pressed = False
        self.paused = False
        self.window.snow.last_camera = None
        self.fit_camera()

    def on_resize(self, width, height):
        super().on_resize(width, height)
        self.fit_camera()

    def follow(self):
        """Камера за героем, по целым пикселям холста, чтобы картинка не дрожала."""
        x = round(self.alien.center_x / WORLD_SCALE) * WORLD_SCALE
        y = round((self.alien.center_y) / WORLD_SCALE) * WORLD_SCALE
        self.camera.position = x, y

    def draw_world(self):
        raise NotImplementedError

    def on_draw(self):
        canvas = self.window.pixels
        with canvas.frame():
            self.window.pixels.setup(self.camera, zoom=1 / WORLD_SCALE)
            self.camera.use()
            self.draw_world()
            canvas.camera.use()  # дальше всё в пикселях холста
            self.window.snow.draw()
            if self.dialogue_active:
                self.draw_dialogue(*canvas.size)
            if self.paused:
                self.draw_pause(*canvas.size)
            self.window.draw_fps()

    def draw_dialogue(self, w, h):
        width = min(w - 8, 300)
        left = w // 2 - width // 2
        pixel_panel(w // 2, 29, width, 52, PANEL, EDGE, cut=4)
        draw_texture(self.speaker_texture, left + 19, 29)
        pixel_text(self.dialogue_text, left + 38, 29, TEXT, anchor_x="left",
                   multiline=True, width=width - 44).draw()

    def draw_pause(self, w, h):
        arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (0, 0, 0, 150))
        draw_texture(big_text("ПАУЗА", (236, 255, 246, 255)), w / 2, h / 2 + 16)
        pixel_text("Esc — продолжить   ·   Q — в меню", w / 2, h / 2, TEXT).draw()
