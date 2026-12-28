"""Компьютер на научном стенде — главный хаб: кнопки слева, набросок местности, пометки команды справа."""
import math

import arcade
from PIL import Image, ImageDraw

from src.camps import MISSION, TECH
from src.forest import CENTER, EDGE as LAND_EDGE, clear_depth
from src import station
from src.minimap import CITY_AREA, city_terrain
from src.mission import STAGES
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
# что уже стоит: (вкладка, название, что даёт, есть ли по сюжету)
MODS = [
    ("drone", "Модуль маскировки", "Искажатель Урка: воздух вокруг дрожит, и дрона почти не видно. C — включить.", None),
    ("drone", "Увеличенная батарея", "Перебранная банка: заряда хватает в полтора раза дольше.", "battery"),
    ("suit", "Модуль управления дроном", "Дрон ходит за вами и летит в точку по карте (M).", None),
]
# расчёт пути к обломку: круг от Сора и варианты (точки мира, чем плох или хорош); последний — верный
FRAGMENT, FRAGMENT_RADIUS = (15400, 3300), 500
PATHS = [(((9300, 340), (10200, 2100)), "Через посёлок: увидят"),
         (((10300, 3300),), "Напрямик по чаще: не пройти"),
         (((13000, 100), (14900, 100), (15500, 1500)), "Вдоль опор: темно и чисто")]
PATH_TIME = 2.2                     # секунд на вариант
URK_NOTE = "Осколок надо забрать, пока не замело. Я готовлю мотоцикл, а ты посчитай маршрут по данным Сора."
URK_DONE = "Маршрут принял. Мотоцикл почти готов."
RECON_CELL = 40                     # мира в точке карты разведки
NEAR_STATION = 900                  # насколько близко надо ткнуть, чтобы дрон нашёл подстанцию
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
        self.game = None             # задаёт игровой экран
        self.recon = None            # картинка карты разведки
        self.probe = None            # [секунды, цель в мире] — дрон в разведке
        self.verdict, self.misses, self.tab = "", [], "drone"
        self.plot = None             # сколько секунд считается маршрут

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
            if self.quest.stage == "bike":
                items.append(Item("Разведка", lambda: self.page("recon")))
            if self.quest.stage == "charged":
                items.append(Item("Маршрут", lambda: self.page("route")))
                items.append(Item("Модификации", lambda: self.page("mods")))
            if self.quest.stage in ("raided", "module", "cloak", *STAGES):
                items.append(Item("Словарик", lambda: self.page("words")))
            items.append(Item("Выйти", self.close))
        elif name == "words":
            items = [Item("Назад", lambda: self.page("main"))]
        elif name == "recon":
            self.recon = self.recon or city_terrain(cell=RECON_CELL)
            self.verdict = ""
            items = [Item("Назад", lambda: self.page("main"))]
        elif name == "route":
            self.recon = city_terrain(True, RECON_CELL)
            self.verdict = ""
            items = [Item("Рассчитать", self.count), Item("Назад", lambda: self.page("main"))]
        elif name == "mods":
            self.verdict = ""
            items = [Item("Дрон", lambda: self.show_tab("drone")), Item("Костюм", lambda: self.show_tab("suit")),
                     Item("Изучить новое", self.research), Item("Назад", lambda: self.page("main"))]
        else:
            items = [Item("Настроить сетку", self.quest.start), Item("Назад", lambda: self.page("main"))]
        self.menu = Menu(items)
        self.layout()

    def layout(self):
        self.canvas.fit()
        w, h = self.canvas.size
        self.menu.layout(56, h - 48, 92)

    def show_tab(self, tab):
        self.tab, self.verdict = tab, ""

    def research(self):
        """Заготовка: изучать новое пока не из чего."""
        self.verdict = "Пока не из чего: нужны находки"

    # ---------- маршрут ----------
    def count(self):
        if self.plot is None and not self.game.story_phases.get("route"):
            self.plot = 0.0

    def draw_route(self, w, h):
        left, bottom, scale = self.map_box()
        wide, tall = self.recon.width * scale, self.recon.height * scale
        pixel_panel(round(left + wide / 2), round(bottom + tall / 2), round(wide) + 6, round(tall) + 6, PANEL, EDGE,
                    cut=4)
        arcade.draw_texture_rect(self.recon, arcade.LBWH(left, bottom, wide, tall), pixelated=True)

        def dot(x, y, color, size=1):
            if left <= x < left + wide and bottom <= y < bottom + tall:
                arcade.draw_lbwh_rectangle_filled(round(x), round(y), size, size, color)

        x, y = self.on_map(FRAGMENT)                  # где, по расчёту Сора, лежит обломок
        radius = FRAGMENT_RADIUS / RECON_CELL * scale
        for a in range(48):
            dot(x + radius * math.cos(a / 48 * math.tau), y + radius * math.sin(a / 48 * math.tau), ALERT)
        dot(x - 1, y - 1, ALERT, 3)
        done = self.game.story_phases.get("route")
        text = "Маршрут готов" if done else "Круг — расчёт Сора. Нажмите «Рассчитать»"
        for n, (bends, verdict) in enumerate(PATHS):
            best = n == len(PATHS) - 1
            share = float(best) if done else -1 if self.plot is None else self.plot / PATH_TIME - n
            if share <= 0 or (share >= 1 and best and not done):
                continue
            if share >= 1.5 and not best:             # отброшенные гаснут
                continue
            if not done and share <= 1.5:
                text = verdict
            points = [self.on_map(p) for p in (self.start, *bends, FRAGMENT)]
            legs = list(zip(points, points[1:]))
            left_to_draw = sum(math.dist(a, b) for a, b in legs) * min(1.0, share / 0.7)
            color = INK if best else ALERT if share > 0.7 else TEXT
            for a, b in legs:
                length = math.dist(a, b)
                for step in range(0, int(min(length, left_to_draw)), 3):
                    dot(a[0] + (b[0] - a[0]) * step / length, a[1] + (b[1] - a[1]) * step / length, color, 2)
                left_to_draw -= length
                if left_to_draw <= 0:
                    break
        pixel_text(text, round(left + wide / 2), bottom - 10, ACCENT).draw()

    # ---------- разведка ----------
    def map_box(self):
        """(левый, нижний, масштаб) карты разведки на холсте."""
        w, h = self.canvas.size
        image = self.recon
        scale = min(1.0, (w - 116) / image.width, (h - 64) / image.height)
        return round(108 + (w - 116 - image.width * scale) / 2), round(h / 2 - 6 - image.height * scale / 2), scale

    def on_map(self, point):
        """Точка мира на холсте."""
        left, bottom, scale = self.map_box()
        return (left + (point[0] - CITY_AREA[0]) / RECON_CELL * scale,
                bottom + (point[1] - CITY_AREA[1]) / RECON_CELL * scale)

    def send(self, x, y):
        left, bottom, scale = self.map_box()
        if self.probe or self.quest.stage != "bike" or not (0 <= x - left < self.recon.width * scale
                                                           and 0 <= y - bottom < self.recon.height * scale):
            return
        target = CITY_AREA[0] + (x - left) / scale * RECON_CELL, CITY_AREA[1] + (y - bottom) / scale * RECON_CELL
        self.probe, self.verdict = [0.0, target], ""

    @property
    def start(self):
        return CITY_AREA[0] + 200, 340       # дрон приходит со стороны лагеря, с запада

    def flight_time(self, target):
        return 2.0 + math.dist(self.start, target) / 2600

    def update(self, delta_time):
        """Разведка и расчёт идут, даже если компьютер закрыли."""
        if self.plot is not None:
            self.plot += delta_time
            if self.plot >= PATH_TIME * len(PATHS):
                self.plot = None
                self.game.story_phases["route"] = True
                self.game.save_game()
        if not self.probe:
            return
        self.probe[0] += delta_time
        t, target = self.probe
        if t < self.flight_time(target) + 2.5:
            return
        self.probe = None
        if math.dist(target, station.CENTER) < NEAR_STATION:
            self.verdict = "Нашёл: электростанция. Скажите Урку"
            self.game.story_phases["station"] = True
            self.recon = city_terrain(True, RECON_CELL)
            self.quest.move_on("found")
        else:
            self.misses.append(target)
            self.verdict = "Пусто: тока тут не видно"

    def draw_recon(self, w, h):
        left, bottom, scale = self.map_box()
        wide, tall = self.recon.width * scale, self.recon.height * scale
        pixel_panel(round(left + wide / 2), round(bottom + tall / 2), round(wide) + 6, round(tall) + 6, PANEL, EDGE,
                    cut=4)
        arcade.draw_texture_rect(self.recon, arcade.LBWH(left, bottom, wide, tall), pixelated=True)

        def dot(x, y, color, size=1):
            if left <= x < left + wide and bottom <= y < bottom + tall:
                arcade.draw_lbwh_rectangle_filled(round(x), round(y), size, size, color)

        for point in self.misses:
            x, y = self.on_map(point)
            for d in range(-2, 3):
                dot(x + d, y + d, ALERT)
                dot(x + d, y - d, ALERT)
        if self.probe:
            t, target = self.probe
            fly = self.flight_time(target)
            (ax, ay), (bx, by) = self.on_map(self.start), self.on_map(target)
            k = min(1.0, t / fly)
            k = k * k * (3 - 2 * k)
            x, y = ax + (bx - ax) * k, ay + (by - ay) * k
            for n in range(0, int(math.hypot(x - ax, y - ay)), 4):      # пунктир пройденного
                share = n / math.hypot(x - ax, y - ay)
                dot(ax + (x - ax) * share, ay + (y - ay) * share, INK)
            arcade.draw_lbwh_rectangle_filled(round(x) - 2, round(y) - 1, 5, 3, (120, 220, 255, 255))
            arcade.draw_lbwh_rectangle_filled(round(x) - 1, round(y) + 2, 3, 1, (120, 220, 255, 255))
            if int(t * 12) % 2:                                          # винты мелькают
                dot(x - 4, y + 2, TEXT, 2)
                dot(x + 3, y + 2, TEXT, 2)
            if t > fly:                                                  # осматривается
                for ring in range(3):
                    radius = 4 + ((t - fly) * 16 + ring * 8) % 24
                    for a in range(36):
                        dot(x + radius * math.cos(a / 36 * math.tau), y + radius * math.sin(a / 36 * math.tau), INK)
        text = self.verdict or ("Дрон летит…" if self.probe and self.probe[0] < self.flight_time(self.probe[1])
                                else "Осматривается…" if self.probe else "Клик — отправить дрон туда, где может быть ток")
        pixel_text(text, round(left + wide / 2), bottom - 10, ACCENT).draw()

    def draw_mods(self, w, h):
        have = self.game.story_phases.get("mods", [])
        left, width = 108, w - 120
        pixel_panel(left + width // 2, h // 2 - 8, width, h - 44, PANEL, EDGE, cut=4)
        pixel_text("ДРОН" if self.tab == "drone" else "КОСТЮМ", left + 8, h - 38, ACCENT, anchor_x="left").draw()
        y = h - 54
        for tab, name, text, key in MODS:
            if tab != self.tab or key and key not in have:
                continue
            pixel_text(name, left + 8, y, INK, anchor_x="left").draw()
            body = pixel_text(text, left + 12, y - 7, TEXT, anchor_x="left", multiline=True, width=width - 24)
            body.anchor_y = "top"
            body.draw()
            y -= body.content_height + 18
        if self.verdict:
            pixel_text(self.verdict, left + width // 2, 30, EDGE).draw()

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
        if pressed and self.name == "recon":
            self.send(*point)
        (self.menu.on_mouse_press if pressed else self.menu.on_mouse_motion)(*point)

    @property
    def status(self):
        return {None: "Сетка не настроена", "asked": "Несс ждёт настройку сетки",
                "done": "Пойман сигнал: Несс ждёт", "scout": "Сигнал на востоке", "seen": "На востоке есть живые", "gather": "Идёт сбор команды", "drone": "Дрон готов", "scouted": "Снимки получены", "raid": "Дрон ждёт автономного режима",
                "march": "Вылазка", "inside": "Вылазка", "dressed": "Есть что разобрать", "raided": "Словарик начат",
                "module": "Дрон на поводке", "cloak": "Дрон с маскировкой", "fragment": "Обломок посчитан",
                "bike": "Мотоцикл без заряда", "found": "Есть электростанция", "sneak": "Вылазка за током",
                "lookout": "Вылазка за током", "enter": "Вылазка за током", "charge": "Идёт зарядка",
                "return": "Возвращаются", "charged": "Заряд есть"}[self.quest.stage]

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

            if self.name in ("recon", "mods", "route"):
                {"recon": self.draw_recon, "mods": self.draw_mods, "route": self.draw_route}[self.name](w, h)
                pixel_text("W/S — выбор · Enter — нажать · E — закрыть", w // 2, 8, EDGE).draw()
                return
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
            if self.quest.stage == "charged":
                notes = [("Урк", URK_DONE if self.game.story_phases.get("route") else URK_NOTE)]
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
