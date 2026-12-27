"""Компьютер на научном стенде — главный хаб: кнопки слева, набросок местности, пометки команды справа."""
import math

import arcade
from PIL import Image, ImageDraw

from src.camps import MISSION, TECH
from src.forest import CENTER, EDGE as LAND_EDGE, clear_depth
from src.pixel import Canvas, draw_texture
from src.quest import SETUP_TIME, SIGNAL_PLACE, SIGNAL_STEP, STEPS
from src.ui import ACCENT, EDGE, PANEL, TEXT, Item, Menu, pixel_panel, pixel_text

NOTES = [  # (кто внёс, что); новые пометки по сюжету дописывать сюда
    ("Сор", "Север Прародины, сейчас полярная ночь. Равнина, кругом хвойный лес. "
            "Земля промёрзла: копать придётся с подогревом."),
]
WORDS = {  # что разобрали по находкам: {находка: [(слово, догадка)]}
    "flyer": [("СКИДКА", "крупно и ярко: приманка для прохожих"), ("КУРТКИ", "то, что на нас: верхняя одежда")],
    "postcard": [("С НОВЫМ ГОДОМ", "пожелание к празднику; рядом нарисовано дерево"),
                 ("ЦЕЛУЮ", "стоит в конце: знак расположения")],
    "manual": [("ВЕНТИЛЯТОР", "машина, гонящая воздух"), ("НЕ ВКЛЮЧАТЬ", "запрет: рядом знак опасности")],
}
NESS_NOTE = "Погоди... Что это там, на востоке? Очень любопытно. Подойди, обсудим."
CPS = 17  # букв в секунду: Несс пишет прямо сейчас
ALERT = (240, 120, 110, 255)
INK, FAINT = (118, 235, 190, 255), (52, 112, 100, 255)


def sketch(size, grid):
    """Набросок местности в один цвет: кромка леса, высоты, ёлочки, корабль и лагеря; grid — с сеткой."""
    step = 2 * LAND_EDGE / size
    image = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(image)
    if grid:
        for n in range(0, size, 12):
            draw.line([(n, 0), (n, size - 1)], fill=(36, 72, 72, 255))
            draw.line([(0, n), (size - 1, n)], fill=(36, 72, 72, 255))

    def band(col, row):  # 0 — лес, дальше ступени открытого места
        depth = clear_depth(CENTER[0] - LAND_EDGE + col * step, CENTER[1] + LAND_EDGE - row * step)
        return 0 if depth <= 0 else 1 + int(depth // 700)

    bands = [[band(col, row) for col in range(size + 1)] for row in range(size + 1)]
    for row in range(size):
        for col in range(size):
            here = bands[row][col]
            if here != bands[row][col + 1] or here != bands[row + 1][col]:
                forest_edge = 0 in (here, bands[row][col + 1], bands[row + 1][col])
                image.putpixel((col, row), INK if forest_edge else FAINT)
            elif not here and col % 7 == (row // 6 * 3) % 7 and row % 6 == 2:
                draw.line([(col, row - 1), (col, row + 1)], fill=FAINT)
                draw.point([(col - 1, row + 1), (col + 1, row + 1)], fill=FAINT)

    def mark(position):
        return (round((position[0] - CENTER[0] + LAND_EDGE) / step),
                round((CENTER[1] + LAND_EDGE - position[1]) / step))

    x, y = mark((0, 0))  # корабль
    draw.ellipse([x - 3, y - 2, x + 3, y + 2], outline=INK)
    for position in (TECH, MISSION):
        x, y = mark(position)
        draw.rectangle([x - 2, y - 2, x + 2, y + 2], outline=INK)
    return arcade.Texture(image)


class Hub:
    def __init__(self, window, quest):
        self.window, self.quest = window, quest
        self.canvas = Canvas(window)
        self.open = False
        self.menu = None
        self.sketches = {}

    def show(self):
        self.open = True
        self.page("main")

    def close(self):
        self.open = False

    def page(self, name):
        self.name = name
        if name == "main":
            items = [Item("Настройки", lambda: self.page("settings"))]
            if self.quest.stage == "dressed":
                items.append(Item("Разобрать находки", self.analyse))
            if self.quest.stage == "raided":
                items.append(Item("Словарик", lambda: self.page("words")))
            items.append(Item("Выйти", self.close))
        elif name == "words":
            items = [Item("Назад", lambda: self.page("main"))]
        else:
            items = [Item("Настроить сетку", self.quest.start), Item("Назад", lambda: self.page("main"))]
        self.menu = Menu(items)
        self.layout()

    def layout(self):
        self.canvas.fit()
        w, h = self.canvas.size
        self.menu.layout(56, h - 48, 92)

    def analyse(self):
        self.quest.move_on("raided")
        self.page("words")

    def key(self, key):
        if key in (arcade.key.ESCAPE, arcade.key.E):
            if self.name == "main" or key == arcade.key.E:
                self.close()
            else:
                self.page("main")
        else:
            self.menu.on_key_press(key)

    def mouse(self, x, y, pressed=False):
        point = self.canvas.to_canvas(x, y)
        (self.menu.on_mouse_press if pressed else self.menu.on_mouse_motion)(*point)

    @property
    def status(self):
        return {None: "Сетка не настроена", "asked": "Несс ждёт настройку сетки",
                "done": "Пойман сигнал: Несс ждёт", "scout": "Сигнал на востоке", "seen": "На востоке есть живые", "gather": "Идёт сбор команды", "drone": "Дрон готов", "scouted": "Снимки получены", "raid": "Дрон ждёт автономного режима",
                "march": "Вылазка", "inside": "Вылазка", "dressed": "Есть что разобрать", "raided": "Словарик начат"}[self.quest.stage]

    def draw_scan(self, left, bottom, size):
        """Во время настройки по наброску идёт луч; где пойман сигнал — расходятся кольца."""
        quest = self.quest
        if quest.busy and quest.since < 0:
            x = left + int(quest.setup * 70) % size
            arcade.draw_lbwh_rectangle_filled(x, bottom, 1, size, INK)
        if quest.since < 0 or not (quest.busy or quest.mapped):
            return
        step = 2 * LAND_EDGE / size
        x = left + round((SIGNAL_PLACE[0] - CENTER[0] + LAND_EDGE) / step)
        y = bottom + size - round((CENTER[1] + LAND_EDGE - SIGNAL_PLACE[1]) / step)
        dots = [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
        for ring in range(3):
            radius = 3 + (quest.since * 7 + ring * 5) % 15
            dots += [(round(x + radius * math.cos(a / 24 * math.tau)), round(y + radius * math.sin(a / 24 * math.tau)))
                     for a in range(24)]
        for px, py in dots:
            if left <= px < left + size and bottom <= py < bottom + size:
                arcade.draw_lbwh_rectangle_filled(px, py, 1, 1, ALERT)

    def draw_words(self, left, top, width):
        """Словарик: слово их языка и догадка, что оно значит."""
        y = top - 6
        for word, guess in (pair for pairs in WORDS.values() for pair in pairs):
            pixel_text(word, left, y, ACCENT, anchor_x="left").draw()
            body = pixel_text(guess, left + 4, y - 4, TEXT, anchor_x="left", multiline=True, width=width - 4)
            body.anchor_y = "top"
            body.draw()
            y -= body.content_height + 9

    def draw(self):
        if not self.open:
            return
        self.layout()
        w, h = self.canvas.size
        side = max(90, min(140, w - 320))  # ширина колонки пометок
        size = min(128, w - 130 - side)    # и наброска между кнопками и пометками
        middle = 108 + (w - 116 - side) // 2
        grid = self.quest.mapped
        if (size, grid) not in self.sketches:
            self.sketches[size, grid] = sketch(size, grid)
        with self.canvas.transparent():
            arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (5, 10, 18, 240))
            pixel_panel(w // 2, h - 13, w - 12, 16, PANEL, EDGE)
            pixel_text("НАУЧНЫЙ СТЕНД", 14, h - 13, ACCENT, anchor_x="left").draw()
            pixel_text(self.status, w - 14, h - 13, TEXT, anchor_x="right").draw()

            pixel_text("настройки" if self.name == "settings" else "меню", 56, h - 30, EDGE).draw()
            self.menu.draw()

            pixel_panel(middle, h // 2 - 8, size + 8, size + 8, PANEL, EDGE, cut=4)
            if self.name == "words":
                self.draw_words(middle - size // 2, h // 2 - 8 + size // 2, size)
            else:
                draw_texture(self.sketches[size, grid], middle, h // 2 - 8)
                self.draw_scan(middle - size // 2, h // 2 - 8 - size // 2, size)

            left = w - side - 8
            pixel_panel(left + side // 2, h // 2 - 10, side, h - 40, PANEL, EDGE, cut=4)
            pixel_text("Пометки", left + 6, h - 36, ACCENT, anchor_x="left").draw()
            y = h - 50
            notes = NOTES
            if self.quest.since >= 0 and (self.quest.busy or self.quest.mapped):
                notes = [("Несс", NESS_NOTE[:int(self.quest.since * CPS) if self.quest.since < 60 else None]), *NOTES]
            for author, note in notes:
                pixel_text(author, left + 6, y, EDGE, anchor_x="left").draw()
                body = pixel_text(note, left + 6, y - 6, TEXT, anchor_x="left", multiline=True, width=side - 12)
                body.anchor_y = "top"
                body.draw()
                y -= body.content_height + 20

            if self.quest.busy:
                k = self.quest.setup / SETUP_TIME
                low = h // 2 - 8 - size // 2 + 18  # внизу наброска, чтобы не закрывать сигнал
                pixel_panel(middle, low, 110, 26, PANEL, EDGE, cut=4)
                step = SIGNAL_STEP if self.quest.since >= 0 else STEPS[min(2, int(self.quest.setup))]
                pixel_text(step, middle, low + 4, TEXT).draw()
                for i in range(24):
                    color = ACCENT if i < k * 24 else (40, 70, 86, 255)
                    arcade.draw_lbwh_rectangle_filled(middle - 48 + i * 4, low - 9, 3, 3, color)

            pixel_text("W/S — выбор · Enter — нажать · E — закрыть", middle, 8, EDGE).draw()
