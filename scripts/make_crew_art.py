"""Спрайты экипажа: светлые скафандры и четвёртый пришелец (Урк, охрана).

Запуск из корня проекта: .venv/bin/python -m scripts.make_crew_art
"""
import math
import os

from PIL import Image, ImageDraw

from src.registry import ALIEN_IDLE_RIGHT_PATH

PERSONS = "resources/persons/"
LAMP_HERO = (255, 239, 25)
# тёмный скафандр -> светлый, цвета взяты из пары вариантов самой команды
LIGHT = {(79, 81, 96): (223, 227, 255), (44, 46, 60): (122, 126, 152),
         (11, 61, 0): (20, 107, 0), (17, 89, 1): (20, 107, 0), (8, 39, 5): (9, 47, 0),
         (50, 60, 57): (78, 100, 82)}


def lighten(source, target):
    """Светлый вариант; нарисованные в картинке свечения убираются (свет считает игра)."""
    img = Image.open(PERSONS + source).convert("RGBA")
    img.putdata([(0, 0, 0, 0) if a < 200 else (*LIGHT.get((r, g, b), (r, g, b)), 255)
                 for r, g, b, a in img.getdata()])
    img.save(PERSONS + target)


# Урк: стойка нарисована автором (alien_urk/hand/suit_idle0.png, её генератор только читает).
# Ходьба собирается из бега героя: та же фигура, сверху авторская голова, глаз и лампочка.
HAND = "alien_urk/hand/suit_idle0.png"
HERO_GREEN, HERO_SHADE = (20, 107, 0), (9, 47, 0)
SKIN, SHADE, PLATE, GLINT = (72, 115, 55), (46, 74, 36), (28, 30, 40), (82, 90, 122)
LAMP = (240, 255, 53)  # по этому цвету игра вешает на лампочку настоящий свет (src/light.py)
SUITS = {"suit": ((223, 227, 255), (122, 126, 152)),     # светлый скафандр
         "dark": ((79, 81, 96), (44, 46, 60)),           # тёмный скафандр
         "casual": ((74, 52, 40), (46, 32, 26))}         # без скафандра, с патронташем
HEAD_ROWS = 15


def load(path):
    img = Image.open(PERSONS + path).convert("RGBA")
    img.putdata([(r, g, b, 255) if a >= 200 else (0, 0, 0, 0) for r, g, b, a in img.getdata()])
    return img


def head_of(img):
    """Голова: (точки силуэта, глаза как тёмные точки внутри него, середина по x)."""
    top, px = img.getbbox()[1], img.load()
    mask = {(x, y - top) for y in range(top, top + HEAD_ROWS) for x in range(img.width) if px[x, y][3]}
    inner = {(x, y) for x, y in mask
             if all(p in mask for p in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))}
    eyes = {(x, y) for x, y in inner if sum(px[x, y + top][:3]) < 40 and 3 <= y <= 11}
    xs = [x for x, y in mask if 2 <= y <= 12]
    return mask, eyes, (min(xs) + max(xs)) / 2


def urk_run(number, hand):
    img = load(f"alien_in_spacesuit/light/run{number}.png")
    top, px = img.getbbox()[1], img.load()
    _, run_eyes, run_middle = head_of(img)
    mask, eyes, middle = head_of(hand)
    colors = {HERO_GREEN: SKIN, HERO_SHADE: SHADE, LAMP_HERO: (223, 227, 255)}
    for y in range(img.height):
        for x in range(img.width):
            if px[x, y][3]:
                px[x, y] = (*colors.get(px[x, y][:3], px[x, y][:3]), 255)
    body_left = min(x for x in range(img.width) for y in range(top, top + HEAD_ROWS) if px[x, y][3])
    for y in range(top, top + HEAD_ROWS):
        for x in range(img.width):
            px[x, y] = (0, 0, 0, 0)
    shift = round(run_middle - middle)
    for x, y in mask:  # авторский силуэт: контур, кожа, тень слева
        edge = any(p not in mask for p in ((x - 1, y), (x + 1, y), (x, y - 1))) or (
            (x, y + 1) not in mask and y < HEAD_ROWS - 1)
        shade = (x - 2, y) not in mask
        px[x + shift, y + top] = (*((0, 0, 0) if edge else SHADE if shade else SKIN), 255)
    # в профиль виден один глаз: авторский левый, на месте глаза бегущего
    eye = [(x, y) for x, y in eyes if x < middle]
    cx, cy = (sum(v) / len(eye) for v in zip(*eye))
    tx, ty = (sum(v) / len(run_eyes) for v in zip(*run_eyes))
    for x, y in eye:
        px[round(x - cx + tx), round(y - cy + ty) + top] = (0, 0, 0, 255)

    def plate(stamp, column, row):
        """Чёрная пластина поверх костюма; за край фигуры не выходит."""
        for dy, line in enumerate(stamp.split()):
            for dx, char in enumerate(line):
                point = body_left + column + dx, top + row + dy
                if char != "." and px[point][3]:
                    px[point] = (*{"K": (4, 4, 18), "P": PLATE, "q": GLINT}[char], 255)

    plate(".KKK. KqqPK KPPPK .KKK.", -1, 20)    # наплечник
    plate("KKKKKK KqPPPK KPPPPK .KPPK. ..KK..", 3, 24)  # нагрудный щит
    plate("qP PP", 1, 35)                       # наколенники
    plate("qP PP", 8, 35)
    return img


def dress(img, suit):
    """Перекрашивает скафандр; гражданскому добавляет патронташ."""
    light, dim = SUITS[suit]
    out = img.copy()
    colors = {SUITS["suit"][0]: light, SUITS["suit"][1]: dim}
    out.putdata([(*colors.get((r, g, b), (r, g, b)), a) if a else (0, 0, 0, 0)
                 for r, g, b, a in img.getdata()])
    if suit == "casual":  # патронташ наискось
        px, (left, top) = out.load(), out.getbbox()[:2]
        for step in range(11):
            x, y = left + 10 - step, top + 19 + step
            for dx in (0, 1):
                if px[x + dx, y][3] and px[x + dx, y][:3] not in ((0, 0, 0), (8, 7, 27), LAMP):
                    px[x + dx, y] = (126, 82, 46, 255) if (step + dx) % 3 else (60, 38, 24, 255)
    return out


def breathe(img):
    """Второй кадр стойки: голова на пиксель ниже."""
    neck = img.getbbox()[1] + 17
    out = img.copy()
    out.paste((0, 0, 0, 0), (0, 0, img.width, neck))
    out.alpha_composite(img.crop((0, 0, img.width, neck)), (0, 1))
    return out


def urk():
    os.makedirs(PERSONS + "alien_urk/small", exist_ok=True)
    hand = load(HAND)
    frames = {"idle0": hand, "idle1": breathe(hand)}
    frames.update({f"run{n}": urk_run(n, hand) for n in range(1, 19)})
    frames.update({f"left{n}": face_left(frames[f"run{n}"], LAMP) for n in range(1, 19)})
    for suit in SUITS:
        for name, frame in frames.items():
            dress(frame, suit).save(f"{PERSONS}alien_urk/small/{suit}_{name}.png")


def add_lamp(img, color, spot=None):
    """Лампочка на плече, там же, где у стойки героя."""
    px, (_, top, right, _) = img.load(), img.getbbox()
    spot = spot or (right - 3, top + 25)
    light = [(x, y) for y in range(top + 20, top + 30) for x in range(img.width)
             if px[x, y][3] and sum(px[x, y][:3]) > 300]  # на светлую ткань, не на контур и не на щит
    px[min(light, key=lambda p: (p[0] - spot[0]) ** 2 + (p[1] - spot[1]) ** 2)] = (*color, 255)


def face_left(img, color):
    """Отражённый кадр с лампочкой на левой руке: идущему влево она видна."""
    out = img.copy()
    add_lamp(out, color)
    return out.transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def idle_left():
    """Стойка героя «смотрит влево»: тело отражено, а лампочка остаётся на той же руке."""
    img = load("steady_alien_spacesuit_right-export.png")
    px = img.load()
    spot = next((x, y) for y in range(img.height) for x in range(img.width) if px[x, y][:3] == LAMP_HERO)
    out = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    mirrored = out.load()
    mirrored[img.width - 1 - spot[0], spot[1]] = (223, 227, 255, 255)
    add_lamp(out, LAMP_HERO, spot)
    out.save(PERSONS + "alien_in_spacesuit/light/idle_left.png")


def shifted(img, box, rows):
    """Копия, где части строк внутри box сдвинуты вбок: rows(y) -> на сколько пикселей."""
    out = img.copy()
    left, top, right, bottom = box
    out.paste((0, 0, 0, 0), box)
    for y in range(top, bottom):
        line = img.crop((left, y, right, y + 1))
        out.alpha_composite(line, (left + rows(y), y))
    return out


def crouch(img, depth):
    """Лёгкий присед: всё выше колен чуть опускается."""
    knee = img.height - 6
    out = img.copy()
    out.paste((0, 0, 0, 0), (0, 0, img.width, knee + depth))
    out.alpha_composite(img.crop((0, 0, img.width, knee)), (0, depth))
    return out


def moves(name, stand, pad=0):
    """Кадры редких движений из стойки: {ключ из `src/idle.py`: картинка}. pad — запас сверху (шапка Сора)."""
    if name == "urk":       # качает головой, плечи на месте
        top = stand.getbbox()[1]
        return {key: shifted(stand, (1, top, stand.width - 1, top + HEAD_ROWS), lambda y: dx)
                for key, dx in (("left", -1), ("right", 1))}
    if name == "sor":       # одна нога от колена, чем ниже, тем дальше
        return {key: shifted(stand, (24, 40 + pad, 30, 48 + pad),
                             lambda y: round(swing * min(1.0, (y - pad - 39) / 5)))
                for key, swing in (("1", 1), ("2", 2))}
    return {"1": crouch(stand, 1)}


def idle():
    os.makedirs(PERSONS + "idle", exist_ok=True)
    for name, stand in (("urk", "alien_urk/small/suit_idle0"), ("sor", "alien_sor/sor_light"),
                        ("ness", "alien_ness/ness_small")):
        for key, frame in moves(name, load(f"{stand}.png")).items():
            frame.save(f"{PERSONS}idle/{name}_{key}.png")


# ---------- повороты к собеседнику ----------
INK = (8, 7, 27, 255)
# кто: (картинка спереди, цвет лампы, окно лица (слева, сверху, справа, снизу) от края фигуры,
#       ось тела по x, строк в портрете, ранец на спине (ширина, высота, верх, цвет))
TURNS = {
    "sor": ("alien_sor/sor_light.png", (255, 0, 0), (6, 4, 14, 11), 23.5, 16, (7, 10, 21, (196, 200, 224))),
    "ness": ("alien_ness/ness_small.png", (251, 255, 0), (7, 7, 22, 15), 13.5, 19, (10, 9, 21, (196, 200, 224))),
    "urk": ("alien_urk/small/suit_idle0.png", LAMP, (3, 6, 15, 13), 24.5, 17, (10, 10, 30, PLATE)),
}
# профили (смотрят вправо) нарисованы по пикселям
SOR_COLORS = {"K": (0, 0, 0), "w": (20, 107, 0), "j": (78, 100, 82), "g": (45, 67, 40),
              "G": (223, 227, 255), "c": (122, 126, 152), "d": (17, 17, 17)}
SOR_SIDE = """
.....KKKKKK.....
....KwwwwwwK....
....KwwwwwwwK...
...KwwwwwwwwK...
...KwwwwwKKwK...
...KwwwwwKKwK...
...KwwwwwKKwK...
...KwwwwwKKwK...
...KwwwwwKKwK...
...KwwwwwwKwwK..
....KwwwwwwwK...
....KwwwwwwK....
.....KwwwwK.....
....KKwwwwKK....
...KjjKKKKjjK...
...KjjKggKjjK...
....KKKKKKKK....
......KGGK......
......KGGK......
......KGGK......
.....KKGGKK.....
....KcGGGGGK....
....KcGGGGGGK...
....KcGKKKGGK...
....KcKGGGKGK...
....KcKGGGKGK...
....KcKGGGKK....
....KcKcGGKK....
.....KKcGGKK....
.....KKGGGKK....
.....KcKGGGK....
.....KcKGGGK....
.....KcKGGGK....
.....KcGKGGGK...
.....KcGKGGGK...
....KddddKGGK...
....KddddKKKKK..
....KGGGKwwwwK..
....KcGGKwwwwK..
....KcGGKwKwKwK.
....KcGGKwKwKwK.
....KcGGKwKwKwK.
....KcGKKwKwKwK.
....KcGKKwKwKwK.
....KcGK.KKKKKK.
....KcGK.KcGK...
....KcGK.KcGK...
....KcGK..KcGK..
....ddddd.ddddd.
"""
NESS_SIDE_COLORS = {"K": (0, 0, 0), "d": (31, 31, 31), "e": (50, 79, 40), "f": (223, 227, 255),
                    "h": (122, 126, 152), "n": (18, 18, 18)}
NESS_SIDE = """
...KddKeeeeKdK..
....KKKKKKKKK...
....KffhffhfK...
...KfffffffffK..
...KhffKKKfffK..
...KhfKfffKffK..
...KhfKfffKffK..
...KhfKfffKffK..
...KhfKfffKffK..
...KhfKfffKffK..
...KhffKKKfffK..
...KKKKKKKKKKK..
....KKKKKKKKK...
....KhffffffK...
....KhffffhfK...
....KhffKfffK...
....KhffKfffK...
....KhfK.KfffK..
....KKKK.KKKKK..
....KnnK.KnnnnK.
....KKKK.KKKKKK.
"""


def paint(rows, colors):
    lines = rows.split()
    img = Image.new("RGBA", (max(map(len, lines)), len(lines)))
    px = img.load()
    for y, line in enumerate(lines):
        for x, char in enumerate(line):
            if char != ".":
                px[x, y] = (*colors[char], 255)
    return img


def find_lamp(img, color):
    px = img.load()
    return next((x, y) for y in range(img.height) for x in range(img.width) if px[x, y][:3] == color)


def without_lamp(img, color):
    out = img.copy()
    out.putpixel(find_lamp(img, color), (223, 227, 255, 255))
    return out


def take_eyes(img, window):
    """Стирает глаза в окне лица и возвращает их: (левый, правый) — списки точек."""
    left, top = img.getbbox()[:2]
    px = img.load()
    box = [(x, y) for y in range(top + window[1], top + window[3]) for x in range(left + window[0], left + window[2])]
    dark = [p for p in box if px[p][3] and sum(px[p][:3]) < 40]
    colors = [px[p] for p in box if px[p][3] and px[p][1] > px[p][0] + 15]
    skin = max(set(colors), key=colors.count)
    for p in dark:
        px[p] = skin
    middle = left + (window[0] + window[2]) / 2
    return [p for p in dark if p[0] < middle], [p for p in dark if p[0] >= middle]


def put(img, points, dx):
    px = img.load()
    for x, y in points:
        if px[x + dx, y][3] and sum(px[x + dx, y][:3]) > 40:  # не на контур
            px[x + dx, y] = (0, 0, 0, 255)


def mirror(img, axis):
    """Отражает вокруг оси тела, а не середины картинки: фигура не отъезжает вбок."""
    out = Image.new("RGBA", img.size)
    out.paste(img.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (round(2 * axis - (img.width - 1)), 0))
    return out


def at_axis(sprite, size, axis):
    """Ставит профиль на холст: ногами на землю, серединой на ось."""
    out = Image.new("RGBA", size)
    out.alpha_composite(sprite, (round(axis - 7.5), size[1] - sprite.height))
    return out


URK_COLORS = {"K": (8, 7, 27), "w": (72, 115, 55), "g": (46, 74, 36), "c": (223, 227, 255),
              "b": (122, 126, 152), "d": (28, 30, 40), "f": (82, 90, 122)}
URK_SIDE = """
....KKKKKKK.....
..KKwwwwwwwKK...
.KgwwwwwwwwwwK..
KgwwwwwwwwwwwwK.
KgwwwwwwwwwwwwK.
KgwwwwwwwwwwwwK.
KgwwwwwKKwwwwwK.
KgwwwwwKKKKwwwK.
KgwwwwwKKKKKwwK.
KgwwwwwwKKKKKwK.
KgwwwwwwwKKKKwK.
KgwwwwwwwwKKwwK.
.KgwwwwwwwwwwwK.
.KgwwwwwwwwwwK..
..KggwwwwwwwK...
...KKgwwwwwKK...
.....KggwwKK....
.....KKwwwKK....
...KKKKKKKKKKK..
...KcccccccccK..
...KcccccccccK..
...KcKKKKccKddK.
...KKccccKcKddK.
...KKccccKcKddK.
...KKccccKcKfdK.
...KKccccKcKddK.
...KcKcccKcKddK.
...KcKcccKccKKK.
...KbcKcccKccK..
...KbcKKKKKccK..
...KKKKwwwKKKK..
...KbcKwwwKccK..
...KbcKKKKKccK..
....KbccccccK...
....KbccKcccK...
....KbcK.KccK...
....KbcK.KccK...
....KbcK.KccK...
....KbbK.KbbbK..
....KKKK.KKKKK..
"""


def ness_head(size, pose, antenna):
    """Голова Несса вполоборота и в профиль (смотрит вправо): голая голова и наушники —
    тонкая дуга поверх макушки и чашки, уезжающие вслед за головой.

    antenna=False — антенна на дальней чашке и лишь выглядывает из-за головы.
    """
    ink, white, grey = (0, 0, 0, 255), (228, 232, 255, 255), (122, 126, 152, 255)
    skin, light, dark = (92, 148, 73, 255), (107, 174, 83, 255), (52, 91, 40, 255)
    side = pose == "side"
    img = Image.new("RGBA", size)
    draw = ImageDraw.Draw(img)

    def mast(foot, tip):
        draw.line([foot, tip], fill=ink, width=2)
        draw.rectangle([tip[0] - 2, tip[1] - 2, tip[0] + 1, tip[1] + 1], fill=(172, 50, 50, 255), outline=ink)

    def cup(box):
        draw.ellipse(box, fill=white, outline=ink)
        if box[2] - box[0] > 4:
            draw.ellipse([box[0] + 2, box[1] + 2, box[2] - 2, box[3] - 2], fill=grey)

    if not antenna:
        mast((14, 7) if side else (22, 9), (19, 2) if side else (24, 2))
    if not side:
        cup((20, 7, 24, 14))  # дальняя чашка выглядывает из-за щеки
    head = [4, 4, 22, 17] if side else [5, 4, 22, 17]
    draw.ellipse(head, fill=skin, outline=ink)
    draw.arc([head[0] + 2, head[1] + 1, head[2] - 2, head[3] - 2], 250, 340, fill=light, width=2)
    draw.arc([head[0] + 1, head[1], head[2] - 1, head[3] - 1], 50, 130, fill=dark, width=2)
    if side:
        draw.polygon([(16, 8), (18, 8), (21, 11), (21, 13), (19, 14), (16, 11)], fill=ink)
        band = [(10, 9), (10, 5), (12, 3), (14, 3)]
        ear = (6, 7, 13, 15)
    else:
        draw.polygon([(10, 8), (12, 8), (15, 11), (15, 13), (13, 14), (10, 11)], fill=ink)
        draw.polygon([(20, 8), (21, 8), (21, 11), (19, 14), (18, 13), (18, 11)], fill=ink)
        band = [(5, 9), (6, 5), (10, 3), (17, 3), (21, 5), (22, 8)]
        ear = (2, 7, 8, 15)
    draw.line(band, fill=ink, width=4, joint="curve")
    draw.line(band, fill=white, width=2, joint="curve")
    cup(ear)
    if antenna:
        mast((ear[0] + 2, ear[1] + 1), (ear[0] - 1, 2))
    return img


def turned_body(img, neck):
    """Тело вполоборота: дальняя (правая) половина сжата сильнее ближней. Убираются целые
    столбцы, где меньше всего контура, поэтому обводка рук и ног не рвётся."""
    left, _, right, bottom = img.getbbox()
    px = img.load()
    middle = (left + right) // 2
    ink = {x: sum(1 for y in range(neck, bottom) if px[x, y][3] and sum(px[x, y][:3]) < 60)
           for x in range(left, right)}
    drop = []
    for start, stop, count in ((left + 1, middle, 1), (middle, right - 1, 3)):
        for x in sorted(range(start, stop), key=lambda x: (ink[x], x)):
            if count and all(abs(x - d) > 1 for d in drop):
                drop.append(x)
                count -= 1
    keep = [x for x in range(left, right) if x not in drop]
    out = img.copy()
    out.paste((0, 0, 0, 0), (0, neck, img.width, img.height))
    for new_x, x in enumerate(keep, left + len(drop) // 2):
        out.paste(img.crop((x, neck, x + 1, img.height)), (new_x, neck))
    return out


def side_of_crew(name, front, axis, antenna=True):
    """Профиль вправо; лампочка на дальней руке и не видна."""
    if name == "sor":
        return at_axis(paint(SOR_SIDE, SOR_COLORS), front.size, axis)
    if name == "urk":
        return at_axis(paint(URK_SIDE, URK_COLORS), front.size, axis)
    body = at_axis(paint(NESS_SIDE, NESS_SIDE_COLORS), front.size, axis)
    body.alpha_composite(ness_head(front.size, "side", antenna))
    return body


def turn_frames(name):
    source, lamp, window, axis, _, (pack_w, pack_h, pack_top, pack_color) = TURNS[name]
    front = load(source)
    spot = find_lamp(front, lamp)
    neck = front.getbbox()[1] + 17 if name != "ness" else 18

    quarter = without_lamp(front, lamp)
    if name != "ness":  # глаза сдвигаются, но не срезаются: дальний остаётся на месте
        left_eye, right_eye = take_eyes(quarter, window)
        put(quarter, left_eye, 1)
        put(quarter, right_eye, 0)
    quarter = turned_body(quarter, neck)
    quarter_left = mirror(quarter, axis)
    if name == "ness":
        for img, turned, antenna in ((quarter, False, True), (quarter_left, True, False)):
            head = ness_head(front.size, "quarter", antenna)
            img.paste((0, 0, 0, 0), (0, 0, img.width, neck))
            img.alpha_composite(mirror(head, axis) if turned else head)
    add_lamp(quarter, lamp, (spot[0] - 2, spot[1]))
    add_lamp(quarter_left, lamp, spot)  # та же рука, что и спереди

    side = side_of_crew(name, front, axis)
    near = side_of_crew(name, front, axis, antenna=False)  # смотрит влево: ближе другой бок
    add_lamp(near, lamp, (round(axis), spot[1]))

    back = without_lamp(front, lamp)
    take_eyes(back, window)
    back = mirror(back, axis)
    x0 = round(axis - (pack_w - 1) / 2)
    draw = ImageDraw.Draw(back)
    draw.rounded_rectangle([x0, pack_top, x0 + pack_w - 1, pack_top + pack_h - 1], radius=2,
                           fill=(*pack_color, 255), outline=INK)
    for y in (pack_top + 3, pack_top + pack_h - 3):
        draw.line([(x0 + 2, y), (x0 + pack_w - 3, y)], fill=(122, 126, 152, 255))

    return {"q_right": quarter, "q_left": quarter_left, "right": side, "left": mirror(near, axis), "back": back}


WALK_FRAMES = 8
SUIT, SUIT_SHADE, BOOT = (223, 227, 255), (168, 174, 204), (17, 17, 17)
# кто: (шея: сколько строк профиля оставить сверху, плечо, бедро, длины руки и ноги,
#       толщина руки и ноги, кисть (ширина, высота), цвет кожи)
WALKERS = {
    "sor": (20, 23, 33, 11, 13, 3, 3, (5, 6), (20, 107, 0)),
    "ness": (20, 22, 29, 8, 8, 3, 3, (3, 3), (87, 156, 63)),
}


def bone(image, points, width, color):
    """Конечность с контуром: ломаная со скруглёнными суставами."""
    for radius, fill in ((width / 2 + 1, INK), (width / 2, (*color, 255))):
        d = ImageDraw.Draw(image)
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            steps = int(max(abs(x1 - x0), abs(y1 - y0))) * 2 + 1
            for n in range(steps + 1):
                x, y = x0 + (x1 - x0) * n / steps, y0 + (y1 - y0) * n / steps
                d.ellipse([x - radius + 0.5, y - radius + 0.5, x + radius - 0.5, y + radius - 0.5], fill=fill)


def joint(start, angle, length):
    return start[0] + math.sin(angle) * length, start[1] + math.cos(angle) * length


def leg_shape(image, hip, t, length, width, shade):
    swing = 0.5 * math.sin(t)
    bend = 0.9 * max(0.0, math.cos(t))      # колено сгибается, пока нога несётся вперёд
    knee = joint(hip, swing, length / 2)
    foot = joint(knee, swing - bend, length / 2)
    bone(image, [hip, knee, foot], width, SUIT_SHADE if shade else SUIT)
    bone(image, [foot, (foot[0] + 2.5, foot[1])], 2, BOOT)


def arm_shape(image, shoulder, t, length, width, hand, skin, shade):
    swing = -1.0 * math.sin(t)              # рука идёт навстречу своей ноге
    elbow = joint(shoulder, swing * 0.8, length / 2)
    wrist = joint(elbow, swing + 0.35, length / 2)
    bone(image, [shoulder, elbow, wrist], width, SUIT_SHADE if shade else SUIT)
    w, h = hand
    d = ImageDraw.Draw(image)
    box = [round(wrist[0] - w / 2), round(wrist[1]), round(wrist[0] + w / 2), round(wrist[1]) + h - 1]
    d.rounded_rectangle(box, radius=2, fill=(*skin, 255), outline=INK)
    if h > 4:                               # три пальца Сора
        for x in (box[0] + 2, box[0] + 4):
            d.line([(x, box[1] + 3), (x, box[3])], fill=INK)


def walk_side(name, n):
    """Один кадр шага вправо: голова из профиля, туловище, руки и ноги в движении."""
    neck, shoulder_y, hip_y, arm, leg, arm_w, leg_w, hand, skin = WALKERS[name]
    source, _, window, axis, *_ = TURNS[name]
    front = load(source)
    side = side_of_crew(name, front, axis)
    size = side.size
    t = n / WALK_FRAMES * math.tau
    bob = 1 if n % (WALK_FRAMES // 2) == WALK_FRAMES // 4 else 0   # на проходе тело приподнято
    frame = Image.new("RGBA", size)
    hip = (axis - 0.5, hip_y - bob)
    reach = size[1] - 1 - 1.5 - hip[1]                              # до снега
    shoulder = (axis - 0.5, shoulder_y - bob)

    arm_shape(frame, shoulder, t + math.pi, arm, arm_w, hand, skin, True)    # дальняя рука
    leg_shape(frame, hip, t + math.pi, reach, leg_w, True)
    leg_shape(frame, hip, t, reach, leg_w, False)
    d = ImageDraw.Draw(frame)
    top = neck - 1 - bob
    d.polygon([(axis - 2, top), (axis + 2, top), (axis + 4, shoulder_y + 2 - bob), (axis + 3, hip_y + 1 - bob),
               (axis - 3, hip_y + 1 - bob), (axis - 4, shoulder_y + 1 - bob)], fill=(*SUIT, 255), outline=INK)
    d.line([(axis - 3, shoulder_y + 2 - bob), (axis - 2, hip_y - 1 - bob)], fill=(*SUIT_SHADE, 255))
    d.line([(axis - 3, hip_y - bob), (axis + 2, hip_y - bob)], fill=(*BOOT, 255), width=2)
    head = side.crop((0, 0, size[0], neck))
    frame.alpha_composite(head, (0, 0) if not bob else (0, 0), (0, bob))
    arm_shape(frame, shoulder, t, arm, arm_w, hand, skin, False)             # ближняя рука
    return frame


def urk_walk(n, way):
    """Бег Урка как есть, но голова с крупным глазом из его профиля."""
    frame = load(f"alien_urk/small/suit_{'run' if way == 'right' else 'left'}{n}.png")
    left, top, right, _ = frame.getbbox()
    rows = 17
    head_rows = frame.crop((0, top, frame.width, top + rows))
    box = head_rows.getbbox()
    middle = (box[0] + box[2]) / 2
    head = paint(URK_SIDE, URK_COLORS).crop((0, 0, 16, rows))
    head = head.crop(head.getbbox())
    if way == "left":
        head = head.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    out = frame.copy()
    out.paste((0, 0, 0, 0), (0, 0, out.width, top + rows))
    out.alpha_composite(head, (round(middle - head.width / 2), top))
    return out


def hero_turns():
    """Герой для вида с дрона: бока — из его кадров бега, спина — стойка без глаз."""
    front = load(ALIEN_IDLE_RIGHT_PATH.removeprefix(PERSONS))
    back = front.copy()
    px = back.load()
    top = back.getbbox()[1]
    skin = max((px[x, y] for y in range(top, top + 17) for x in range(back.width)
                if px[x, y][3] and px[x, y][1] > px[x, y][0] + 15), key=lambda c: c[1])
    for y in range(top + 2, top + 16):
        for x in range(2, back.width - 2):
            if px[x, y][3] and sum(px[x, y][:3]) < 40 and px[x - 2, y][3] and px[x + 2, y][3]:
                px[x, y] = skin
    back.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(f"{PERSONS}turn/hero_back.png")
    load("alien_in_spacesuit/light/run1.png").save(f"{PERSONS}turn/hero_right.png")
    load("alien_in_spacesuit/light/left1.png").save(f"{PERSONS}turn/hero_left.png")


def walks():
    os.makedirs(PERSONS + "walk", exist_ok=True)
    for name in WALKERS:
        lamp, axis = TURNS[name][1], TURNS[name][3]
        spot = find_lamp(load(TURNS[name][0]), lamp)
        for n in range(WALK_FRAMES):
            right = walk_side(name, n)
            right.save(f"{PERSONS}walk/{name}_right{n}.png")
            near = right.copy()
            near.putpixel((round(axis), WALKERS[name][1] + 1), (*lamp, 255))
            mirror(near, axis).save(f"{PERSONS}walk/{name}_left{n}.png")
    for way in ("right", "left"):
        for n in range(1, 19):
            urk_walk(n, way).save(f"{PERSONS}walk/urk_{way}{n - 1}.png")


def turns():
    os.makedirs(PERSONS + "turn", exist_ok=True)
    os.makedirs(PERSONS + "portraits", exist_ok=True)
    for name, (source, *_, rows, _) in TURNS.items():
        for pose, img in turn_frames(name).items():
            img.save(f"{PERSONS}turn/{name}_{pose}.png")
        front = load(source)
        left, top, right, _ = front.getbbox()
        head = front.crop((left, top, right, top + rows))
        head.crop(head.getbbox()).save(f"{PERSONS}portraits/{name}.png")
    hero = load(ALIEN_IDLE_RIGHT_PATH.removeprefix(PERSONS))
    left, top, right, _ = hero.getbbox()
    head = hero.crop((left, top, right, top + 17))
    head.crop(head.getbbox()).save(f"{PERSONS}portraits/hero.png")


def clean_lamp(target):
    """Оставляет от красной лампы один огонёк: нарисованный вокруг отсвет заменяет свет игры."""
    img = Image.open(PERSONS + target).convert("RGBA")
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = px[x, y]
            if a and r > 1.4 * g and r > 40 and (r, g, b) != (255, 0, 0):
                edge = any(not px[x + dx, y + dy][3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                px[x, y] = (0, 0, 0, 255) if edge else (223, 227, 255, 255)
    img.save(PERSONS + target)


def crew():
    lighten("alien_sor/alien_sor_not_animated.png", "alien_sor/sor_light.png")
    clean_lamp("alien_sor/sor_light.png")
    os.makedirs(PERSONS + "alien_in_spacesuit/light", exist_ok=True)
    for n in range(1, 19):
        lighten(f"alien_in_spacesuit/steady_alien_spacesuit_right-export{n}.png",
                f"alien_in_spacesuit/light/run{n}.png")
        frame = Image.open(PERSONS + f"alien_in_spacesuit/light/run{n}.png").convert("RGBA")
        face_left(frame, LAMP_HERO).save(PERSONS + f"alien_in_spacesuit/light/left{n}.png")


if __name__ == "__main__":
    crew()
    idle_left()
    urk()
    idle()
    turns()
    walks()
    hero_turns()
