"""Вращающаяся Земля: шар по развёртке, крупными пикселями, в нужном месте экрана.

Рисуется сразу в окно: пиксель крупный, а двигаться и расти шар может по точкам экрана.
"""
from arcade.gl import geometry
from PIL import Image

FRAGMENT = """#version 330
uniform sampler2D map;      // цвет поверхности; альфа: 1 без облаков, 0.66 дымка, 0.33 облако
uniform vec2 center;        // в точках экрана
uniform float radius;       // в крупных пикселях
uniform float factor;       // точек экрана в крупном пикселе
uniform float spin;         // долгота центра, радианы
uniform float tilt;         // широта центра
uniform float drift;        // насколько облака обогнали поверхность
out vec4 color;

float bayer(ivec2 p) {
    int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
    return (float(m[((p.y % 4 + 4) % 4) * 4 + (p.x % 4 + 4) % 4]) + 0.5) / 16.0;
}

vec2 uv(vec3 v, float lon) {
    return vec2(fract((atan(v.x, v.z) + lon) / 6.2831853 + 0.5), 0.5 - asin(clamp(v.y, -1.0, 1.0)) / 3.14159265);
}

void main() {
    vec2 cell = floor((gl_FragCoord.xy - center) / factor);
    vec2 p = (cell + 0.5) / radius;
    float r = length(p);
    float dither = bayer(ivec2(cell));
    if (r > 1.0) {  // атмосфера: кольцо в несколько ступеней
        float glow = max(0.0, 1.0 - (r - 1.0) * radius / 9.0);
        glow = floor(glow * 4.0 + dither) / 4.0;
        if (glow <= 0.0) discard;
        color = vec4(0.35, 0.63, 0.94, glow * 0.6);
        return;
    }
    vec3 v = vec3(p, sqrt(1.0 - r * r));
    float c = cos(tilt), s = sin(tilt);
    v = vec3(v.x, v.y * c + v.z * s, v.z * c - v.y * s);
    vec3 surface = texture(map, uv(v, spin)).rgb;
    float cloud = texture(map, uv(v, spin + drift)).a;
    if (cloud < 0.5) surface = vec3(0.91, 0.93, 0.97);
    else if (cloud < 0.8) surface = mix(surface, vec3(0.65, 0.74, 0.88), 0.7);
    if (p.x * p.x + p.y * p.y > 0.86) surface = mix(surface, vec3(0.45, 0.68, 0.96), 0.45);  // дымка у края
    float sun = dot(vec3(p, sqrt(1.0 - r * r)), normalize(vec3(-0.45, 0.35, 0.82)));
    // ночная сторона ступенями; дизеринг только на стыках ступеней
    float shade = clamp(floor(sun * 3.2 + 0.5 + (dither - 0.5) * 0.4) / 3.0, 0.0, 1.0);
    color = vec4(surface * mix(vec3(0.16, 0.2, 0.36), vec3(1.0), shade), 1.0);
}
"""


class Earth:
    def __init__(self, ctx):
        self.ctx = ctx
        image = Image.open("resources/cutscene/earth_map.png").convert("RGBA")
        self.map = ctx.texture(image.size, components=4, data=image.tobytes(),
                               filter=(ctx.NEAREST, ctx.NEAREST))
        self.quad = geometry.quad_2d_fs()
        self.program = ctx.program(vertex_shader="""#version 330
            in vec2 in_vert;
            void main() { gl_Position = vec4(in_vert, 0.0, 1.0); }""", fragment_shader=FRAGMENT)

    def draw(self, center, radius, factor, spin, tilt=-0.25, drift=0.0):
        program = self.program
        program["center"] = round(center[0]), round(center[1])
        program["radius"], program["factor"] = radius, factor
        program["spin"], program["tilt"], program["drift"] = spin, tilt, drift
        self.map.use(0)
        self.ctx.enable(self.ctx.BLEND)
        self.ctx.blend_func = self.ctx.BLEND_DEFAULT
        self.quad.render(program)
