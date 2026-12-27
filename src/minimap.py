"""Мини-карта в углу: лес, поляна с дорогами, корабль, лагеря и сам герой."""
import random

import arcade
from PIL import Image

from src.forest import CENTER, EDGE, clear_depth
from src.ui import ACCENT, EDGE as BORDER, PANEL, pixel_panel, pixel_text

SCALE = 80                 # мировых единиц в одном пикселе карты
WIDTH, HEIGHT = 60, 44     # окошко карты в пикселях холста
# значки нарисованы по пикселям; буква — цвет
COLORS = {"#": (8, 8, 14, 255), "s": (70, 70, 96, 255), "t": (130, 235, 199, 255),
          "a": (232, 176, 86, 255), "b": (150, 100, 64, 255), "w": (255, 255, 255, 255), "y": (255, 239, 25, 255), "r": (240, 120, 110, 255)}
ICONS = {
    "ship": (".####..", "#ssstt#", "#sysys#", ".####.."),
    "tech": ("..t..", ".#t#.", "..#..", ".#.#.", "#...#"),
    "mission": ("#####", "#aba#", "#bab#", "#####"),
    "hero": (".#.", "#w#", ".#."),
    "signal": ("..r..", ".r.r.", "r.r.r", ".r.r.", "..r.."),
}


def icon(rows):
    image = Image.new("RGBA", (len(rows[0]), len(rows)))
    image.putdata([COLORS.get(char, (0, 0, 0, 0)) for row in rows for char in row])
    return arcade.Texture(image)


def terrain():
    """Вся местность одной картинкой; кромка леса неровная, как от руки."""
    size = 2 * EDGE // SCALE
    rng = random.Random(5)
    image = Image.new("RGBA", (size, size))
    pixels = []
    for row in range(size):
        for col in range(size):
            x = CENTER[0] - EDGE + (col + 0.5) * SCALE
            y = CENTER[1] + EDGE - (row + 0.5) * SCALE
            depth = clear_depth(x, y) + rng.uniform(-70, 70)
            if depth > 0:
                pixels.append((86, 112, 146, 255) if depth > 90 else (62, 86, 120, 255))
            else:  # лес: редкие светлые точки — верхушки ёлок
                pixels.append((34, 62, 66, 255) if rng.random() < 0.16 else (17, 34, 44, 255))
    image.putdata(pixels)
    return arcade.Texture(image)


class Minimap:
    def __init__(self, ctx, places):
        """places: [(значок, (x, y) в мире)]."""
        self.ctx = ctx
        self.land = terrain()
        self.places = [(icon(ICONS[name]), position) for name, position in places]
        self.hero = icon(ICONS["hero"])

    def corner(self, width, height):
        return width - WIDTH - 6, height - HEIGHT - 6

    def frame(self, width, height):
        """Рамка: рисуется на холсте вместе с остальным интерфейсом."""
        left, bottom = self.corner(width, height)
        pixel_panel(left + WIDTH // 2, bottom + HEIGHT // 2, WIDTH + 4, HEIGHT + 4, PANEL, BORDER, cut=4)

    def lost(self, width, height, clock):
        """Местность не отсканирована: рамка на месте, а вместо карты помехи и надпись."""
        self.frame(width, height)
        left, bottom = self.corner(width, height)
        rng = random.Random(int(clock * 8))
        for _ in range(70):
            arcade.draw_lbwh_rectangle_filled(left + rng.randrange(WIDTH), bottom + rng.randrange(HEIGHT), 1, 1,
                                              (86, 132, 150, rng.randint(50, 150)))
        for line, text in enumerate(("нет", "сигнала")):
            pixel_text(text, left + WIDTH // 2, bottom + HEIGHT // 2 + 5 - line * 10, ACCENT).draw()

    def draw(self, canvas, hero, clock):
        """Сама карта: прямо в окно, чтобы ползла по точкам экрана, а не прыгала крупными пикселями."""
        left, bottom = self.corner(*canvas.size)
        middle = left + WIDTH // 2, bottom + HEIGHT // 2
        f = canvas.factor
        # точка карты, где лежит левый нижний угол местности; значки стоят от неё, а не порознь
        origin = [round((m + (c - EDGE - h) / SCALE) * f) / f for m, c, h in zip(middle, CENTER, hero)]

        canvas.screen_camera.use()
        self.ctx.scissor = left * f, bottom * f, WIDTH * f, HEIGHT * f
        arcade.draw_lbwh_rectangle_filled(left, bottom, WIDTH, HEIGHT, (17, 34, 44, 255))
        arcade.draw_texture_rect(self.land, arcade.LBWH(*origin, self.land.width, self.land.height),
                                 pixelated=True)
        for texture, position in self.places:  # дальние значки прижимаются к краю: видно, куда идти
            x, y = (o + round((p - c + EDGE) / SCALE) for o, p, c in zip(origin, position, CENTER))
            x = min(left + WIDTH - 4, max(left + 4, x))
            y = min(bottom + HEIGHT - 4, max(bottom + 4, y))
            self.stamp(texture, x, y)
        if clock % 1.2 < 0.9:
            self.stamp(self.hero, *middle)
        self.ctx.scissor = None

    def stamp(self, texture, x, y):
        arcade.draw_texture_rect(texture, arcade.LBWH(x - texture.width // 2, y - texture.height // 2,
                                                      texture.width, texture.height), pixelated=True)
