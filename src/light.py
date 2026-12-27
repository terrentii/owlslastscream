"""Пиксельный свет и тени.

`Lighting`: ночь в игровых локациях. Тени строятся из силуэта самого спрайта, поэтому
начинаются ровно там, где он стоит; фигуры освещаются попиксельно, ровными ступенями.
`DoorLight`: свет из люка в прологе.
"""
import math
from array import array
from typing import NamedTuple

from arcade.gl import BufferDescription, geometry
from PIL import Image

from src.pixel import WORLD_SCALE

FRAGMENT = """#version 330
uniform vec4 door;    // x0, y0, x1, y1 в пикселях холста, ось y вверх
uniform float power;  // насколько открыт люк, 0..1
out vec4 color;

float bayer(ivec2 p) {
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[(p.y % 4) * 4 + p.x % 4]) + 0.5) / 16.0;
}

void main() {
    vec2 p = floor(gl_FragCoord.xy) + 0.5;
    vec2 outside = max(max(door.xy - p, p - door.zw), 0.0);
    if (outside == vec2(0.0)) discard;  // внутри проёма свет уже нарисован
    // ореол на обшивке вокруг проёма
    float halo = pow(max(0.0, 1.0 - length(outside) / 28.0), 2.0) * 0.32;
    // полоса света по снегу: расширяется к зрителю
    float spill = 0.0;
    float down = door.y - p.y;
    if (down > 0.0) {
        float half_width = (door.z - door.x) * 0.5 + down * 1.5;
        float side = abs(p.x - (door.x + door.z) * 0.5) / half_width;
        spill = (1.0 - smoothstep(0.7, 1.05, side)) * max(0.0, 1.0 - down / 32.0) * 0.9;
    }
    float light = max(halo, spill) * power;
    light = floor(light * 6.0 + bayer(ivec2(gl_FragCoord.xy))) / 6.0;
    color = vec4(vec3(0.42, 0.85, 0.68) * light * 0.6, 1.0);
}
"""


class DoorLight:
    def __init__(self, ctx):
        self.ctx = ctx
        self.quad = geometry.quad_2d_fs()
        self.program = ctx.program(
            vertex_shader="""#version 330
                in vec2 in_vert;
                void main() { gl_Position = vec4(in_vert, 0.0, 1.0); }""",
            fragment_shader=FRAGMENT)

    def draw(self, door, power):
        if power <= 0:
            return
        self.program["door"] = door
        self.program["power"] = power
        self.ctx.enable(self.ctx.BLEND)
        self.ctx.blend_func = self.ctx.ONE, self.ctx.ONE  # свет прибавляется к картинке
        self.quad.render(self.program)
        self.ctx.blend_func = self.ctx.BLEND_DEFAULT


MAX_LIGHTS, MAX_CASTERS = 24, 40
ATLAS = 2048
SQUASH = 1.35  # круг света на земле сплюснут: смотрим сверху под углом


def snap(value):
    """К пиксельной сетке, половинки всегда вверх.

    Не `round()`: тот округляет половинки к чётному, и спрайт нечётной ширины при каждом
    сдвиге камеры на пиксель прыгал относительно земли.
    """
    return math.floor(value + 0.5 + 1e-4)


class Light(NamedTuple):
    """Точечный источник. Всё в мировых координатах."""
    x: float
    y: float               # точка на земле под источником
    height: float = 0.0    # высота самого огонька
    radius: float = 270.0
    color: tuple = (0.62, 0.86, 1.0)  # во что свет красит то, что освещает
    strength: float = 1.0  # < 1: лампочка — лишь пятнышко вокруг себя, радиусом radius, без теней


# лампочки на скафандрах: цвет пикселя в спрайте -> цвет света
LAMPS = {(255, 239, 25): (1.0, 0.86, 0.42), (251, 255, 0): (1.0, 0.86, 0.42),
         (240, 255, 53): (1.0, 0.86, 0.42), (255, 0, 0): (1.0, 0.32, 0.28)}
LAMP_RADIUS, LAMP_STRENGTH = 7 * WORLD_SCALE, 0.6   # 7 пикселей холста вокруг лампочки


COMMON = """#version 330
const float SQUASH = 1.35;
uniform sampler2D atlas;
uniform vec4 lights[24];    // x, y на земле, высота огонька, радиус (пиксели холста)
uniform vec4 colors[24];    // цвет и сила
uniform int light_count;
out vec4 color;

float bayer(ivec2 p) {
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[(p.y % 4) * 4 + p.x % 4]) + 0.5) / 16.0;
}

float falloff(vec2 p, vec4 light) {
    return min(1.0, max(0.0, 1.0 - length((p - light.xy) * vec2(1.0, SQUASH)) / light.w) * 1.4);
}

// пятнышко лампочки: ступенями, вокруг самого огонька
vec3 lamp(vec2 p, int i, float dither) {
    float g = max(0.0, 1.0 - distance(p, lights[i].xy + vec2(0.0, lights[i].z)) / lights[i].w);
    return colors[i].rgb * colors[i].a * floor(g * 3.0 + dither) / 3.0;
}

bool solid(vec2 slot, vec2 size, vec2 q) {
    if (any(lessThan(q, vec2(0.0))) || any(greaterThanEqual(q, size))) return false;
    return texelFetch(atlas, ivec2(slot + floor(q)), 0).a > 0.5;
}
"""

GROUND = COMMON + """
const vec2 MOON = vec2(0.86, -0.5);          // куда ложатся лунные тени
const vec3 NIGHT = vec3(0.34, 0.39, 0.55);   // земля под луной
const vec3 SHADE = vec3(0.23, 0.27, 0.43);   // земля в лунной тени
uniform vec4 rects[40];     // силуэты: левый край, основание, ширина, высота
uniform vec3 slots[40];     // место в атласе и тип: 0 стоит, 1 лежит объёмом
uniform int caster_count;
uniform int glow_pass;
uniform ivec2 anchor;       // сдвиг узора: где в мире левый нижний угол холста

// тень силуэта j: dir - направление от света, k - длина тени в долях высоты
float shade(int j, vec2 p, vec2 dir, float k) {
    vec4 r = rects[j];
    if (length(p - vec2(r.x + r.z * 0.5, r.y)) > r.z + r.w * 2.5) return 0.0;
    if (slots[j].z < 0.5) {  // фигура: силуэт кладётся на землю от самых ног
        if (abs(dir.y) < 0.45) dir.y = dir.y > 0.0 ? 0.45 : -0.45;
        float v = (p.y - r.y) / (dir.y * k);
        if (v < 0.0 || v >= r.w) return 0.0;
        float u = p.x - r.x - dir.x * k * v;
        return solid(slots[j].xy, r.zw, vec2(u, v)) ? 1.0 - 0.5 * v / r.w : 0.0;
    }
    float reach = r.w * k * 0.4;  // объём: силуэт протягивается по земле
    for (float s = 0.0; s <= reach; s += 1.0)
        if (solid(slots[j].xy, r.zw, p - r.xy - dir * s)) return 1.0 - 0.4 * s / max(reach, 1.0);
    return 0.0;
}

void main() {
    vec2 p = floor(gl_FragCoord.xy) + 0.5;
    float dither = bayer(ivec2(gl_FragCoord.xy) + anchor);
    if (glow_pass == 1) {  // свечение вокруг самих огоньков, цветом огонька
        vec3 glow = vec3(0.0);
        for (int i = 0; i < light_count; i++) {
            if (lights[i].z <= 0.0) continue;  // свет без видимого огонька
            if (colors[i].a < 1.0) {
                glow = max(glow, lamp(p, i, dither) * 0.7);
                continue;
            }
            float g = max(0.0, 1.0 - length(p - lights[i].xy - vec2(0.0, lights[i].z)) / 12.0);
            glow = max(glow, max(colors[i].rgb - vec3(0.45, 0.3, 0.2), 0.0) * floor(g * g * 4.0 + dither) / 4.0);
        }
        color = vec4(glow * 0.7, 1.0);
        return;
    }
    float moon = 0.0, lit = 0.0, total = 0.0;
    vec3 tint = vec3(0.0);
    for (int j = 0; j < caster_count; j++)
        moon = max(moon, shade(j, p, normalize(MOON), 0.7));
    for (int i = 0; i < light_count; i++) {
        if (colors[i].a < 1.0) continue;  // лампочки землю не освещают, только пятнышко выше
        float f = falloff(p, lights[i]);
        for (int j = 0; j < caster_count && f > 0.0; j++) {
            vec2 away = vec2(rects[j].x + rects[j].z * 0.5, rects[j].y) - lights[i].xy;
            float dist = length(away);
            if (dist < 4.0) continue;  // собственная стойка лампы
            f *= 1.0 - 0.85 * shade(j, p, away / dist, clamp(dist / 60.0, 0.35, 1.2));
        }
        lit = 1.0 - (1.0 - lit) * (1.0 - f);
        tint += colors[i].rgb * f;
        total += f;
    }
    float level = floor(lit * 6.0 + dither) / 6.0;
    vec3 night = mix(NIGHT, SHADE, floor(moon * 3.0 + dither) / 3.0);
    color = vec4(mix(night, tint / max(total, 0.001), level * 0.95), 1.0);  // на это умножается земля
}
"""

FIGURE = COMMON + """
flat in vec4 rect;   // левый край, низ, ширина, высота фигуры
flat in vec3 slot_fade;  // место в атласе и можно ли «проедать» крону перед героем
uniform vec3 hole;   // где герой на этом слое и радиус окна вокруг него

void main() {
    vec2 slot = slot_fade.xy;
    vec2 q = floor(gl_FragCoord.xy - rect.xy) + 0.5;
    if (!solid(slot, rect.zw, q)) discard;
    if (slot_fade.z > 0.5 && hole.z > 0.0) {  // окно вокруг героя решетом: его видно, ёлка на месте
        float d = length((gl_FragCoord.xy - hole.xy) * vec2(1.25, 0.9));
        if (bayer(ivec2(q)) < 0.8 * (1.0 - smoothstep(hole.z * 0.6, hole.z, d))) discard;
    }
    vec3 albedo = texelFetch(atlas, ivec2(slot + floor(q)), 0).rgb;
    // огни и стекло сопла светятся сами
    if (distance(albedo, vec3(0.91, 0.84, 0.24)) < 0.03 || distance(albedo, vec3(1.0, 0.99, 0.59)) < 0.03
            || distance(albedo, vec3(0.51, 0.92, 0.78)) < 0.03 || distance(albedo, vec3(0.98, 1.0, 0.0)) < 0.03
            || distance(albedo, vec3(1.0, 0.94, 0.1)) < 0.03 || distance(albedo, vec3(0.94, 1.0, 0.21)) < 0.03
            || distance(albedo, vec3(1.0, 0.0, 0.0)) < 0.03 || distance(albedo, vec3(0.81, 0.96, 1.0)) < 0.03) {
        color = vec4(albedo, 1.0);
        return;
    }
    vec2 p = rect.xy + q;
    vec2 feet = vec2(rect.x + rect.z * 0.5, rect.y);
    vec2 normal = (p - rect.xy - rect.zw * 0.5) / (rect.zw * 0.5);  // фигура считается выпуклой
    float lit = 0.0, total = 0.0, rim = 0.0;
    vec3 tint = vec3(0.0), halo = vec3(0.0);
    float dither = bayer(ivec2(q));
    for (int i = 0; i < light_count; i++) {
        if (colors[i].a < 1.0) {
            halo = max(halo, lamp(p, i, dither));
            continue;
        }
        float f = falloff(feet, lights[i]);
        if (f <= 0.0) continue;
        vec2 to = normalize(lights[i].xy + vec2(0.0, lights[i].z) - p + vec2(0.001));
        lit = max(lit, f * clamp(0.95 + 0.75 * dot(normal, to), 0.0, 1.5));  // сторона к лампе светлее
        if (!solid(slot, rect.zw, q + floor(to * 1.5 + 0.5))) rim = max(rim, f);  // контровой край
        tint += colors[i].rgb * f;
        total += f;
    }
    tint = total > 0.0 ? tint / total : vec3(1.0);
    float level = floor(lit * 3.0 + 0.5 + (dither - 0.5) * 0.5) / 3.0;  // ровные тона
    vec3 result = albedo * mix(vec3(0.42, 0.48, 0.68), tint * 1.35, level);
    result += tint * floor(rim * 3.0 + 0.5) / 3.0 * 0.5;
    if (!solid(slot, rect.zw, q + vec2(-1.0, 1.0))) result += vec3(0.08, 0.12, 0.22);  // луна слева сверху
    color = vec4(result + halo * 0.45, 1.0);
}
"""


class Lighting:
    """Ночное освещение локации.

    `lights` — список `Light`, `casters` — спрайты, отбрасывающие тень, `solids` — те из них,
    что лежат на земле объёмом (корабль, дома), а не стоят, как фигуры.
    Кадр: земля, `ground()`, затем фигуры и ёлки через `draw()`.
    """

    def __init__(self, ctx):
        self.ctx = ctx
        self.lights, self.casters, self.solids = [], [], []
        self.glows, self.lamps = [], {}  # огоньки на фигурах в этом кадре и где они на кадрах спрайтов
        self.atlas = ctx.texture((ATLAS, ATLAS), components=4, filter=(ctx.NEAREST, ctx.NEAREST))
        self.slots, self.shelf = {}, [0, 0, 0]  # x, y и высота текущей полки атласа
        self.quad = geometry.quad_2d_fs()
        vertex = """#version 330
            in vec2 in_vert;
            void main() { gl_Position = vec4(in_vert, 0.0, 1.0); }"""
        self.ground_program = ctx.program(vertex_shader=vertex, fragment_shader=GROUND)
        # фигуры и ёлки рисуются одним вызовом: по прямоугольнику на спрайт
        self.figure_program = ctx.program(vertex_shader="""#version 330
            in vec2 in_uv;
            in vec4 in_rect;
            in vec3 in_slot;
            uniform vec2 viewport;
            flat out vec4 rect;
            flat out vec3 slot_fade;
            void main() {
                rect = in_rect;
                slot_fade = in_slot;
                gl_Position = vec4((in_rect.xy + in_uv * in_rect.zw) / viewport * 2.0 - 1.0, 0.0, 1.0);
            }""", fragment_shader=FIGURE)
        self.instances = ctx.buffer(reserve=1024 * 28)
        corners = ctx.buffer(data=array("f", [0, 0, 1, 0, 0, 1, 1, 1]))
        self.figures = ctx.geometry(
            [BufferDescription(corners, "2f", ["in_uv"]),
             BufferDescription(self.instances, "4f 3f", ["in_rect", "in_slot"], instanced=True)],
            mode=ctx.TRIANGLE_STRIP)

    def silhouette(self, sprite):
        """Кадр спрайта в атласе: (место, размер, сдвиг левого нижнего угла от центра)."""
        texture = sprite.texture
        flipped = texture._vertex_order[0] == 1  # arcade хранит отражение отдельно от картинки
        key = texture.image_data.hash, flipped
        if key not in self.slots:
            image = texture.image.convert("RGBA")
            if flipped:
                image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            image.putalpha(image.getchannel("A").point(lambda a: 255 if a > 200 else 0))
            box = image.getbbox()
            pixels = enumerate(image.getdata())
            found = next((i for i, (r, g, b, a) in pixels if a and (r, g, b) in LAMPS), None)
            if found is not None:  # сдвиг от центра по x, основание по y, высота над основанием
                y_lamp, x_lamp = divmod(found, image.width)
                self.lamps[key] = (x_lamp + 0.5 - image.width / 2, image.height / 2 - box[3],
                                   box[3] - y_lamp - 0.5, LAMPS[image.getpixel((x_lamp, y_lamp))[:3]])
            part = image.crop(box).transpose(Image.Transpose.FLIP_TOP_BOTTOM)  # в GL ось y вверх
            x, y, tall = self.shelf
            if x + part.width > ATLAS:
                x, y, tall = 0, y + tall, 0
            self.atlas.write(part.tobytes(), viewport=(x, y, part.width, part.height))
            self.shelf = [x + part.width + 1, y, max(tall, part.height + 1)]
            self.slots[key] = ((x, y), part.size, (box[0] - image.width / 2, image.height / 2 - box[3]))
        return self.slots[key]

    def lamp(self, sprite):
        """Слабый свет от лампочки на фигуре или None."""
        self.silhouette(sprite)
        texture = sprite.texture
        found = self.lamps.get((texture.image_data.hash, texture._vertex_order[0] == 1))
        if found:
            dx, dy, height, color = found
            return Light(sprite.center_x + dx * WORLD_SCALE, sprite.center_y + dy * WORLD_SCALE,
                         height * WORLD_SCALE, LAMP_RADIUS, color, LAMP_STRENGTH)

    def _place(self, sprite, origin):
        slot, size, (dx, dy) = self.silhouette(sprite)
        left = snap((sprite.center_x - origin[0]) / WORLD_SCALE + dx)
        bottom = snap((sprite.center_y - origin[1]) / WORLD_SCALE + dy)
        return slot, (left, bottom, *size)

    def _set_lights(self, program, origin, size):
        s = WORLD_SCALE
        middle = origin[0] + size[0] * s / 2, origin[1] + size[1] * s / 2
        lights = sorted([l for l in [*self.lights, *self.glows] if l.strength > 0], key=lambda l: math.dist((l.x, l.y), middle) - l.radius)[:MAX_LIGHTS]
        program["light_count"] = len(lights)
        program["lights"] = _flat([((l.x - origin[0]) / s, (l.y - origin[1]) / s, l.height / s, l.radius / s)
                                   for l in lights], MAX_LIGHTS, 4)
        program["colors"] = _flat([(*l.color, l.strength) for l in lights], MAX_LIGHTS, 4)

    def ground(self, origin, size, figures=()):
        """Кладёт ночь и тени на то, что уже нарисовано. origin: мировая точка левого нижнего угла холста."""
        middle = origin[0] + size[0] * WORLD_SCALE / 2, origin[1] + size[1] * WORLD_SCALE / 2
        casters = sorted([*figures, *self.casters],
                         key=lambda c: math.dist(c.position, middle))[:MAX_CASTERS]
        placed = [(self._place(c, origin), c in self.solids) for c in casters]
        program = self.ground_program
        self.glows = [light for light in map(self.lamp, figures) if light]
        program["caster_count"] = len(placed)
        program["rects"] = _flat([rect for (_, rect), _ in placed], MAX_CASTERS, 4)
        program["slots"] = _flat([(*slot, float(solid)) for (slot, _), solid in placed], MAX_CASTERS, 3)
        self._set_lights(program, origin, size)
        program["anchor"] = tuple(snap(v / WORLD_SCALE) % 4 for v in origin)
        self.atlas.use(0)
        self.ctx.enable(self.ctx.BLEND)
        for glow, blend in ((0, (self.ctx.ZERO, self.ctx.SRC_COLOR)), (1, (self.ctx.ONE, self.ctx.ONE))):
            program["glow_pass"] = glow
            self.ctx.blend_func = blend
            self.quad.render(program)
        self.ctx.blend_func = self.ctx.BLEND_DEFAULT

    def draw(self, sprites, origin, size, fade=(), hole=(0.0, 0.0, 0.0)):
        """Рисует спрайты по порядку, освещая по пикселям. `fade` — кого прореживать у героя."""
        if not sprites:
            return
        data = array("f")
        for sprite in sprites:
            slot, rect = self._place(sprite, origin)
            data.extend((*rect, *slot, float(sprite in fade or hasattr(sprite, "base"))))
        self.instances.orphan(len(data) * 4)
        self.instances.write(data)
        self.figure_program["viewport"] = size
        self.figure_program["hole"] = hole
        self._set_lights(self.figure_program, origin, size)
        self.atlas.use(0)
        self.ctx.disable(self.ctx.BLEND)  # пиксели непрозрачны, лишнее отброшено шейдером
        self.figures.render(self.figure_program, instances=len(sprites))
        self.ctx.enable(self.ctx.BLEND)


def _flat(rows, count, width):
    return [v for row in rows for v in row] + [0.0] * ((count - len(rows)) * width)
