"""Команда в людской одежде: те же кадры, что в скафандрах, но переодетые (куртка героя и
комбинезон Несса — в цветах рисунков автора). Всё в resources/persons/disguise/.

Запуск из корня проекта: .venv/bin/python -m scripts.make_disguise_art
"""
import os

from PIL import Image, ImageDraw

from scripts.make_crew_art import moves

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
ARMOR = (28, 30, 40), (82, 90, 122)        # пластины Урка: под курткой их не видно
ARMOR_LINE = (4, 4, 18)                    # и их контур (кроме края самой фигуры)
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
            elif a and ((r, g, b) in ARMOR or (r, g, b) == ARMOR_LINE and all(
                    image.getpixel(p)[3] for p in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))):
                px[x, y] = (*(top_color if y < belt else leg_color), 255)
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
        if key == "idle":
            for move, frame in moves(name, image, 6 if name == "sor" else 0).items():
                frame.save(f"{OUT}{name}_fidget_{move}.png")


def head_at(image):
    """(середина головы, макушка): по ним капюшон едет вместе с головой."""
    top = image.getbbox()[1]
    xs = [x for x in range(image.width) if image.getpixel((x, top + 8))[3]]
    return (min(xs) + max(xs)) // 2, top


def drawn(name, base):
    """Капюшон автора: то, что нарисовано в hand/{name}.png поверх кадра base. None, если пусто."""
    path = f"{OUT}hand/{name}.png"
    if not os.path.exists(path):
        return None
    art = Image.open(path).convert("RGBA")
    layer = Image.new("RGBA", art.size)
    layer.putdata([a if a != b and a[3] else (0, 0, 0, 0) for a, b in zip(art.getdata(), base.getdata())])
    return (layer, head_at(base)) if layer.getbbox() else None


def put(image, art, mirror=False):
    """Переносит нарисованный капюшон на другой кадр."""
    layer, (x0, y0) = art
    if mirror:
        layer, x0 = layer.transpose(Image.FLIP_LEFT_RIGHT), layer.width - 1 - x0
    x, y = head_at(image)
    moved = Image.new("RGBA", image.size)
    moved.paste(layer, (x - x0, y - y0))
    out = image.copy()
    out.alpha_composite(moved)
    return out


RAISE = (1.5, 0.4), (1.45, 0.75), (1.3, 1.2)  # натягивание: (во сколько раз шире, выше) нарисованного


def raising(stand, art, wide, tall):
    """Капюшон поднимают из-за спины: он за головой и шире неё, потом садится на макушку."""
    layer = art[0]
    left, top, right, bottom = layer.getbbox()
    cloth = layer.crop((left, top, right, bottom))
    cloth.putdata([p if p[1] <= max(p[0], p[2]) + 20 else (0, 0, 0, 0) for p in cloth.getdata()])  # без пикселей лица
    width, height = round((right - left) * wide), round((bottom - top) * tall)
    out = Image.new("RGBA", stand.size)
    out.paste(cloth.resize((width, height), Image.NEAREST), ((left + right - width) // 2, bottom - height))
    head = stand.crop((0, 0, stand.width, stand.getbbox()[1] + 17))
    out.alpha_composite(head)                                   # голова перед капюшоном
    under = stand.copy()
    under.paste((0, 0, 0, 0), (0, 0, stand.width, head.height))
    out.alpha_composite(under)                                  # и куртка тоже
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
    bases = {"right": jacket(load(f"{suit}run1.png")), "left": jacket(load(f"{suit}left1.png"))}
    for n in range(1, 19):
        for way, name in (("right", f"run{n}"), ("left", f"left{n}")):
            image = jacket(load(f"{suit}{name}.png"))
            image.save(f"{OUT}hero_{way}{n - 1}.png")
            own, mirror = drawn(f"hood_{way}", bases[way]), False
            if not own and way == "left":
                own, mirror = drawn("hood_right", bases["right"]), True
            put(image, own, mirror).save(f"{OUT}hero_hood{way}{n - 1}.png")
    front = drawn("hood_front", stand)
    for step, (wide, tall) in enumerate(RAISE):
        raising(stand, front, wide, tall).save(f"{OUT}hero_hood{step}.png")
    put(stand, front).save(f"{OUT}hero_hood3.png")


def urk_hood():
    """Капюшон Урка: тот же, что нарисовал автор герою, перекрашенный под его куртку."""
    color, fold = WEAR["urk"][:2]
    paint = {RED: color, RED_DARK: fold, (255, 254, 188): (150, 174, 196), (255, 242, 188): (116, 142, 170)}

    def recolor(art):
        layer = art[0].copy()
        layer.putdata([(*paint.get(p[:3], p[:3]), p[3]) if p[3] and p[1] <= p[0] + 40 or p[:3] in paint
                       else (0, 0, 0, 0) for p in layer.getdata()])
        return layer, art[1]

    front = recolor(drawn("hood_front", jacket(load("steady_alien_spacesuit_right-export.png"))))
    side = recolor(drawn("hood_right", jacket(load("alien_in_spacesuit/light/run1.png"))))

    def frame(name):
        return Image.open(f"{OUT}urk_{name}.png").convert("RGBA")

    stand = frame("idle")
    for name in ("idle", "fidget_left"):
        put(frame(name), front).save(f"{OUT}urk_hood_{name}.png")
    put(frame("q_left"), side, True).save(f"{OUT}urk_hood_q_left.png")
    for n in range(18):
        for way in ("right", "left"):
            put(frame(f"walk_{way}{n}"), side, way == "left").save(f"{OUT}urk_hood_walk_{way}{n}.png")
    for step, (wide, tall) in enumerate(RAISE):
        raising(stand, front, wide, tall).save(f"{OUT}urk_hood{step}.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    hero()
    for name in WEAR:
        crew(name)
    urk_hood()


if __name__ == "__main__":
    main()
