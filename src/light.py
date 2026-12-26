"""Пиксельный свет из дверного проёма.

Шейдер рисует прямо в холст, поэтому пятно света состоит из тех же пикселей, что и
картинка: яркость ступенями, переходы дизерингом, без гладких градиентов.
"""
from arcade.gl import geometry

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
