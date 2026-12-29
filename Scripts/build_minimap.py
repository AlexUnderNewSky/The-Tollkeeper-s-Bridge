"""Рисует картинки миникарты из геометрии greybox.

Запуск: Tools -> Execute Python Script при открытой L_TollkeepersBridge.
Перезапускать после перестройки карты. Создаёт T_Map (вид сверху)
и T_MapMine (срез каменоломни на высоте героя) в /Game/UI.
"""
import math
import os
import struct
import zlib

import unreal

# Мир -> картинка. Те же числа стоят в WBP_Minimap: менять вместе.
X0, Y0, SPAN = -10450.0, -9800.0, 22500.0
SIZE = 2048

OUTSIDE = (52, 50, 44)
WATER_COLOR = (98, 90, 50)         # чумная река: тот же болотный цвет, что в мире
FOLDER_COLOR = {
    "Banks": (150, 134, 104),
    "Bridge": (186, 160, 118),
    "Rock": (104, 98, 90),
    "Cliff": (128, 116, 98),
    "Quarry": (112, 90, 70),
    "Shore": (128, 120, 100),
    "Downstream": (84, 108, 70),
    "Forest": (70, 98, 58),
    "Company": (130, 110, 88),
    "Village": (122, 92, 66),
    "Grove": (70, 98, 58),
}
WATER = (98, 90, 50)
MINE_FLOOR = (168, 150, 118)
MINE_WALL = (58, 52, 46)


# одетые объекты (Scripts/dress_level.py) красим по материалу
MATERIAL_COLOR = {
    "MI_D_Grass": (112, 116, 76),
    "MI_D_Dirt": (176, 146, 100), "MI_D_Sand": (168, 148, 108),
    "MI_D_Rock": (108, 102, 94),
    "MI_D_Stone": (186, 164, 126),
    "MI_D_Water": WATER_COLOR, "M_River": WATER_COLOR, "M_Fall": WATER_COLOR, "M_Masonry": (150, 142, 128), "M_CaveRock": (108, 100, 92), "M_Rapids": WATER_COLOR,
    "MI_D_Fir": (58, 86, 52),
    "MI_D_Leaf": (96, 112, 62),
    "MI_D_Thatch": (170, 128, 70),
    "MI_D_Plaster": (150, 112, 80),
    "MI_D_Wood": (116, 84, 56),
    "MI_D_Canvas": (196, 176, 136),
    "MI_D_Charred": (52, 42, 36),
}


def color_of(label, folder):
    if any(word in label for word in ("Water", "River_Bed", "Bend_Bed", "Bend_Fall")):
        return WATER
    if label.startswith(("Ramp_River", "River_Wall")):
        return (96, 100, 92)
    if label.startswith(("Path_Up", "Ledge")):
        return (196, 178, 136)
    return FOLDER_COLOR.get(folder)


def outline(actor):
    """Выпуклый контур актора на плоскости XY и его высоты (низ, верх)."""
    comp = actor.static_mesh_component
    mesh = comp.static_mesh
    round_shape = mesh.get_name() in ("Cylinder", "Sphere", "Cone")
    if round_shape:
        local = [unreal.Vector(50 * math.cos(a), 50 * math.sin(a), z)
                 for a in (i * math.pi / 8 for i in range(16)) for z in (-50, 50)]
    else:
        local = [unreal.Vector(x, y, z)
                 for x in (-50, 50) for y in (-50, 50) for z in (-50, 50)]
    transform = actor.get_actor_transform()
    world = [unreal.MathLibrary.transform_location(transform, p) for p in local]
    points = sorted({(round(p.x, 1), round(p.y, 1)) for p in world})

    def half(seq):
        hull = []
        for p in seq:
            while len(hull) > 1 and ((hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1])
                                     - (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0])) <= 0:
                hull.pop()
            hull.append(p)
        return hull[:-1]

    hull = half(points) + half(points[::-1])
    return hull, min(p.z for p in world), max(p.z for p in world)


def fill(pixels, polygon, color):
    pts = [((x - X0) * SIZE / SPAN, (y - Y0) * SIZE / SPAN) for x, y in polygon]
    if len(pts) < 3:
        return
    top = max(0, int(min(p[1] for p in pts)))
    bottom = min(SIZE - 1, int(max(p[1] for p in pts)))
    for row in range(top, bottom + 1):
        y = row + 0.5
        xs = sorted(ax + (y - ay) * (bx - ax) / (by - ay)
                    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1])
                    if (ay <= y) != (by <= y))
        for left, right in zip(xs[::2], xs[1::2]):
            a, b = max(0, int(left + 0.5)), min(SIZE, int(right + 0.5))
            if a < b:
                pixels[row * SIZE + a:row * SIZE + b] = [color] * (b - a)


def inked(pixels):
    """Тёмная кромка на границах цветов, чтобы формы читались."""
    out = list(pixels)
    for i in range(SIZE + 1, SIZE * SIZE - SIZE - 1):
        if pixels[i] != pixels[i + 1] or pixels[i] != pixels[i + SIZE]:
            out[i] = tuple(int(c * 0.62) for c in pixels[i])
    return out


def write_png(path, pixels):
    raw = bytearray()
    for row in range(SIZE):
        raw.append(0)
        for color in pixels[row * SIZE:(row + 1) * SIZE]:
            raw.extend(color)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


def import_texture(path, name):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = "/Game/UI"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = unreal.load_asset("/Game/UI/" + name)
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_EDITOR_ICON)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    unreal.EditorAssetLibrary.save_loaded_asset(texture, only_if_is_dirty=False)


def river_faces():
    """Настоящее русло: грани сетки воды из build_terrain.py (в OBJ ось Y перевёрнута)."""
    path = os.path.join(unreal.Paths.project_saved_dir(), "Terrain", "SM_River.obj")
    if not os.path.exists(path):
        return []
    points, faces = [], []
    with open(path) as f:
        for line in f:
            part = line.split()
            if part and part[0] == "v":
                points.append((float(part[1]), -float(part[2])))
            elif part and part[0] == "f":
                faces.append([points[int(p.split("/")[0]) - 1] for p in part[1:]])
    return faces


def build():
    shapes = []
    overlay = []        # мост и тропа: рисуются поверх воды и скал
    for actor in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if not (isinstance(actor, unreal.StaticMeshActor)
                and (actor.actor_has_tag("GB_Script") or actor.actor_has_tag("GB_Dress"))):
            continue
        folder = str(actor.get_folder_path()).split("/")[-1]
        label = actor.get_actor_label()
        comp = actor.static_mesh_component
        if label.startswith(("Path_Up", "Ledge_Base", "Ledge_Mid", "Ledge_Tip")):
            overlay.append(((196, 172, 128), outline(actor)[0]))
            continue
        if label == "Bridge_Deck":
            overlay.append(((150, 142, 128), outline(actor)[0]))
            continue
        if label.startswith(("Bank_", "D_Land")):
            polygon, low, high = outline(actor)
            shapes.append((high - 2, low, folder, label, (112, 116, 76), polygon))       # земля: спрятана, но на карте нужна
            continue
        # модели из пака (dress_level.py): кроны кругами, дома по невидимой коробке под ними
        if "ElderboomVillage" in comp.static_mesh.get_path_name():
            if "Alder" in comp.static_mesh.get_name():
                o, e = actor.get_actor_bounds(False)
                radius = max(e.x, e.y) * 0.45
                polygon = [(o.x + radius * math.cos(i * math.pi / 6), o.y + radius * math.sin(i * math.pi / 6))
                           for i in range(12)]
                shapes.append((o.z + e.z, o.z - e.z, folder, label, (70, 98, 58), polygon))
            continue
        if folder in ("Mountain", "Terrain", "Fall", "Trail"):
            continue        # цельные сетки: на карте вместо них заглушки под ними
        covered = ("Collapse_Rubble", "River_Water", "Bend_Water", "Path_Up", "Ledge", "D_Cliffs", "Big_Rock",
                   "D_Land", "D_Shore", "Bank_", "Bridge_Deck", "Parapet", "Road_", "Path_Herb", "D_Road", "D_Trails")
        if not comp.get_editor_property("visible") and not label.startswith(covered):
            if label.startswith("D_Houses"):
                polygon, low, high = outline(actor)
                shapes.append((high, low, folder, label, (132, 96, 72), polygon))
            continue
        if label.startswith("Screen_Wall") or label.startswith("D_Edge") and actor.is_hidden_ed():
            continue
        material = actor.static_mesh_component.get_material(0)
        color = MATERIAL_COLOR.get(material.get_name() if material else "") or color_of(label, folder)
        if "Trunk" in label or label.startswith("D_Forest") and "Bark" in (material.get_name() if material else ""):
            color = None
        if color:
            polygon, low, high = outline(actor)
            shapes.append((high, low, folder, label, color, polygon))
    shapes.sort(key=lambda s: s[0])

    river = river_faces()
    world = [(112, 116, 76) if river else OUTSIDE] * (SIZE * SIZE)
    for _high, _low, _folder, _label, color, polygon in shapes:
        if not (river and color in (WATER, WATER_COLOR)):    # старые кубы воды шире настоящей реки
            fill(world, polygon, color)
    for polygon in river:
        fill(world, polygon, WATER_COLOR)
    for color, polygon in overlay:
        fill(world, polygon, color)

    # Каменоломня: пол внутри эллипса скалы, стены там, где камень на уровне груди
    mine = [OUTSIDE] * (SIZE * SIZE)
    ellipse = [(2800 * math.cos(i / 40 * math.pi), -5000 + 1800 * math.sin(i / 40 * math.pi))
               for i in range(80)]
    fill(mine, ellipse, MINE_FLOOR)
    for high, low, folder, label, color, polygon in shapes:
        if folder == "Quarry" and "Water" in label:
            fill(mine, polygon, WATER)
        elif folder in ("Rock", "Quarry") and low <= 100 <= high:
            fill(mine, polygon, MINE_WALL)

    # обходной лаз заделан: в породе он остался, но на карте его быть не должно
    for x0, x1, y0, y1 in ((-1200, -1100, -5600, -5200), (-1200, 600, -5800, -5600), (-500, -100, -6100, -5800),
                           (600, 1100, -5700, -5600)):
        fill(mine, [(x0 - 10, y0 - 10), (x1 + 10, y0 - 10), (x1 + 10, y1 + 10), (x0 - 10, y1 + 10)], MINE_WALL)

    # логово лежит ниже: отдельная картинка, когда герой внизу
    lair = [OUTSIDE] * (SIZE * SIZE)
    for x0, x1, y0, y1 in ((700, 1100, -5500, -4800), (700, 1400, -5900, -5500), (1400, 2400, -6100, -5000)):
        fill(lair, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], MINE_FLOOR)

    out_dir = os.path.join(unreal.Paths.project_saved_dir(), "Minimap")
    os.makedirs(out_dir, exist_ok=True)
    for name, pixels in (("T_Map", world), ("T_MapMine", mine), ("T_MapLair", lair)):
        path = os.path.abspath(os.path.join(out_dir, name + ".png"))
        write_png(path, inked(pixels))
        import_texture(path, name)
    unreal.log("Миникарта построена: %d фигур" % len(shapes))


build()
