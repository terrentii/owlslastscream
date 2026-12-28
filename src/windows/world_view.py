"""Общая обвязка игровых локаций: пиксельный холст, снег и пауза."""
import math

import arcade

from src.light import Lighting
from src.pixel import WORLD_SCALE, big_text, draw_texture
from src.ui import TEXT, pixel_text


class WorldView(arcade.View):
    def fit_camera(self):
        self.window.pixels.fit()
        self.window.pixels.setup(self.camera, zoom=1 / WORLD_SCALE)
        self.window.snow.resize(*self.window.pixels.size)

    @property
    def lighting(self):
        if not hasattr(self, "_lighting"):
            self._lighting = Lighting(self.window.ctx)
        return self._lighting

    def _frame(self):
        """Мировая точка левого нижнего угла холста и его размер."""
        width, height = self.window.pixels.full
        x, y = self.camera.position
        return (x - width * WORLD_SCALE / 2, y - height * WORLD_SCALE / 2), (width, height)

    def draw_night(self, *figures):
        """Ночь и тени на землю; `figures` и сам герой тоже отбрасывают тень."""
        self.lighting.ground(*self._frame(), figures=(self.alien, *figures))

    def draw_figures(self, *figures, **options):
        self.lighting.draw(figures, *self._frame(), **options)

    def on_show_view(self):
        self.left_pressed = self.right_pressed = False
        self.up_pressed = self.down_pressed = False
        self.paused = False
        self.window.snow.last_camera = None
        self.fit_camera()

    def on_resize(self, width, height):
        super().on_resize(width, height)
        self.fit_camera()

    moving, on_top = (), ()  # что рисовать вместе с героем: [(спрайт, линия земли)] и поверх всего

    def focus(self):
        return self.alien.position

    def draw_world(self):
        raise NotImplementedError

    def draw_player(self):
        """Герой и те, кто идёт вместе с ним: их слой не сдвигается, поэтому они не дрожат."""
        feet = self.alien.bottom
        behind = [s for s, line in self.moving if line >= feet]
        ahead = [s for s, line in self.moving if line < feet]
        self.draw_figures(*behind, self.alien, *ahead)
        self.arrow_list.draw(pixelated=True)

    def on_draw(self):
        canvas = self.window.pixels
        with canvas.frame():
            x, y = self.focus()
            half_w, half_h = canvas.full[0] / 2, canvas.full[1] / 2
            # левый нижний угол кадра в пикселях холста: целая часть камерой, дробная сдвигом
            left, bottom = x / WORLD_SCALE - canvas.width / 2, y / WORLD_SCALE - canvas.height / 2
            canvas.setup(self.camera, zoom=1 / WORLD_SCALE)
            self.camera.position = ((math.floor(left) + half_w) * WORLD_SCALE,
                                    (math.floor(bottom) + half_h) * WORLD_SCALE)
            self.camera.use()
            self.draw_world()
            canvas.shift(left - math.floor(left), bottom - math.floor(bottom))
            canvas.overlay()
            # герой всегда в одной точке экрана, ровно по пиксельной сетке
            canvas.setup(self.camera, zoom=1 / WORLD_SCALE)
            self.camera.position = (x + (half_w - canvas.width // 2) * WORLD_SCALE,
                                    y + (half_h - canvas.height // 2) * WORLD_SCALE)
            self.camera.use()
            self.draw_player()
            canvas.layer("ui")  # дальше всё в пикселях холста, поверх ёлок
            if self.on_top:     # кто ближе всех к камере и никем не заслонён
                self.draw_figures(*self.on_top)  # камера та же, что у героя; слой — уже верхний
            self.window.snow.draw()
            if not self.paused:
                self.draw_hud(*canvas.size)
            if self.paused:
                self.draw_pause(*canvas.size)
            self.window.draw_fps()
        self.draw_overlay(canvas)

    def draw_hud(self, w, h):
        pass

    def draw_overlay(self, canvas):
        """После холста, прямо в окно: то, что должно двигаться плавно."""

    def draw_pause(self, w, h):
        arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (0, 0, 0, 150))
        draw_texture(big_text("ПАУЗА", (236, 255, 246, 255)), w / 2, h / 2 + 16)
        pixel_text("Esc — продолжить   ·   Q — в меню", w / 2, h / 2, TEXT).draw()
