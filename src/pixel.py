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


class Canvas:
    def __init__(self, window):
        self.window = window
        self.ctx = window.ctx
        self.size = None
        self.quad = geometry.quad_2d_fs()
        self.program = self.ctx.program(
            vertex_shader="""#version 330
                in vec2 in_vert; in vec2 in_uv; out vec2 uv;
                void main() { gl_Position = vec4(in_vert, 0.0, 1.0); uv = in_uv; }""",
            fragment_shader="""#version 330
                uniform sampler2D image; in vec2 uv; out vec4 color;
                void main() { color = vec4(texture(image, uv).rgb, 1.0); }""")
        self.fit()

    def fit(self):
        """Подбирает целый множитель и размер холста под окно."""
        fw, fh = self.window.get_framebuffer_size()
        self.factor = max(2, round(fh / ROWS))
        size = math.ceil(fw / self.factor), math.ceil(fh / self.factor)
        if size != self.size:
            self.size = self.width, self.height = size
            self.texture = self.ctx.texture(size, components=4,
                                            filter=(self.ctx.NEAREST, self.ctx.NEAREST))
            self.buffer = self.ctx.framebuffer(color_attachments=[self.texture])
            self.camera = arcade.camera.Camera2D(render_target=self.buffer)
            self.setup(self.camera)
            self.camera.position = self.width / 2, self.height / 2

    def setup(self, camera, zoom=1.0):
        """Нацеливает камеру на холст."""
        camera.render_target = self.buffer
        camera.viewport = arcade.LBWH(0, 0, self.width, self.height)
        camera.zoom = 1.0  # иначе Arcade домножит проекцию на прошлый зум
        camera.projection = arcade.LRBT(-self.width / 2, self.width / 2,
                                        -self.height / 2, self.height / 2)
        camera.zoom = zoom

    def to_canvas(self, x, y):
        """Координаты мыши в окне -> координаты холста."""
        ratio = self.window.get_framebuffer_size()[0] / self.window.width
        return x * ratio / self.factor, y * ratio / self.factor

    @contextmanager
    def frame(self):
        """Всё нарисованное внутри попадает на холст, в конце холст растягивается в окно."""
        self.fit()
        self.buffer.clear()
        self.camera.use()
        yield
        self.ctx.screen.use()
        self.ctx.viewport = (0, 0, self.width * self.factor, self.height * self.factor)
        self.ctx.disable(self.ctx.BLEND)
        self.texture.use(0)
        self.quad.render(self.program)
        self.ctx.enable(self.ctx.BLEND)
