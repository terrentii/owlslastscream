"""Меню в стиле бортовой панели: кнопки со срезанными углами, мышь и клавиатура."""
import arcade

FONT = "Tiny5"  # пиксельный шрифт, resources/fonts
PANEL = (9, 20, 32, 225)
PANEL_HOVER = (20, 52, 60, 245)
EDGE = (86, 132, 150, 255)
ACCENT = (118, 235, 190, 255)
SHADE = (3, 8, 16, 170)
TEXT = (196, 214, 224, 255)
TEXT_HOVER = (236, 255, 246, 255)


def pixel_text(text, x, y, color, **kwargs):
    """Обычный текст интерфейса: пиксель шрифта равен пикселю холста (Tiny5, 8 px)."""
    kwargs.setdefault("anchor_x", "center")
    return arcade.Text(text, round(x), round(y), color, 6, font_name=FONT,
                       anchor_y="center", **kwargs)


def pixel_shape(left, bottom, cols, rows, p, color, cut=3):
    """Панель по пиксельной сетке: ступенчатые срезы слева сверху и справа снизу."""
    start, previous = 0, None
    for row in range(rows + 1):
        inset = None
        if row < rows:
            edge = 1 if row in (0, rows - 1) else 0  # скруглённые остальные углы
            inset = (max(edge, cut - (rows - 1 - row)), max(edge, cut - row))
        if inset != previous:  # одинаковые строки рисуем одним прямоугольником
            if previous:
                arcade.draw_lbwh_rectangle_filled(
                    left + previous[0] * p, bottom + start * p,
                    (cols - previous[0] - previous[1]) * p, (row - start) * p, color)
            start, previous = row, inset


def pixel_panel(cx, cy, w, h, fill, edge, cut=3):
    cols, rows = round(w), round(h)
    left, bottom = round(cx - cols / 2), round(cy - rows / 2)
    pixel_shape(left + 1, bottom - 1, cols, rows, 1, SHADE, cut)  # тень
    pixel_shape(left, bottom, cols, rows, 1, edge, cut)
    pixel_shape(left + 1, bottom + 1, cols - 2, rows - 2, 1, fill, cut - 1)
    # блик по верхней кромке
    arcade.draw_lbwh_rectangle_filled(
        left + cut + 1, bottom + rows - 2, cols - cut - 3, 1, (*edge[:3], 90))


class Item:
    """Кнопка (action) или строка настройки (value + step)."""

    def __init__(self, label, action=None, value=None, step=None, bar=False):
        self.label, self.action, self.value, self.step = label, action, value, step
        self.bar = bar  # value() возвращает 0..10, рисуем делениями


class Menu:
    ROW, GAP = 13, 2

    def __init__(self, items):
        self.items = items
        self.selected = 0
        self.rows = []  # (cx, cy, w, h, подпись, значение)

    def layout(self, cx, top, width):
        """cx: центр, top: центр верхней строки (в пикселях холста)."""
        cx, top = round(cx), round(top)
        self.rows = []
        for i, item in enumerate(self.items):
            cy = top - i * (self.ROW + self.GAP)
            x = cx - width // 2 + 7 if item.value else cx
            label = pixel_text(item.label, x, cy, TEXT,
                               anchor_x="left" if item.value else "center")
            value = pixel_text("", cx + round(width * 0.24), cy, ACCENT) if item.value else None
            self.rows.append((cx, cy, width, self.ROW, label, value))

    def draw(self):
        for i, (item, (cx, cy, w, h, label, value)) in enumerate(zip(self.items, self.rows)):
            hover = i == self.selected
            pixel_panel(cx, cy, w, h, PANEL_HOVER if hover else PANEL, ACCENT if hover else EDGE)
            if hover:  # три «огонька» слева, как на корабле
                for n in range(3):
                    arcade.draw_lbwh_rectangle_filled(
                        cx - w // 2 - 3, cy + (n - 1) * 3, 1, 1, ACCENT)
            label.color = TEXT_HOVER if hover else TEXT
            label.draw()
            if value and item.bar:
                self._draw_bar(value.x, cy, item.value())
                value.text = "‹" + " " * 18 + "›"
                value.draw()
            elif value:
                value.text = f"‹  {item.value()}  ›"
                value.draw()

    @staticmethod
    def _draw_bar(cx, cy, level):
        for n in range(10):
            arcade.draw_lbwh_rectangle_filled(
                round(cx) - 15 + n * 3, cy - 3, 2, 6,
                ACCENT if n < level else (40, 70, 86, 255))

    def _row_at(self, x, y):
        for i, (cx, cy, w, h, *_) in enumerate(self.rows):
            if abs(x - cx) <= w / 2 and abs(y - cy) <= h / 2:
                return i
        return None

    def on_mouse_motion(self, x, y):
        row = self._row_at(x, y)
        if row is not None:
            self.selected = row

    def on_mouse_press(self, x, y):
        row = self._row_at(x, y)
        if row is None:
            return
        self.selected = row
        item = self.items[row]
        if item.step:
            item.step(-1 if x < self.rows[row][5].x else 1)
        else:
            item.action()

    def on_key_press(self, key):
        item = self.items[self.selected]
        if key in (arcade.key.UP, arcade.key.W):
            self.selected = (self.selected - 1) % len(self.items)
        elif key in (arcade.key.DOWN, arcade.key.S):
            self.selected = (self.selected + 1) % len(self.items)
        elif key in (arcade.key.LEFT, arcade.key.A) and item.step:
            item.step(-1)
        elif key in (arcade.key.RIGHT, arcade.key.D) and item.step:
            item.step(1)
        elif key in (arcade.key.ENTER, arcade.key.SPACE):
            item.step(1) if item.step else item.action()
