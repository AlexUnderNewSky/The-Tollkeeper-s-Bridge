"""Оформление «тетрадь охотника»: значки, пергаментные карты, уголь поиска.

Tools -> Execute Python Script -> build_journal_ui.py (не во время Play).
Значки рисуются кодом, сторонних картинок нет. Повторный запуск безопасен.
"""
import math
import os
import struct
import zlib

import unreal

UI = "/Game/UI"
RAW = os.path.abspath(os.path.join(unreal.Paths.project_saved_dir(), "JournalIcons"))
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


# ---- значки: белые силуэты 64x64, цвет задаёт виджет ----
def ellipse(cx, cy, rx, ry, angle=0.0):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def test(x, y):
        u, v = (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c
        return (u / rx) ** 2 + (v / ry) ** 2 <= 1.0
    return test


def poly(*points):
    def test(x, y):
        inside = False
        for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                inside = not inside
        return inside
    return test


def any_of(*tests):
    return lambda x, y: any(t(x, y) for t in tests)


def minus(a, b):
    return lambda x, y: a(x, y) and not b(x, y)


def stroke(width, *points):
    def test(x, y):
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            dx, dy = bx - ax, by - ay
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
            if math.hypot(x - ax - t * dx, y - ay - t * dy) <= width / 2:
                return True
        return False
    return test


ICONS = {
    # отпечаток сапога носком вверх: подошва и каблук
    "T_Step": any_of(ellipse(32, 23, 15, 21), poly((21, 30), (43, 30), (40, 40), (24, 40)),
                     ellipse(32, 52, 12, 10)),
    # перо: главный ответ
    "T_Icon_Quill": any_of(minus(ellipse(38, 24, 12, 27, 45), stroke(2.5, (10, 56), (54, 8))),
                           stroke(4, (8, 58), (26, 38))),
    "T_Icon_Ask": any_of(stroke(8, (21, 22), (24, 13), (33, 9), (42, 13), (44, 22), (39, 29),
                                (32, 34), (32, 42)), ellipse(32, 54, 5.5, 5.5)),
    # сапог в профиль: уйти
    "T_Icon_Boot": any_of(poly((18, 6), (38, 6), (37, 34), (56, 44), (58, 53), (18, 53)),
                          poly((18, 56), (58, 56), (58, 60), (18, 60))),
    "T_Icon_Coin": minus(ellipse(32, 32, 26, 26),
                         any_of(minus(ellipse(32, 32, 20, 20), ellipse(32, 32, 16, 16)),
                                poly((32, 22), (40, 32), (32, 42), (24, 32)))),
    "T_Icon_Knife": any_of(poly((58, 4), (52, 24), (30, 44), (22, 36), (40, 14)),
                           stroke(6, (14, 34), (34, 54)), stroke(8, (22, 44), (8, 58))),
    # метка захваченной цели: кольцо и четыре чернильных зубца внутрь
    "T_Icon_Lock": any_of(minus(ellipse(32, 32, 22, 22), ellipse(32, 32, 18, 18)),
                          poly((26, 0), (38, 0), (32, 15)), poly((26, 64), (38, 64), (32, 49)),
                          poly((0, 26), (0, 38), (15, 32)), poly((64, 26), (64, 38), (49, 32))),
    # мешок зерна с перехваченной горловиной
    "T_Sack": any_of(ellipse(32, 42, 22, 20), poly((24, 16), (40, 16), (46, 30), (18, 30)),
                     poly((20, 4), (30, 11), (34, 11), (44, 4), (38, 18), (26, 18))),
}


def write_png(path, test, size=64, grid=4):
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            hits = sum(test(x + (i + 0.5) / grid, y + (j + 0.5) / grid)
                       for i in range(grid) for j in range(grid))
            rows += bytes((255, 255, 255, hits * 255 // (grid * grid)))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


def build_icons():
    os.makedirs(RAW, exist_ok=True)
    for name, test in ICONS.items():
        png = os.path.join(RAW, name + ".png")
        write_png(png, test)
        task = unreal.AssetImportTask()
        for key, value in (("filename", png), ("destination_path", UI), ("destination_name", name),
                           ("automated", True), ("replace_existing", True), ("save", False)):
            task.set_editor_property(key, value)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture = unreal.load_asset("%s/%s" % (UI, name))
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
        texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
        EAL.save_loaded_asset(texture, only_if_is_dirty=False)


# ---- материалы ----
# карта из плоских цветов -> рисунок чернилами на пергаменте; нужны uv, Map, Mine, Inside
INK = """
float3 px[5];
float2 off[5] = { float2(0, 0), float2(0.0013, 0), float2(-0.0013, 0), float2(0, 0.0013), float2(0, -0.0013) };
for (int i = 0; i < 5; i++)
    px[i] = lerp(Texture2DSample(Map, MapSampler, uv + off[i]).rgb,
                 Texture2DSample(Mine, MineSampler, uv + off[i]).rgb, Inside);
float3 src = px[0];
float edge = 0;
for (int j = 1; j < 5; j++) edge += length(px[j] - src);
edge = saturate(edge * 5);
float grain = frac(sin(dot(floor(uv * 900), float2(12.9898, 78.233))) * 43758.5453);
float blot = sin(uv.x * 23 + sin(uv.y * 17) * 2) * sin(uv.y * 29 + sin(uv.x * 13) * 2);
float3 paper = float3(0.62, 0.49, 0.29) * (0.97 + grain * 0.06 + blot * 0.05);
float lum = dot(src, float3(0.3, 0.6, 0.1));
float3 c = paper * (0.62 + 0.7 * saturate(lum * 2.2));
if (src.b > src.r * 1.25) c = lerp(paper, float3(0.16, 0.24, 0.26), 0.6)
    * (1.0 + 0.1 * step(0.8, frac(uv.y * 160 + sin(uv.x * 90) * 0.4)));
else if (src.g > src.r * 1.08) c = lerp(paper, float3(0.14, 0.15, 0.06), 0.55);
c = lerp(c, float3(0.07, 0.04, 0.02), edge * 0.85);
"""

# неровный угольный обвод со штриховкой; нужны p (от центра в долях радиуса) и pix
CHARCOAL = """
float an = atan2(p.y, p.x);
float wob = 1.0 + 0.06 * sin(an * 5 + 1.3) + 0.035 * sin(an * 11) + 0.02 * sin(an * 23 + 2.1);
float q = length(p) / wob;
float rough = 0.6 + 0.4 * frac(sin(dot(floor(pix), float2(41.3, 289.1))) * 43758.5453);
float line1 = 1 - smoothstep(0.02, 0.07, abs(q - 0.93));
float line2 = (1 - smoothstep(0.01, 0.045, abs(q - 0.82 - 0.04 * sin(an * 3)))) * step(0.2, sin(an * 2 + 0.7));
float hatch = step(0.62, frac((pix.x + pix.y) / 9.0)) * step(q, 0.9);
float coal = saturate(max(line1, line2 * 0.7) * rough + hatch * 0.32 + step(q, 0.93) * 0.08);
"""


def ui_material(name):
    path = "%s/%s" % (UI, name)
    if EAL.does_asset_exist(path):
        material = unreal.load_asset(path)
        MEL.delete_all_material_expressions(material)
    else:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, UI, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    return material


def build(name, code, textures=(), scalars=(), vertex=False):
    """Материал из одного Custom-узла, который возвращает float4(цвет, прозрачность)."""
    material = ui_material(name)

    def new(cls, y):
        return MEL.create_material_expression(material, cls, -500, y)
    nodes = [("UV", new(unreal.MaterialExpressionTextureCoordinate, -300), "")]
    for i, (key, asset) in enumerate(textures):
        node = new(unreal.MaterialExpressionTextureObjectParameter, -200 + i * 150)
        node.set_editor_property("parameter_name", key)
        node.set_editor_property("texture", unreal.load_asset(asset))
        nodes.append((key, node, ""))
    for i, (key, value) in enumerate(scalars):
        node = new(unreal.MaterialExpressionScalarParameter, 200 + i * 90)
        node.set_editor_property("parameter_name", key)
        node.set_editor_property("default_value", value)
        nodes.append((key, node, ""))
    if vertex:
        color = new(unreal.MaterialExpressionVertexColor, -500)
        nodes += [("Tint", color, ""), ("Alpha", color, "A")]
    custom = MEL.create_material_expression(material, unreal.MaterialExpressionCustom, -150, 0)
    pins = []
    for key, _, _ in nodes:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", key)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("code", code)
    for key, node, output in nodes:
        assert MEL.connect_material_expressions(node, output, custom, key), (name, key)
    for channels, target in (("rgb", unreal.MaterialProperty.MP_EMISSIVE_COLOR),
                             ("a", unreal.MaterialProperty.MP_OPACITY)):
        mask = MEL.create_material_expression(material, unreal.MaterialExpressionComponentMask, 150,
                                              0 if channels == "rgb" else 250)
        for c in "rgba":
            mask.set_editor_property(c, c in channels)
        assert MEL.connect_material_expressions(custom, "", mask, "")
        assert MEL.connect_material_property(mask, "", target)
    MEL.recompile_material(material)
    EAL.save_loaded_asset(material, only_if_is_dirty=False)


MAPS = (("Map", UI + "/T_Map"), ("Mine", UI + "/T_MapMine"))

MINIMAP = """
float2 d = UV - 0.5;
float a = radians(Angle);
float2 w = float2(-sin(a) * d.x - cos(a) * d.y, cos(a) * d.x - sin(a) * d.y);
float2 uv = float2(CenterU, CenterV) + w * Span;
""" + INK + """
if (any(uv < 0) || any(uv > 1)) c = paper * 0.55;
if (AreaR > 0) {
    float2 p = (uv - float2(AreaU, AreaV)) / AreaR;
    float2 pix = UV * 280;
""" + CHARCOAL + """
    c = lerp(c, float3(0.09, 0.03, 0.015), coal * step(q, 1.05));
}
// клочок: скруглённый квадрат с рваным краем и подпалиной
float ang = atan2(d.y, d.x);
float shape = pow(pow(abs(d.x), 3.2) + pow(abs(d.y), 3.2), 1.0 / 3.2);
float tear = 0.478 + 0.008 * sin(ang * 11) + 0.006 * sin(ang * 27 + 1.7) + 0.004 * sin(ang * 61 + 0.3);
c *= lerp(1.0, 0.35, smoothstep(tear - 0.07, tear, shape));
return float4(c, saturate((tear - shape) * 250));
"""

# большая карта: тот же рисунок без поворота, край рваный по всем сторонам
BIG_MAP = "float2 uv = UV;" + INK + """
float2 m = min(UV, 1 - UV);
float t = (m.x < m.y) ? UV.y : UV.x;
float tear = 0.006 + 0.004 * sin(t * 47) + 0.003 * sin(t * 113 + 1.1);
float inside = min(m.x, m.y) - tear;
c *= lerp(0.4, 1.0, smoothstep(0.0, 0.05, inside));
return float4(c, saturate(inside * 600));
"""

AREA = """
float2 p = (UV - 0.5) * 2;
float2 pix = UV * 100;
""" + CHARCOAL + """
return float4(Tint, coal * Alpha);
"""

# разворот тетради: тёмный стол, два листа, сгиб посередине
PAGE = """
float2 d = abs(UV - 0.5);
float grain = frac(sin(dot(floor(UV * float2(1600, 900)), float2(12.9898, 78.233))) * 43758.5453);
float blot = sin(UV.x * 19 + sin(UV.y * 13) * 2) * sin(UV.y * 23 + sin(UV.x * 11) * 2);
float3 paper = float3(0.60, 0.48, 0.29) * (0.97 + grain * 0.06 + blot * 0.045);
float edge = 0.004 * sin(UV.x * 83) * sin(UV.y * 61) + 0.003 * sin((UV.x + UV.y) * 157);
float page = step(d.x, 0.485 + edge) * step(d.y, 0.485 + edge);
paper *= lerp(1.0, 0.55, smoothstep(0.40, 0.49, max(d.x, d.y)));
paper *= lerp(0.6, 1.0, smoothstep(0.0, 0.035, d.x));
return float4(lerp(float3(0.015, 0.01, 0.006), paper, page), 0.985);
"""

# лист записки: рваные края, пожелтевшая бумага, пятна и сгиб
NOTE_PAPER = """
struct F {
    float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
    float n(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
        return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + 1), f.x), f.y); }
    float fbm(float2 p) { return n(p) * 0.55 + n(p * 2.7 + 7.1) * 0.3 + n(p * 7.3 + 3.7) * 0.15; }
}; F f;
float2 p = UV * float2(860, 620);
float2 q = min(p, float2(860, 620) - p);
float along = q.x < q.y ? p.y : p.x + 900;
float bite = 7 + 15 * f.fbm(float2(along / 46, q.x < q.y ? 3 : 11)) + 20 * smoothstep(0.66, 0.9, f.n(float2(along / 90, 5)));
float e = min(q.x, q.y) - bite + (f.n(p / 3.5) - 0.5) * 5;
float3 paper = float3(0.56, 0.43, 0.23);
paper *= 0.86 + 0.24 * f.fbm(p / 120) + 0.07 * (f.n(p / 2.2) - 0.5) + 0.05 * (f.n(p * float2(0.05, 0.7)) - 0.5);
paper *= 1 - 0.22 * smoothstep(0.55, 0.75, f.fbm(p / 60 + 31)) * f.n(p / 25);
paper = lerp(float3(0.13, 0.065, 0.022), paper, smoothstep(0, 46, e + (f.fbm(p / 34) - 0.5) * 26));
paper *= 1 - 0.16 * exp(-abs(p.y - 322 - 3 * sin(p.x / 140)) / 3.0);
paper += 0.05 * exp(-abs(p.y - 327 - 3 * sin(p.x / 140)) / 3.0);
return float4(paper, smoothstep(-0.8, 0.8, e));
"""


def note_window():
    """Окно записки: вместо тёмной плашки рваный лист и чернила."""
    build("M_NotePaper", NOTE_PAPER)
    path = "/Game/UI/WBP_Note"
    widget = unreal.load_asset(path)
    name = path + ".WBP_Note:WidgetTree."
    panel = unreal.load_object(None, name + "Panel")
    brush = panel.get_editor_property("background")
    brush.set_editor_property("resource_object", unreal.load_asset("/Game/UI/M_NotePaper"))
    panel.modify()
    panel.set_brush(brush)
    panel.set_brush_color(unreal.LinearColor(1, 1, 1, 1))
    panel.set_padding(unreal.Margin(68, 54, 64, 46))
    slot = panel.slot
    layout = slot.get_editor_property("layout_data")
    offsets = layout.get_editor_property("offsets")
    offsets.right, offsets.bottom = 860.0, 620.0        # самая длинная записка помещается с запасом
    layout.set_editor_property("offsets", offsets)
    slot.modify()
    slot.set_editor_property("layout_data", layout)
    for key, color in (("TitleText", (0.085, 0.016, 0.006)), ("BodyText", (0.028, 0.014, 0.006)),
                       ("HintText", (0.11, 0.06, 0.022))):
        text = unreal.load_object(None, name + key)
        text.modify()
        text.set_color_and_opacity(unreal.SlateColor(specified_color=unreal.LinearColor(*color, 1.0)))
        text.set_shadow_color_and_opacity(unreal.LinearColor(0, 0, 0, 0))
        hand = "/Game/UI/Fonts/F_MarckScript"       # рукописный, OFL (Content/UI/Fonts/OFL_MarckScript.txt)
        if EAL.does_asset_exist(hand):
            font = text.get_editor_property("font")
            font.set_editor_property("font_object", unreal.load_asset(hand))
            font.set_editor_property("size", {"TitleText": 36, "BodyText": 23, "HintText": 19}[key])
            text.set_font(font)
    unreal.BlueprintEditorLibrary.compile_blueprint(widget)
    EAL.save_loaded_asset(widget, only_if_is_dirty=False)


def main():
    note_window()
    build_icons()
    build("M_Minimap", MINIMAP, MAPS, (("CenterU", 0.5), ("CenterV", 0.5), ("Angle", 0.0),
                                       ("Span", 0.233333), ("Inside", 0.0), ("AreaU", 0.0),
                                       ("AreaV", 0.0), ("AreaR", 0.0)))
    build("M_MapPaper", BIG_MAP, MAPS, (("Inside", 0.0),))
    build("M_Area", AREA, vertex=True)
    build("M_Page", PAGE)
    unreal.log("Оформление тетради готово")


main()
