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


# разборы вылазок: каждый расспрашивает о последней один раз. Новая миссия — новая запись здесь и в DEBRIEF_AT
DEBRIEF_AT = {"raided": "raid", "module": "raid", "cloak": "raid", "charged": "station"}
DEBRIEFS = {
    "raid": {
        "ness": [("ness", "Ну что, как оно там? Рассказывай!"),
                 ("hero", "Дверь вскрыли, оделись. Внутри тепло и пахнет чем-то сладким."),
                 ("ness", "Сладким! А я в комбинезоне хожу. **Детском**. Никому не говори."),
                 ("hero", "Тебе идёт."),
                 ("ness", "Ну всё, я обиделся. Почти.")],
        "sor": [("sor", "Вас видели?"),
                ("hero", "Нет. Свет в окнах горел, но никто не вышел."),
                ("sor", "Они не ждут чужих. Это пока нам на руку."),
                ("hero", "Мы взяли их вещи. Это кража?"),
                ("sor", "Да. Запомни, где взяли. Будет чем — вернём.")],
        "urk": [("urk", "Разбор. Что сделали плохо?"),
                ("hero", "Шумели на лестнице."),
                ("urk", "И шли кучей под фонарём. В другой раз — по одному."),
                ("urk", "Но вернулись все. Значит, годится.")],
    },
    "station": {
        "ness": [("ness", "Погоди, вы правда залезли к ним на **станцию**?"),
                 ("hero", "Пока Урк заряжал, сторож спал в трёх шагах."),
                 ("ness", "Ну вы даёте. Я бы там помер. Прямо стоя."),
                 ("ness", "А дрон как? Я за него переживал больше, чем за вас. Шучу. Наверное.")],
        "sor": [("sor", "Урк сказал, их провода — наши, только старые."),
                ("hero", "Он их сразу узнал."),
                ("sor", "Ничего странного. Предки здесь жили, и долго. Уходя, забрали не всё."),
                ("sor", "Странно другое: люди это нашли и заставили работать. Они быстро учатся.")],
        "urk": [("urk", "Ну, что вынес с вылазки?"),
                ("hero", "Что ждать дольше, чем идти."),
                ("urk", "Верно. И что дрон без маскировки — это фонарь над головой."),
                ("urk", "Нормально отработал. В следующий раз пойдёшь первым.")],
    },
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
