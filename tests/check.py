"""Быстрая проверка без окна: .venv/bin/python -m tests.check"""
import os
import tempfile

from src import config

with tempfile.TemporaryDirectory() as tmp:
    path = os.path.join(tmp, "s.json")
    assert config.load(path) == config.DEFAULTS
    for junk in ("не json", "[1, 2]", '{"volume": "громко", "width": 13, "snow": 99}'):
        with open(path, "w", encoding="utf-8") as f:
            f.write(junk)
        loaded = config.load(path)
        assert loaded["volume"] == 7 and loaded["width"] == 1280 and loaded["snow"] in range(4)
    config.save(dict(config.DEFAULTS, volume=3, fullscreen=False), path)
    assert config.load(path)["volume"] == 3 and config.load(path)["fullscreen"] is False

options = config.resolutions_for(2560, 1080)
assert (2560, 1080) in options and (1920, 1080) in options and (2560, 1440) not in options
assert (1234, 777) in config.resolutions_for(1234, 777)
print("OK")

# Scale2x/3x: размер растёт в целое число раз, новых цветов не появляется
from PIL import Image
from src.pixel import scale2x, scale3x

sample = Image.new("RGBA", (3, 3), (0, 0, 0, 255))
for i in range(3):
    sample.putpixel((i, i), (255, 255, 255, 255))
for factor, scale in ((2, scale2x), (3, scale3x)):
    result = scale(sample)
    assert result.size == (3 * factor, 3 * factor)
    assert set(result.getdata()) <= set(sample.getdata())
print("OK pixel")

# сдвиг камеры на целый пиксель не должен менять округление (иначе спрайты дрожат)
from src.light import snap

assert all(snap(v / 2 - k) == snap(v / 2) - k for v in range(-41, 41) for k in range(-7, 8))
print("OK snap")

# редкие движения: пришелец шевелится и возвращается в стойку
import arcade
from src.idle import MOVES, Fidget

for name in MOVES:
    stand = arcade.load_texture({"urk": "resources/persons/alien_urk/small/suit_idle0.png",
                                 "sor": "resources/persons/alien_sor/sor_light.png",
                                 "ness": "resources/persons/alien_ness/ness_small.png"}[name])
    sprite = arcade.Sprite(stand)
    fidget, seen = Fidget(sprite, name), []
    for _ in range(3000):  # 30 секунд
        fidget.update(0.01)
        seen.append(sprite.texture is stand)
    assert not all(seen) and sum(seen) > len(seen) * 0.6, name
print("OK idle")

# квест с картой: Несс просит, компьютер настраивается, стадия запоминается
from types import SimpleNamespace
from src.quest import COMPUTER_AT, SETUP_TIME, MapQuest

view = SimpleNamespace(story_phases={}, save_game=lambda: None)
quest = MapQuest(view)
quest.start()
assert not quest.busy  # без просьбы Несса настраивать нечего
assert "навигационную сетку" in " ".join(quest.talk()) and quest.stage == "asked"
assert quest.near(COMPUTER_AT) and not quest.near((0, 0))
quest.start()
quest.update(SETUP_TIME)
assert view.story_phases == {"map": "done"} and not quest.busy and quest.mapped
assert "сигнал" in " ".join(quest.talk()) and quest.stage == "scout" and quest.mapped
print("OK quest")

# поворот к собеседнику: по шагам туда и обратно
from src.turn import Turner, side_of

assert [side_of(*d) for d in ((100, 0), (-100, 0), (10, 100), (-10, 100), (0, -100))] == [2, -2, 3, -3, 0]
sprite = arcade.Sprite("resources/persons/alien_sor/sor_light.png")
turner = Turner(sprite, "sor", Fidget(sprite, "sor"))
for _ in range(50):
    turner.update(0.02, (sprite.center_x + 10, sprite.center_y + 100))
assert turner.step == 3 and sprite.texture is turner.textures[3]
for _ in range(50):
    turner.update(0.02)
assert turner.step == 0
print("OK turn")

# тропы проходимы от поляны до конца, восточная ведёт к выходу в город
from src.forest import PATHS, clear_depth

assert all(clear_depth(x, y) > 150 for path in PATHS for x, y, _ in path if abs(x - 640) < 5300)
assert clear_depth(5230, 265) > 0 and clear_depth(5190, 480) > 0
print("OK paths")

# русская раскладка: так pyglet на Linux отдаёт «у», «ц» и «ф» — номером клавиши
from pyglet.window.key import user_key
from src.window import RUSSIAN_KEYS

assert [RUSSIAN_KEYS[user_key(code)] for code in (26, 25, 38)] == [arcade.key.E, arcade.key.W, arcade.key.A]
print("OK keys")
