"""Подсказка по клавишам: видна, пока зажат Tab. Новые клавиши дописывать сюда.

Рисовать только на пиксельном холсте: прямо в окне мелкий шрифт мылится.
"""
import arcade

from src.ui import ACCENT, EDGE, PANEL, TEXT, pixel_panel, pixel_text

KEY = arcade.key.TAB
COLUMNS = (  # (раздел, [(клавиши, что делают)])
    (("ГЕРОЙ", [("WASD / стрелки", "ходить"), ("E", "действие, разговор"), ("держать E", "тихо открыть калитку"), ("H", "капюшон"),
                ("S / W", "лестница вниз, вверх")]),
     ("МЕНЮ", [("Esc", "пауза"), ("Q в паузе", "в главное меню"), ("Tab", "эта подсказка")])),
    (("ДРОН РЯДОМ", [("M + клик", "лететь в точку"), ("X", "ко мне"), ("R / F", "выше, ниже"),
                     ("C / V", "маскировка вкл, выкл"), ("B", "на зарядку"),
                     ("E у пульта", "полёт FPV")]),
     ("ПОЛЁТ С ПУЛЬТА", [("WASD", "лететь"), ("Пробел / Shift", "выше, ниже"), ("мышь, стрелки", "смотреть"),
                         ("ЛКМ, F, E", "снимок"), ("колесо, + −", "зум"), ("C / V", "маскировка")])),
)
LINE, WIDE = 9, 182


def draw(w, h):
    """w, h — размер холста; рисуется поверх всего."""
    pixel_panel(w // 2, h // 2, WIDE * 2 + 8, h - 12, PANEL, EDGE, cut=4)
    for n, column in enumerate(COLUMNS):
        left, y = w // 2 - WIDE + 6 + n * WIDE, h - 18
        for title, keys in column:
            pixel_text(title, left, y, ACCENT, anchor_x="left").draw()
            y -= LINE + 2
            for key, what in keys:
                pixel_text(key, left, y, TEXT, anchor_x="left").draw()
                pixel_text(what, left + 74, y, EDGE, anchor_x="left").draw()
                y -= LINE
            y -= 7
