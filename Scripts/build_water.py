"""Материалы воды (река с течением, водопад), латуни колокольчиков и меловой доски.

Запуск: Tools -> Execute Python Script. Потом dress_level.py, он их назначает.
Текстур для воды нет: волны и пена считаются в коде материала.
"""
import os

import unreal

lib = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary

NOISE = """
struct F {
    float h(float2 p) { return frac(sin(dot(p, float2(12.9898, 78.233))) * 43758.5453); }
    float n(float2 p) {
        float2 i = floor(p), f = frac(p);
        f = f * f * (3 - 2 * f);
        return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y);
    }
    float wave(float2 p, float t) {
        return n((p + float2(0, -t * 70)) / 180) + 0.5 * n((p + float2(t * 14, -t * 110)) / 70)
             + 0.25 * n((p + float2(-t * 20, -t * 90)) / 29);
    }
} f;
"""

FLOW = """
float2 p = WP.xy;
float w = f.wave(p, T) / 1.75;
float2 q = p + float2(f.n((p + float2(0, -T * 40)) / 260) - 0.5, f.n((p + float2(9, -T * 55)) / 190) - 0.5) * 150;
float3 col = lerp(float3(0.022, 0.018, 0.005), float3(0.07, 0.054, 0.015), smoothstep(0.2, 0.8, w));
float band = f.n(float2(q.x / 85, (q.y - T * 95) / 640)) * 0.6 + f.n(float2(q.x / 31 + 5, (q.y - T * 130) / 260)) * 0.4;
col = lerp(col, float3(0.12, 0.092, 0.024), smoothstep(0.45, 0.75, band) * 0.85);
float thread = 1 - abs(f.n(float2(q.x / 46 + 11, (q.y - T * 120) / 300)) * 2 - 1);
float broken = smoothstep(0.45, 0.75, f.n(float2(q.x / 17, (q.y - T * 130) / 55)));
float patch = smoothstep(0.45, 0.7, f.n((p + float2(0, -T * 30)) / 420));
col = lerp(col, float3(0.27, 0.22, 0.095), smoothstep(0.82, 0.98, thread) * broken * (0.5 + 0.5 * patch));
float fleck = smoothstep(0.76, 0.86, f.n((q + float2(0, -T * 100)) / 13)) * patch;
col = lerp(col, float3(0.17, 0.15, 0.05), fleck * 0.3);
"""

RIPPLE = """
float2 p = WP.xy;
float2 g = 0;
float amp[3] = { 0.3, 0.16, 0.08 };
float size[3] = { 130, 61, 27 };
float ang[3] = { 0.35, -0.6, 1.1 };
for (int i = 0; i < 3; i++) {
    float c = cos(ang[i]), s = sin(ang[i]);
    float2x2 R = float2x2(c, -s, s, c);
    float2 q = mul(R, p + float2(0, -T * (70 + 25 * i))) / float2(size[i], size[i] * 1.6);
    float h0 = f.n(q);
    float2 d = float2(f.n(q + float2(0.08, 0)), f.n(q + float2(0, 0.08))) - h0;
    g += mul(d, R) * (amp[i] / 0.08);
}
"""

RIVER_COLOR = NOISE + FLOW + """
return col;
"""

RIVER_NORMAL = NOISE + RIPPLE + """
return normalize(float3(-g * 0.55, 1));
"""

FALL_COLOR = NOISE + """
float s = f.n(float2(WP.x / 26, (WP.z + T * 420) / 520)) * 0.6 + f.n(float2(WP.x / 9, (WP.z + T * 560) / 230)) * 0.4;
return lerp(float3(0.028, 0.022, 0.006), float3(0.13, 0.108, 0.048), smoothstep(0.3, 0.85, s));
"""

RAPIDS_COLOR = NOISE + """
float2 p = WP.xy;
float s = f.n(float2(p.x / 55, (p.y - T * 260) / 190)) * 0.6 + f.n(float2(p.x / 21 + 3, (p.y - T * 380) / 70)) * 0.4;
return lerp(float3(0.035, 0.028, 0.008), float3(0.24, 0.2, 0.09), smoothstep(0.48, 0.82, s));
"""

HASH = """
struct G {
    float h(float3 p) {
        p = frac(p * 0.3183099 + float3(0.71, 0.113, 0.419)) * 17;
        return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
    }
    float n(float3 p) {
        float3 i = floor(p), q = frac(p);
        q = q * q * (3 - 2 * q);
        return lerp(lerp(lerp(h(i), h(i + float3(1,0,0)), q.x), lerp(h(i + float3(0,1,0)), h(i + float3(1,1,0)), q.x), q.y),
                    lerp(lerp(h(i + float3(0,0,1)), h(i + float3(1,0,1)), q.x), lerp(h(i + float3(0,1,1)), h(i + float3(1,1,1)), q.x), q.y), q.z);
    }
} g;
"""

GRASS = """
float3 grass = lerp(float3(0.028, 0.045, 0.012), float3(0.105, 0.095, 0.032), g.n(WP / 420) * 0.7 + g.n(WP / 130) * 0.3);
grass *= 0.75 + 0.5 * g.n(WP / 37);
"""

TRIPLANAR = """
float3 w = pow(abs(N), 4);
w /= w.x + w.y + w.z;
"""

CLIFF_COLOR = HASH + TRIPLANAR + """
float3 c = Tex.Sample(TexSampler, WP.yz / 520).rgb * w.x + Tex.Sample(TexSampler, WP.xz / 520).rgb * w.y
         + Tex.Sample(TexSampler, WP.xy / 520).rgb * w.z;
float grey = dot(c, float3(0.3, 0.59, 0.11));
c = lerp(grey.xxx, c, 0.3) * float3(0.8, 0.76, 0.7);
c *= 0.85 + 0.3 * g.n(WP / 330) + 0.12 * (g.n(WP / float3(900, 900, 90)) - 0.5);
float moss = 0.6 * smoothstep(0.7, 0.95, N.z) * smoothstep(0.42, 0.68, g.n(WP / 190) * 0.7 + g.n(WP / 45) * 0.3);
return lerp(c, float3(0.07, 0.085, 0.035) * (0.7 + 0.8 * g.n(WP / 23)), moss);
"""

CLIFF_NORMAL = TRIPLANAR + """
float2 a = Tex.Sample(TexSampler, WP.yz / 520).rg * 2 - 1;
float2 b = Tex.Sample(TexSampler, WP.xz / 520).rg * 2 - 1;
float2 c = Tex.Sample(TexSampler, WP.xy / 520).rg * 2 - 1;
float3 d = float3(0, a.x, -a.y) * w.x + float3(b.x, 0, -b.y) * w.y + float3(c.x, c.y, 0) * w.z;
return normalize(N + d * 0.65);
"""

# трава: пятна цвета плюс зерно настоящей текстуры, чтобы земля не была гладкой
TERRAIN_NORMAL = TRIPLANAR + """
float2 a = Tex.Sample(TexSampler, WP.xy / 190).rg * 2 - 1;
float2 b = Tex.Sample(TexSampler, WP.xy / 610 + 0.37).rg * 2 - 1;
return normalize(N + float3(a.x + b.x, -a.y - b.y, 0) * 0.75);
"""

# земля: бесшовные поверхности Megascans. Два масштаба одной текстуры прячут повтор плитки
ROAD_COLOR = HASH + TRIPLANAR + """
float3 c = Tex.Sample(TexSampler, WP.yz / 260).rgb * w.x + Tex.Sample(TexSampler, WP.xz / 260).rgb * w.y
         + Tex.Sample(TexSampler, WP.xy / 260).rgb * w.z;       // бока насыпей не тянутся полосами
float3 far = Tex.Sample(TexSampler, WP.xy / 1130 + 0.37).rgb;
c = lerp(c, far, 0.3 * w.z);
c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.75) * float3(0.95, 0.88, 0.76);
return c * (0.75 + 0.5 * g.n(WP / 230));
"""

ROCK_PATH_COLOR = HASH + TRIPLANAR + """
float3 c = Tex.Sample(TexSampler, WP.yz / 300).rgb * w.x + Tex.Sample(TexSampler, WP.xz / 300).rgb * w.y
         + Tex.Sample(TexSampler, WP.xy / 300).rgb * w.z;
c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.3) * float3(0.92, 0.86, 0.76);
return c * (0.7 + 0.5 * g.n(WP / 150) + 0.2 * (g.n(WP / 35) - 0.5));
"""

GRASS_SAMPLE = """
float3 grass = lerp(Tex.Sample(TexSampler, WP.xy / 240).rgb, Tex.Sample(TexSampler, WP.xy / 1270 + 0.41).rgb, 0.4);
grass = lerp(dot(grass, float3(0.3, 0.59, 0.11)).xxx, grass, 0.72) * float3(0.8, 0.76, 0.56);
grass *= 0.65 + 0.5 * g.n(WP / 430) + 0.25 * g.n(WP / 140);
"""

TERRAIN_COLOR = HASH + GRASS_SAMPLE + """
float h = UV.x * 1000 + (g.n(WP / 140) - 0.5) * 110 + (g.n(WP / 40) - 0.5) * 30;
float3 gravel = Gravel.Sample(GravelSampler, WP.xy / 380).rgb * (0.65 + 0.3 * g.n(WP / 260));
gravel = lerp(dot(gravel, float3(0.3, 0.59, 0.11)).xxx, gravel, 0.18) * float3(0.62, 0.58, 0.5);
gravel *= lerp(0.65, 1.0, smoothstep(5, 55, UV.x * 1000));
return lerp(gravel, grass, smoothstep(70, 165, h));
"""

GRASS_COLOR = HASH + GRASS_SAMPLE + "return grass;"

# гряда по краю карты: трава, на крутых местах и пятнами проступает камень
RIDGE_COLOR = HASH + TRIPLANAR + GRASS_SAMPLE + """
float3 rock = Gravel.Sample(GravelSampler, WP.yz / 900).rgb * w.x + Gravel.Sample(GravelSampler, WP.xz / 900).rgb * w.y
            + Gravel.Sample(GravelSampler, WP.xy / 900).rgb * w.z;
rock = lerp(dot(rock, float3(0.3, 0.59, 0.11)).xxx, rock, 0.3) * float3(0.55, 0.52, 0.46);
rock *= 0.7 + 0.6 * g.n(WP / 500);
float patch = g.n(WP / 620) * 0.65 + g.n(WP / 170) * 0.35;
float bare = smoothstep(0.82, 0.6, N.z + (patch - 0.5) * 0.45);
return lerp(grass * 0.75, rock, bare);
"""

# палатки роты: выцветшая ткань вместо яркой красной из пака
TENT_COLOR = """
float3 c = Tex.Sample(TexSampler, UV).rgb;
return lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.4) * float3(0.85, 0.78, 0.66);
"""

# дым лагеря: мягкий клуб, который тает к краям и переливается вверх
SMOKE_ALPHA = HASH + """
float soft = pow(saturate(abs(dot(N, V))), 3);
float n = g.n(WP / 130 + float3(0, 0, -T * 0.6)) * 0.65 + g.n(WP / 47 + float3(0, 0, -T)) * 0.35;
return soft * smoothstep(0.2, 0.8, n) * 0.55;
"""

SOIL_COLOR = HASH + """
float3 c = Tex.Sample(TexSampler, WP.xy / 300).rgb;
return c * (0.7 + 0.5 * g.n(WP / 180));
"""

STREAM_COLOR = NOISE + FLOW + """
float slope = smoothstep(0.004, 0.05, 1 - N.z);
float s = f.n(float2(p.x / 48, (p.y - T * 240) / 170)) * 0.6 + f.n(float2(p.x / 19 + 3, (p.y - T * 340) / 60)) * 0.4;
float foam = slope * smoothstep(0.42, 0.78, s) + 0.18 * slope;
float2 r = (p - float2(0, -3080)) / float2(520, 330);
foam += saturate(1 - length(r)) * smoothstep(0.3, 0.7, f.n(p / 26 + float2(0, -T * 4)) * 0.6 + f.n(p / 70 + float2(T, -T)) * 0.4) * 1.6;
return lerp(col, float3(0.26, 0.22, 0.1), saturate(foam));
"""

STREAM_NORMAL = NOISE + RIPPLE + """
return normalize(N + float3(-g * 0.55, 0));
"""

FALLING_ALPHA = NOISE + """
float edge = smoothstep(0.0, 0.2, UV.x) * smoothstep(0.0, 0.2, 1 - UV.x);
float s = f.n(float2(UV.x * 26, UV.y * 1.8 - T * 0.76)) * 0.6 + f.n(float2(UV.x * 61 + 4, UV.y * 4.5 - T * 1.2)) * 0.4;
return edge * saturate(smoothstep(0.15, 0.75, s) * 0.7 + 0.3);
"""

SPRAY_MOVE = """
float3 c = floor(WP / 10) * 10 + 5;
float h1 = frac(sin(dot(c, float3(12.9898, 78.233, 37.719))) * 43758.5453);
float h2 = frac(h1 * 17.31 + 0.23), h3 = frac(h1 * 71.77 + 0.61);
float mist = step(1.5, UV.x);
float2 corner = float2(UV.x - 2 * mist, UV.y) - 0.5;
float3 move;
float size;
if (mist > 0.5) {
    float age = frac(T * 0.09 + h1);
    move = float3((h2 - 0.5) * 150 * age, 240 * age, 260 * age * h3);
    size = 90 + 250 * age;
} else {
    float t = frac(T * 1.3 + h1) * 0.75;
    move = float3((h2 - 0.5) * 220 * t, (h3 - 0.3) * 240 * t, (230 + 190 * h3) * t - 620 * t * t);
    size = 5 + 11 * h2;
}
return c - WP + move + (View.ViewRight * corner.x + View.ViewUp * corner.y) * size;
"""

SPRAY_FADE = """
float3 c = floor(WP / 10) * 10 + 5;
float h1 = frac(sin(dot(c, float3(12.9898, 78.233, 37.719))) * 43758.5453);
float mist = step(1.5, UV.x);
float age = mist > 0.5 ? frac(T * 0.09 + h1) : frac(T * 1.3 + h1);
return mist > 0.5 ? 0.13 * sin(age * 3.14159) : 0.75 * (1 - age);
"""

CAVE_COLOR = HASH + TRIPLANAR + """
float3 c = Tex.Sample(TexSampler, WP.yz / 430).rgb * w.x + Tex.Sample(TexSampler, WP.xz / 430).rgb * w.y
         + Tex.Sample(TexSampler, WP.xy / 430).rgb * w.z;
c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.35) * float3(0.55, 0.5, 0.45);
return c * (0.6 + 0.65 * g.n(WP / 240) + 0.25 * (g.n(WP / float3(500, 500, 60)) - 0.5));
"""

MASONRY_COLOR = HASH + TRIPLANAR + """
float2 uv = w.x > w.y && w.x > w.z ? WP.yz : (w.y > w.z ? WP.xz : WP.xy);
float2 q = uv / float2(74, 36);
q.x += 0.5 * frac(floor(q.y) * 0.5) * 2 + 0.22 * g.n(float3(floor(q.y) * 7.3, 0, 0));
q += float2(g.n(WP / 60) - 0.5, g.n(WP / 45 + 5) - 0.5) * 0.12;
float2 cell = floor(q), f = frac(q);
float gap = min(min(f.x, 1 - f.x) * 2.05, min(f.y, 1 - f.y));
float stone = smoothstep(0.02, 0.11, gap);
float3 c = Tex.Sample(TexSampler, uv / 260 + g.h(float3(cell, 3)) ).rgb;
c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.3) * float3(0.62, 0.58, 0.52);
c *= 0.55 + 0.85 * g.h(float3(cell, 1));
c = lerp(float3(0.045, 0.04, 0.032), c, stone);
float moss = smoothstep(0.55, 0.8, g.n(WP / 130) * 0.7 + g.n(WP / 31) * 0.3) * smoothstep(-40, -220, WP.z);
return lerp(c, float3(0.02, 0.035, 0.01), moss);
"""

DIRT_COLOR = HASH + TRIPLANAR + """
float3 c = Tex.Sample(TexSampler, WP.yz / 260).rgb * w.x + Tex.Sample(TexSampler, WP.xz / 260).rgb * w.y
         + Tex.Sample(TexSampler, WP.xy / 260).rgb * w.z;
c = lerp(dot(c, float3(0.3, 0.59, 0.11)).xxx, c, 0.45) * float3(1.05, 0.95, 0.8);
return c * (0.65 + 0.6 * g.n(WP / 170) + 0.2 * (g.n(WP / 40) - 0.5));
"""


def node(mat, code, y, names, out=unreal.CustomMaterialOutputType.CMOT_FLOAT3, textures=None):
    """Custom-узел с входами по именам: WP, T, N, UV, Tex."""
    made = lib.create_material_expression(mat, unreal.MaterialExpressionCustom, -350, y)
    inputs = []
    for name in names:
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    made.set_editor_property("inputs", inputs)
    made.set_editor_property("output_type", out)
    made.set_editor_property("code", code)
    kinds = {"WP": unreal.MaterialExpressionWorldPosition, "T": unreal.MaterialExpressionTime,
             "N": unreal.MaterialExpressionVertexNormalWS, "UV": unreal.MaterialExpressionTextureCoordinate,
             "Tex": unreal.MaterialExpressionTextureObject, "Gravel": unreal.MaterialExpressionTextureObject, "V": unreal.MaterialExpressionCameraVectorWS}
    for k, name in enumerate(names):
        src = lib.create_material_expression(mat, kinds[name], -750, y + k * 90)
        if name in ("Tex", "Gravel"):
            path = textures[name] if isinstance(textures, dict) else textures
            src.set_editor_property("texture", unreal.load_asset(path))
            if path.endswith("_N"):
                src.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        if name == "WP" and code in (SPRAY_MOVE, SPRAY_FADE):
            src.set_editor_property("world_position_shader_offset",
                                    unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        lib.connect_material_expressions(src, "", made, name)
    return made


NOISE = """
struct F {
    float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
    float n(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
        return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + 1), f.x), f.y); }
    float fbm(float2 p) { return n(p) * 0.55 + n(p * 2.3 + 7.1) * 0.3 + n(p * 5.1 + 3.7) * 0.15; }
}; F f;
float2 p = UV * 2 - 1;
"""
BLOOD_SHAPE = NOISE + """
float r = length(p) + (f.fbm(WP.xy / 22) - 0.5) * 0.95;
float core = smoothstep(0.74, 0.62, r);
float drops = step(0.74, f.n(WP.xy / 6.5)) * step(0.45, f.n(WP.xy / 31)) * smoothstep(1.0, 0.72, length(p));
"""
PUDDLE_SHAPE = NOISE + """
float w = f.fbm(WP.xy / 150) + (f.n(WP.xy / 37) - 0.5) * 0.12;
float pool = smoothstep(0.52, 0.56, w);
float damp = smoothstep(0.42, 0.54, w);
float fade = smoothstep(1.0, 0.7, abs(p.x)) * smoothstep(1.0, 0.7, abs(p.y));
"""
CLAW_SHAPE = NOISE + """
float mask = 0, rim = 0, side = 0;
for (int i = 0; i < 5; i++) {
    float top = i == 0 ? 0.26 : 0.03 + 0.09 * f.h(float2(i, 3)) + (i == 4 ? 0.07 : 0.0);
    float len = i == 0 ? 0.64 : (i == 4 ? 0.74 : 0.82 + 0.08 * f.h(float2(i, 9)));
    float t = saturate((UV.y - top) / len);
    float c = 0.2 + 0.15 * i + (UV.y - 0.5) * 0.14 + sin(UV.y * 6 + i) * 0.014 + (f.n(float2(UV.y * 38, i)) - 0.5) * 0.022;
    float wide = (0.052 + 0.01 * f.h(float2(i, 5))) * pow(max(sin(t * 3.14159), 0), 0.6);
    float d = abs(UV.x - c);
    float m = wide > 0.002 ? smoothstep(wide, wide * 0.7, d) : 0;
    mask = max(mask, m);
    rim = max(rim, m * smoothstep(wide * 0.35, wide * 0.8, d));
    if (m > 0) side = sign(UV.x - c);
}
"""


def decal_materials():
    """Кровь, лужи и следы когтей: проекционные декали, без текстур."""
    P = unreal.MaterialProperty
    one = unreal.CustomMaterialOutputType.CMOT_FLOAT1

    def decal(name, shape, color, alpha, rough, normal=None):
        m = fresh(name)
        m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        inputs = ("WP", "UV", "T")
        lib.connect_material_property(node(m, shape + color, 0, inputs), "", P.MP_BASE_COLOR)
        lib.connect_material_property(node(m, shape + alpha, 250, inputs, one), "", P.MP_OPACITY)
        lib.connect_material_property(node(m, shape + rough, 500, inputs, one), "", P.MP_ROUGHNESS)
        if normal:
            lib.connect_material_property(node(m, shape + normal, 750, inputs), "", P.MP_NORMAL)
        done(m)

    decal("M_DecalBlood", BLOOD_SHAPE,
          "return lerp(float3(0.018, 0.003, 0.002), float3(0.065, 0.004, 0.002), core * f.n(WP.xy / 14));",
          "return max(core * (0.78 + 0.2 * f.n(WP.xy / 9)), drops * 0.85);",
          "return lerp(0.65, 0.3, core * f.n(WP.xy / 25));")
    decal("M_DecalPuddle", PUDDLE_SHAPE,
          "return lerp(float3(0.022, 0.018, 0.012), float3(0.004, 0.011, 0.01), pool);",
          "return max(pool * 0.93, damp * 0.5) * fade;",
          "return lerp(0.32, 0.03, pool);",
          "return normalize(float3((f.n(WP.xy / 24 + T * 0.35) - 0.5) * 0.09 * pool, "
          "(f.n(WP.xy / 24 - T * 0.3 + 5) - 0.5) * 0.09 * pool, 1));")
    decal("M_DecalClaw", CLAW_SHAPE,
          "float chip = 0.65 + 0.7 * f.n(WP.xz / 3 + WP.y / 3);\nfloat3 core = lerp(float3(0.006, 0.002, 0.001), float3(0.13, 0.006, 0.003), smoothstep(0.35, 0.8, UV.y) * f.n(UV * 14));\nfloat torn = smoothstep(0.36, 0.68, f.fbm(UV * float2(31, 17)));          // сколы кусками, а не каймой\nfloat edge = smoothstep(0.1, 0.8, rim) * (side > 0 ? 0.55 + 0.45 * torn : 0.3 + 0.4 * torn);\nreturn lerp(core, float3(0.6, 0.43, 0.28) * chip, edge);",
          "return mask * 0.96;",
          "return 0.85;",
          "return normalize(float3(-side * mask * 0.8, 0, 1));")


def door_wax():
    """Старый сургуч: тёмный, пятнами, в бороздках оттиска почти чёрный."""
    P = unreal.MaterialProperty
    m = fresh("M_DoorWax")
    code = NOISE + """
float2 q = (UV - 0.5) * 80;
float2 a[5] = {float2(0, 17), float2(13, 0), float2(0, -17), float2(-13, 0), float2(-15, 0)};
float2 b[5] = {float2(13, 0), float2(0, -17), float2(-13, 0), float2(0, 17), float2(15, 0)};
float cut = 99;
for (int i = 0; i < 5; i++) {
    float2 d = b[i] - a[i];
    cut = min(cut, length(q - a[i] - d * saturate(dot(q - a[i], d) / dot(d, d))));
}
float groove = max(smoothstep(2.8, 1.2, cut), 0.6 * smoothstep(2.0, 0.6, abs(length(q) - 17)));
float3 wax = lerp(float3(0.052, 0.004, 0.003), float3(0.14, 0.011, 0.006), f.fbm(q / 11));
wax = lerp(wax, float3(0.11, 0.07, 0.055), 0.35 * smoothstep(0.62, 0.8, f.fbm(q / 4 + 9)));
return lerp(wax, float3(0.012, 0.002, 0.001), groove);
"""
    lib.connect_material_property(node(m, code, 0, ("UV",)), "", P.MP_BASE_COLOR)
    rough = NOISE + "return 0.3 + 0.35 * f.fbm(UV * 14);"
    lib.connect_material_property(node(m, rough, 300, ("UV",), unreal.CustomMaterialOutputType.CMOT_FLOAT1),
                                  "", P.MP_ROUGHNESS)
    done(m)


def note_sheet():
    """Лист записки, лежащий в мире: бумага со строчками чернил."""
    P = unreal.MaterialProperty
    m = fresh("M_NoteSheet")
    code = """
float2 g = floor(UV * float2(34, 13));
float word = step(0.34, frac(sin(dot(floor(UV * float2(11, 13)), float2(12.99, 78.23))) * 43758.5453));
float ink = step(0.45, frac(UV.y * 13)) * step(frac(UV.y * 13), 0.68) * step(0.09, UV.x) * step(UV.x, 0.91)
    * step(0.1, UV.y) * step(UV.y, 0.88) * word * step(0.3, frac(sin(dot(g, float2(39.3, 11.1))) * 9631.7));
float3 paper = float3(0.55, 0.43, 0.24) * lerp(1.0, 0.6, smoothstep(0.3, 0.5, max(abs(UV.x - 0.5), abs(UV.y - 0.5))));
return lerp(paper, float3(0.04, 0.02, 0.012), ink);
"""
    lib.connect_material_property(node(m, code, 0, ("UV",)), "", P.MP_BASE_COLOR)
    constant(m, 0.9, P.MP_ROUGHNESS, 800)
    done(m)


def terrain_materials():
    P = unreal.MaterialProperty
    mine = "/Game/Scene_OldMine/Assets/Megascans/"
    gravel = mine + "Surfaces/Desert_Western_Ground_Gravel_Slate_01/T_Desert_Western_Ground_Gravel_Slate_01_D"
    soil = mine + "3D_Assets/Coa_Har_Patch_Ground_Coarse_01/T_Coa_Har_Patch_Ground_Coarse_01_D"
    float1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1

    def flat(path):
        """Копия без виртуальной подкачки (Custom-узел её не читает). Лежит в Content/Fab, вне Git."""
        copy = "/Game/Fab/TerrainCopies/" + path.rsplit("/", 1)[1]
        if not eal.does_asset_exist(copy):
            eal.duplicate_asset(path, copy)
            made = unreal.load_asset(copy)
            made.set_editor_property("virtual_texture_streaming", False)
            eal.save_loaded_asset(made)
        return copy

    gravel, soil = flat(gravel), flat(soil)
    wall = mine + "Surfaces/Wall_Mine_Rock_01/T_Wall_Mine_Rock_01_"      # бесшовная, в отличие от развёрток камней
    rock_d, rock_n = flat(wall + "D"), flat(wall + "N")

    def world(mat):
        mat.set_editor_property("tangent_space_normal", False)

    grain_n = flat(mine + "Surfaces/Desert_Western_Ground_Gravel_Slate_01/T_Desert_Western_Ground_Gravel_Slate_01_N")

    def surfaced(name, color, extra, tex, normal, rough):
        m = fresh(name)
        world(m)
        lib.connect_material_property(node(m, color, 0, extra, textures=tex), "", P.MP_BASE_COLOR)
        lib.connect_material_property(node(m, normal[0], 400, ("WP", "N", "Tex"), textures=normal[1]), "", P.MP_NORMAL)
        constant(m, rough, P.MP_ROUGHNESS, 800)
        done(m)

    surfaces = "/Game/Fab/Megascans/Surfaces/"
    grass = surfaces + "Uncut_Grass_oilpt20/Raw/oilpt20_tier_0/Textures/T_oilpt20_8K_"
    rough = surfaces + "Forest_European_Broadleaf_Ground_Dirt_Rough_xlpiabx/Raw/xlpiabx_tier_0/Textures/T_xlpiabx_8k_"
    fine = surfaces + "Forest_European_Broadleaf_Ground_Dirt_Fine_01_xlpnffacc/Raw/xlpnffacc_tier_0/Textures/T_xlpnffacc_8k_"

    surfaced("M_Terrain", TERRAIN_COLOR, ("WP", "UV", "Tex", "Gravel"), {"Tex": grass + "B", "Gravel": gravel},
             (TERRAIN_NORMAL, grass + "N"), 0.95)
    surfaced("M_Road", ROAD_COLOR, ("WP", "N", "Tex"), rough + "B", (TERRAIN_NORMAL, rough + "N"), 0.93)
    surfaced("M_Ridge", RIDGE_COLOR, ("WP", "N", "Tex", "Gravel"), {"Tex": grass + "B", "Gravel": rock_d},
             (CLIFF_NORMAL, rock_n), 0.95)
    ridge = unreal.load_asset("/Game/Greybox/M_Ridge")
    ridge.set_editor_property("two_sided", True)       # с торца ущелья гряду видно изнутри
    done(ridge)
    surfaced("M_Grass", GRASS_COLOR, ("WP", "Tex"), grass + "B", (TERRAIN_NORMAL, grass + "N"), 0.95)
    surfaced("M_TrailDirt", ROAD_COLOR, ("WP", "N", "Tex"), rough + "B", (TERRAIN_NORMAL, rough + "N"), 0.95)
    surfaced("M_MineFloor", DIRT_COLOR, ("WP", "N", "Tex"), fine + "B", (TERRAIN_NORMAL, fine + "N"), 0.95)
    surfaced("M_TrailRock", ROCK_PATH_COLOR, ("WP", "N", "Tex"), rock_d, (CLIFF_NORMAL, rock_n), 0.9)

    m = fresh("M_Cliff")
    world(m)
    lib.connect_material_property(node(m, CLIFF_COLOR, 0, ("WP", "N", "Tex"), textures=rock_d), "", P.MP_BASE_COLOR)
    lib.connect_material_property(node(m, CLIFF_NORMAL, 400, ("WP", "N", "Tex"), textures=rock_n), "", P.MP_NORMAL)
    constant(m, 0.92, P.MP_ROUGHNESS, 800)
    done(m)

    for name, code in (("M_CaveRock", CAVE_COLOR), ("M_Masonry", MASONRY_COLOR)):
        m = fresh(name)
        world(m)
        lib.connect_material_property(node(m, code, 0, ("WP", "N", "Tex"), textures=rock_d), "", P.MP_BASE_COLOR)
        lib.connect_material_property(node(m, CLIFF_NORMAL, 400, ("WP", "N", "Tex"), textures=rock_n), "",
                                      P.MP_NORMAL)
        constant(m, 0.9, P.MP_ROUGHNESS, 800)
        done(m)

    m = fresh("M_Stream")
    world(m)
    lib.connect_material_property(node(m, STREAM_COLOR, 0, ("WP", "T", "N")), "", P.MP_BASE_COLOR)
    lib.connect_material_property(node(m, STREAM_NORMAL, 400, ("WP", "T", "N")), "", P.MP_NORMAL)
    constant(m, 0.34, P.MP_ROUGHNESS, 800)
    constant(m, 0.12, P.MP_SPECULAR, 900)
    done(m)

    m = fresh("M_Smoke")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    constant(m, (0.17, 0.17, 0.18), P.MP_EMISSIVE_COLOR, 0)
    lib.connect_material_property(node(m, SMOKE_ALPHA, 400, ("WP", "N", "V", "T"), float1), "", P.MP_OPACITY)
    done(m)

    tent = "/Game/Fab/Medieval_Tent/medieval_tent/Textures/medieval_tent_texture_0"
    if eal.does_asset_exist(tent):
        m = fresh("M_Tent")
        m.set_editor_property("two_sided", True)
        lib.connect_material_property(node(m, TENT_COLOR, 0, ("UV", "Tex"), textures=tent), "", P.MP_BASE_COLOR)
        constant(m, 0.95, P.MP_ROUGHNESS, 500)
        done(m)

    m = fresh("M_Falling")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("two_sided", True)
    lib.connect_material_property(node(m, FALL_COLOR, 0, ("WP", "T")), "", P.MP_BASE_COLOR)
    lib.connect_material_property(node(m, FALLING_ALPHA, 400, ("UV", "T"), float1), "", P.MP_OPACITY)
    constant(m, (0.01, 0.008, 0.002), P.MP_EMISSIVE_COLOR, 700)
    constant(m, 0.25, P.MP_ROUGHNESS, 800)
    done(m)

    m = fresh("M_Spray")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    constant(m, (0.085, 0.07, 0.038), P.MP_EMISSIVE_COLOR, 0)
    lib.connect_material_property(node(m, SPRAY_MOVE, 200, ("WP", "UV", "T")), "", P.MP_WORLD_POSITION_OFFSET)
    fade = node(m, SPRAY_FADE, 600, ("WP", "UV", "T"), float1)
    through = lib.create_material_expression(m, unreal.MaterialExpressionVertexInterpolator, -100, 600)
    lib.connect_material_expressions(fade, "", through, "")
    soft = lib.create_material_expression(m, unreal.MaterialExpressionCustom, -100, 900)
    inputs = []
    for name in ("UV", "A"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    soft.set_editor_property("inputs", inputs)
    soft.set_editor_property("output_type", float1)
    soft.set_editor_property("code", "float2 q = float2(UV.x - 2 * step(1.5, UV.x), UV.y) - 0.5;\n"
                                     "float d = saturate(1 - length(q) * 2);\nreturn A * d * d * 2;")
    uv = lib.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -400, 900)
    lib.connect_material_expressions(uv, "", soft, "UV")
    lib.connect_material_expressions(through, "", soft, "A")
    lib.connect_material_property(soft, "", P.MP_OPACITY)
    done(m)


def fresh(name):
    path = "/Game/Greybox/" + name
    mat = unreal.load_asset(path) if eal.does_asset_exist(path) else \
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Greybox", unreal.Material,
                                                                 unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(mat)
    return mat


def custom(mat, code, y):
    node = lib.create_material_expression(mat, unreal.MaterialExpressionCustom, -350, y)
    inputs = []
    for name in ("WP", "T"):
        item = unreal.CustomInput()
        item.set_editor_property("input_name", name)
        inputs.append(item)
    node.set_editor_property("inputs", inputs)
    node.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    node.set_editor_property("code", code)
    wp = lib.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -700, y)
    time = lib.create_material_expression(mat, unreal.MaterialExpressionTime, -700, y + 120)
    lib.connect_material_expressions(wp, "", node, "WP")
    lib.connect_material_expressions(time, "", node, "T")
    return node


def constant(mat, value, prop, y):
    if isinstance(value, tuple):
        node = lib.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -350, y)
        node.set_editor_property("constant", unreal.LinearColor(*value, 1.0))
    else:
        node = lib.create_material_expression(mat, unreal.MaterialExpressionConstant, -350, y)
        node.set_editor_property("r", value)
    lib.connect_material_property(node, "", prop)


def done(mat):
    lib.recompile_material(mat)
    eal.save_loaded_asset(mat)


def build():
    river = fresh("M_River")
    river.set_editor_property("tangent_space_normal", False)
    lib.connect_material_property(custom(river, RIVER_COLOR, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    lib.connect_material_property(custom(river, RIVER_NORMAL, 300), "", unreal.MaterialProperty.MP_NORMAL)
    constant(river, 0.34, unreal.MaterialProperty.MP_ROUGHNESS, 600)
    constant(river, 0.12, unreal.MaterialProperty.MP_SPECULAR, 700)
    done(river)

    fall = fresh("M_Fall")
    color = custom(fall, FALL_COLOR, 0)
    lib.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    dim = lib.create_material_expression(fall, unreal.MaterialExpressionMultiply, -100, 250)
    dim.set_editor_property("const_b", 0.03)
    lib.connect_material_expressions(color, "", dim, "A")
    lib.connect_material_property(dim, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    constant(fall, 0.2, unreal.MaterialProperty.MP_ROUGHNESS, 400)
    done(fall)

    rapids = fresh("M_Rapids")
    rapids.set_editor_property("tangent_space_normal", False)
    lib.connect_material_property(custom(rapids, RAPIDS_COLOR, 0), "", unreal.MaterialProperty.MP_BASE_COLOR)
    lib.connect_material_property(custom(rapids, RIVER_NORMAL, 300), "", unreal.MaterialProperty.MP_NORMAL)
    constant(rapids, 0.15, unreal.MaterialProperty.MP_ROUGHNESS, 600)
    done(rapids)

    brass = fresh("M_Brass")
    constant(brass, (0.42, 0.27, 0.09), unreal.MaterialProperty.MP_BASE_COLOR, 0)
    constant(brass, 1.0, unreal.MaterialProperty.MP_METALLIC, 150)
    constant(brass, 0.32, unreal.MaterialProperty.MP_ROUGHNESS, 250)
    constant(brass, (0.02, 0.013, 0.004), unreal.MaterialProperty.MP_EMISSIVE_COLOR, 350)
    done(brass)

    blood = fresh("M_Blood")
    constant(blood, (0.05, 0.002, 0.001), unreal.MaterialProperty.MP_BASE_COLOR, 0)
    constant(blood, 0.45, unreal.MaterialProperty.MP_ROUGHNESS, 150)
    constant(blood, 0.1, unreal.MaterialProperty.MP_SPECULAR, 250)
    done(blood)

    terrain_materials()
    decal_materials()
    note_sheet()
    door_wax()

    # доска: надпись нарисована заранее (Scripts/board.png), шрифты UE не знают кириллицу
    here = os.path.dirname(unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path()))
    task = unreal.AssetImportTask()
    task.filename = os.path.join(here, "Scripts", "board.png")
    task.destination_path, task.destination_name = "/Game/UI", "T_Board"
    task.automated, task.replace_existing, task.save = True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    board = fresh("M_Board")
    sample = lib.create_material_expression(board, unreal.MaterialExpressionTextureSample, -400, 0)
    sample.set_editor_property("texture", unreal.load_asset("/Game/UI/T_Board"))
    lib.connect_material_property(sample, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    glow = lib.create_material_expression(board, unreal.MaterialExpressionMultiply, -150, 200)
    glow.set_editor_property("const_b", 0.35)
    lib.connect_material_expressions(sample, "RGB", glow, "A")
    lib.connect_material_property(glow, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    constant(board, 0.9, unreal.MaterialProperty.MP_ROUGHNESS, 400)
    done(board)


build()
