"""Пролог: полёт, удар о ёлку и вышку, падение на поляну. Без слов, пропускается."""
import math
import random

import arcade
from PIL import Image, ImageChops

from src import config
from src.light import DoorLight
from src.pixel import draw_texture
from src.ship3d import render
from src.ui import TEXT, pixel_text

ART = "resources/cutscene/"
FADE = 0.6


def lerp(a, b, t):
    return a + (b - a) * min(1.0, max(0.0, t))


def ease(t):
    """Плавный разгон и торможение, 0..1."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


HIT_SPRUCE, HIT_TOWER = 0.6, 0.45
TOWER_TOP = 154  # верх мачты на экране
TOUCH, STOP = 1.5, 3.8  # касание снега и остановка в последнем кадре
GROUND = 56  # высота центра лежащего корабля
SHIP = 104  # длина корабля в кадре посадки
OPEN = 5.0  # когда начинает открываться люк
CREW = ["persons/alien_in_spacesuit/steady_alien_spacesuit_right-export1", "persons/alien_ness/ness_small",
        "persons/alien_sor/alien_sor_not_animated", "persons/steady_alien_spacesuit_right-export"]


class Cutscene(arcade.View):
    def __init__(self):
        super().__init__()
        self.art = {name: arcade.load_texture(f"{ART}{name}.png") for name in
                    ("space", "moon", "earth", "cloud0", "cloud1", "cloud2", "night", "tower",
                     "spruce", "clearing")}
        self.light = DoorLight(self.window.ctx)
        tree = self.art["spruce"]  # режется на полоски, чтобы качаться без поворота пикселей
        self.strips = [(y, tree.crop(0, y, tree.width, min(3, tree.height - y)))
                       for y in range(0, tree.height, 3)]
        self.frames = {}
        for n in range(int(STOP * 60) + 2):  # крупные кадры посадки дорогие: готовим заранее
            pose = self.landing(n / 60, 400)  # от ширины холста зависят только x и y
            self.frame(pose["yaw"], pose["pitch"], pose["roll"], SHIP)
        for n in range(int(4.0 * 60) + 2):
            pose = self.tower_pose(n / 60, 300, 400)
            self.frame(pose["yaw"], pose["pitch"], pose["roll"], pose["length"])
        self.doorway, self.door = self.open_hatch()  # кадры и рамка люка
        # (длительность, кадр, насколько густ снег относительно настройки игрока)
        self.shots = [(5.0, self.shot_space, 0), (6.5, self.shot_moon, 0),
                      (5.0, self.shot_clouds, 1.2), (5.0, self.shot_forest, 1.6),
                      (3.0, self.shot_spruce, 1.6), (4.0, self.shot_tower, 1.6),
                      (11.0, self.shot_crash, 1.0)]

    # ---------- общее ----------
    def on_show_view(self):
        self.index, self.time, self.particles, self.fired = 0, 0.0, [], set()
        self.window.snow.last_camera = None
        self.refit()
        self.start_shot()

    def on_hide_view(self):
        self.window.snow.set_amount(config.SNOW_LEVELS[self.window.cfg["snow"]][1])

    def on_resize(self, width, height):
        super().on_resize(width, height)
        self.refit()

    def refit(self):
        self.window.pixels.fit()
        self.window.snow.resize(*self.window.pixels.size)

    def start_shot(self):
        self.time, self.particles, self.fired = 0.0, [], set()
        base = config.SNOW_LEVELS[self.window.cfg["snow"]][1]
        self.window.snow.set_amount(int(base * self.shots[self.index][2]))

    def finish(self):
        self.window.cfg["cutscene_seen"] = True
        config.save(self.window.cfg)
        self.window.switch_view("game")

    def on_key_press(self, key, modifiers):
        if key in (arcade.key.ESCAPE, arcade.key.ENTER, arcade.key.SPACE):
            self.finish()

    def on_mouse_press(self, x, y, button, modifiers):
        self.finish()

    def on_update(self, delta_time):
        dt = min(delta_time, 0.05)
        self.time += dt
        # во время полёта в буран снег гонит быстрее обычного
        self.window.snow.update(dt * (2.5 if self.index >= 2 else 1))
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] -= p[5] * dt  # тяжесть
            p[4] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        if self.time >= self.shots[self.index][0]:
            if self.index + 1 == len(self.shots):
                self.finish()
                return
            self.index += 1
            self.start_shot()

    def on_draw(self):
        canvas = self.window.pixels
        with canvas.frame():
            w, h = canvas.size
            duration, shot, _ = self.shots[self.index]
            shot(self.time, w, h)
            if canvas.sprites:  # затемнение и подписи должны лечь поверх подвижных спрайтов
                canvas.overlay()
            fade = max(1 - self.time / FADE, 1 - (duration - self.time) / FADE, 0)
            # удар переходит в следующий кадр встык, без затемнения
            if self.index in (3, 4) and self.time > duration - FADE:
                fade = 0
            if self.index in (4, 5) and self.time < FADE:
                fade = 0
            if fade:
                arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (0, 0, 0, int(255 * min(1, fade))))
            if self.index < 2:
                pixel_text("Enter — пропустить", w - 6, 9, (*TEXT[:3], 120),
                           anchor_x="right").draw()
            self.window.draw_fps()

    def once(self, name, when):
        if self.time >= when and name not in self.fired:
            self.fired.add(name)
            return True
        return False

    def burst(self, x, y, count, color, speed, life=1.2, gravity=90, size=2):
        for _ in range(count):
            angle, v = random.uniform(0, math.tau), random.uniform(0.2, 1) * speed
            self.particles.append([x, y, math.cos(angle) * v, math.sin(angle) * v,
                                   random.uniform(0.4, 1) * life, gravity, color,
                                   random.randint(1, size)])

    def draw_particles(self):
        for x, y, _, _, life, _, color, size in self.particles:
            arcade.draw_lbwh_rectangle_filled(round(x), round(y), size, size,
                                              (*color, int(255 * min(1, life * 2))))

    def sprite(self, texture, x, y, alpha=255):
        """Подвижная картинка с центром в (x, y): едет плавно, по точкам экрана."""
        self.window.pixels.sprite(texture, x - texture.width // 2, y - texture.height // 2, alpha)

    def backdrop(self, name, w, h, dx=0, dy=0, moving=False):
        art = self.art[name]
        if moving:
            self.window.pixels.sprite(art, (w - art.width) // 2 + dx, dy)
            return
        arcade.draw_texture_rect(art, arcade.LBWH((w - art.width) // 2 + round(dx), round(dy),
                                                  art.width, art.height), pixelated=True)

    def frame(self, yaw, pitch, roll, length, hatch=0.0):
        """Картинка корабля для позы; углы округляются, чтобы кадры переиспользовались."""
        key = (round(yaw / 4) * 4, round(pitch / 4) * 4, round(roll / 4) * 4 % 360,
               length, round(hatch, 1))
        if key not in self.frames:
            image, points = render(*key)
            self.frames[key] = (arcade.Texture(image), points)
        return self.frames[key]

    def ship(self, x, y, yaw=0.0, pitch=0.0, roll=0.0, length=40, hatch=0.0, flame=True, moving=True):
        """Рисует корабль в нужном положении, возвращает его опорные точки на экране."""
        texture, points = self.frame(yaw, pitch, roll, length, hatch)
        if moving:  # пламя и всё дальнейшее идут на верхний слой
            self.sprite(texture, x, y)
            self.window.pixels.overlay()
        x, y = round(x), round(y)
        if flame:  # след из сопел, против направления носа
            (nx, ny), (tx, ty) = points["nose"], points["tail"]
            norm = math.hypot(tx - nx, ty - ny) or 1
            dx, dy = (tx - nx) / norm, (ty - ny) / norm
            for n in range(1, 8):
                size = 2 if n < 4 else 1
                arcade.draw_lbwh_rectangle_filled(
                    round(x + tx + dx * n * 3), round(y + ty + dy * n * 3 + random.randint(-1, 1)),
                    size, size, (130, 235, 200, 230 - n * 28))
        if not moving:
            arcade.draw_texture_rect(texture, arcade.LBWH(x - texture.width // 2, y - texture.height // 2,
                                                          texture.width, texture.height), pixelated=True)
        return {name: (x + px, y + py) for name, (px, py) in points.items()}

    def smoke(self, x, y):
        self.particles.append([x, y, random.uniform(-14, -3), random.uniform(4, 14),
                               random.uniform(0.8, 1.8), 0, (90, 96, 112), 2])

    @staticmethod
    def shake(t, start, length, power):
        k = max(0.0, 1 - (t - start) / length) if t >= start else 0
        return random.uniform(-1, 1) * power * k, random.uniform(-1, 1) * power * k

    # ---------- кадры ----------
    def shot_space(self, t, w, h):
        self.backdrop("space", w, h, dx=-t * 5, moving=True)
        # подходит к зрителю боком и покачивается, показывая то брюхо, то спину
        self.ship(lerp(-30, w * 0.62, t / 5), h * 0.46 + 3 * math.sin(t * 2),
                  yaw=lerp(-35, 10, ease(t / 5)), roll=22 * math.sin(t * 1.5))

    def shot_moon(self, t, w, h):
        self.backdrop("space", w, h, dx=-25 - t * 5, moving=True)
        k = t / 6.5
        self.sprite(self.art["earth"], w / 2 + lerp(120, 40, k), h * lerp(0.6, 0.45, k))
        self.sprite(self.art["moon"], lerp(w / 2 + 20, -60, k), h * 0.45 - t * 3)
        turn = ease((t - 1.6) / 3.0)  # «бочка» на фоне Луны
        self.ship(lerp(w * 0.16, w / 2 + 30, k), h * 0.36 + 26 * math.sin(k * math.pi),
                  yaw=30 * math.sin(k * math.tau), pitch=lerp(14, -6, k), roll=360 * turn)

    def shot_clouds(self, t, w, h):
        for n in range(20):  # небо светлеет к горизонту
            color = (10 + n * 2, 18 + n * 3, 40 + n * 4)
            arcade.draw_lbwh_rectangle_filled(0, h - (n + 1) * h / 20, w, h / 20 + 1, color)
        clouds = [((i * 47 + t * (40 + 25 * (i % 3))) % (h + 80) - 40,
                   (i * 137) % (w + 100) - 50 - t * 10, i % 3) for i in range(10)]
        for y, x, kind in clouds:
            if kind != 2:
                self.sprite(self.art[f"cloud{kind}"], x, y)
        dx, dy = self.shake(t, 1.5, 6, 2)
        rough = ease((t - 1.5) / 1.5)  # буран подхватывает корабль
        self.ship(w / 2 + lerp(-40, 30, t / 5) + dx, h * lerp(0.62, 0.4, t / 5) + dy,
                  yaw=20 * math.sin(t * 1.7) * rough, pitch=lerp(-8, -28, t / 5),
                  roll=55 * math.sin(t * 2.6) * rough, flame=random.random() > 0.3 or t < 2)
        for y, x, kind in clouds:
            if kind == 2:  # ближние облака перед кораблём
                self.sprite(self.art["cloud2"], x, y, alpha=190)
        self.window.snow.draw()

    def places(self, w):
        """Ёлка и вышка разведены по краям; возвращает их x и высоты."""
        spread = min(w * 0.36, 145)
        return w / 2 - spread, w / 2 + spread

    def scene_forest(self, t, w, h, lamp=True, sx=0.0, sy=0.0, swing=0.0):
        self.backdrop("night", w, h, dx=sx, dy=sy - 6)
        spruce_x, tower_x = self.places(w)
        tower = self.art["tower"]
        draw_texture(tower, tower_x + sx, TOWER_TOP - tower.height / 2 + sy)
        if lamp:
            on = int(self.total_time(t) * 2) % 2 == 0
            x, y = round(tower_x + sx) - 1, round(TOWER_TOP - 1 + sy)
            if on:
                arcade.draw_circle_filled(x + 1.5, y + 1.5, 5, (255, 60, 60, 60))
            arcade.draw_lbwh_rectangle_filled(x, y, 3, 3, (255, 70, 70) if on else (110, 30, 30))
        height = self.art["spruce"].height
        for top, strip in self.strips:  # верхушка отклоняется сильнее комля
            shift = round(swing * (1 - top / height) ** 2)
            left = round(spruce_x - strip.width / 2 + sx) + shift
            bottom = round(-4 + height - top - strip.height + sy)
            arcade.draw_texture_rect(strip, arcade.LBWH(left, bottom, strip.width, strip.height),
                                     pixelated=True)

    def total_time(self, t):
        return sum(shot[0] for shot in self.shots[:self.index]) + t

    def shot_forest(self, t, w, h):
        self.scene_forest(t, w, h)
        if t > 2.4:  # тишина, и в кадр врывается корабль
            k = (t - 2.4) / 2.6
            spruce_x = self.places(w)[0]
            self.ship(lerp(-30, spruce_x - 34, k), lerp(h + 14, 118, k), yaw=lerp(30, 0, k),
                      pitch=-22, roll=40 * math.sin(t * 5))
        self.window.snow.draw()

    def shot_spruce(self, t, w, h):
        spruce_x, tower_x = self.places(w)
        top = self.art["spruce"].height - 10
        sx, sy = self.shake(t, HIT_SPRUCE, 0.6, 3)
        after = max(0.0, t - HIT_SPRUCE)
        swing = 9 * math.sin(after * 11) * max(0, 1 - after / 2) if after else 0
        self.scene_forest(t, w, h, sx=sx, sy=sy, swing=swing)
        if self.once("hit", HIT_SPRUCE):
            self.burst(spruce_x, top, 60, (230, 240, 250), 55)
        if t < HIT_SPRUCE:
            k = t / HIT_SPRUCE
            self.ship(lerp(spruce_x - 34, spruce_x, k), lerp(118, top + 6, k), pitch=-22,
                      roll=lerp(20, 0, k))
        else:  # подбросило и закрутило в сторону вышки
            k = after / (3.0 - HIT_SPRUCE)
            x = lerp(spruce_x, tower_x - 70, k)
            y = lerp(top + 6, 140, k) + 22 * math.sin(min(1, k) * math.pi)
            if random.random() < 0.5:
                self.smoke(x - 14, y)
            self.draw_particles()
            self.ship(x, y, yaw=lerp(0, 360, ease(k)), pitch=30 * math.sin(after * 4) * (1 - k) + 10 * k,
                      roll=360 * ease(k), flame=random.random() > 0.4)
        self.window.snow.draw()

    def tower_pose(self, t, tower_x, w):
        """Корабль у вышки: подлёт с той же скоростью, удар, уход за лес."""
        if t < HIT_TOWER:
            k = t / HIT_TOWER
            return dict(x=lerp(tower_x - 70, tower_x - 8, k), y=lerp(140, 142, k),
                        yaw=0, pitch=10, roll=0, length=40)
        k = (t - HIT_TOWER) / 3.2
        return dict(x=lerp(tower_x - 8, w + 40, k), y=142 + 24 * math.sin(k * 2.6) - 70 * k * k,
                    yaw=lerp(0, 50, k), pitch=lerp(10, -25, k), roll=600 * k,
                    length=max(22, round(40 - 20 * k)))  # удаляется: по пикселю, а не скачками

    def shot_tower(self, t, w, h):
        tower_x = self.places(w)[1]
        # толчок: затухающее качание, а не случайная тряска; дробная часть идёт сдвигом слоя
        after = t - HIT_TOWER
        power = 4 * max(0.0, 1 - after / 0.7) if after >= 0 else 0
        sx, sy = power * math.sin(after * 38), power * 0.6 * math.sin(after * 47)
        ix, iy = math.ceil(sx), math.ceil(sy)
        lamp = t < HIT_TOWER or (t < 1.4 and random.random() < 0.4)
        self.scene_forest(t, w, h, lamp=lamp, sx=ix, sy=iy)
        self.window.pixels.shift(ix - sx, iy - sy)
        if self.once("hit", HIT_TOWER):
            self.burst(tower_x - 4, 142, 45, (255, 220, 120), 100, life=1.1)
            self.burst(tower_x - 4, 142, 18, (190, 70, 70), 55, size=3, gravity=110)
        pose = self.tower_pose(t, tower_x, w)
        x, y = pose.pop("x") + sx, pose.pop("y") + sy
        if t >= HIT_TOWER and x < w + 40:
            self.smoke(x - 12, y)
        self.draw_particles()
        self.ship(x, y, flame=t < HIT_TOWER, **pose)
        if HIT_TOWER <= t < HIT_TOWER + 0.08:
            arcade.draw_lbwh_rectangle_filled(0, 0, w, h, (255, 240, 210, 200))
        self.window.snow.draw()

    def landing(self, t, w):
        """Положение корабля в последнем кадре: заход, юзом по снегу, остановка."""
        end = round(w / 2) + 40
        start = end - min(150, w * 0.4)
        if t < TOUCH:
            k = t / TOUCH
            return dict(x=lerp(-40, start, k), y=lerp(196, GROUND, k ** 1.2), yaw=15, pitch=-24,
                        roll=40 * math.sin(t * 7) * (1 - k))
        k = min(1.0, (t - TOUCH) / (STOP - TOUCH))
        slide = 1 - (1 - k) ** 2
        calm = 1 - k
        return dict(x=lerp(start, end, slide),
                    y=GROUND + 9 * abs(math.sin(k * 3 * math.pi)) * calm ** 2,
                    yaw=15 * calm, pitch=-24 * calm ** 3 + 10 * math.sin(k * 10) * calm,
                    roll=16 * math.sin(k * 12) * calm)

    def open_hatch(self):
        """Кадры открывающегося люка: бирюзовый свет идёт по корпусу сверху вниз, в нём тени.

        Возвращает кадры проёма (от закрытого до открытого) и его рамку внутри кадра корабля."""
        ships = [render(length=SHIP, hatch=n / 10)[0] for n in range(11)]
        closed = ships[0].convert("RGB")
        masks = [ImageChops.difference(closed, ship.convert("RGB")).convert("L").point(lambda v: 255 if v > 40 else 0)
                 for ship in ships]
        box = masks[-1].getbbox()
        crew = Image.new("RGBA", closed.size)
        for path, place in zip(CREW, (0.1, 0.36, 0.67, 0.9)):
            sprite = Image.open(f"resources/{path}.png").convert("RGBA")
            sprite = sprite.crop(sprite.getbbox())
            sprite = sprite.resize((round(sprite.width * 0.4), round(sprite.height * 0.4)),
                                   Image.Resampling.NEAREST)
            shadow = Image.new("RGBA", sprite.size, (10, 24, 36, 255))
            shadow.putalpha(sprite.getchannel("A").point(lambda v: 255 if v > 100 else 0))
            x = box[0] + round((box[2] - box[0]) * place) - sprite.width // 2
            crew.alpha_composite(shadow, (x, box[3] - 1 - sprite.height))
        frames = []
        for ship, mask in zip(ships, masks):  # тени видны только там, где уже есть свет
            ship.paste(crew, (0, 0), ImageChops.multiply(crew.getchannel("A"), mask))
            frames.append(arcade.Texture(ship.crop(box)))
        return frames, (*box, closed.height)

    def shot_crash(self, t, w, h):
        sx, sy = self.shake(t, TOUCH, 1.6, 4)
        self.backdrop("clearing", w, h, dx=sx, dy=sy - 4)
        pose = self.landing(t, w)
        x, y = pose["x"], pose["y"]
        start = self.landing(TOUCH, w)["x"]
        if t >= TOUCH:  # борозда тянется за кораблём
            arcade.draw_polygon_filled([(start - 40, 46), (start - 40, 41), (x + sx, 30 + sy),
                                        (x + sx, 46 + sy)], (62, 84, 116))
        if self.once("land", TOUCH):
            self.burst(start + 14, 38, 80, (232, 242, 252), 90, life=1.3, size=3)
        if TOUCH <= t < STOP - 0.3:  # снег веером из-под носа
            self.burst(x + 36, 38, 7, (232, 242, 252), 70, life=0.9, gravity=120)
        smoking = t < TOUCH or random.random() < (0.3 if t < 6 else 0.1)
        if smoking:
            self.smoke(x - 30 if t < STOP else x - 26, y + 14)
        self.ship(x + sx, y + sy, length=SHIP, flame=False, moving=t < STOP, **{
            k: v for k, v in pose.items() if k not in ("x", "y")})
        pile = ease((t - TOUCH) / (STOP - TOUCH))  # сугроб растёт, пока корабль скользит
        x0, y0, x1, y1, size = self.door
        left = round(x) - size // 2 + x0  # там же, где draw_texture ставит кадр корабля
        sill = round(y) - size // 2 + size - y1
        if t >= TOUCH:
            grow = 0.4 + 0.6 * pile
            for dx, top, width, height in [(0, 0, 92, 18), (48, 13, 46, 28), (66, 4, 34, 22),
                                           (-50, 11, 48, 26), (-68, 2, 32, 14)]:
                arcade.draw_ellipse_filled(round(x + dx + sx), round(sill + top * grow - height / 2 + sy),
                                           width * grow, height * grow, (116, 146, 180))
        opened = ease((t - OPEN) / 2.4)
        if opened:
            arcade.draw_texture_rect(self.doorway[round(opened * 10)],
                                     arcade.LBWH(left, sill, x1 - x0, y1 - y0), pixelated=True)
            self.light.draw((left, sill, left + x1 - x0, sill + y1 - y0), opened)
        self.draw_particles()
        self.window.snow.draw()
