"""Спрайты экипажа: светлые скафандры и четвёртый пришелец (Урк, охрана).

Запуск из корня проекта: .venv/bin/python -m scripts.make_crew_art
"""
import os

from PIL import Image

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


def idle():
    os.makedirs(PERSONS + "idle", exist_ok=True)
    urk_stand = load("alien_urk/small/suit_idle0.png")
    top = urk_stand.getbbox()[1]
    for name, dx in (("left", -1), ("right", 1)):  # качает головой, плечи на месте
        shifted(urk_stand, (1, top, urk_stand.width - 1, top + HEAD_ROWS), lambda y: dx).save(
            f"{PERSONS}idle/urk_{name}.png")
    sor = load("alien_sor/sor_light.png")
    for name, swing in (("1", 1), ("2", 2)):  # одна нога от колена, чем ниже, тем дальше
        shifted(sor, (24, 40, 30, 48), lambda y: round(swing * min(1.0, (y - 39) / 5))).save(
            f"{PERSONS}idle/sor_{name}.png")
    ness = load("alien_ness/ness_small.png")
    crouch(ness, 1).save(PERSONS + "idle/ness_1.png")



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
