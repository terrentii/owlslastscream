"""Первый квест: настроить навигационную сетку на стенде связи — появляется мини-карта,
а при настройке ловится странный сигнал на востоке.

Стадия лежит в story_phases["map"]: нет → "asked" (Несс попросил) → "done" (настроено) →
"scout" (Несс отправил проверить сигнал) → "seen" (увидел в Коле живых) → "gather" (рассказал Нессу, тот
зовёт всех запускать дрон) → "drone" (команда собралась, дрон достан)
→ "scouted" (дрон принёс пять снимков) → "raid" → "march" → "inside" → "dressed" → "raided"
(вылазка за одеждой, см. `src/raid.py`)
→ "module" (все разошлись, из пульта достан модуль управления дроном, см. `src/pet.py`) → "cloak" (Урк дал маскировку)
→ "fragment" … "charged": зарядка мотоцикла на подстанции, см. `src/mission.py`.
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
    "seen": ["Погоди, погоди. **Живые**? Здесь, на **Прародине**?",
             "Так. Созови ребят, надо запускать **дрон**. Своими ногами туда пока не суёмся."],
    "gather": ["Зови **Сора** и **Урка**. А я пошёл за дроном, он у стенда."],
    "drone": ["Вот он, красавец. Вставай за **пульт** и запускай."],
    "scouted": ["Снимки огонь. Видел витрину? **Одежда**. Без неё нам к ним вплотную не подойти.",
                "Идём ночью, всей гурьбой. Переведи дрон у пульта в **автономный** режим: пусть сторожит сверху."],
    "raid": ["Дрон — на автономный, и выдвигаемся. Тихо и вместе."],
    "march": ["Веди. Я за тобой."], "inside": ["Тсс."],
    "dressed": ["Всё, что нашли, разберём на **стенде**."],
    "raided": ["Первые слова есть. Мало, но уже что-то.",
               "Все по своим делам. А ты сними с **пульта** модуль управления: пусть **дрон** ходит за тобой."],
    "module": ["Дрон теперь твой. **Урк** обещал ему что-то вроде маскировки, загляни к нему."],
    "cloak": ["Ну всё, ты с питомцем. Загляни к **Сору**: он что-то насчитал."],
    "fragment": ["Обломок? Отлично. Только сперва к **Урку**: без него никуда."],
    "bike": ["Урк прав, без **мотоцикла** не дотащим. Сядь за **компьютер**, там появилась **разведка**."],
    "found": ["Нашёл? Скажи **Урку**. А я в ваши ночные прогулки не лезу."],
    "sneak": ["Не болтай, **Урк** ждать не любит."], "lookout": ["Дрон в помощь."], "enter": ["Тихо там."],
    "charge": ["Ну, как там заряжается?"], "return": ["Давайте домой, не геройствуйте."],
    "charged": ["Заряд есть! Теперь достанем этот **обломок**. Дай только всё проверить."],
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
        stage = self.view.story_phases.get("map")
        return "gather" if stage == "told" else stage  # "told" — из старых сохранений

    @property
    def mapped(self):
        return self.stage in ("done", "scout", "seen", "gather", "drone", "scouted", "raid", "march", "inside",
                              "dressed", "raided", "module", "cloak", "fragment", "bike", "found", "sneak",
                              "lookout", "enter", "charge", "return", "charged")

    @property
    def busy(self):
        return self.setup is not None

    def talk(self):
        """Реплики Несса; первый разговор выдаёт задание."""
        lines = NESS[self.stage]
        if self.stage in (None, "done", "seen", "scouted"):
            self._set({None: "asked", "done": "scout", "seen": "gather", "scouted": "raid"}[self.stage])
        return lines

    def saw_people(self):
        self._set("seen")

    @property
    def warned(self):
        return self.view.story_phases.get("warned", [])

    def warn(self, name):
        """Предупредили члена экипажа."""
        if name not in self.warned:
            self.view.story_phases["warned"] = [*self.warned, name]
            self.view.save_game()

    def move_on(self, stage):
        self._set(stage)

    def gathered(self):
        self._set("drone")

    def scouted(self):
        """Дрон принёс все снимки."""
        self._set("scouted")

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
