"""Белка по кадрам (смотрит вправо; влево зеркалится в игре): округлый силуэт и мех с тенями."""
import math
import os

from PIL import Image, ImageDraw

from scripts.make_camp_art import Scaled

OUT = "resources/animals/"
SIZE = 19, 15
K = 0.72                          # белка стала меньше
INK = (52, 28, 24, 255)          # контур тёплый, а не чёрный: переходы мягче
FUR, SHADE, DEEP, LIGHT = (176, 96, 56, 255), (138, 70, 46, 255), (108, 52, 40, 255), (210, 132, 80, 255)
CREAM, CREAM_SHADE = (232, 214, 194, 255), (196, 170, 156, 255)


def leg(d, root, paw, width=5):
    """Лапа сужается от тела к пальцам, без ступенек."""
    for n in range(9):
        k = n / 8
        x, y = root[0] + (paw[0] - root[0]) * k, root[1] + (paw[1] - root[1]) * k
        r = width / 2 * (1 - k) + 1.0 * k
        d.ellipse([x - r, y - r, x + r, y + r], fill=FUR)


def tail(d, points):
    """Пушистый хвост: цепочка кругов (x, y, радиус)."""
    for (x0, y0, r0), (x1, y1, r1) in zip(points, points[1:]):
        for n in range(7):
            k = n / 6
            x, y, r = x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, r0 + (r1 - r0) * k
            d.ellipse([x - r, y - r, x + r, y + r], fill=FUR)


def fur(body):
    """Тени снизу, свет по хребту и пряди; потом контур."""
    src, out = body.load(), body.copy()
    px = out.load()

    def empty(x, y):
        return not (0 <= x < body.width and 0 <= y < body.height and src[x, y][3])

    for y in range(body.height):
        for x in range(body.width):
            if empty(x, y):
                continue
            if empty(x, y + 1):
                px[x, y] = DEEP
            elif empty(x, y + 2) or (empty(x, y + 3) and (x + y) % 2):
                px[x, y] = SHADE
            elif empty(x, y - 1) or (empty(x, y - 2) and (x + y) % 2):
                px[x, y] = LIGHT
            elif (x * 2 + y * 3) % 9 == 0:
                px[x, y] = SHADE      # пряди шерсти
            elif (x * 3 + y) % 13 == 0:
                px[x, y] = LIGHT
    for y in range(body.height):
        for x in range(body.width):
            if not src[x, y][3] and any(not empty(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                px[x, y] = INK
    return out


def squirrel(draw_body, details):
    body = Image.new("RGBA", SIZE)
    draw_body(Scaled(ImageDraw.Draw(body), K))
    image = fur(body)
    details(Scaled(ImageDraw.Draw(image), K))
    return image


def face(d, x, y):
    d.point((x, y), fill=(14, 8, 10, 255))
    d.point((x, y - 1), fill=(255, 255, 255, 255))
    d.point((x + 3, y + 1), fill=INK)


def run(n):
    """Скачок по кругу, восемь кадров: сжалась, толкнулась, летит, приземлилась."""
    t = n / 8 * math.tau
    lift = 1.6 - 1.6 * math.cos(t)
    reach = math.sin(t)
    y = 13 - lift
    sway = math.sin(t - 1.3)

    def body(d):
        leg(d, (10, y + 1), (9 - 4 * reach, min(19, y + 6 - max(0, -reach))))
        leg(d, (15, y + 1), (17 + 3 * reach, min(19, y + 6 - max(0, reach) * 2)), 4)
        tail(d, [(9, y, 2.2), (5, y - 2 + sway, 3.0), (4, y - 6 + 1.6 * sway, 3.2), (6, y - 9 + 2 * sway, 2.0)])
        d.ellipse([8, y - 3, 18, y + 4], fill=FUR)
        d.ellipse([14, y - 6, 21, y + 1], fill=FUR)
        d.polygon([(15, y - 4), (16, y - 9), (18, y - 5)], fill=FUR)

    def details(d):
        d.ellipse([12, round(y) + 1, 16, round(y) + 3], fill=CREAM)
        d.line([(13, round(y) + 3), (15, round(y) + 3)], fill=CREAM_SHADE)
        face(d, 18, round(y) - 3)

    return squirrel(body, details)


def sit(n):
    """Сидит столбиком и грызёт орех."""
    nod = n % 2

    def body(d):
        tail(d, [(9, 17, 2.5), (5, 14, 3.2), (4, 9, 3.4), (6, 4 + nod, 3.0), (9, 3 + nod, 1.6)])
        d.ellipse([8, 9, 17, 19], fill=FUR)
        d.ellipse([11, 5 + nod, 19, 13 + nod], fill=FUR)
        d.polygon([(13, 7 + nod), (13, 2 + nod), (16, 6 + nod)], fill=FUR)
        leg(d, (11, 17), (17, 19), 4)

    def details(d):
        d.ellipse([12, 12, 16, 17], fill=CREAM)
        d.line([(13, 17), (15, 17)], fill=CREAM_SHADE)
        d.ellipse([17, 11 + nod, 20, 14 + nod], fill=(150, 112, 66, 255), outline=INK)
        d.line([(14, 13), (17, 13 + nod)], fill=DEEP, width=2)
        face(d, 16, 8 + nod)

    return squirrel(body, details)


FRAMES = {"squirrel_run": [run(n) for n in range(8)], "squirrel_sit": [sit(n) for n in range(2)]}


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, frames in FRAMES.items():
        for n, image in enumerate(frames):
            image.save(f"{OUT}{name}{n}.png")


if __name__ == "__main__":
    main()
