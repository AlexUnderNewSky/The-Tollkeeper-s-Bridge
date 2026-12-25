"""Знак огня: картинка руны и два материала (руна и язык пламени).

Запуск: Tools -> Execute Python Script. Повторный запуск пересоздаёт картинку
и графы материалов. Всё своё, паки не нужны.

В картинке R - сама линия, G - порядок, в котором её чертят (0..1): по нему
материал "рисует" знак на глазах, пока герой ведёт рукой.
"""
import math
import os
import struct
import zlib

import unreal

FOLDER = "/Game/Effects"
SIZE = 512
ME = unreal.MaterialEditingLibrary


def strokes():
    """Линии знака в порядке черчения: круг, клин пламени, стержень с засечками."""
    def at(r, deg):
        a = math.radians(deg)
        return (r * math.cos(a), r * math.sin(a))

    ring = [at(0.82, -90 + 360 * i / 64) for i in range(65)]
    flame = [(-0.46, -0.30), (0.0, 0.62), (0.46, -0.30), (0.20, 0.02), (0.0, -0.30), (-0.20, 0.02), (-0.46, -0.30)]
    stem = [(0.0, -0.82), (0.0, -0.30)]
    left = [(-0.30, -0.62), (0.0, -0.46)]
    right = [(0.30, -0.62), (0.0, -0.46)]
    return (ring, flame, stem, left, right)


def segments():
    out, total = [], 0.0
    for line in strokes():
        for a, b in zip(line, line[1:]):
            length = math.dist(a, b)
            out.append((a, b, total, length))
            total += length
    return [(a, b, start / total, length / total) for a, b, start, length in out]


def picture():
    segs = segments()
    rows = []
    for j in range(SIZE):
        y = 1.0 - 2.0 * (j + 0.5) / SIZE
        row = bytearray([0])
        for i in range(SIZE):
            x = 2.0 * (i + 0.5) / SIZE - 1.0
            best, order = 9.0, 0.0
            for (ax, ay), (bx, by), start, share in segs:
                dx, dy = bx - ax, by - ay
                u = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
                d = math.hypot(x - ax - dx * u, y - ay - dy * u)
                if d < best:
                    best, order = d, start + share * u
            core = max(0.0, min(1.0, (0.030 - best) / 0.012))
            glow = math.exp(-((best / 0.075) ** 2)) * 0.35
            row += bytes((int(255 * max(core, glow)), int(255 * order), 0))
        rows.append(bytes(row))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "T_Rune_Fire.png")
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))
    return path


def texture():
    task = unreal.AssetImportTask()
    task.filename = picture()
    task.destination_path = FOLDER
    task.destination_name = "T_Rune_Fire"
    task.automated = True
    task.replace_existing = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.load_asset(FOLDER + "/T_Rune_Fire")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    unreal.EditorAssetLibrary.save_loaded_asset(tex, only_if_is_dirty=False)
    return tex


def material(name, code, inputs):
    """Светящийся аддитивный материал из одной HLSL-вставки."""
    path = FOLDER + "/" + name
    mat = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else \
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    ME.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    custom = ME.create_material_expression(mat, unreal.MaterialExpressionCustom, -300, 0)
    custom.set_editor_property("code", code)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for pin in [name_ for name_, _ in inputs]:
        item = unreal.CustomInput()
        item.set_editor_property("input_name", pin)
        pins.append(item)
    custom.set_editor_property("inputs", pins)
    for i, (pin, make) in enumerate(inputs):
        node, out = make(mat, -700, i * 160)
        assert ME.connect_material_expressions(node, out, custom, pin), pin
    ME.connect_material_property(custom, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    return mat


def done(mat):
    ME.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat, only_if_is_dirty=False)


def expression(cls, out="", **values):
    def make(mat, x, y):
        node = ME.create_material_expression(mat, cls, x, y)
        for key, value in values.items():
            node.set_editor_property(key, value)
        return node, out
    return make


def scalar(name, value):
    return expression(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=value)


def build():
    tex = texture()
    rune = material("M_Rune", """
float ink = Tex.r * step(Tex.g, Reveal);
float tip = exp(-pow((Tex.g - Reveal) * 28.0, 2)) * step(Reveal, 0.995);   // раскалённый кончик
float flicker = 0.88 + 0.12 * sin(Time * 21.0 + Tex.g * 40.0);
return (float3(1.0, 0.33, 0.04) * ink + float3(1.0, 0.8, 0.45) * tip * Tex.r * 2.0) * Fade * flicker * 3.5;
""", (("Tex", expression(unreal.MaterialExpressionTextureSample, "RGB", texture=tex,
                         sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)),
      ("Reveal", scalar("Reveal", 1.0)), ("Fade", scalar("Fade", 1.0)),
      ("Time", expression(unreal.MaterialExpressionTime))))
    done(rune)

    flame = material("M_Flame", """
float2 p = UV * 2.0 - 1.0;
float soft = saturate(1.0 - dot(p, p));
float2 q = UV * float2(3.0, 2.2) + float2(0.0, Time * 2.6);
float n = 0.0, a = 0.55;
for (int i = 0; i < 3; i++)
{
    float2 c = floor(q), f = frac(q);
    f = f * f * (3.0 - 2.0 * f);
    float4 h = frac(sin(float4(dot(c, float2(127.1, 311.7)), dot(c + float2(1, 0), float2(127.1, 311.7)),
                               dot(c + float2(0, 1), float2(127.1, 311.7)), dot(c + float2(1, 1), float2(127.1, 311.7)))) * 43758.5453);
    n += a * lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y);
    q *= 2.1;
    a *= 0.5;
}
float tongue = saturate((n - 0.32) * 3.2) * soft * soft;
return Tint.rgb * tongue * Tint.a * 1.6;
""", (("UV", expression(unreal.MaterialExpressionTextureCoordinate)),
      ("Time", expression(unreal.MaterialExpressionTime)),
      ("Tint", expression(unreal.MaterialExpressionParticleColor, "RGBA"))))
    flame.set_editor_property("used_with_niagara_sprites", True)
    done(flame)
    unreal.log("Знак огня: картинка и материалы готовы")


build()
