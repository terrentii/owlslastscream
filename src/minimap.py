"""Мини-карта в углу: лес, поляна с дорогами, корабль, лагеря и сам герой."""
import math
import random

import arcade
from PIL import Image

from src.city import BUILDINGS, OX, OY, ROAD_Y, footprint, open_depth
from src.forest import CENTER, EDGE, clear_depth
from src.ui import ACCENT, EDGE as BORDER, PANEL, TEXT, pixel_panel, pixel_text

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


# карта посёлка: появляется после съёмки с дрона
CITY_SCALE = 60
CITY_AREA = OX - 4500, OY - 2300, OX + 3300, OY + 2600
SHOP_AT = next((x, y) for name, x, y in BUILDINGS if name == "shop")


def city_terrain():
    """Посёлок сверху: лес, открытые места, дорога и крыши; «Жакеты» выделены."""
    x0, y0, x1, y1 = CITY_AREA
    size = (x1 - x0) // CITY_SCALE, (y1 - y0) // CITY_SCALE
    rng = random.Random(9)
    image = Image.new("RGBA", size)
    for row in range(size[1]):
        for col in range(size[0]):
            x, y = x0 + (col + 0.5) * CITY_SCALE, y1 - (row + 0.5) * CITY_SCALE
            depth = max(open_depth(x, y), clear_depth(x, y))
            if depth > 0:
                color = (150, 160, 196, 255) if abs(y - OY - ROAD_Y) < 90 else (74, 96, 132, 255)
            else:
                color = (34, 62, 66, 255) if rng.random() < 0.18 else (17, 34, 44, 255)
            image.putpixel((col, row), color)
    for name, x, y in BUILDINGS:
        shop = name == "shop"
        half = {"block": 6, "school": 9, "house": 3}.get(name.split("_")[0], 5)
        col, row = (x - x0) // CITY_SCALE, (y1 - y) // CITY_SCALE
        for i in range(-half, half + 1):
            for j in range(-4, 1):
                if 0 <= col + i < size[0] and 0 <= row + j < size[1]:
                    edge = abs(i) == half or j in (-4, 0)
                    image.putpixel((col + i, row + j), (8, 8, 14, 255) if edge else
                                   (255, 76, 176, 255) if shop else (214, 170, 110, 255))
    return arcade.Texture(image)


def city_spot(point):
    """Точка мира в пикселях картинки посёлка (от левого нижнего угла)."""
    return (point[0] - CITY_AREA[0]) / CITY_SCALE, (point[1] - CITY_AREA[1]) / CITY_SCALE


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
        self.city = city_terrain()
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

    def draw_city(self, canvas, hero, clock):
        """Та же рамка, но посёлок по снимку дрона."""
        left, bottom = self.corner(*canvas.size)
        middle = left + WIDTH // 2, bottom + HEIGHT // 2
        f = canvas.factor
        hx, hy = city_spot(hero)
        canvas.screen_camera.use()
        self.ctx.scissor = left * f, bottom * f, WIDTH * f, HEIGHT * f
        arcade.draw_lbwh_rectangle_filled(left, bottom, WIDTH, HEIGHT, (17, 34, 44, 255))
        origin = round((middle[0] - hx) * f) / f, round((middle[1] - hy) * f) / f
        arcade.draw_texture_rect(self.city, arcade.LBWH(*origin, self.city.width, self.city.height), pixelated=True)
        if clock % 1.0 < 0.65:  # куда идти
            sx, sy = city_spot(SHOP_AT)
            x = min(left + WIDTH - 4, max(left + 4, origin[0] + sx))
            y = min(bottom + HEIGHT - 4, max(bottom + 4, origin[1] + sy))
            arcade.draw_lbwh_rectangle_filled(x - 2, y - 2, 4, 4, (255, 255, 255, 255))
        if clock % 1.2 < 0.9:
            self.stamp(self.hero, *middle)
        self.ctx.scissor = None

    def big(self, w, h, hero, clock):
        """Карта на весь экран после съёмки: маршрут пунктиром от героя к «Жакетам»."""
        scale = 2 if w >= self.city.width * 2 + 8 and h >= self.city.height * 2 + 8 else 1
        wide, tall = self.city.width * scale, self.city.height * scale
        left, bottom = w // 2 - wide // 2, h // 2 - tall // 2
        pixel_panel(w // 2, bottom + tall // 2, wide + 6, tall + 6, PANEL, BORDER, cut=4)
        arcade.draw_texture_rect(self.city, arcade.LBWH(left, bottom, wide, tall), pixelated=True)
        spot = lambda p: tuple(o + v * scale for o, v in zip((left, bottom), city_spot(p)))
        way = [hero, (OX - 2300, OY + ROAD_Y), (OX - 1150, OY + ROAD_Y), (OX - 1150, OY + 120), SHOP_AT]
        dots = []
        for a, b in zip(way, way[1:]):
            (ax, ay), (bx, by) = spot(a), spot(b)
            steps = max(1, int(math.hypot(bx - ax, by - ay) // 5))
            dots += [(ax + (bx - ax) * n / steps, ay + (by - ay) * n / steps) for n in range(steps)]
        for n, (x, y) in enumerate(dots):
            if (n - int(clock * 8)) % 3:
                arcade.draw_lbwh_rectangle_filled(x - 1, y - 1, 2, 2, ACCENT)
        for point, text, color in ((hero, "мы", ACCENT), (SHOP_AT, "одежда", (255, 160, 210, 255))):
            x, y = spot(point)
            arcade.draw_lbwh_rectangle_filled(x - 2, y - 2, 5, 5, color)
            pixel_text(text, x, y + 9, color).draw()
        pixel_text("КАРТА ПОСЁЛКА", w // 2, bottom + tall - 8, ACCENT).draw()  # подписи внутри карты, по лесу
        pixel_text("E — идём", w // 2, bottom + 8, TEXT).draw()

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
