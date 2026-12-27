"""Перерисовывает крупные текстуры под единый пиксель: resources/pixel/.

Запуск из корня проекта: .venv/bin/python -m scripts.make_pixel_assets
Размер в мире / WORLD_SCALE = размер новой текстуры в пикселях.
"""
from PIL import Image

from src.pixel import WORLD_SCALE, scale3x
from src.ship3d import render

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


# Круглоголовый по пикселям. Не симметричен, как и оригинал: антенна слева, глаза и блики
# разные, левая перчатка темнее, складки и огонёк на поясе не повторяются.
NESS = """
.KK.......................
KaaK......................
KaaK....KKKKKKKKKKKK......
.KK..KKKbbcccccccccKKK....
.KK.KbbccKKKKKKKKKcccKK...
.KK.KbcKKddeeeeeeeKKKcK...
.KKKbcKddddddddeeeeeKKcK..
.KKKbKddddddddddddeeeKcK..
..KKbKdKKddddddddddeKKKK..
..KbcKfKKKKdddddddKKKeKcK.
..KbcKfKKKKKddddKKKKKKKcK.
..KbcKfKKKKKKdddKKKKKKKcK.
..KbcKfdKKKKKdddKKKKKeKcK.
..KKcKfddKKKdddddKKKddKcK.
...KKcKffddddddddddddKcK..
....KKKKfffddddddddKKKK...
......KKKffffdddddKKK.....
......KKKKKKKKKKKKKKK.....
......KggKhhhhhhKhgKK.....
.......KKKKKKKKKKKKK......
........KKiijiijjiiKK.....
.......KiiiijiijiiiiKK....
......KiiiiiijjiiiiiiK....
......KiKiiiiiiiiiKiiiK...
.....KiiKjiiiiiiiiKiijK...
.....KjiKijjiiiijjKKiijK..
....KiiiKiiiiiiiiiiKiiiK..
....KiiiKjjiiiiiijjKiiiK..
....KKKKKiiiiiiiiiiiKKKK..
....KkkkKKKKKKKKKmKKlllK..
.....KK.KKKKKKKKKKKK.KK...
........KjiiiiiijijjK.....
........KijjjiiijijiK.....
........KiiiiKKKiiiiK.....
........KjiiiK.KijjiK.....
........KiiiiK.KiiiiK.....
........KKKKKK.KKKKKK.....
........KnnnnK.KnnnnK.....
........KKKKKK.KKKKKK.....
"""
NESS_COLORS = {"K": (0, 0, 0), "a": (172, 50, 50), "b": (205, 208, 228), "c": (228, 232, 255),
               "d": (92, 148, 73), "e": (107, 174, 83), "f": (52, 91, 40), "g": (31, 31, 31),
               "h": (50, 79, 40), "i": (223, 227, 255), "j": (122, 126, 152), "k": (71, 123, 54),
               "l": (87, 156, 63), "m": (251, 255, 0), "n": (18, 18, 18)}


def draw_ness():
    """Круглоголовый чуть ниже главного героя: 37 пикселей против 39, палитра оригинала."""
    rows = NESS.split()
    assert len({len(row) for row in rows}) == 1, "ряды разной ширины"
    img = Image.new("RGBA", (len(rows[0]), len(rows)))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c != ".":
                img.putpixel((x, y), (*NESS_COLORS[c], 255))
    img.save("resources/persons/alien_ness/ness_small.png")


def draw_ship():
    """Корабль на поляне: тот же объёмный рендер, что и в прологе, без нарисованных ореолов."""
    image = render(yaw=35, pitch=10, length=170, halo=False)[0]
    image.crop(image.getbbox()).save("resources/pixel/spaceship.png")


if __name__ == "__main__":
    draw_ness()
    draw_ship()
    redraw("background/gorod", "gorod", 8, colors=64, exact=True)
    redraw("buildings/shop", "shop", 8)
    redraw("UI/arrow/arrow_mini", "arrow", 5)
