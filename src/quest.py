"""Первый квест: настроить навигационную сетку на стенде связи — появляется мини-карта,
а при настройке ловится странный сигнал на востоке.

Стадия лежит в story_phases["map"]: нет → "asked" (Несс попросил) → "done" (настроено) →
"scout" (Несс отправил проверить сигнал).
"""
import math

from src.ui import ACCENT, EDGE, PANEL, TEXT, pixel_panel, pixel_text

COMPUTER_AT = -330, 1060     # компьютер в лагере связи
REACH = 190                  # с какого расстояния им можно пользоваться
SETUP_TIME, NOTICE_TIME = 7.0, 4.0
SIGNAL_AT = 3.0              # на какой секунде настройки ловится сигнал
SIGNAL_PLACE = 5500, 300     # откуда он идёт (там город)

NESS = {
    None: ["Ну, вроде сели... Мы тут уже обустроились, вещи разложили.",
           "Настроишь нам **навигационную сетку**? **Компьютер** стоит в лагере к северо-западу от корабля."],
    "asked": ["**Компьютер** к северо-западу от корабля. Без карты мы тут как слепые."],
    "done": ["Видел? На **востоке**, за лесом, ровный **сигнал**. Помехи так не выглядят: сам собой он не появится.",
             "Надо бы проверить. Сгоняй туда, а я пока начну прикидывать, как чинить **корабль**."],
    "scout": ["**Сигнал** всё там же, на востоке. Глянь, что это, а я пока посижу над **кораблём**."],
}
STEPS = ("Опрашиваем датчики…", "Считываем рельеф…", "Строим сетку…")
SIGNAL_STEP = "Неизвестный сигнал…"


class MapQuest:
    def __init__(self, view):
        self.view = view             # story_phases берём у экрана: сброс сохранения их заменяет
        self.setup = None            # сколько секунд уже идёт настройка
        self.notice = 0.0
        self.since = 1e9             # секунд с тех пор, как пойман сигнал (давно — если уже настроено)

    @property
    def stage(self):
        return self.view.story_phases.get("map")

    @property
    def mapped(self):
        return self.stage in ("done", "scout")

    @property
    def busy(self):
        return self.setup is not None

    def talk(self):
        """Реплики Несса; первый разговор выдаёт задание."""
        lines = NESS[self.stage]
        if self.stage in (None, "done"):
            self._set("asked" if self.stage is None else "scout")
        return lines

    def near(self, hero):
        """Можно ли сесть за компьютер."""
        return math.dist(hero, COMPUTER_AT) < REACH

    def start(self):
        """Кнопка в хабе: настройка идёт, только если о ней просили."""
        if self.stage == "asked" and not self.busy:
            self.setup, self.since = 0.0, -SIGNAL_AT

    def update(self, delta_time):
        self.notice = max(0.0, self.notice - delta_time)
        self.since += delta_time
        if self.busy:
            self.setup += delta_time
            if self.setup >= SETUP_TIME:
                self.setup, self.notice = None, NOTICE_TIME
                self._set("done")

    def _set(self, stage):
        self.view.story_phases["map"] = stage
        self.view.save_game()

    def draw(self, w, h, hero):
        if self.notice:
            pixel_panel(w // 2, 34, 190, 24, PANEL, EDGE, cut=4)
            pixel_text("Навигационная сетка настроена", w // 2, 34, ACCENT).draw()
