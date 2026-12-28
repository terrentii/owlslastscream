"""Тот же мир в объёме для вида с дрона: земля, здания-коробки, объёмные модели из кубиков
(корабль, вещи города — `src/voxels.py`), ёлки крест-накрест и спрайты, как в Doom: пришельцы
и лагерное оборудование всегда повёрнуты к камере.

Геометрия строится один раз при запуске дрона, рисуется двумя вызовами в маленький буфер —
пиксель получается крупный, как в старых играх.
"""
import math
import random
from array import array
from functools import lru_cache

from arcade.gl import BufferDescription, geometry
from PIL import Image, ImageDraw
from pyglet.math import Mat4, Vec3

from src import station, voxels
from src.city import ART
from src.crew import PAD
from src.flight import solids
from src.registry import ALIEN_IDLE_RIGHT_PATH
from src.pixel import WORLD_SCALE

X0, Y0, X1, Y1 = -5200, -5200, 15400, 5900   # что видно с высоты
GROUND_STEP = 6                               # единиц мира в пикселе картинки земли
ATLAS = 2048
ROWS = 360                                    # строк в картинке камеры
SKY = (0.055, 0.075, 0.15)
MAX_LIGHTS = 64

STORM = (0.36, 0.42, 0.58)   # цвет пурги
# где есть что показывать: лес вокруг поляны и город; за их краями стоит пурга
LAND = [(-4960, -5240, 6240, 5960), (5200, -2400, 17800, 5600)]
FAR = 60000                  # земля тянется далеко за края, чтобы под пургой не было пустоты

VERTEX = """#version 330
uniform mat4 vp;
in vec3 in_pos; in float in_off; in vec2 in_uv;
out vec2 uv; out vec3 spot; out float far; out float solid_color;
void main() {
    spot = in_pos; uv = in_uv; solid_color = in_off;
    gl_Position = vp * vec4(in_pos, 1.0);
    far = gl_Position.w;
}
"""
NOISE = """
const float SNOW_CELL = 48.0;   // клетка пурги на земле и стенах, в точках мира
const float SKY_CELL = 0.014;   // клетка пурги на небе, в радианах
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
// пурга как в игре: несколько ровных тонов, переход между ними дизерингом по клеткам
float stepped(float v, vec2 cell) {
    ivec2 c = ivec2(mod(cell, 4.0));
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return floor(v * 4.0 + (float(m[c.y * 4 + c.x]) + 0.5) / 16.0) / 4.0;
}
"""
FRAGMENT = """#version 330
uniform sampler2D image; uniform vec4 lights[64]; uniform vec3 colors[64]; uniform int count;
uniform vec3 sky; uniform vec3 storm; uniform vec4 land[2]; uniform float time; uniform vec3 eye;
in vec2 uv; in vec3 spot; in float far; in float solid_color; out vec4 color;
""" + NOISE + """
void main() {
    vec4 albedo = texture(image, uv);
    if (albedo.a < 0.5) discard;
    vec3 result = albedo.rgb;
    bool glows = distance(result, vec3(1.0, 0.99, 0.59)) < 0.03 || distance(result, vec3(0.51, 0.92, 0.78)) < 0.03;
    if (!glows) {
        float lit = 0.0, total = 0.0; vec3 tint = vec3(0.0);
        for (int i = 0; i < count; i++) {
            float f = smoothstep(0.0, 1.0, 1.0 - distance(spot.xy, lights[i].xy) / lights[i].z);
            f *= max(0.0, 1.0 - spot.z / 1100.0);
            lit = 1.0 - (1.0 - lit) * (1.0 - f * 0.8); tint += colors[i] * f; total += f;
        }
        vec3 glow = tint / max(total, 0.001);
        // модели (in_off = 1) почти в своих цветах, земля и стены — в ночи
        result *= solid_color > 0.5 ? mix(vec3(0.80, 0.83, 0.95), glow * 1.15, lit * 0.6)
                                    : mix(vec3(0.50, 0.56, 0.74), glow * 1.08, lit);
    }
    float inside = -1e9;
    for (int i = 0; i < 2; i++)
        inside = max(inside, min(min(spot.x - land[i].x, land[i].z - spot.x), min(spot.y - land[i].y, land[i].w - spot.y)));
    // вдали клетки крупнее (ступенями вдвое), иначе они меньше пикселя и рябят
    float side = SNOW_CELL * exp2(max(0.0, ceil(log2(far * SKY_CELL / SNOW_CELL))));
    vec3 cell = floor(spot / side + 0.01);
    vec2 middle = (cell.xy + 0.5) * side;
    // узор дизеринга по направлению взгляда, как на небе: на земле вдали он не сплющивается в полосы
    vec3 look = spot - eye;
    vec2 grid = floor(vec2(atan(look.y, look.x), atan(look.z, length(look.xy))) / SKY_CELL);
    float calm = smoothstep(2500.0, 7000.0, far);      // вдали пурга ровная, без пятен
    float drift = noise(middle / 900.0 + vec2(time * 0.9, time * 0.25)) * 0.65
                + noise(middle / 250.0 + vec2(time * 2.6, -time * 0.5)) * 0.35;
    float blizzard = stepped(1.0 - smoothstep(0.0, 1500.0, inside - (drift - 0.5) * 800.0), grid);
    float fog = stepped(smoothstep(3500.0, 17000.0, far), grid);
    result = mix(result, mix(sky, storm, 0.45), glows ? fog * 0.5 : fog);
    // прозрачность — пометка для обводки: 0 небо, 0.75 модель, 1 всё прочее
    // 1 — модель из кубиков (обводится), 2 — спрайт (обводка уже нарисована)
    color = vec4(mix(result, storm * mix(0.85 + 0.3 * stepped(drift, grid), 1.0, calm), blizzard), solid_color > 0.5 && solid_color < 1.5 ? 0.75 : 1.0);
}
"""
# вывод картинки: небо с пургой у горизонта и помехи ультразвуковой передачи
LINK = """#version 330
uniform sampler2D image; uniform vec3 sky; uniform vec3 storm; uniform float time; uniform float static_;
uniform float yaw; uniform float pitch; uniform float tan_half; uniform vec2 size;
in vec2 uv; out vec4 color;
""" + NOISE + """
bool model(vec2 p) { float a = texture(image, p).a; return a > 0.6 && a < 0.9; }
vec3 at(vec2 p) {
    vec4 c = texture(image, p);
    vec2 px = 1.0 / size;
    // чёрный контур вокруг фигур и предметов, как на рисунках
    if (!model(p) && (model(p + vec2(px.x, 0.0)) || model(p - vec2(px.x, 0.0))
                      || model(p + vec2(0.0, px.y)) || model(p - vec2(0.0, px.y))))
        return vec3(0.03, 0.02, 0.05);
    if (c.a > 0.5) return c.rgb;
    float height = pitch + atan((p.y - 0.5) * 2.0 * tan_half);       // под каким углом смотрит пиксель
    float around = yaw - atan((p.x - 0.5) * 2.0 * tan_half * size.x / size.y);
    vec2 cell = floor(vec2(around, height) / SKY_CELL);
    vec2 middle = (cell + 0.5) * SKY_CELL;
    float drift = noise(vec2(middle.x * 7.0 + time * 1.4, middle.y * 22.0 - time * 0.4));
    float wall = stepped(1.0 - smoothstep(0.0, 0.2, middle.y - (drift - 0.5) * 0.12), cell);
    return mix(sky, storm * (0.8 + 0.35 * stepped(drift, cell)), wall);
}
void main() {
    vec2 pixel = 1.0 / size;
    float row = floor(uv.y * size.y), tick = floor(time * 14.0);
    float power = 0.45 + static_;                                    // лёгкий флёр есть всегда
    // доплер: строки дрожат, изредка целая полоса уезжает вбок
    float shift = (hash(vec2(row, tick)) - 0.5) * 0.7 * power;
    float band = floor(uv.y * 14.0 + time * 0.7);
    shift += step(0.965 - 0.08 * static_, hash(vec2(band, floor(time * 3.0)))) * 5.0 * power;
    vec2 p = uv + vec2(shift * pixel.x, 0.0);
    // ошибки передачи: отдельные блоки приходят крупнее
    vec2 block = floor(uv * size / 8.0);
    if (hash(block + tick * 0.37) > 0.995 - 0.05 * static_) p = (floor(p * size / 4.0) + 0.5) * 4.0 * pixel;
    // цвета идут на разных частотах и расходятся
    float apart = pixel.x * (0.8 + 1.5 * static_);
    vec3 result = vec3(at(p + vec2(apart, 0.0)).r, at(p).g, at(p - vec2(apart, 0.0)).b);
    // многолучёвость: запоздавшее эхо сигнала двоит картинку
    result = mix(result, at(p - vec2(pixel.x * 7.0, pixel.y)), 0.14 * power + 0.04);
    result = floor(result * 40.0 + hash(uv * size + tick)) / 40.0;    // мало оттенков и зерно
    result *= 1.0 - 0.07 * smoothstep(0.85, 1.0, sin(uv.y * 6.0 - time * 2.2));
    color = vec4(result, 1.0);
}
"""


class Atlas:
    def __init__(self):
        self.image = Image.new("RGBA", (ATLAS, ATLAS))
        self.slots, self.shelf = {}, [0, 0, 0]

    def add(self, key, picture):
        """Кладёт картинку и возвращает её место в долях: (u0, v0, u1, v1)."""
        if key not in self.slots:
            x, y, tall = self.shelf
            if x + picture.width > ATLAS:
                x, y, tall = 0, y + tall, 0
            assert y + picture.height <= ATLAS, "атлас 3D переполнен"
            self.image.paste(picture, (x, y))
            self.shelf = [x + picture.width + 1, y, max(tall, picture.height + 1)]
            self.slots[key] = (x / ATLAS, y / ATLAS, (x + picture.width) / ATLAS, (y + picture.height) / ATLAS)
        return self.slots[key]


def quad(out, corners, uv, offsets=(0, 0, 0, 0)):
    """offsets: 1 — модель из кубиков, 2 — спрайт; обе светятся мягче, в своих цветах."""
    """corners: низ-лево, низ-право, верх-право, верх-лево."""
    u0, v0, u1, v1 = uv
    spots = ((u0, v1), (u1, v1), (u1, v0), (u0, v0))
    for i in (0, 1, 2, 0, 2, 3):
        out.extend((*corners[i], offsets[i], *spots[i]))


def crossed(out, atlas, picture, key, x, y):
    """Ёлка: две неподвижные плоскости крест-накрест."""
    half, h, uv = picture.width * WORLD_SCALE / 2, picture.height * WORLD_SCALE, atlas.add(key, picture)
    quad(out, [(x - half, y, 0), (x + half, y, 0), (x + half, y, h), (x - half, y, h)], uv)
    quad(out, [(x, y - half, 0), (x, y + half, 0), (x, y + half, h), (x, y - half, h)], uv)


def solid_model(out, atlas, faces, x, y, mark=1):
    """Модель из кубиков: каждая грань красится одним пикселем палитры."""
    for corners, color in faces:
        u0, v0, u1, v1 = atlas.slots.get(color) or atlas.add(color, Image.new("RGBA", (3, 3), (*color, 255)))
        u, v = (u0 + u1) / 2, (v0 + v1) / 2
        quad(out, [(x + cx, y + cy, cz) for cx, cy, cz in corners], (u, v, u, v), (mark,) * 4)


# как превращать картинку предмета в объём: имя -> (толщина от середины, ровный брусок)
SHAPE = {"console_open0": (10, True), "container": (12, True), "containers": (13, True), "drill_head": (11, True),
         "motor": (10, True), "pipes": (7, True), "drone_box": (8, True), "drone_box_open": (8, True),
         "antenna0": (5, False), "work_lamp": (3, False), "bike0": (9, False), "torch": (3, False),
         "lamp": (3, False), "sign": (2, True), "drone_pad": (4, False), "bench": (6, True),
         "swing": (2, True), "slide": (8, False), "fort": (8, False), "sled": (5, False),
         "snowman": (12, False),
         "booth": (16, True), "transformer_big": (12, False), "transformer_small": (12, False), "fence": (2, True),
         "fence_side": (2, True), "gate": (3, True), "wicket": (2, True), "hole": (2, True),
         "wire_pole": (2, True), "wire_portal": (2, True)}


@lru_cache(maxsize=64)
def prop_faces(name, path):
    depth, flat = SHAPE[name]
    return voxels.mesh(voxels.puffy(Image.open(path).convert("RGBA"), depth, flat), WORLD_SCALE)


FACING = -math.pi / 2  # все стоят лицом к югу, как на земле
# сектор вокруг пришельца (по 45°, от взгляда спереди против часовой) -> какой его вид показать
VIEWS = ("front", "q_left", "left", "left", "back", "right", "right", "q_right")


def view_of(eye, spot):
    """Какой стороной пришелец в точке spot виден камере из eye."""
    angle = math.atan2(eye[1] - spot[1], eye[0] - spot[0]) - FACING
    return VIEWS[round(angle / (math.pi / 4)) % 8]


def alien_views(name):
    front = {"sor": "alien_sor/sor_light", "ness": "alien_ness/ness_small", "urk": "alien_urk/small/suit_idle0"}
    paths = {"front": ALIEN_IDLE_RIGHT_PATH if name == "hero" else f"resources/persons/{front[name]}.png"}
    for view in ("left", "back", "right", "q_left", "q_right"):
        half = name == "hero" and view.startswith("q_")  # у героя вполоборота нет
        paths[view] = paths["front"] if half else f"resources/persons/turn/{name}_{view}.png"
    return {view: Image.open(path).convert("RGBA") for view, path in paths.items()}


@lru_cache(maxsize=1)
def ship_faces():
    model, step = voxels.ship()
    return voxels.mesh(model, step * WORLD_SCALE)


def roof_texture(base, rim, seed):
    """Крыша: тёмный край, чтобы дом не сливался с землёй, наметённый снег и трубы."""
    rng = random.Random(seed)
    image = Image.new("RGBA", (96, 64), (*base, 255))
    d = ImageDraw.Draw(image)
    for _ in range(46):
        x, y = rng.randrange(90), rng.randrange(60)
        d.ellipse([x, y, x + rng.randint(4, 16), y + rng.randint(2, 6)],
                  fill=(*(min(255, v + rng.choice((18, 34))) for v in base), 255))
    for _ in range(3):
        x, y = rng.randrange(10, 80), rng.randrange(8, 48)
        d.rectangle([x, y, x + 6, y + 6], fill=(74, 62, 74, 255), outline=(20, 16, 30, 255))
    d.rectangle([0, 0, 95, 63], outline=(*rim, 255), width=4)
    d.rectangle([0, 0, 95, 63], outline=(20, 16, 30, 255))
    return image


def mound(width, height):
    """Низкий сугроб из кубиков."""
    model, a, b, c = {}, width / 2, width * 0.2, height * 0.45
    for x in range(-int(a), int(a) + 1):
        for y in range(-int(b), int(b) + 1):
            for z in range(int(c) + 1):
                if (x / a) ** 2 + (y / b) ** 2 + (z / c) ** 2 <= 1:
                    model[x, y, z] = ((198, 208, 236) if z > c * 0.45 else (160, 174, 214),) * 6
    return model


ROOFS = {"shop": ((60, 60, 78), (228, 234, 248)), "grocery": ((112, 96, 84), (228, 234, 248)),
         "school": ((150, 160, 190), (232, 228, 220))}  # (крыша, кромка) — как на рисунках


def crooked(x, y, z):
    """Перекос дома: сдвиг точки зависит только от неё самой, поэтому стены не расходятся."""
    lift = min(1.0, z / 160)  # у земли ровнее
    return (x + lift * (13 * math.sin(z / 97 + y / 171) + 7 * math.sin(x / 83 + z / 41)),
            y + lift * (11 * math.sin(z / 113 + x / 149)),
            z + lift * (10 * math.sin(x / 101 + y / 67) + 6 * math.sin(x / 47)))


def wall(out, corners, uv, across=8, up=5):
    """Четырёхугольник, порезанный на кусочки и покошенный: линии чуть гуляют."""
    u0, v0, u1, v1 = uv
    a, b, c, d = corners  # низ-лево, низ-право, верх-право, верх-лево

    def point(i, j):
        s, t = i / across, j / up
        return crooked(*((a[n] * (1 - s) + b[n] * s) * (1 - t) + (d[n] * (1 - s) + c[n] * s) * t for n in range(3)))

    def cell(i, j):
        return u0 + (u1 - u0) * i / across, v1 + (v0 - v1) * j / up

    for i in range(across):
        for j in range(up):
            (ua, va), (ub, vb) = cell(i, j), cell(i + 1, j + 1)
            quad(out, [point(i, j), point(i + 1, j), point(i + 1, j + 1), point(i, j + 1)], (ua, vb, ub, va))


def building(out, atlas, name, x0, x1, y0, y1, height, roof):
    front = atlas.add(f"{name}_front", Image.open(f"{ART}3d/{name}_front.png").convert("RGBA"))
    side = atlas.add(f"{name}_side", Image.open(f"{ART}3d/{name}_side.png").convert("RGBA"))
    house = name.startswith("house")
    west = atlas.add("roof_west", roof_texture((196, 206, 232), (132, 74, 70), 1))
    east = atlas.add("roof_east", roof_texture((150, 162, 198), (104, 56, 60), 2))
    base, rim = ROOFS.get(name, ((128, 138, 170), (52, 50, 70)))
    flat = atlas.add(f"roof_{name.split('_')[0]}", roof_texture(base, rim, 3))
    top = height + (roof if house else 0)
    wall(out, [(x0, y0, 0), (x1, y0, 0), (x1, y0, top), (x0, y0, top)], front)
    wall(out, [(x1, y1, 0), (x0, y1, 0), (x0, y1, top), (x1, y1, top)], front if house else side)
    wall(out, [(x1, y0, 0), (x1, y1, 0), (x1, y1, height), (x1, y0, height)], side)
    wall(out, [(x0, y1, 0), (x0, y0, 0), (x0, y0, height), (x0, y1, height)], side)
    if house:
        middle, eave, over = (x0 + x1) / 2, height - 6, 24
        wall(out, [(x0 - over, y0 - over, eave), (x0 - over, y1 + over, eave), (middle, y1 + over, top + 8),
                   (middle, y0 - over, top + 8)], west)
        wall(out, [(x1 + over, y1 + over, eave), (x1 + over, y0 - over, eave), (middle, y0 - over, top + 8),
                   (middle, y1 + over, top + 8)], east)
    else:
        wall(out, [(x0, y0, height), (x1, y0, height), (x1, y1, height), (x0, y1, height)], flat)


def ground_image(game):
    """Всё, что лежит на снегу, одной картинкой."""
    size = (X1 - X0) // GROUND_STEP, (Y1 - Y0) // GROUND_STEP
    image = Image.new("RGBA", size)
    tile = Image.open("resources/pixel/snow.png").convert("RGBA")
    tile = tile.resize((tile.width // 2, tile.height // 2), Image.Resampling.NEAREST)
    for x in range(0, size[0], tile.width):
        for y in range(0, size[1], tile.height):
            image.paste(tile, (x, y))
    for sprite in [*game.camps.ground, *game.town.ground]:
        part = sprite.texture.image.convert("RGBA")
        k = WORLD_SCALE / GROUND_STEP
        part = part.resize((max(1, round(part.width * k)), max(1, round(part.height * k))), Image.Resampling.NEAREST)
        x = round((sprite.center_x - X0) / GROUND_STEP - part.width / 2)
        y = round((Y1 - sprite.center_y) / GROUND_STEP - part.height / 2)
        image.alpha_composite(part, (max(0, x), max(0, y)))
    return image


class World3D:
    def __init__(self, window):
        self.window, self.ctx = window, window.ctx

    def build(self, game):
        """Постройка мира по шагам (несколько секунд): отдаёт долю готового для шкалы загрузки."""
        window, ctx = self.window, self.ctx
        atlas, out = Atlas(), array("f")
        yield 0.02

        for name, x0, x1, y0, y1, height, roof in solids():
            building(out, atlas, name, x0, x1, y0, y1, height, roof)
        yield 0.08
        trees = self.trees = [t for cell in game.forest.cells.values() for t in cell]
        for tree in trees:
            crossed(out, atlas, tree.texture.image.convert("RGBA"), tree.texture.image_data.hash,
                    tree.center_x, tree.base)

        yield 0.2

        # во что дрон упирается: (x, y, полуширина, полуглубина, высота)
        solid = self.obstacles = [(t.center_x, t.base, t.width * 0.25, t.width * 0.25, t.height * 0.9) for t in trees]

        def block(x, y, width, height, deep=0.5):
            solid.append((x, y, width / 2, width / 2 * deep, height))

        def place(name, path, sprite):
            if not name.startswith("wire"):     # картинка с проводами широкая, а стоит только столб
                block(sprite.center_x, sprite.bottom, sprite.width * 0.9, sprite.height)
            solid_model(out, atlas, prop_faces(name, path), sprite.center_x, sprite.bottom)

        town = game.town
        torch = voxels.mesh(voxels.puffy(game.torch_list[0].texture.image.convert("RGBA"), 3), WORLD_SCALE)
        for sprite in game.torch_list:
            solid_model(out, atlas, torch, sprite.center_x, sprite.bottom)
            block(sprite.center_x, sprite.bottom, sprite.width * 0.7, sprite.height, 1.0)
        place("sign", "resources/pixel/sign.png", game.sign)
        for n, (sprite, (name, path)) in enumerate(zip(town.scenery, town.scenery_art)):
            if n % 4 == 0:
                yield 0.25 + 0.4 * n / len(town.scenery)
            if name.startswith("bank"):
                wide, high = sprite.texture.width, sprite.texture.height
                solid_model(out, atlas, voxels.mesh(mound(wide, high), WORLD_SCALE), sprite.center_x, sprite.bottom, mark=2)
                block(sprite.center_x, sprite.bottom, wide * WORLD_SCALE, high * 0.45 * WORLD_SCALE, 0.4)
            elif name not in station.FLAT:
                place(name, path, sprite)
        for name, (x0, y0), (x1, y1) in town.station.walls():
            picture = Image.open(f"{station.ART}{name}.png").convert("RGBA")
            if picture.width == 48:                      # у звена по краям картинки пусто
                picture = picture.crop((3, 0, 45, picture.height))
            high = picture.height * WORLD_SCALE
            quad(out, [(x0, y0, 0), (x1, y1, 0), (x1, y1, high), (x0, y0, high)], atlas.add(f"wall_{name}", picture))
            solid.append(((x0 + x1) / 2, (y0 + y1) / 2, max(8, abs(x1 - x0) / 2), max(8, abs(y1 - y0) / 2), high))
        yield 0.65
        solid_model(out, atlas, ship_faces(), 0, 0)
        hull, step = voxels.ship()
        low, high = zip(*((min(axis), max(axis)) for axis in zip(*hull)))
        k = step * WORLD_SCALE
        solid.append(((low[0] + high[0]) / 2 * k, (low[1] + high[1]) / 2 * k,
                      (high[0] - low[0]) / 2 * k, (high[1] - low[1]) / 2 * k, high[2] * k))
        yield 0.85

        # спрайты: (x, y подножия, {вид: место в атласе, размер в мире})
        def cell(key, picture):
            return atlas.add(key, picture), picture.width * WORLD_SCALE, picture.height * WORLD_SCALE

        def upright(name, sprite):
            picture = Image.open(f"resources/camps/{name}.png").convert("RGBA")
            return sprite.center_x, sprite.bottom, {None: cell(name, picture)}

        self.sprites = [upright(name, sprite) for name, sprite in game.camps.props.items()]
        self.sprites += [upright("drone_box_open", game.crew.box), upright("drone_pad", game.crew.pad)]
        spots = [(name, sprite.center_x, sprite.bottom) for name, sprite in
                 (("ness", game.ness), ("sor", game.sor), ("urk", game.urk))]
        spots.append(("hero", PAD[0], PAD[1] - 60))  # герой остался у пульта
        for name, x, y in spots:
            views = alien_views(name)
            self.sprites.append((x, y, {view: cell(f"{name}_{view}", picture) for view, picture in views.items()}))
            block(x, y, views["front"].width * WORLD_SCALE * 0.8, views["front"].height * WORLD_SCALE, 0.7)

        for x, y, looks in self.sprites[:len(game.camps.props) + 1]:  # оборудование и ящик; на площадку садятся
            _, width, height = looks[None]
            block(x, y, width * 0.8, height)

        self.atlas = ctx.texture(atlas.image.size, components=4, data=atlas.image.tobytes(),
                                 filter=(ctx.NEAREST, ctx.NEAREST))
        yield 0.9
        self.land = ground_image(game)
        yield 0.97
        self.ground = ctx.texture(self.land.size, components=4, data=self.land.tobytes(),
                                  filter=(ctx.NEAREST, ctx.NEAREST))
        floor = array("f")
        # земля под пургой тянется далеко: за картой берётся краевой снег
        wide, tall = X1 - X0, Y1 - Y0
        quad(floor, [(X0 - FAR, Y0 - FAR, 0), (X1 + FAR, Y0 - FAR, 0), (X1 + FAR, Y1 + FAR, 0), (X0 - FAR, Y1 + FAR, 0)],
             (-FAR / wide, -FAR / tall, 1 + FAR / wide, 1 + FAR / tall))
        self.program = ctx.program(vertex_shader=VERTEX, fragment_shader=FRAGMENT)
        self.meshes = [(self._mesh(floor), self.ground, len(floor) // 6), (self._mesh(out), self.atlas, len(out) // 6)]
        self.blit = ctx.program(
            vertex_shader="""#version 330
                in vec2 in_vert; in vec2 in_uv; out vec2 uv;
                void main() { gl_Position = vec4(in_vert, 0.0, 1.0); uv = in_uv; }""",
            fragment_shader=LINK)
        self.blit["sky"], self.blit["storm"] = SKY, STORM
        self.screen_quad = geometry.quad_2d_fs()
        self.live = ctx.buffer(reserve=len(self.sprites) * 6 * 6 * 4)  # спрайты: заново каждый кадр
        self.live_mesh = ctx.geometry([BufferDescription(self.live, "3f 1f 2f", ["in_pos", "in_off", "in_uv"])],
                                      mode=ctx.TRIANGLES)
        self.size = None

        lights = [(l.x, l.y, l.radius * 1.4, l.color) for l in
                  [*game.torch_lights, *game.camps.lights, *town.lights] if l.strength >= 1][:MAX_LIGHTS]
        self.program["count"] = len(lights)
        pad = MAX_LIGHTS - len(lights)
        self.program["lights"] = [v for x, y, r, _ in lights for v in (x, y, r, 0)] + [0.0] * 4 * pad
        self.program["colors"] = [v for *_, color in lights for v in color] + [0.0] * 3 * pad
        self.program["sky"], self.program["storm"] = SKY, STORM
        self.program["land"] = [float(v) for rect in LAND for v in rect]

    def _mesh(self, data):
        buffer = self.ctx.buffer(data=data)
        return self.ctx.geometry([BufferDescription(buffer, "3f 1f 2f", ["in_pos", "in_off", "in_uv"])],
                                 mode=self.ctx.TRIANGLES)

    def _target(self):
        width, height = self.window.get_framebuffer_size()
        factor = max(2, round(height / ROWS))
        size = math.ceil(width / factor), math.ceil(height / factor)
        if size != self.size:
            self.size = size
            self.picture = self.ctx.texture(size, components=4, filter=(self.ctx.NEAREST, self.ctx.NEAREST))
            self.target = self.ctx.framebuffer(color_attachments=[self.picture],
                                               depth_attachment=self.ctx.depth_texture(size))

    def _sprites(self, flight):
        """Спрайты поворачиваются к камере, пришельцы — нужной стороной."""
        data = array("f")
        rx, ry = math.sin(flight.yaw), -math.cos(flight.yaw)
        for x, y, views in self.sprites:
            uv, wide, high = views[None] if None in views else views[view_of((flight.x, flight.y), (x, y))]
            left, right = (x - rx * wide / 2, y - ry * wide / 2), (x + rx * wide / 2, y + ry * wide / 2)
            quad(data, [(*left, 0), (*right, 0), (*right, high), (*left, high)], uv, (2, 2, 2, 2))
        self.live.write(data)
        self.atlas.use(0)
        self.live_mesh.render(self.program, vertices=len(data) // 6)

    def draw(self, flight, clock=0.0, static=0.0):
        """static: 0..1 — насколько плоха связь: помех на картинке тем больше."""
        self._target()
        ctx = self.ctx
        eye = Vec3(flight.x, flight.y, flight.z)
        aspect = self.size[0] / self.size[1]
        matrix = Mat4.perspective_projection(aspect, 20, 40000, flight.fov) @ \
            Mat4.look_at(eye, eye + Vec3(*flight.forward()), Vec3(0, 0, 1))
        self.program["vp"] = matrix
        self.program["time"] = clock % 1000
        self.program["eye"] = tuple(eye)
        previous = ctx.viewport
        self.target.use()
        self.target.clear(color_normalized=(*SKY, 0.0), depth=1.0)  # прозрачное — это небо
        ctx.enable(ctx.DEPTH_TEST)
        ctx.disable(ctx.BLEND)
        for mesh, texture, count in self.meshes:
            texture.use(0)
            mesh.render(self.program, vertices=count)
        self._sprites(flight)
        ctx.disable(ctx.DEPTH_TEST)
        ctx.screen.use()
        ctx.viewport = (0, 0, *self.window.get_framebuffer_size())
        self.picture.use(0)
        self.blit["time"], self.blit["static_"] = clock % 1000, min(1.0, static)
        self.blit["yaw"], self.blit["pitch"] = flight.yaw, flight.pitch
        self.blit["tan_half"] = math.tan(math.radians(flight.fov) / 2)
        self.blit["size"] = self.size
        self.screen_quad.render(self.blit)
        ctx.enable(ctx.BLEND)
        ctx.viewport = previous


