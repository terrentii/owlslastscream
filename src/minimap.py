"""Мини-карта в углу: лес, поляна с дорогами, корабль, лагеря и сам герой."""
import math
import random

import arcade
from PIL import Image, ImageDraw

from src.city import BUILDINGS, OX, OY, ROAD_Y, footprint, open_depth
from src.forest import CENTER, EDGE, clear_depth
from src import station
from src.pet import HERO_SIGHT, SIGHT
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
    # враги на карте: у каждого состояния свой значок
    "sleep": ("wwww.", "..w..", ".w...", "wwww."),
    "alert": (".rrr.", ".rrr.", "..r..", ".....", "..r.."),
}


def icon(rows):
    image = Image.new("RGBA", (len(rows[0]), len(rows)))
    image.putdata([COLORS.get(char, (0, 0, 0, 0)) for row in rows for char in row])
    return arcade.Texture(image)


# карта посёлка: появляется после съёмки с дрона
CITY_SCALE = 60
CITY_AREA = OX - 4500, OY - 2300, OX + 6900, OY + 2600
GUARD = {"sleep": "не активен", "alert": "проснулся"}
ROAD_END = OX + 3780                 # дальше дорогу не накатали
SHOP_AT = next((x, y) for name, x, y in BUILDINGS if name == "shop")


def city_terrain(found=False, cell=CITY_SCALE):
    """Посёлок сверху: лес, открытые места, дорога и крыши; «Жакеты» выделены, подстанция — когда найдена.
    Дальние опоры ЛЭП у восточного края видны всегда: по ним и догадываются, где искать."""
    x0, y0, x1, y1 = CITY_AREA
    size = (x1 - x0) // cell, (y1 - y0) // cell
    rng = random.Random(9)
    image = Image.new("RGBA", size)
    for row in range(size[1]):
        for col in range(size[0]):
            x, y = x0 + (col + 0.5) * cell, y1 - (row + 0.5) * cell
            depth = max(open_depth(x, y), clear_depth(x, y))
            if depth > 0:
                t = (x - station.ROAD_FROM[0]) / (station.X0 - station.ROAD_FROM[0])    # подъезд к станции
                turn = found and 0 <= t <= 1 and \
                    abs(y - station.ROAD_FROM[1] - (750 - station.ROAD_FROM[1]) * t * t * (3 - 2 * t)) < 130
                road = turn or abs(y - OY - ROAD_Y) < 90 and x < ROAD_END
                color = (150, 160, 196, 255) if road else (74, 96, 132, 255)
            else:
                color = (34, 62, 66, 255) if rng.random() < 0.18 else (17, 34, 44, 255)
            image.putpixel((col, row), color)
    for name, x, y in BUILDINGS:
        shop = name == "shop"
        half = {"block": 6, "school": 9, "house": 3}.get(name.split("_")[0], 5)
        col, row = (x - x0) // cell, (y1 - y) // cell
        for i in range(-half, half + 1):
            for j in range(-4, 1):
                if 0 <= col + i < size[0] and 0 <= row + j < size[1]:
                    edge = abs(i) == half or j in (-4, 0)
                    image.putpixel((col + i, row + j), (8, 8, 14, 255) if edge else
                                   (255, 76, 176, 255) if shop else (214, 170, 110, 255))
    draw = ImageDraw.Draw(image)
    spot = lambda x, y: ((x - x0) / cell, (y1 - y) / cell)
    wire = [spot(*p) for p in station.POLES if found or p[0] > station.X1 + 700]
    if len(wire) > 1:
        draw.line(wire, fill=(96, 104, 132, 255))
    for point in wire:
        draw.point(point, fill=(188, 196, 220, 255))
    if found:
        draw.rectangle([*spot(station.X0, station.Y1), *spot(station.X1, station.Y0)], outline=(188, 196, 220, 255))
        for x, y in (station.BIG, station.SMALL):
            sx, sy = spot(x, y)
            draw.rectangle([sx - 2, sy - 2, sx + 1, sy], fill=(232, 214, 61, 255))
        sx, sy = spot(*station.BOOTH)
        draw.rectangle([sx - 1, sy - 2, sx + 2, sy], fill=(214, 170, 110, 255))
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
        self.found, self.guard = False, None
        self.guards = {name: icon(ICONS[name]) for name in GUARD}
        self.places = [(icon(ICONS[name]), position) for name, position in places]
        self.hero = icon(ICONS["hero"])

    def mark(self, found, guard):
        """Что уже разведано: подстанция и состояние сторожа."""
        if found != self.found:
            self.found, self.city = found, city_terrain(found)
        self.guard = guard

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

    def draw_city(self, canvas, hero, clock, pet=None):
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
        self.watch(left, bottom, middle, hero, pet, CITY_SCALE, clock)
        if clock % 1.0 < 0.65 and not pet:  # куда идти
            sx, sy = city_spot(SHOP_AT)
            x = min(left + WIDTH - 4, max(left + 4, origin[0] + sx))
            y = min(bottom + HEIGHT - 4, max(bottom + 4, origin[1] + sy))
            arcade.draw_lbwh_rectangle_filled(x - 2, y - 2, 4, 4, (255, 255, 255, 255))
        if self.guard:
            sx, sy = city_spot(station.BOOTH)
            self.stamp(self.guards[self.guard], min(left + WIDTH - 4, max(left + 4, origin[0] + sx)),
                       min(bottom + HEIGHT - 4, max(bottom + 4, origin[1] + sy)))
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

    def draw(self, canvas, hero, clock, pet=None):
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
        self.watch(left, bottom, middle, hero, pet, SCALE, clock)
        for texture, position in self.places:  # дальние значки прижимаются к краю: видно, куда идти
            x, y = (o + round((p - c + EDGE) / SCALE) for o, p, c in zip(origin, position, CENTER))
            x = min(left + WIDTH - 4, max(left + 4, x))
            y = min(bottom + HEIGHT - 4, max(bottom + 4, y))
            self.stamp(texture, x, y)
        if clock % 1.2 < 0.9:
            self.stamp(self.hero, *middle)
        self.ctx.scissor = None

    def watch(self, left, bottom, middle, hero, pet, cell, clock):
        """Туман в окошке: видно только вокруг героя и под дроном; дальний дрон прижат к краю."""
        if not pet:
            return
        spot = lambda x, y: (middle[0] + (x - hero[0]) / cell, middle[1] + (y - hero[1]) / cell)
        self.fog(left, bottom, WIDTH, HEIGHT, [(*middle, HERO_SIGHT / cell),
                                               *((*spot(x, y), r / cell) for x, y, r in pet.sees())], 2)
        x, y = spot(pet.x, pet.y)
        self.blip(min(left + WIDTH - 3, max(left + 3, x)), min(bottom + HEIGHT - 3, max(bottom + 3, y)), pet, clock)

    def fog(self, left, bottom, wide, tall, circles, step, dim=185):
        """Темнота полосками по `step`, с дырами кругов."""
        for row in range(0, tall, step):
            y, seen = bottom + row + step / 2, []
            for cx, cy, r in circles:
                if abs(y - cy) < r:
                    half = math.sqrt(r * r - (y - cy) ** 2)
                    seen.append((cx - half - left, cx + half - left))
            at = 0.0
            for a, b in [*sorted(seen), (wide, wide)]:
                if min(a, wide) > at:
                    arcade.draw_lbwh_rectangle_filled(left + round(at), bottom + row, round(min(a, wide) - at),
                                                      min(step, tall - row), (4, 8, 18, dim))
                at = max(at, b)

    def blip(self, x, y, pet, clock):
        color = (130, 150, 170, 255) if pet.high or pet.away is not None else (120, 220, 255, 255)
        if pet.battery > 60 or clock % 0.6 < 0.4:
            arcade.draw_lbwh_rectangle_filled(x - 2, y - 1, 5, 3, color)
            arcade.draw_lbwh_rectangle_filled(x - 1, y + 2, 3, 1, color)

    def sheet(self, w, h, city):
        """Крупная карта на холсте: (картинка, левый, нижний, масштаб, угол мира, мира в точке)."""
        image, corner, cell = (self.city, CITY_AREA[:2], CITY_SCALE) if city else \
            (self.land, (CENTER[0] - EDGE, CENTER[1] - EDGE), SCALE)
        fit = min((w - 8) / image.width, (h - 8) / image.height)
        scale = min(2, int(fit)) if fit >= 1 else fit
        return image, round(w / 2 - image.width * scale / 2), round(h / 2 - image.height * scale / 2), \
            scale, corner, cell

    def world_at(self, w, h, city, x, y):
        """Точка мира под курсором на крупной карте (или None, если мимо)."""
        image, left, bottom, scale, (x0, y0), cell = self.sheet(w, h, city)
        if 0 <= x - left < image.width * scale and 0 <= y - bottom < image.height * scale:
            return x0 + (x - left) / scale * cell, y0 + (y - bottom) / scale * cell
        return None

    def command(self, w, h, city, hero, pet, clock):
        """Крупная карта, на которой дрону показывают точку."""
        image, left, bottom, scale, (x0, y0), cell = self.sheet(w, h, city)
        wide, tall = round(image.width * scale), round(image.height * scale)
        pixel_panel(left + wide // 2, bottom + tall // 2, wide + 6, tall + 6, PANEL, BORDER, cut=4)
        arcade.draw_texture_rect(image, arcade.LBWH(left, bottom, wide, tall), pixelated=True)
        spot = lambda x, y: (left + (x - x0) / cell * scale, bottom + (y - y0) / cell * scale)
        self.fog(left, bottom, wide, tall, [(*spot(*hero), HERO_SIGHT / cell * scale),
                                            *((*spot(x, y), r / cell * scale) for x, y, r in pet.sees())], 2, 120)  # целиться надо видя местность
        inside = lambda x, y: (min(left + wide - 4, max(left + 4, x)), min(bottom + tall - 4, max(bottom + 4, y)))
        if pet.post:
            x, y = inside(*spot(*pet.post))
            for dx, dy in ((-4, 0), (3, 0), (0, -4), (0, 3)):
                arcade.draw_lbwh_rectangle_filled(x + dx, y + dy, 2, 2, ACCENT)
        self.blip(*inside(*spot(pet.x, pet.y)), pet, clock)
        if city and self.guard:
            x, y = inside(*spot(*station.BOOTH))
            self.stamp(self.guards[self.guard], x, y + 7)
            pixel_text(GUARD[self.guard], x, y + 16, TEXT).draw()
        self.stamp(self.hero, *inside(*spot(*hero)))
        pixel_text("КУДА ЛЕТЕТЬ ДРОНУ", w // 2, bottom + tall - 8, ACCENT).draw()
        pixel_text("клик — точка · отпустить M — закрыть", w // 2, bottom + 8, TEXT).draw()

    def stamp(self, texture, x, y):
        arcade.draw_texture_rect(texture, arcade.LBWH(x - texture.width // 2, y - texture.height // 2,
                                                      texture.width, texture.height), pixelated=True)
