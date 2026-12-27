"""Вся Кола одной картинкой (без ночи и света): docs/city_map.png. 1 пиксель = пиксель холста.

Запуск из корня проекта: .venv/bin/python -m scripts.render_city_map
"""
from PIL import Image, ImageDraw, ImageFont

from src.city import BUILDINGS, CHILD, LAMPS, OX, OY, Town, open_depth
from src.forest import Forest, clear_depth
from src.pixel import WORLD_SCALE

LEFT, BOTTOM, RIGHT, TOP = OX - 4700, OY - 2500, OX + 5300, OY + 3000
OUT = "docs/city_map.png"


def main():
    size = (RIGHT - LEFT) // WORLD_SCALE, (TOP - BOTTOM) // WORLD_SCALE
    image = Image.new("RGBA", size, (206, 214, 236, 255))
    town = Town()
    town.child.visible = True
    forest = Forest([], depth=lambda x, y: max(clear_depth(x, y), open_depth(x, y)),
                    more=[(LEFT, BOTTOM, RIGHT, TOP)], alone=0)

    def paste(sprite):
        part = sprite.texture.image.convert("RGBA")
        x = round((sprite.center_x - LEFT) / WORLD_SCALE - part.width / 2)
        y = round((TOP - sprite.center_y) / WORLD_SCALE - part.height / 2)
        if -part.width < x < size[0] and -part.height < y < size[1]:
            image.paste(part, (x, y), part)

    for sprite in town.ground:
        paste(sprite)
    things = [*town.props, *forest.visible(LEFT, BOTTOM, RIGHT, TOP)]
    for sprite in sorted(things, key=lambda s: -s.bottom):
        paste(sprite)

    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("resources/fonts/Tiny5-Regular.ttf", 32)
    names = {"house": "дом", "block": "трёхэтажка", "shop": "магазин", "grocery": "продукты", "school": "школа"}
    marks = [(x, y, names[name.split("_")[0]]) for name, x, y in BUILDINGS]
    marks += [(*LAMPS[0], "1. фонарь"), (*CHILD, "2. ребёнок"), (OX - 120, OY + 620, "площадка"), (OX - 80, OY + 80, "площадь"), (OX - 4300, OY - 1090, "из леса →")]
    for x, y, text in marks:
        draw.text(((x - LEFT) / WORLD_SCALE, (TOP - y) / WORLD_SCALE + 4), text, font=font, anchor="ma",
                  fill=(20, 24, 48), stroke_width=3, stroke_fill=(255, 255, 255))
    image.convert("RGB").save(OUT)
    print(OUT, image.size)


if __name__ == "__main__":
    main()
