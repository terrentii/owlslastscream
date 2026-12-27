"""Команда в людской одежде: те же кадры, что в скафандрах, но переодетые (куртка героя и
комбинезон Несса — в цветах рисунков автора). Всё в resources/persons/disguise/.

Запуск из корня проекта: .venv/bin/python -m scripts.make_disguise_art
"""
import os

from PIL import Image, ImageDraw

PERSONS = "resources/persons/"
OUT = PERSONS + "disguise/"
INK = (8, 6, 16, 255)
SUIT = (223, 227, 255), (122, 126, 152), (168, 174, 204), (196, 200, 224), (205, 208, 228), (228, 232, 255)
# (куртка, складки, штаны, складки штанов)
WEAR = {
    "urk": ((62, 84, 112), (42, 58, 82), (44, 40, 48), (28, 26, 34)),       # синяя куртка
    "sor": ((88, 90, 104), (60, 62, 76), (54, 56, 68), (38, 40, 50)),       # тёмная одежда, как у автора
    "ness": ((68, 108, 160), (46, 78, 122), (68, 108, 160), (46, 78, 122)), # детский комбинезон
}
RED, RED_DARK = (40, 4, 4), (26, 2, 2)     # куртка героя, цвета с рисунка автора
KNIT, KNIT_STRIPE = (138, 52, 56), (206, 182, 128)
KNIT_LIGHT, KNIT_DARK = (168, 74, 72), (96, 34, 44)
LAMPS = (255, 0, 0), (251, 255, 0), (240, 255, 53), (255, 239, 25)  # огоньки скафандра под одеждой не видны


def load(path):
    image = Image.open(PERSONS + path).convert("RGBA")
    image.putdata([p if p[3] >= 200 else (0, 0, 0, 0) for p in image.getdata()])
    return image


def dress(image, name, neck):
    """Скафандр ниже шеи становится одеждой: верх — куртка, низ — штаны."""
    top_color, top_fold, leg_color, leg_fold = WEAR[name]
    out = image.copy()
    px = out.load()
    left, top, right, bottom = out.getbbox()
    belt = top + neck + round((bottom - top - neck) * 0.62)
    for y in range(top + neck - 2, bottom):
        for x in range(left, right):
            r, g, b, a = px[x, y]
            if a and (r, g, b) in LAMPS:
                px[x, y] = (*top_fold, 255)
            elif a and (r, g, b) in SUIT:
                light = (r, g, b) in (SUIT[0], SUIT[5])
                color = (top_color if light else top_fold) if y < belt else (leg_color if light else leg_fold)
                px[x, y] = (*color, 255)
    if name == "ness":  # серая молния, как на рисунке
        middle = (left + right) // 2
        for y in range(top + neck + 1, bottom - 5):
            if px[middle, y][3] and sum(px[middle, y][:3]) > 60:
                px[middle, y] = (122, 126, 130, 255)
    return out


# вязаная шапка по пикселям: помпон, купол и отворот в рубчик; глаза начинаются сразу под ней
BEANIE = ("....###....",
          "...#ooo#...",
          "..##ooo##..",
          ".#kkkkkkk#.",
          "#kklkkkkkk#",
          "#klkkkkkkk#",
          "###########",
          "#rsrsrsrsr#",
          "###########")


def sor_extras(image):
    """Сору вязаная шапка и полосатый шарф."""
    out = image.copy()
    draw = ImageDraw.Draw(out)
    left, top, right, _ = out.getbbox()
    px = out.load()
    head = [x for x in range(left, right) if px[x, top + 4][3]]
    a, b = min(head), max(head)
    hat = Image.new("RGBA", (len(BEANIE[0]), len(BEANIE)))
    colors = {"#": INK, "k": (*KNIT, 255), "l": (*KNIT_LIGHT, 255), "o": (*KNIT_STRIPE, 255),
              "r": (*KNIT, 255), "s": (*KNIT_DARK, 255)}
    hat.putdata([colors.get(c, (0, 0, 0, 0)) for row in BEANIE for c in row])
    hat = hat.resize((b - a + 1, hat.height), Image.NEAREST)
    out.alpha_composite(hat, (a, top - 6))
    neck = [x for x in range(left, right) if px[x, top + 15][3]]
    if neck:
        a, b = min(neck), max(neck)
        draw.rectangle([a - 1, top + 14, b + 1, top + 17], fill=(*KNIT, 255), outline=INK)
        draw.line([(a, top + 15), (b, top + 16)], fill=(*KNIT_STRIPE, 255))
        draw.rectangle([a, top + 18, a + 3, top + 23], fill=(*KNIT, 255), outline=INK)
    canvas = Image.new("RGBA", image.size)
    canvas.paste(out, (0, 0))
    return canvas


def crew(name):
    front = {"urk": "alien_urk/small/suit_idle0", "sor": "alien_sor/sor_light", "ness": "alien_ness/ness_small"}
    frames = {"idle": front[name]}
    frames.update({view: f"turn/{name}_{view}" for view in ("q_right", "right", "back", "left", "q_left")})
    count = 18 if name == "urk" else 8
    frames.update({f"walk_{way}{n}": f"walk/{name}_{way}{n}" for way in ("right", "left") for n in range(count)})
    neck = 19 if name == "ness" else 16
    for key, path in frames.items():
        image = load(f"{path}.png")
        image = dress(image, name, neck)
        if name == "sor":  # шапке нужен запас сверху
            roomy = Image.new("RGBA", (image.width, image.height + 6))
            roomy.paste(image, (0, 6))
            image = sor_extras(roomy)
        image.save(f"{OUT}{name}_{key}.png")


HOOD, HOOD_DARK, HOOD_LIGHT = (74, 14, 14, 255), (48, 6, 8, 255), (104, 26, 22, 255)
FUR, FUR_DARK = (206, 190, 158, 255), (136, 116, 96, 255)    # меховая опушка: по ней капюшон и читается
# точки (вбок от середины головы, вниз от макушки): контур, проём для лица и складка
FRONT = dict(
    shape=[(0, -6), (4, -5), (8, -2), (10, 3), (10, 11), (9, 16), (12, 20), (6, 22), (-6, 22), (-12, 20),
           (-9, 16), (-10, 11), (-10, 3), (-8, -2), (-4, -5)],
    face=[(-3, 1), (3, 1), (6, 4), (6, 11), (4, 15), (1, 17), (-1, 17), (-4, 15), (-6, 11), (-6, 4)],
    fold=[(0, -5), (0, -1)])
SIDE = dict(  # смотрит вправо: острый верх свисает назад, козырёк выступает вперёд
    shape=[(8, -2), (5, -5), (-1, -6), (-7, -4), (-10, 0), (-14, 7), (-10, 8), (-10, 14), (-12, 20),
           (-4, 22), (5, 21), (7, 17), (4, 14), (9, 1)],
    face=[(8, -1), (2, 1), (-1, 5), (-1, 10), (1, 14), (5, 17), (12, 17), (12, -1)],
    fold=[(-13, 7), (-7, 2), (-5, -3)])


def hood(image, raised, side=0):
    """Капюшон на герое: raised 0..1 — насколько поднят; side: 0 лицом, 1 вправо, -1 влево."""
    if raised <= 0:
        return image
    _, top, _, _ = image.getbbox()
    px = image.load()
    head = [x for x in range(image.width) if px[x, top + 8][3]]
    middle, low = (min(head) + max(head)) / 2, top + 20
    way = -1 if side < 0 else 1
    plan = SIDE if side else FRONT

    def at(points):  # поднимаясь, капюшон растёт от воротника вверх
        return [(round(middle + way * x), round(low + (top + y - low) * raised)) for x, y in points]

    size = image.size
    shape, face = Image.new("L", size), Image.new("L", size)
    ImageDraw.Draw(shape).polygon(at(plan["shape"]), fill=255)
    ImageDraw.Draw(face).polygon(at(plan["face"]), fill=255)
    cover = Image.new("RGBA", size)
    draw = ImageDraw.Draw(cover)
    draw.polygon(at(plan["shape"]), fill=HOOD, outline=INK)
    draw.line(at(plan["fold"]), fill=HOOD_DARK, width=1)
    if side:
        draw.line(at([(-6, -3), (-1, -4), (4, -3)]), fill=HOOD_LIGHT)
        draw.line(at([(-9, 15), (-2, 18), (4, 19)]), fill=HOOD_DARK)
    else:
        draw.line(at([(-7, -1), (-4, -4), (-1, -4)]), fill=HOOD_LIGHT)
        draw.line(at([(-9, 17), (-4, 20), (4, 20), (9, 17)]), fill=HOOD_DARK)
    pix, inside, hooded = cover.load(), face.load(), shape.load()
    width, height = size
    near = lambda x, y, r: any(0 <= x + i < width and 0 <= y + j < height and inside[x + i, y + j]
                               for i in range(-r, r + 1) for j in range(-r, r + 1) if abs(i) + abs(j) <= r)
    for y in range(height):
        for x in range(width):
            if inside[x, y]:
                pix[x, y] = (0, 0, 0, 0)
            elif hooded[x, y] and near(x, y, 2):  # опушка вокруг проёма, клочками
                pix[x, y] = FUR if near(x, y, 1) and (x * 3 + y * 5) % 7 else FUR_DARK
    out = image.copy()
    spots = out.load()
    for y in range(height):  # в проёме, где нет головы, темно
        for x in range(width):
            if inside[x, y] and hooded[x, y] and not spots[x, y][3]:
                spots[x, y] = (20, 4, 8, 255)
    out.alpha_composite(cover)
    brow = round(low + (top + 3 - low) * raised)
    for y in range(max(0, brow - 2), brow + 2):  # тень от козырька на лице
        for x in range(width):
            if inside[x, y] and out.getpixel((x, y))[3]:
                r, g, b_, alpha = out.getpixel((x, y))
                out.putpixel((x, y), (r * 6 // 10, g * 6 // 10, b_ * 6 // 10, alpha))
    if raised < 0.8:  # пока капюшон только поднимают, он за головой
        head_only = image.crop((0, 0, width, top + 17))
        out.alpha_composite(head_only)
    return out


COLLAR = (255, 254, 188, 255)   # воротничок с рисунка автора
TROUSERS = (16, 12, 16, 255), (8, 6, 10, 255)


def jacket(image):
    """Герой в куртке: кадр в скафандре, переодетый. Движения те же, что и были."""
    out = image.copy()
    px = out.load()
    left, top, right, bottom = out.getbbox()
    neck = top + 17
    belt = neck + round((bottom - neck) * 0.68)
    for y in range(neck - 2, bottom):
        for x in range(left, right):
            r, g, b, a = px[x, y]
            if not a:
                continue
            if (r, g, b) in LAMPS:
                px[x, y] = (*RED_DARK, 255)
            elif (r, g, b) in SUIT:
                light = (r, g, b) in (SUIT[0], SUIT[5])
                if neck + 1 <= y <= neck + 3:
                    px[x, y] = COLLAR
                elif y < belt:
                    px[x, y] = (*(RED if light else RED_DARK), 255)
                else:
                    px[x, y] = TROUSERS[0 if light else 1]
    return out


def hero():
    suit = "alien_in_spacesuit/light/"
    stand = jacket(load("steady_alien_spacesuit_right-export.png"))
    stand.save(f"{OUT}hero_idle.png")
    for n in range(1, 19):
        for way, name, side in (("right", f"run{n}", 1), ("left", f"left{n}", -1)):
            image = jacket(load(f"{suit}{name}.png"))
            image.save(f"{OUT}hero_{way}{n - 1}.png")
            hood(image, 1.0, side).save(f"{OUT}hero_hood{way}{n - 1}.png")
    for step, raised in enumerate((0.4, 0.65, 0.85, 1.0)):
        hood(stand, raised).save(f"{OUT}hero_hood{step}.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    hero()
    for name in WEAR:
        crew(name)


if __name__ == "__main__":
    main()
