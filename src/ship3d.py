"""Корабль в объёме: по мотивам спрайта spaceship.png, виден с любой стороны.

Это божья коровка с большой головой: тело из двух неровных шаров и стеклянная кабина.
Модель рисуется лучами прямо в пиксели холста, поэтому при поворотах пиксель не «плывёт».
Тело плоское (свет и тень), кабина с бликом. Оси корабля: x нос, y верх, z борт к зрителю.
"""
import math

from PIL import Image

OUTLINE = (12, 9, 32)
YELLOW = (232, 214, 60)
BODY = [(28, 29, 40), (46, 49, 62)]
SEAM = [(17, 17, 26), (28, 29, 40)]  # полоса между «крыльями»
GLASS = [(22, 38, 52), (34, 56, 70), (52, 92, 104), (150, 214, 214)]
# (материал, центр, радиусы) в долях половины длины
FLAT = 0.7  # вся модель сплюснута по высоте
PARTS = [
    ("body", (-0.26, 0.02, 0.0), (0.76, 0.62, 0.72)),
    ("body", (0.04, -0.08, 0.0), (0.66, 0.5, 0.62)),
    ("glass", (0.34, 0.09, 0.0), (0.43, 0.36, 0.55)),
]


def _side(x, y, sign):
    """Точка на борту тела."""
    (cx, cy, _), (rx, ry, rz) = PARTS[0][1], PARTS[0][2]
    return (x, y, sign * rz * math.sqrt(max(0.0, 1 - ((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2)))


# четыре пятна, по два на крыло
LIGHTS = [_side(x, y, s) for s in (1, -1) for x, y in ((-0.66, 0.16), (-0.02, 0.32))]


def _matrix(yaw, pitch, roll):
    """Поворот корабля плюс взгляд чуть сверху."""
    def rot(axis, degrees):
        c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        i, j = [(1, 2), (2, 0), (0, 1)][axis]
        m = [[float(a == b) for b in range(3)] for a in range(3)]
        m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
        return m

    def mul(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

    return mul(rot(0, 24), mul(rot(2, pitch), mul(rot(1, yaw), rot(0, roll))))


def render(yaw=0.0, pitch=0.0, roll=0.0, length=48, hatch=0.0, door=True, halo=True):
    """Возвращает (картинка, точки): nose, tail, hatch_left, hatch_right в пикселях от центра, y вверх."""
    m = _matrix(yaw, pitch, roll)
    unit = length / 2
    size = int(length * 1.4) | 1
    mid = size // 2
    squash = (1.0, FLAT, 1.0)  # модель -> экран: сначала сплюснуть, потом повернуть
    back = lambda v: [(m[0][i] * v[0] + m[1][i] * v[1] + m[2][i] * v[2]) / squash[i] for i in range(3)]
    fwd = lambda v: [m[i][0] * v[0] + m[i][1] * v[1] * FLAT + m[i][2] * v[2] for i in range(3)]
    ray = back((0, 0, -1))
    light = (0.45, 0.72, 0.53)
    img = Image.new("RGBA", (size, size))
    px = img.load()
    owner, depth = {}, {}
    parts = []  # всё, что не зависит от пикселя, считается один раз
    rx, ry, rz = ray
    for n, (_, c, r) in enumerate(PARTS):
        vx, vy, _z = fwd(c)
        a, b, d = rx / r[0], ry / r[1], rz / r[2]
        parts.append((n, mid + vx * unit, mid - vy * unit, (max(r) * unit + 1) ** 2,
                      c[0], c[1], c[2], 1 / r[0], 1 / r[1], 1 / r[2], a, b, d, a * a + b * b + d * d))
    (m00, m01, m02), (m10, m11, m12), (m20, m21, m22) = m
    sqrt = math.sqrt

    for iy in range(size):
        sy = (mid - iy) / unit
        for ix in range(size):
            best = None
            for n, cx, cy, rr, x0, y0, z0, ix_, iy_, iz_, va, vb, vc, vv in parts:
                if (ix - cx) * (ix - cx) + (iy - cy) * (iy - cy) > rr:
                    continue
                if best is None:
                    sx = (ix - mid) / unit
                    ox = m00 * sx + m10 * sy + m20 * 4.0
                    oy = (m01 * sx + m11 * sy + m21 * 4.0) / FLAT
                    oz = m02 * sx + m12 * sy + m22 * 4.0
                    best = (1e9, -1)
                px_, py_, pz_ = (ox - x0) * ix_, (oy - y0) * iy_, (oz - z0) * iz_
                half = px_ * va + py_ * vb + pz_ * vc
                disc = half * half - vv * (px_ * px_ + py_ * py_ + pz_ * pz_ - 1)
                if disc >= 0:
                    t = (-half - sqrt(disc)) / vv
                    if t < best[0]:
                        best = (t, n)
            if best is None or best[1] < 0:
                continue
            t, n = best
            origin = (ox, oy, oz)
            material, c, r = PARTS[n]
            x, y, z = hit = [origin[i] + t * ray[i] for i in range(3)]
            normal = fwd([(hit[i] - c[i]) / r[i] ** 2 for i in range(3)])
            norm = math.sqrt(sum(v * v for v in normal))
            lit = sum(normal[i] * light[i] for i in range(3)) / norm
            if material == "glass":
                color = GLASS[0 if lit < 0.05 else 1 if lit < 0.5 else 2 if lit < 0.86 else 3]
            else:
                level = int(lit > 0.35)
                color = SEAM[level] if abs(z) < 0.08 and y > 0 else BODY[level]
                if door and z > 0 and -0.46 < x < 0.26 and -0.52 < y < 0.24:  # люк на борту
                    if y > 0.24 - 0.76 * hatch:
                        color = (170, 250, 220)  # ровный бирюзовый свет
                    elif min(x + 0.46, 0.26 - x, 0.24 - y) < 1.6 / length:
                        color = OUTLINE
                if x < -0.97 and abs(y) < 0.13:
                    color = (130, 235, 200)  # сопло
                if any((x - a) ** 2 + (y - b) ** 2 + (z - d) ** 2 < 0.014 for a, b, d in LIGHTS):
                    color = YELLOW
            px[ix, iy] = (*color, 255)
            owner[ix, iy], depth[ix, iy] = material, t

    edges = []
    for iy in range(size):
        for ix in range(size):
            near = [(ix + dx, iy + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
            if (ix, iy) not in owner:
                if any(q in owner for q in near):
                    edges.append((ix, iy))
            elif any(q in owner and owner[q] != owner[ix, iy] and depth[q] < depth[ix, iy] - 0.04 for q in near):
                edges.append((ix, iy))
    for q in edges:
        px[q] = (*OUTLINE, 255)

    # ореолы и яркая середина у видимых огней
    glow = Image.new("RGBA", img.size)
    hp = glow.load()
    cores = []
    reach = max(1, length // 24)
    for point in LIGHTS:
        vx, vy, vz = fwd(point)
        ix, iy = round(mid + vx * unit), round(mid - vy * unit)
        if (ix, iy) not in owner or px[ix, iy][:3] != YELLOW:
            continue
        cores.append((ix, iy))
        for dx in range(-reach - 1, reach + 2):
            for dy in range(-reach - 1, reach + 2):
                qx, qy = ix + dx, iy + dy
                if 0 <= qx < size and 0 <= qy < size and abs(dx) + abs(dy) <= reach + 1:
                    hp[qx, qy] = (*YELLOW, max(hp[qx, qy][3], 70))
    if halo:
        img.alpha_composite(glow)
    px = img.load()
    for q in cores:
        px[q] = (255, 252, 150, 255)

    def anchor(point):
        vx, vy, _ = fwd(point)
        return (vx * unit, vy * unit)

    points = {"nose": anchor((0.78, 0.04, 0)), "tail": anchor((-1.02, 0.02, 0)),
              "hatch_left": anchor(_side(-0.46, -0.5, 1)), "hatch_right": anchor(_side(0.26, -0.5, 1))}
    return img, points
