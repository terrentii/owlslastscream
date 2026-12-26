"""Перерисовывает крупные текстуры под единый пиксель: resources/pixel/.

Запуск из корня проекта: .venv/bin/python -m scripts.make_pixel_assets
Размер в мире / WORLD_SCALE = размер новой текстуры в пикселях.
"""
from PIL import Image

from src.pixel import WORLD_SCALE, scale3x

OUT = "resources/pixel/"


def load(path):
    return Image.open(f"resources/{path}.png").convert("RGBA")


def redraw(path, name, world_scale, colors=None, exact=False):
    """world_scale: во сколько раз исходник был растянут в игре раньше."""
    image = load(path)
    width, height = (round(side * world_scale / WORLD_SCALE) for side in image.size)
    if colors:  # шумную «живописную» картинку сводим к палитре, как в пиксель-арте
        image = image.quantize(colors, method=Image.Quantize.FASTOCTREE).convert("RGBA")
    image = scale3x(image)
    if exact or abs(image.width - width) > width * 0.12:  # 3x дал не тот размер: подгоняем
        image = image.resize((width, height), Image.Resampling.NEAREST)
    image.save(f"{OUT}{name}.png")
    print(name, image.size)


if __name__ == "__main__":
    redraw("background/forest_map", "forest_map", 10, colors=40, exact=True)  # под картой расставлены стены
    redraw("background/gorod", "gorod", 8, colors=64, exact=True)
    redraw("buildings/spaceship/spaceship", "spaceship", 10)
    redraw("buildings/shop", "shop", 8)
    redraw("UI/arrow/arrow_mini", "arrow", 5)
