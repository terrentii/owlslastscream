"""Единый пиксель: вся игра рисуется на маленький холст и растягивается в целое число раз.

Правило для арта: 1 пиксель текстуры = 1 пиксель холста. В игровом мире это
значит scale=WORLD_SCALE у спрайта и zoom=1/WORLD_SCALE у камеры.
"""
import math
from contextlib import contextmanager
from functools import lru_cache

import arcade
from arcade.gl import geometry
from PIL import Image, ImageDraw, ImageFont

FONT_FILE = "resources/fonts/Tiny5-Regular.ttf"
ROWS = 180  # высота холста, к которой стремимся
WORLD_SCALE = 3  # мировых единиц в одном пикселе холста: пиксель основного пришельца


def _scale(image, factor):
    """EPX/Scale2x и Scale3x: увеличивают пиксель-арт, сглаживая ступеньки новыми пикселями."""
    src = image.convert("RGBA")
    w, h = src.size
    a = src.load()
    out = Image.new("RGBA", (w * factor, h * factor))
    o = out.load()
    for y in range(h):
        for x in range(w):
            E = a[x, y]
            B = a[x, max(y - 1, 0)]
            H = a[x, min(y + 1, h - 1)]
            D = a[max(x - 1, 0), y]
            F = a[min(x + 1, w - 1), y]
            block = [E] * (factor * factor)
            if B != H and D != F:
                if factor == 2:
                    block = [D if D == B else E, F if B == F else E,
                             D if D == H else E, F if H == F else E]
                else:
                    A = a[max(x - 1, 0), max(y - 1, 0)]
                    C = a[min(x + 1, w - 1), max(y - 1, 0)]
                    G = a[max(x - 1, 0), min(y + 1, h - 1)]
                    I = a[min(x + 1, w - 1), min(y + 1, h - 1)]
                    block = [
                        D if D == B else E,
                        B if (D == B and E != C) or (B == F and E != A) else E,
                        F if B == F else E,
                        D if (D == B and E != G) or (D == H and E != A) else E,
                        E,
                        F if (B == F and E != I) or (H == F and E != C) else E,
                        D if D == H else E,
                        H if (D == H and E != I) or (H == F and E != G) else E,
                        F if H == F else E,
                    ]
            for i, color in enumerate(block):
                o[x * factor + i % factor, y * factor + i // factor] = color
    return out


def scale2x(image):
    return _scale(image, 2)


def scale3x(image):
    return _scale(image, 3)


@lru_cache(maxsize=16)
def big_text(text, color):
    """Крупная надпись на той же пиксельной сетке: буквы 5 px перерисованы в 15 px."""
    font = ImageFont.truetype(FONT_FILE, 8)
    left, top, right, bottom = font.getbbox(text)
    mask = Image.new("1", (right - left + 2, bottom - top + 2))
    ImageDraw.Draw(mask).text((1 - left, 1 - top), text, font=font, fill=1)
    image = Image.new("RGBA", mask.size)
    image.paste(tuple(color), mask=mask)
    return arcade.Texture(scale2x(image))


def draw_texture(texture, cx, cy, alpha=255):
    """Рисует текстуру 1:1, ровно по пиксельной сетке."""
    w, h = texture.width, texture.height
    arcade.draw_texture_rect(texture, arcade.LBWH(round(cx - w / 2), round(cy - h / 2), w, h),
                             pixelated=True, alpha=alpha)


LAYERS = ("base", "actors", "front", "ui")  # снизу вверх


class Canvas:
    """Холст из двух слоёв, который растягивается в окно в целое число раз.

    Пиксель везде одного размера, но слой мира и отдельные спрайты можно ставить с
    точностью до точки экрана: иначе всё движется рывками по целому крупному пикселю.
    Порядок на экране: нижний слой (со сдвигом), подвижные спрайты, верхний слой.
    """

    def __init__(self, window, rows=ROWS, step=1):
        """step=3: пиксель ровно втрое крупнее, чем у холста с rows*3 (панель и буквы поверх неё)."""
        self.rows, self.step = rows, step
        self.window = window
        self.ctx = window.ctx
        self.size = None
        self.quad = geometry.quad_2d_fs()
        self.program = self.ctx.program(
            vertex_shader="""#version 330
                in vec2 in_vert; in vec2 in_uv; out vec2 uv;
                void main() { gl_Position = vec4(in_vert, 0.0, 1.0); uv = in_uv; }""",
            fragment_shader="""#version 330
                uniform sampler2D image; uniform float opaque; in vec2 uv; out vec4 color;
                void main() { vec4 c = texture(image, uv); color = vec4(c.rgb, max(c.a, opaque)); }""")
        self.fit()

    def fit(self):
        """Подбирает целый множитель и размер холста под окно."""
        fw, fh = self.window.get_framebuffer_size()
        self.factor = self.step * max(2, round(fh / self.rows / self.step))
        size = math.ceil(fw / self.factor), math.ceil(fh / self.factor)
        if size != self.size:
            self.size = self.width, self.height = size
            self.full = size[0] + 1, size[1] + 1  # запас в пиксель под дробный сдвиг
            self.textures = {name: self.ctx.texture(self.full, components=4,
                                                    filter=(self.ctx.NEAREST, self.ctx.NEAREST))
                             for name in LAYERS}
            self.buffers = {name: self.ctx.framebuffer(color_attachments=[t])
                            for name, t in self.textures.items()}
            self.base = self.target = self.buffers["base"]
            self.camera = arcade.camera.Camera2D(render_target=self.base)
            self.setup(self.camera)
            self.camera.position = self.full[0] / 2, self.full[1] / 2
            self.screen_camera = arcade.camera.Camera2D(render_target=self.ctx.screen)
            self.setup(self.screen_camera, target=self.ctx.screen,
                       viewport=(self.full[0] * self.factor, self.full[1] * self.factor))
            self.screen_camera.position = self.camera.position

    def setup(self, camera, zoom=1.0, target=None, viewport=None):
        """Нацеливает камеру на холст (на тот слой, в который сейчас рисуют)."""
        width, height = self.full
        camera.render_target = target or self.target
        camera.viewport = arcade.LBWH(0, 0, *(viewport or self.full))
        camera.zoom = 1.0  # иначе Arcade домножит проекцию на прошлый зум
        camera.projection = arcade.LRBT(-width / 2, width / 2, -height / 2, height / 2)
        camera.zoom = zoom

    def to_canvas(self, x, y):
        """Координаты мыши в окне -> координаты холста."""
        ratio = self.window.get_framebuffer_size()[0] / self.window.width
        return x * ratio / self.factor, y * ratio / self.factor

    def _layer_blend(self):
        # альфа копится правильно, чтобы прозрачный слой потом лёг на картинку
        self.ctx.blend_func = (self.ctx.SRC_ALPHA, self.ctx.ONE_MINUS_SRC_ALPHA,
                               self.ctx.ONE, self.ctx.ONE_MINUS_SRC_ALPHA)

    def sprite(self, texture, left, bottom, alpha=255):
        """Подвижный спрайт: координаты холста могут быть дробными."""
        self.sprites.append((texture, left, bottom, alpha))

    def layer(self, name):
        """Переключает рисование на слой из LAYERS (все выше нижнего прозрачные)."""
        if self.target is not self.buffers[name]:
            self.target = self.camera.render_target = self.buffers[name]
            self.used.add(name)
            self.camera.use()
            self._layer_blend()

    def custom(self, draw):
        """Рисует `draw(factor)` в окне, по порядку с подвижными спрайтами."""
        self.sprites.append((None, draw, 0, 0))

    def overlay(self):
        """Всё дальнейшее рисуется поверх подвижных спрайтов и без сдвига."""
        self.layer("actors")

    def shift(self, x, y):
        """Сдвиг нижнего слоя влево и вниз на доли пикселя холста (0..1)."""
        self.offset = round(x * self.factor), round(y * self.factor)

    @contextmanager
    def frame(self):
        """Всё нарисованное внутри попадает на холст, в конце холст растягивается в окно."""
        self.fit()
        self.base.clear()
        for name in LAYERS[1:]:
            self.buffers[name].clear(color=(0, 0, 0, 0))
        self.used = set()
        self.target = self.camera.render_target = self.base
        self.sprites, self.offset = [], (0, 0)
        self.camera.use()
        yield
        self._compose()

    @contextmanager
    def transparent(self):
        """Прозрачный холст поверх уже нарисованного кадра (свой размер пикселя)."""
        self.fit()
        self.base.clear(color=(0, 0, 0, 0))
        self.target = self.camera.render_target = self.base
        self.camera.use()
        self._layer_blend()
        yield
        self.ctx.screen.use()
        self.ctx.viewport = 0, 0, self.full[0] * self.factor, self.full[1] * self.factor
        self.ctx.enable(self.ctx.BLEND)
        self.ctx.blend_func = self.ctx.ONE, self.ctx.ONE_MINUS_SRC_ALPHA
        self.textures["base"].use(0)
        self.program["opaque"] = 0.0
        self.quad.render(self.program)
        self.ctx.blend_func = self.ctx.BLEND_DEFAULT

    def _compose(self):
        width, height = self.full[0] * self.factor, self.full[1] * self.factor
        shifted = -self.offset[0], -self.offset[1], width, height
        self.ctx.screen.use()
        self.ctx.viewport = shifted
        self.ctx.disable(self.ctx.BLEND)
        self.textures["base"].use(0)
        self.program["opaque"] = 1.0
        self.quad.render(self.program)
        self.ctx.enable(self.ctx.BLEND)
        if self.sprites:
            self.screen_camera.use()
            self._layer_blend()
            snap = lambda v: round(v * self.factor) / self.factor
            for texture, left, bottom, alpha in self.sprites:
                if texture is None:  # свой шейдер: ему передаётся размер крупного пикселя
                    left(self.factor)
                    self.screen_camera.use()
                    self._layer_blend()
                    continue
                arcade.draw_texture_rect(texture, arcade.LBWH(snap(left), snap(bottom), texture.width,
                                                              texture.height), pixelated=True, alpha=alpha)
        self.ctx.screen.use()
        self.program["opaque"] = 0.0
        for name in LAYERS[1:]:
            if name not in self.used:
                continue
            # ёлки перед героем едут вместе с миром, герой и подписи стоят на месте
            self.ctx.viewport = shifted if name == "front" else (0, 0, width, height)
            self.ctx.enable(self.ctx.BLEND)  # функции рисования Arcade выключают за собой
            self.ctx.blend_func = self.ctx.ONE, self.ctx.ONE_MINUS_SRC_ALPHA
            self.textures[name].use(0)
            self.quad.render(self.program)
        self.ctx.blend_func = self.ctx.BLEND_DEFAULT
