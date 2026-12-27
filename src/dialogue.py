"""Разговоры с командой по кнопке E: маленькая панель с портретом говорящего.

Реплики Несса даёт квест (`src/quest.py`), Урка и Сора — здесь: сначала спрашивает герой.
"""
import arcade

from src import prologue
from src.cutscene import Subtitles
from src.pixel import Canvas, draw_texture
from src.ui import EDGE, PANEL, pixel_panel

TALK_RANGE = 170
ROWS = 180  # пиксель панели как в игре: заметно мельче, чем в прологе
PORTRAIT = 30  # окошко портрета

LINES = {
    "urk": [
        ("hero", "Урк, как там наше **оборудование**?"),
        ("urk", "Всё проверил. **Бур** цел, **штанги** на месте, **привод** посадку пережил."),
        ("urk", "**Связь** и **компьютер** работают. А вот обшивку пробило, так что пока не взлетим."),
        ("urk", "Машину я накрыл тканью. Не трогай, пока не проверю **аккумуляторы**."),
    ],
    "sor": [
        ("hero", "Сор, куда нас занесло?"),
        ("sor", "На самый север **Прародины**. Рельеф я уже снял."),
        ("sor", "Сейчас тут **полярная ночь**, так что солнца мы ещё долго не увидим."),
        ("sor", "Кругом равнина и **лес**. Земля промёрзла: перед **раскопом** придётся греть."),
    ],
}


WARN = {  # герой предупреждает о жителях (стадия "gather")
    "sor": [
        ("hero", "Сор, мы тут не одни. На **Прародине** кто-то **живёт**."),
        ("sor", "Как это? Снимки ничего такого не показывали... Всё, бегу к стенду."),
    ],
    "urk": [
        ("hero", "Урк, планета **обитаема**. Я видел живых там, на востоке."),
        ("urk", "Живые? Вооружены?.. Ладно, на месте разберёмся. Иду к стенду."),
    ],
}
READY = {  # все собрались у дрона
    "sor": [("sor", "Глянем на них сверху. Интересно, много их там?")],
    "urk": [("urk", "Пусть летит первым. Лишний раз себя показывать незачем.")],
}


class Dialogue:
    def __init__(self, window):
        self.subtitles = Subtitles()
        self.subtitles.WIDTH = 190
        self.panel = Canvas(window, rows=ROWS, step=Subtitles.FINE)
        self.letters = Canvas(window, rows=ROWS * Subtitles.FINE)
        self.portraits = {name: arcade.load_texture(f"resources/persons/portraits/{name}.png")
                          for name in ("hero", "ness", "sor", "urk")}
        self.who, self.lines, self.index, self.time = None, [], 0, 0.0
        self.above = False  # собеседник ниже героя: панель уходит наверх, чтобы его не закрыть

    def open(self, who, lines):
        """who — с кем разговор; lines — [(кто говорит, реплика)]."""
        self.who, self.lines, self.index, self.time = who, lines, 0, 0.0

    def close(self):
        self.who = None

    @property
    def typed_at(self):
        return prologue.timings(self.lines[self.index][1])[1]

    def advance(self):
        """E: допечатать; напечатано — следующая реплика; последняя — закрыть."""
        if not self.who:
            return
        if self.time < self.typed_at:
            self.time = self.typed_at
        elif self.index + 1 < len(self.lines):
            self.index, self.time = self.index + 1, 0.0
        else:
            self.close()

    def update(self, delta_time):
        if self.who:
            self.time += delta_time

    def draw(self):
        if not self.who:
            return
        speaker, line = self.lines[self.index]
        with self.panel.transparent():
            width, height = self.panel.size
            left, bottom = self.subtitles.draw(line, speaker, self.time, width,
                                               ceiling=height if self.above else None, indent=PORTRAIT)
            pixel_panel(left - PORTRAIT // 2 - 2, bottom + PORTRAIT // 2, PORTRAIT, PORTRAIT, PANEL, EDGE)
            draw_texture(self.portraits[speaker], left - PORTRAIT // 2 - 2, bottom + PORTRAIT // 2)
        with self.letters.transparent():
            self.subtitles.flush()
