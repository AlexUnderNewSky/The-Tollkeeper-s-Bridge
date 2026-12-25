"""Одевает greybox: цвета и фактуры, недостающая земля, края карты, лес и мелочи, свет.

Запуск: Tools -> Execute Python Script при открытой L_TollkeepersBridge.
Повторный запуск стирает и строит заново только своё (тег GB_Dress).
Геометрию квеста (GB_Script) не двигает, только назначает материалы и меняет форму крон.
После запуска перестроить миникарту: Scripts/build_minimap.py.
"""
import math
import re

import unreal

TAG = "GB_Dress"
FOLDER = "Dress/"
# прямоугольник суши
X0, X1, Y0, Y1 = -9000, 10600, -9500, 12400

actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

CUBE = unreal.load_asset("/Engine/BasicShapes/Cube")
CYL = unreal.load_asset("/Engine/BasicShapes/Cylinder")
CONE = unreal.load_asset("/Engine/BasicShapes/Cone")
BALL = unreal.load_asset("/Engine/BasicShapes/Sphere")


def rnd(i, k=0):
    """Псевдослучайное 0..1, одинаковое от запуска к запуску."""
    v = math.sin(i * 12.9898 + k * 78.233) * 43758.5453
    return v - math.floor(v)


# ---------------------------------------------------------------- материалы

def master():
    path = "/Game/Greybox/M_D_Surface"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_D_Surface", "/Game/Greybox", unreal.Material, unreal.MaterialFactoryNew())

    def node(cls, x, y):
        return mel.create_material_expression(m, cls, x, y)

    def vector(name, value, y):
        n = node(unreal.MaterialExpressionVectorParameter, -900, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", unreal.LinearColor(*value))
        return n

    def scalar(name, value, y):
        n = node(unreal.MaterialExpressionScalarParameter, -900, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", value)
        return n

    def link(a, b, pin, out=""):
        assert mel.connect_material_expressions(a, out, b, pin), pin

    pos = node(unreal.MaterialExpressionWorldPosition, -900, -500)
    color_a = vector("ColorA", (0.1, 0.1, 0.1, 1), -350)
    color_b = vector("ColorB", (0.2, 0.2, 0.2, 1), -200)
    stretch = vector("Stretch", (0.01, 0.01, 0.01, 1), -50)
    fine = scalar("Fine", 7.0, 100)
    rough = scalar("Rough", 0.9, 250)
    glow = scalar("Glow", 0.0, 350)

    def noise(source, y, low, high):
        n = node(unreal.MaterialExpressionNoise, -450, y)
        n.set_editor_property("noise_function", unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_TEX)
        n.set_editor_property("levels", 2)
        n.set_editor_property("scale", 1.0)
        n.set_editor_property("quality", 1)
        n.set_editor_property("output_min", low)
        n.set_editor_property("output_max", high)
        link(source, n, "World Position")
        return n

    big = node(unreal.MaterialExpressionMultiply, -650, -450)
    link(pos, big, "A")
    link(stretch, big, "B")
    small = node(unreal.MaterialExpressionMultiply, -650, -300)
    link(big, small, "A")
    link(fine, small, "B")
    blend = node(unreal.MaterialExpressionLinearInterpolate, -250, -300)
    link(color_a, blend, "A")
    link(color_b, blend, "B")
    link(noise(big, -450, 0.0, 1.0), blend, "Alpha")
    speck = node(unreal.MaterialExpressionMultiply, -50, -250)
    link(blend, speck, "A")
    link(noise(small, -150, 0.75, 1.25), speck, "B")
    emissive = node(unreal.MaterialExpressionMultiply, 100, 100)
    link(speck, emissive, "A")
    link(glow, emissive, "B")
    mel.connect_material_property(speck, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eal.save_asset(path, only_if_is_dirty=False)
    return m


# имя: (цвет A, цвет B, размер пятна в см по X/Y/Z, шероховатость, свечение)
LOOK = {
    "Grass": ((0.028, 0.045, 0.012), (0.105, 0.095, 0.032), (420, 420, 420), 0.95, 0),
    "Dirt": ((0.045, 0.028, 0.015), (0.13, 0.085, 0.045), (230, 230, 230), 0.95, 0),
    "Rock": ((0.035, 0.035, 0.033), (0.15, 0.14, 0.12), (260, 260, 110), 0.9, 0),
    "Stone": ((0.07, 0.065, 0.055), (0.22, 0.2, 0.17), (90, 90, 55), 0.85, 0),
    "Wood": ((0.035, 0.019, 0.008), (0.14, 0.075, 0.03), (160, 160, 14), 0.8, 0),
    "Plaster": ((0.16, 0.11, 0.065), (0.34, 0.27, 0.17), (140, 140, 140), 0.95, 0),
    "Thatch": ((0.07, 0.045, 0.012), (0.27, 0.18, 0.055), (25, 25, 160), 0.95, 0),
    "Canvas": ((0.17, 0.13, 0.08), (0.33, 0.27, 0.17), (80, 80, 80), 0.95, 0),
    "Bark": ((0.022, 0.014, 0.008), (0.085, 0.055, 0.032), (30, 30, 190), 0.95, 0),
    "Fir": ((0.008, 0.028, 0.012), (0.04, 0.085, 0.03), (90, 90, 45), 0.95, 0),
    "Leaf": ((0.03, 0.045, 0.01), (0.13, 0.11, 0.025), (70, 70, 70), 0.95, 0),
    "Water": ((0.004, 0.022, 0.019), (0.018, 0.06, 0.047), (520, 190, 300), 0.08, 0),
    "Bone": ((0.3, 0.27, 0.2), (0.55, 0.5, 0.4), (40, 40, 40), 0.7, 0),
    "Iron": ((0.02, 0.02, 0.022), (0.07, 0.065, 0.06), (50, 50, 50), 0.45, 0),
    "Window": ((0.5, 0.2, 0.04), (0.9, 0.45, 0.1), (60, 60, 60), 0.5, 2.5),
    "Dark": ((0.004, 0.004, 0.004), (0.01, 0.009, 0.008), (100, 100, 100), 1.0, 0),
    "Smoke": ((0.22, 0.23, 0.24), (0.42, 0.42, 0.43), (160, 160, 160), 1.0, 0.25),
    "Poison": ((0.05, 0.2, 0.03), (0.2, 0.5, 0.08), (20, 20, 20), 0.2, 0.8),
    "Charred": ((0.006, 0.005, 0.004), (0.04, 0.032, 0.026), (50, 50, 50), 0.8, 0),
}


def materials():
    parent = master()
    out = {}
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    for name, (a, b, size, rough, glow) in LOOK.items():
        path = "/Game/Greybox/MI_D_" + name
        if eal.does_asset_exist(path):
            mi = unreal.load_asset(path)
        else:
            mi = tools.create_asset("MI_D_" + name, "/Game/Greybox",
                                    unreal.MaterialInstanceConstant,
                                    unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, parent)
        mel.set_material_instance_vector_parameter_value(mi, "ColorA", unreal.LinearColor(*a, 1))
        mel.set_material_instance_vector_parameter_value(mi, "ColorB", unreal.LinearColor(*b, 1))
        mel.set_material_instance_vector_parameter_value(
            mi, "Stretch", unreal.LinearColor(1 / size[0], 1 / size[1], 1 / size[2], 1))
        mel.set_material_instance_scalar_parameter_value(mi, "Rough", rough)
        mel.set_material_instance_scalar_parameter_value(mi, "Glow", float(glow))
        mel.update_material_instance(mi)
        eal.save_asset(path, only_if_is_dirty=False)
        out[name] = mi
    return out


# первое совпавшее начало имени актора выигрывает
BY_LABEL = (
    (("River_Water", "Bend_Water", "Bend_Fall", "Water_"), "Water"),
    (("Bank_", "Bend_Land"), "Grass"),
    (("Bend_Bed", "River_Bed", "River_Wall", "Ramp_River", "Pier", "Rock", "Boulder",
      "Big_Rock", "Ledge", "Shore", "Spoil", "Den_Rock", "Secret_", "Collapse",
      "Plug_", "CliffExit_Low", "CliffExit_Left", "CliffExit_Right", "CliffExit_Top"), "Rock"),
    (("CliffExit_Dark",), "Dark"),
    (("Path_", "Road_"), "Dirt"),
    (("Bridge_Deck", "Parapet", "VillageWell_Ring", "Campfire_Ring"), "Stone"),
    (("House_Walls", "Herbalist_Back", "Herbalist_Side", "Herbalist_Front",
      "Herbalist_Lintel"), "Plaster"),
    (("House_Roof", "VillageWell_Roof", "Vil_Broom_Straw"), "Thatch"),
    (("House_Window",), "Window"),
    (("Camp_Tent", "Lair_Sack", "Vil_Sack", "Vil_ArmSack", "Rope", "Bell_Rope"), "Canvas"),
    (("River_Trunk", "Screen_Trunk", "Tree_", "Camp_Grove_Trunk", "Grove_Trunk",
      "Village_Trunk"), "Bark"),
    (("River_Crown", "Screen_Crown", "Camp_Grove_Crown", "Grove_Crown",
      "Village_Crown"), "Fir"),
    (("Bush_", "Camp_Grove_Bush"), "Leaf"),
    (("Clue_", "Bone_"), "Bone"),
    (("Camp_Smoke", "Note_", "Trail_Cloth", "Trail_Body"), "Canvas"),
    (("Trail_Hat", "Trail_Shoe", "Board_Chalk", "Claw_Mark"), "Dark"),
    (("Trail_Lantern", "Merc_Helmet"), "Iron"),
    (("Use_GuardCampfire",), "Charred"),
    (("Window_Sill",), "Rock"),
    (("Bell_", "Vil_Axe_Head", "Vil_Hammer_Head", "MineRail"), "Iron"),
    (("Barrel", "Crate", "Table", "Frame_", "PlankE", "PlankN", "PlankS", "PlankW", "Timber",
      "Portal", "Fence", "Trough", "Signpost", "Cart", "Checkpoint", "Toll_", "Campfire_Log",
      "Board_Leg", "Vil_", "Garden_", "Lair_", "Chest_", "Seat_", "Herbalist_Shelf",
      "Herbalist_Bed", "House_Door", "VillageWell_Post", "Minecart", "Den_"), "Wood"),
)
# эти материалы можно заменять; свои цвета (кровь, сумка, одежда) не трогаем
PLAIN = ("WorldGridMaterial", "DefaultMaterial", "BasicShapeMaterial", "M_Dirt_Greybox",
         "M_Wood_Greybox", "M_Water_Greybox", "DefaultTextMaterialOpaque")


def paint(mats):
    count = 0
    for actor in actors.get_all_level_actors():
        if not isinstance(actor, unreal.StaticMeshActor) or actor.actor_has_tag(TAG):
            continue
        # номер в середине имени мешает сравнению: House_3_Walls -> House_Walls
        label = re.sub(r"_\d+(?=_)", "", actor.get_actor_label())
        comp = actor.static_mesh_component
        current = comp.get_material(0)
        name = current.get_name() if current else ""
        if not (name in PLAIN or name.startswith("MI_D_")):
            continue
        for starts, look in BY_LABEL:
            if label.startswith(starts):
                for i in range(comp.get_num_materials()):
                    comp.set_material(i, mats[look])
                count += 1
                break
    return count


# ---------------------------------------------------------------- строительство

class Builder:
    def __init__(self, mats):
        self.mats = mats
        self.n = 0

    def mesh(self, folder, asset, center, size, look, rot=None, solid=True, shadow=True):
        self.n += 1
        actor = actors.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(*center), rot or unreal.Rotator())
        comp = actor.static_mesh_component
        comp.set_static_mesh(asset)
        actor.set_actor_scale3d(unreal.Vector(*(s / 100 for s in size)))
        comp.set_material(0, self.mats[look])
        if not solid:
            comp.set_collision_profile_name("NoCollision")
        if not shadow:
            comp.set_editor_property("cast_shadow", False)
        actor.set_actor_label("D_%s_%04d" % (folder, self.n))
        actor.set_folder_path(FOLDER + folder)
        actor.set_editor_property("tags", [unreal.Name(TAG)])
        return actor

    def box(self, folder, x, y, z, look, **kw):
        return self.mesh(folder, CUBE, [(a + b) / 2 for a, b in (x, y, z)],
                         [abs(b - a) for a, b in (x, y, z)], look, **kw)

    def fir(self, x, y, z, i, far=False):
        height = 520 + rnd(i, 1) * 420
        width = 230 + rnd(i, 2) * 150
        self.mesh("Forest", CYL, (x, y, z + height * 0.2), (38, 38, height * 0.4), "Bark",
                  solid=not far, shadow=not far)
        for level, (rise, scale) in enumerate(((0.48, 1.0), (0.76, 0.7))):
            self.mesh("Forest", CONE, (x, y, z + height * rise), (width * scale, width * scale, height * 0.5),
                      "Fir", solid=False, shadow=not far and level == 0)

    def stone(self, x, y, z, i, size):
        rot = unreal.Rotator(pitch=rnd(i, 3) * 30 - 15, yaw=rnd(i, 4) * 360, roll=rnd(i, 5) * 30 - 15)
        self.mesh("Stones", BALL if rnd(i, 6) < 0.6 else CUBE, (x, y, z + size * 0.15),
                  (size, size * (0.6 + rnd(i, 7) * 0.5), size * 0.55), "Rock", rot)


def clear():
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)


def build_land(b):
    """Достраивает сушу до прямоугольника и пускает воду в верхнее русло."""
    for x, y in (((X0, -5000), (Y0, -2600)), ((X0, -8600), (-2600, 1500)), ((5000, X1), (Y0, 1500))):
        b.box("Land", x, y, (-750, 0), "Grass")
    # за деревней начинается уступ реки: под огородами земля остаётся вровень с двором
    for x, y in (((-5000, -3900), (3000, 4600)), ((-3900, -3100), (3000, 3800))):
        b.box("Land", x, y, (-750, 0), "Grass")
    # выше скалы река тоже есть; к самой скале воду не подводим: под ней логово
    b.box("Land", (-2000, 2000), (Y0, -6900), (-255, -250), "Water", solid=False)


def build_edges(b):
    """Гряда холмов по краю карты и невидимая стена перед ней."""
    sides = ((X0, None, -1), (X1, None, 1), (None, Y0, -1), (None, Y1, 1))
    i = 0
    for x, y, out in sides:
        along = (Y0, Y1) if x is not None else (X0, X1)
        pos = along[0]
        while pos <= along[1]:
            i += 1
            radius = 1500 + rnd(i, 8) * 1500
            tall = 900 + rnd(i, 9) * 1600
            push = radius * 0.38
            cx = x + out * push if x is not None else pos
            cy = y + out * push if y is not None else pos
            river = x is None and -2400 < pos < 2400 and out < 0
            downriver = x is None and out > 0 and -8000 < pos < -1000
            base = 0 if cy < 1500 else -700
            if not (river or downriver):
                b.mesh("Edge", BALL, (cx, cy, base - tall * 0.08), (radius, radius, tall), "Grass",
                       unreal.Rotator(pitch=0, yaw=rnd(i, 10) * 360, roll=0), shadow=False)
                b.mesh("Edge", BALL, (cx + rnd(i, 11) * 500 - 250, cy + rnd(i, 12) * 500 - 250, base),
                       (radius * 0.5, radius * 0.35, tall * 0.75), "Rock",
                       unreal.Rotator(pitch=rnd(i, 13) * 24 - 12, yaw=rnd(i, 14) * 360, roll=0), shadow=False)
                for k in range(3):
                    tx = cx + (rnd(i, 20 + k) - 0.5) * radius * 0.5
                    ty = cy + (rnd(i, 30 + k) - 0.5) * radius * 0.5
                    d = math.hypot(tx - cx, ty - cy) / (radius / 2)
                    top = base - tall * 0.08 + tall / 2 * math.sqrt(max(0, 1 - d * d))
                    b.fir(tx, ty, top - 70, i * 7 + k, far=True)
            pos += 850
    for x, y in (((X0 - 40, X0), (Y0, Y1)), ((X1, X1 + 40), (Y0, Y1)),
                 ((X0, X1), (Y0 - 40, Y0)), ((X0, X1), (Y1, Y1 + 40))):
        wall = b.box("Edge", x, y, (-1600, 1800), "Dark", shadow=False)
        wall.set_actor_hidden_in_game(True)
        wall.set_is_temporarily_hidden_in_editor(True)


def build_places(b):
    """Пустые места получают смысл: голод в деревне, дорога из города, брошенный хутор."""
    # свежие могилы за дорогой
    for i in range(14):
        x, y = -6900 + (i % 7) * 190, -1700 - (i // 7) * 330 + rnd(i, 40) * 50
        b.box("Graves", (x - 45, x + 45), (y - 100, y + 100), (0, 18 + rnd(i, 41) * 14), "Dirt", solid=False)
        b.box("Graves", (x - 6, x + 6), (y - 116, y - 104), (0, 110), "Wood", solid=False)
        b.box("Graves", (x - 32, x + 32), (y - 116, y - 104), (74, 86), "Wood", solid=False)
    # пустые поля: борозды и пугало
    for cx, cy in ((-6150, -1000), (-7300, -4200), (-6200, -4300)):
        for k in range(8):
            y = cy - 420 + k * 120
            b.box("Fields", (cx - 480, cx + 480), (y - 28, y + 28), (0, 10), "Dirt", solid=False)
        b.box("Fields", (cx - 6, cx + 6), (cy - 6, cy + 6), (0, 190), "Wood", solid=False)
        b.box("Fields", (cx - 70, cx + 70), (cy - 5, cy + 5), (140, 152), "Wood", solid=False)
        b.mesh("Fields", BALL, (cx, cy, 205), (42, 42, 48), "Canvas", solid=False)
    # сгоревший хутор выше по реке
    for n, (hx, hy) in enumerate(((-6900, -6400), (-6100, -7300), (-7600, -7500))):
        b.box("Ruins", (hx - 220, hx + 220), (hy - 180, hy - 160), (0, 190), "Charred")
        b.box("Ruins", (hx - 220, hx - 200), (hy - 180, hy + 180), (0, 130), "Charred")
        b.box("Ruins", (hx + 200, hx + 220), (hy - 180, hy + 40), (0, 80), "Charred")
        b.box("Ruins", (hx - 70, hx - 10), (hy + 60, hy + 120), (0, 330), "Stone")
        for k in range(6):
            b.mesh("Ruins", CUBE, (hx + rnd(n * 9 + k, 42) * 320 - 160, hy + rnd(n * 9 + k, 43) * 280 - 140, 20),
                   (240, 16, 16), "Charred",
                   unreal.Rotator(pitch=rnd(k, 44) * 24 - 12, yaw=rnd(n * 9 + k, 45) * 180, roll=0), solid=False)
    # дорога из города, по которой пришла телега, и брошенный обоз у неё
    points = ((2000, 0), (3000, -450), (4200, -800), (5600, -850), (7000, -550), (8800, -900), (10600, -1000))
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        b.mesh("Road", CUBE, ((ax + bx) / 2, (ay + by) / 2, 1), (math.hypot(bx - ax, by - ay) + 60, 340, 2),
               "Dirt", unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(by - ay, bx - ax)), roll=0), solid=False)
    for i, x in enumerate(((5600, -560), (7600, -350), (9400, -640))):
        x, y = x
        b.box("Road", (x - 20, x + 20), (y - 20, y + 20), (0, 110), "Stone")
    b.mesh("Road", CUBE, (6300, -1150, 55), (260, 130, 70), "Wood", unreal.Rotator(pitch=0, yaw=25, roll=28))
    for i, (x, y) in enumerate(((6200, -1040), (6450, -1240), (6700, -1090))):
        b.mesh("Road", CYL, (x, y, 12), (110, 110, 16), "Wood",
               unreal.Rotator(pitch=0, yaw=0, roll=(0, 0, 76)[i]), solid=False)
    # вырубка: наёмники берут дрова у заставы
    for i in range(16):
        x, y = 5600 + rnd(i, 46) * 2200, -2600 - rnd(i, 47) * 1600
        b.mesh("Logging", CYL, (x, y, 30), (80, 80, 60), "Bark")
        if i % 3 == 0:
            b.mesh("Logging", CYL, (x + 140, y + 90, 34), (68, 68, 380), "Bark",
                   unreal.Rotator(pitch=90, yaw=rnd(i, 48) * 180, roll=0))


GROUND = ("Bank_", "Bend_Land")


def obstacles():
    """Всё, рядом с чем деревья не сажаем: (x0, x1, y0, y1)."""
    out = []
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(GROUND) or label.startswith("D_Land"):
            continue
        if isinstance(actor, unreal.StaticMeshActor):
            o, e = actor.get_actor_bounds(False)
            if e.x > 6000 or e.y > 6000 or label.startswith(("River_", "D_Edge")):
                continue
            pad = 420 if label.startswith(("Road", "Path", "Blood", "Massacre", "Trail", "D_Road")) else 230
        else:
            name = actor.get_class().get_name()
            if any(w in name for w in ("Light", "Fog", "Sky", "Cloud", "Volume", "Nav", "Sound")):
                continue
            o, e = actor.get_actor_location(), unreal.Vector(0, 0, 0)
            pad = 420
        out.append((o.x - e.x - pad, o.x + e.x + pad, o.y - e.y - pad, o.y + e.y + pad))
    return out


def ground_z(x, y):
    hit = unreal.SystemLibrary.line_trace_single(
        world, unreal.Vector(x, y, 3000), unreal.Vector(x, y, -2000),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    data = hit.to_tuple()
    actor = data[9]
    if not actor or not actor.get_actor_label().startswith(GROUND + ("D_Land",)):
        return None
    z = data[4].z
    return z if z > -900 or y > 1500 else None


def build_forest(b):
    """Лес, кусты и камни везде, где пусто."""
    blocked = obstacles()
    cells = {}
    for rect in blocked:
        for cx in range(int(rect[0] // 1000), int(rect[1] // 1000) + 1):
            for cy in range(int(rect[2] // 1000), int(rect[3] // 1000) + 1):
                cells.setdefault((cx, cy), []).append(rect)

    def free(x, y):
        return not any(r[0] < x < r[1] and r[2] < y < r[3]
                       for r in cells.get((int(x // 1000), int(y // 1000)), ()))

    step, i = 440, 0
    planted = {"fir": 0, "bush": 0, "stone": 0, "tuft": 0}
    for gx in range((X1 - X0) // step):
        for gy in range((Y1 - Y0) // step):
            i += 1
            x = X0 + step * (gx + 0.15 + rnd(i, 50) * 0.7)
            y = Y0 + step * (gy + 0.15 + rnd(i, 51) * 0.7)
            # двор деревни и предмостье остаются открытыми
            yard = -7700 < x < -4300 and -500 < y < 3700
            post = 1900 < x < 4600 and -1100 < y < 900
            camp = math.hypot(x - 8200, y - 7100) < 1600   # поляна роты видна с уступа
            if camp or not free(x, y):
                continue
            z = ground_z(x, y)
            if z is None:
                continue
            far = x < -7600 or x > 6200 or y > 4200
            pick = rnd(i, 52)
            if yard or post:
                if pick < 0.5:
                    b.mesh("Tufts", CONE, (x, y, z + 14), (60, 60, 30), "Leaf", solid=False, shadow=False)
                    planted["tuft"] += 1
            elif pick < (0.36 if far else 0.45):
                b.fir(x, y, z, i, far)
                planted["fir"] += 1
            elif pick < 0.62:
                size = 80 + rnd(i, 53) * 110
                b.mesh("Bushes", BALL, (x, y, z + size * 0.2), (size, size, size * 0.65), "Leaf",
                       solid=False, shadow=False)
                planted["bush"] += 1
            elif pick < 0.69:
                b.stone(x, y, z, i, 90 + rnd(i, 54) * 180)
                planted["stone"] += 1
            elif pick < 0.86 and not far:
                for k in range(3):
                    b.mesh("Tufts", CONE, (x + rnd(i, 55 + k) * 160 - 80, y + rnd(i, 58 + k) * 160 - 80, z + 16),
                           (46, 46, 34), "Leaf", solid=False, shadow=False)
                planted["tuft"] += 1
    return planted


def shape_trees(b):
    """Шары на стволах становятся еловыми конусами, голые стволы получают крону."""
    for actor in actors.get_all_level_actors():
        if not isinstance(actor, unreal.StaticMeshActor) or actor.actor_has_tag(TAG):
            continue
        label = actor.get_actor_label()
        comp = actor.static_mesh_component
        if label.startswith(("River_Crown", "Screen_Crown", "Camp_Grove_Crown", "Grove_Crown", "Village_Crown")):
            comp.set_static_mesh(CONE)
            if label.startswith("Village_Crown"):   # не на уровне головы
                at = actor.get_actor_location()
                actor.set_actor_location(unreal.Vector(at.x, at.y, 440), False, False)
                actor.set_actor_scale3d(unreal.Vector(2.3, 2.3, 2.6))
        elif label.startswith("Tree_"):
            o, e = actor.get_actor_bounds(False)
            height, index = e.z * 2, int(label.split("_")[1])
            width = 220 + rnd(index, 60) * 120
            for rise, scale in ((0.72, 1.0), (1.02, 0.68)):
                b.mesh("Crowns", CONE, (o.x, o.y, o.z - e.z + height * rise),
                       (width * scale, width * scale, height * 0.55), "Fir", solid=False)


def scatter_screen(b):
    """Ельник, скрывающий лагерь: не строй, а неровная полоса с разной высотой."""
    parts = {a.get_actor_label(): a for a in actors.get_all_level_actors()
             if a.get_actor_label().startswith(("Screen_Trunk_", "Screen_Crown_"))}
    count = len(parts) // 2
    for i in range(1, count + 1):
        x = 2250 + (i - 1) / count * 7600 + rnd(i, 70) * 500 - 250
        # гуще в середине полосы, к краям редеет
        y = 1250 + (rnd(i, 71) + rnd(i, 72) - 1) * 650
        top = 480 + rnd(i, 73) * 480
        base = 80 + rnd(i, 74) * 90
        width = 250 + rnd(i, 75) * 190
        trunk, crown = parts["Screen_Trunk_%03d" % i], parts["Screen_Crown_%03d" % i]
        trunk.set_actor_location(unreal.Vector(x, y, top * 0.2), False, False)
        trunk.set_actor_scale3d(unreal.Vector(0.45, 0.45, top * 0.4 / 100))
        crown.set_actor_location(unreal.Vector(x, y, (top + base) / 2), False, False)
        crown.set_actor_scale3d(unreal.Vector(width / 100, width / 100, (top - base) / 100))
    # подлесок закрывает просветы на уровне глаз
    for i in range(70):
        x, y = 2300 + i * 108 + rnd(i, 76) * 160, 850 + rnd(i, 77) * 850
        size = 130 + rnd(i, 78) * 150
        b.mesh("Bushes", BALL, (x, y, size * 0.22), (size, size * 0.85, size * 0.7), "Leaf",
               solid=False, shadow=False)


def tidy(b):
    """Старые цилиндры-заглушки прячет, столбы дыма превращает в клубы."""
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if actor.actor_has_tag(TAG):
            continue
        if label == "NPC_Varga" or label.startswith(("Enemy_Guard_", "Camp_Smoke_")):
            actor.set_actor_hidden_in_game(True)
            actor.set_is_temporarily_hidden_in_editor(True)
        if label.startswith("Camp_Smoke_"):
            o, e = actor.get_actor_bounds(False)
            index = int(label.rsplit("_", 1)[1])
            for k in range(9):
                size = 90 + k * 34
                b.mesh("Smoke", BALL,
                       (o.x + k * 38 + rnd(index * 9 + k, 80) * 60, o.y - k * 22, o.z - e.z + 120 + k * 150),
                       (size, size, size * 1.25), "Smoke", solid=False, shadow=False)


# квестовые предметы: имя актора -> материал вместо клетки
QUEST_LOOK = {"Quest_Vial": "Poison", "Quest_Well": "Stone", "Quest_Ledger": "Charred",
              "Quest_Note_Ledge": "Canvas", "Quest_Note_Works": "Canvas", "Quest_Note_Body": "Canvas"}


def quest_objects(b):
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label not in QUEST_LOOK:
            continue
        for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
            comp.set_material(0, b.mats[QUEST_LOOK[label]])
        if label == "Quest_Well":   # вода, стойки и навес, чтобы читался как колодец
            at = actor.get_actor_location()
            b.mesh("Well", CYL, (at.x, at.y, 91), (128, 128, 3), "Water", solid=False, shadow=False)
            for dx in (-90, 90):
                b.box("Well", (at.x + dx - 7, at.x + dx + 7), (at.y - 7, at.y + 7), (0, 230), "Wood",
                      solid=False)
            for side in (-1, 1):
                b.mesh("Well", CUBE, (at.x, at.y + side * 32, 238), (240, 82, 10), "Thatch",
                       unreal.Rotator(pitch=0, yaw=0, roll=side * 28), solid=False)


def lighting():
    """Низкое вечернее солнце и сырая дымка над рекой."""
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight):
            actor.set_actor_rotation(unreal.Rotator(pitch=-34, yaw=-138, roll=0), False)
            light = actor.light_component
            light.set_intensity(8.0)
            light.set_light_color(unreal.LinearColor(1.0, 0.8, 0.6, 1))
        elif isinstance(actor, unreal.SkyLight):
            light = actor.light_component
            light.set_editor_property("real_time_capture", True)
            light.set_intensity(3.5)
            light.set_editor_property("lower_hemisphere_is_black", False)
            light.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.12, 0.11, 0.09, 1))
        elif isinstance(actor, unreal.ExponentialHeightFog):
            fog = actor.component
            actor.set_actor_location(unreal.Vector(0, 0, -200), False, False)
            fog.set_editor_property("fog_density", 0.028)
            fog.set_editor_property("fog_height_falloff", 0.12)
            fog.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.16, 0.2, 0.23, 1))
            fog.set_editor_property("start_distance", 900.0)


def main():
    clear()
    mats = materials()
    painted = paint(mats)
    b = Builder(mats)
    build_land(b)
    build_edges(b)
    build_places(b)
    shape_trees(b)
    scatter_screen(b)
    tidy(b)
    quest_objects(b)
    planted = build_forest(b)
    lighting()
    unreal.log("Одето: перекрашено %d, добавлено %d, %s" % (painted, b.n, planted))
    return painted, b.n, planted


result = main()
