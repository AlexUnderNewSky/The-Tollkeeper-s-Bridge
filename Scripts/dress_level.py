"""Одевает greybox: цвета и фактуры, недостающая земля, края карты, лес и мелочи, свет.

Запуск: Tools -> Execute Python Script при открытой L_TollkeepersBridge.
Повторный запуск стирает и строит заново только своё (тег GB_Dress).
Геометрию квеста (GB_Script) не двигает, только назначает материалы и меняет форму крон.
После запуска перестроить миникарту: Scripts/build_minimap.py.
"""
import json
import math
import os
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
PLANE = unreal.load_asset("/Engine/BasicShapes/Plane")


# бесплатный пак ElderBoom Hollow (Fab). Лежит только локально, в репозиторий не идёт;
# без него скрипт собирает деревню и лес из примитивов.
PACK = "/Game/ElderboomVillage/Meshes/"
HAS_PACK = eal.does_asset_exist(PACK + "SM_BlackAlder_Field_04")
ALDERS = (("SM_BlackAlder_Field_04", 1151), ("SM_BlackAlder_Forest_05_PP", 1107),
          ("SM_BlackAlder_Field_04", 1151), ("SM_BlackAlder_Forest_01", 2093))


def pack_mesh(name):
    return unreal.load_asset(name if name.startswith("/Game/") else PACK + name)


# Old Mine (Quixel) и Medieval Village Props: тоже только локально
MINE_PACK = "/Game/Scene_OldMine/Assets/Megascans/3D_Assets/"
PROPS_PACK = "/Game/MedievalVillageProps/"
HAS_MINE = eal.does_asset_exist(MINE_PACK + "Ind_Min_Cart_Metal_Old_02/SM_Ind_Min_Cart_Metal_Old_02")
HAS_PROPS = eal.does_asset_exist(PROPS_PACK + "Vehicles/Cart/Meshes/SM_Cart_A")


def om(name, part=""):
    return "%s%s/SM_%s%s" % (MINE_PACK, name, name, part)


def mv(path):
    """mv("Container/Crate/Crate_A")"""
    folder, name = path.rsplit("/", 1)
    return "%s%s/Meshes/SM_%s" % (PROPS_PACK, folder, name)


def hide(actor, collision=True):
    """Прячет заглушку; коллизия по умолчанию остаётся."""
    for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
        comp.set_visibility(False)   # сохраняется вместе с уровнем, в отличие от "глазика"
    if not collision:
        actor.set_actor_enable_collision(False)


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
    "Sand": ((0.11, 0.08, 0.045), (0.27, 0.2, 0.11), (90, 90, 90), 0.95, 0),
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
    for name, path in (("Grass", "/Game/Greybox/M_Grass"), ("Dirt", "/Game/Greybox/M_TrailDirt"),
                       ("Smoke", "/Game/Greybox/M_Smoke")):
        if eal.does_asset_exist(path):          # настоящие поверхности из build_water.py
            out[name] = unreal.load_asset(path)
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

    def prop(self, folder, name, pos, yaw=0.0, scale=(1, 1, 1), rot=None, solid=False, shadow=True, mats=()):
        """Модель из пака со своими материалами."""
        self.n += 1
        actor = actors.spawn_actor_from_class(
            unreal.StaticMeshActor, unreal.Vector(*pos), rot or unreal.Rotator(pitch=0, yaw=yaw, roll=0))
        comp = actor.static_mesh_component
        comp.set_static_mesh(pack_mesh(name))
        actor.set_actor_scale3d(unreal.Vector(*scale))
        for i, mat in enumerate(mats):
            if mat:
                comp.set_material(i, unreal.load_asset("/Game/ElderboomVillage/Materials/" + mat))
        if not solid:
            comp.set_collision_profile_name("NoCollision")
        if not shadow:
            comp.set_editor_property("cast_shadow", False)
        actor.set_actor_label("D_%s_%04d" % (folder, self.n))
        actor.set_folder_path(FOLDER + folder)
        actor.set_editor_property("tags", [unreal.Name(TAG)])
        return actor

    def alder(self, x, y, z, height, i, far=False):
        name, native = ALDERS[int(rnd(i, 90) * 4) % 4]
        scale = height / native
        self.prop("Forest", name, (x, y, z), rnd(i, 91) * 360, (scale, scale, scale), shadow=not far)

    def bush(self, x, y, z, size, i):
        """Куст: молодая ольха по пояс; без пака - шар."""
        if HAS_PACK:
            scale = size * 1.2 / 1151.0
            self.prop("Bushes", "SM_BlackAlder_Field_04", (x, y, z - 10), rnd(i, 95) * 360,
                      (scale * 1.5, scale * 1.5, scale), shadow=False)
        else:
            self.mesh("Bushes", BALL, (x, y, z + size * 0.2), (size, size, size * 0.65), "Leaf",
                      solid=False, shadow=False)

    def box(self, folder, x, y, z, look, **kw):
        return self.mesh(folder, CUBE, [(a + b) / 2 for a, b in (x, y, z)],
                         [abs(b - a) for a, b in (x, y, z)], look, **kw)

    def fir(self, x, y, z, i, far=False):
        height = 520 + rnd(i, 1) * 420
        width = 230 + rnd(i, 2) * 150
        if HAS_PACK:
            if not far:   # ствол держит игрока, крона проходима
                hide(self.mesh("Trunks", CYL, (x, y, z + 150), (45, 45, 300), "Bark", shadow=False))
            self.alder(x, y, z, height * 1.05, i, far)
            return
        self.mesh("Forest", CYL, (x, y, z + height * 0.2), (38, 38, height * 0.4), "Bark",
                  solid=not far, shadow=not far)
        for level, (rise, scale) in enumerate(((0.48, 1.0), (0.76, 0.7))):
            self.mesh("Forest", CONE, (x, y, z + height * rise), (width * scale, width * scale, height * 0.5),
                      "Fir", solid=False, shadow=not far and level == 0)

    def stone(self, x, y, z, i, size):
        rot = unreal.Rotator(pitch=rnd(i, 3) * 30 - 15, yaw=rnd(i, 4) * 360, roll=rnd(i, 5) * 30 - 15)
        if HAS_MINE:
            path = om("For_Tro_Rock_S_03")
            box = pack_mesh(path).get_bounding_box()
            k = size / max(box.max.x - box.min.x, box.max.y - box.min.y)
            self.prop("Stones", path, (x, y, z - size * 0.06), scale=(k, k, k), rot=rot, solid=True)
        else:
            self.mesh("Stones", BALL, (x, y, z + size * 0.04),
                      (size, size * (0.5 + rnd(i, 7) * 0.4), size * 0.38), "Rock", rot)
        if HAS_PACK:   # трава у подножия прячет гладкий край
            for k in range(3):
                a = rnd(i, 96 + k) * 6.28
                tuft(self, x + math.cos(a) * size * 0.45, y + math.sin(a) * size * 0.45, z, i + k)


FAB = "/Game/Fab/"
SCANNED = FAB + "Megascans/3D/"
BONES = (SCANNED + "Ram_Leg_Bone_tiiieh1fa/Medium/tiiieh1fa_tier_2/StaticMeshes/tiiieh1fa_tier_2",
         SCANNED + "Animal_Leg_Bone_vd5jei1aa/Medium/vd5jei1aa_tier_2/StaticMeshes/vd5jei1aa_tier_2")
CROSS = SCANNED + "Wooden_Grave_Cross_ueqiejgfa/Medium/SM_ueqiejgfa_tier_2/StaticMeshes/SM_ueqiejgfa_tier_2"
BOOT = FAB + "Leather_boot/model/StaticMeshes/model"
BELL = FAB + "Hanging_bell/sm_hangingbell/StaticMeshes/sm_hangingbell"
SCARECROW = FAB + "Scarecrow/scarecrow/StaticMeshes/scarecrow"
SIGN = FAB + "Wooden_Sign_With_Roof/Village_Sign/StaticMeshes/Village_Sign"
SKELETON = "/Game/Human_Skeleton/Meshes/Merged/SK_Human_Skeleton"


def has(path):
    return eal.does_asset_exist(path)


def placed(b, folder, path, rot, solid=False):
    """Статичная или скелетная модель, пока без размера и места."""
    b.n += 1
    asset = unreal.load_asset(path)
    skinned = isinstance(asset, unreal.SkeletalMesh)
    actor = actors.spawn_actor_from_class(unreal.SkeletalMeshActor if skinned else unreal.StaticMeshActor,
                                          unreal.Vector(0, 0, 0), rot)
    comp = actor.skeletal_mesh_component if skinned else actor.static_mesh_component
    if skinned:
        comp.set_skinned_asset_and_update(asset)
    else:
        comp.set_static_mesh(asset)
    if not solid:
        comp.set_collision_profile_name("NoCollision")
    actor.set_actor_label("D_%s_%04d" % (folder, b.n))
    actor.set_folder_path(FOLDER + folder)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    return actor


def settle_at(actor, x, y, low):
    middle, extent = actor.get_actor_bounds(False)
    at = actor.get_actor_location()
    actor.set_actor_location(unreal.Vector(at.x + x - middle.x, at.y + y - middle.y, at.z + low - (middle.z - extent.z)),
                             False, False)
    return actor


def upright(b, folder, path, x, y, low, height, yaw, solid=False):
    actor = placed(b, folder, path, unreal.Rotator(pitch=0, yaw=yaw, roll=0), solid)
    _, extent = actor.get_actor_bounds(False)
    k = height / (extent.z * 2)
    actor.set_actor_scale3d(unreal.Vector(k, k, k))
    return settle_at(actor, x, y, low)


def lay(b, folder, path, x, y, low, length, yaw):
    """Кладёт модель плашмя: самой тонкой стороной вверх, длинной - вдоль yaw."""
    actor = placed(b, folder, path, unreal.Rotator())
    _, e = actor.get_actor_bounds(False)
    thin = min((e.x, 0), (e.y, 1), (e.z, 2))[1]
    roll, pitch = (0, 90) if thin == 0 else ((90, 0) if thin == 1 else (0, 0))
    actor.set_actor_rotation(unreal.Rotator(pitch=pitch, yaw=0, roll=roll), False)
    _, e = actor.get_actor_bounds(False)
    actor.set_actor_rotation(unreal.Rotator(pitch=pitch, yaw=yaw + (90 if e.y > e.x else 0), roll=roll), False)
    k = length / (max(e.x, e.y) * 2)
    actor.set_actor_scale3d(unreal.Vector(k, k, k))
    return settle_at(actor, x, y, low)


def real_props(b, found):
    """Улики и мелочи, для которых есть модели: заглушки прячем, на их место кладём настоящее."""
    body = found.get("Trail_5_Body")
    if body and has(SKELETON):
        o, e = body.get_actor_bounds(False)
        hide(body)
        lay(b, "Clues", SKELETON, o.x, o.y, o.z - e.z, 178, 8)
    for label, path, length, yaw in (("Trail_2_Shoe", BOOT, 30, 35), ("Trail_4_Lantern", mv("Clutter/StreetLamp/Lamp_A"), 38, 70)):
        actor = found.get(label)
        if actor and has(path):
            o, e = actor.get_actor_bounds(False)
            hide(actor)
            lay(b, "Clues", path, o.x, o.y, o.z - e.z, length, yaw)
    sword = "/Game/Medieval_Assassin_Girl/Meshes/mech_separate/SKM_sword"
    for i in (0, 1):
        blade = found.get("Massacre_Blade_%d" % i)
        if not blade or not has(sword):
            continue
        yaw = blade.get_actor_rotation().yaw
        at = blade.get_actor_location()
        for part in ("Blade", "Grip", "Guard"):
            other = found.get("Massacre_%s_%d" % (part, i))
            if other:
                hide(other, collision=False)
        lay(b, "Clues", sword, at.x, at.y, 2, 115, yaw)
    post, arm = found.get("Signpost_Post"), found.get("Signpost_Arm")
    if post and has(SIGN):
        at = post.get_actor_location()
        hide(post)
        if arm:
            hide(arm, collision=False)
        upright(b, "Village", SIGN, at.x, at.y - 10, 0, 230, 0)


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
    """Невидимая стена по краю карты. Гряду холмов за ней строит ridge() из build_terrain.py."""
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
        b.mesh("Graves", BALL, (x, y, -2), (105, 215, 34 + rnd(i, 41) * 26), "Dirt", solid=False)     # холмик
        if i % 2 == 0 and has(CROSS):
            upright(b, "Graves", CROSS, x, y - 112, -4, 115, rnd(i, 92) * 16 - 8)
            continue
        if HAS_PACK:
            stone = ("SM_Mossy_Gravestone_wjuvdeuqx_lod3_Var1", 1.0) if i % 3 else ("SM_Old_Gravestone_wjuvdfeqx_lod3_Var1", 0.65)
            b.prop("Graves", stone[0], (x, y - 112, 0), rnd(i, 92) * 16 - 8, (stone[1],) * 3)
            continue
        b.box("Graves", (x - 6, x + 6), (y - 116, y - 104), (0, 110), "Wood", solid=False)
        b.box("Graves", (x - 32, x + 32), (y - 116, y - 104), (74, 86), "Wood", solid=False)
    # пустые поля: борозды и пугало
    for cx, cy in ((-6150, -1000), (-7300, -4200), (-6200, -4300)):
        for k in range(8):
            y = cy - 420 + k * 120
            b.box("Fields", (cx - 480, cx + 480), (y - 28, y + 28), (0, 10), "Dirt", solid=False)
        if has(SCARECROW):
            upright(b, "Fields", SCARECROW, cx, cy, 0, 215, rnd(int(cx), 93) * 40 - 20)
            continue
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
    # деревенская дорога не кончается в поле: ведёт к сгоревшему хутору. И смычка съезда с тропой травника
    for points, width in ((((-7900, -1900), (-8100, -3000), (-7950, -4300), (-7500, -5450), (-7000, -6150)), 290),
                          (((-5900, 2120), (-5940, 2400), (-6060, 2660)), 200)):
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            b.mesh("Road", CUBE, ((ax + bx) / 2, (ay + by) / 2, 1), (math.hypot(bx - ax, by - ay) + 60, width, 2),
                   "Dirt", unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(by - ay, bx - ax)), roll=0),
                   solid=False)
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


def tuft(b, x, y, z, i):
    if HAS_PACK:
        size = 1.0 + rnd(i, 93) * 0.6
        b.prop("Tufts", "SM_Grass_Clumps_rbojr_Var%d_lod1" % (1 + i % 3), (x, y, z), rnd(i, 94) * 360, (size,) * 3, shadow=False)
    else:
        b.mesh("Tufts", CONE, (x, y, z + 14), (55, 55, 30), "Leaf", solid=False, shadow=False)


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
                    tuft(b, x, y, z, i)
                    planted["tuft"] += 1
            elif pick < (0.36 if far else 0.45):
                b.fir(x, y, z, i, far)
                planted["fir"] += 1
            elif pick < 0.62:
                size = 80 + rnd(i, 53) * 110
                b.bush(x, y, z, size, i)
                planted["bush"] += 1
            elif pick < 0.69:
                b.stone(x, y, z, i, 90 + rnd(i, 54) * 180)
                planted["stone"] += 1
            elif pick < 0.86 and not far:
                for k in range(3):
                    tuft(b, x + rnd(i, 55 + k) * 160 - 80, y + rnd(i, 58 + k) * 160 - 80, z, i + k)
                planted["tuft"] += 1
    # вокруг тропы к травнику лес гуще
    gx = -9000
    while gx < -3400:
        gy = 3900
        while gy < 11000:
            i += 1
            x, y = gx + rnd(i, 70) * 220, gy + rnd(i, 71) * 220
            z = ground_z(x, y) if free(x, y) else None
            if z is not None and rnd(i, 72) < 0.55:
                b.fir(x, y, z, i, x < -7600)
                planted["fir"] += 1
            gy += 330
        gx += 330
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
            if HAS_PACK:
                continue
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
        b.bush(x, y, 0, size, 7000 + i)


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
            b.mesh("Well", CYL, (at.x, at.y, 40), (112, 112, 2), "Water", solid=False, shadow=False)     # глубоко в кольце
            bucket = "/Game/MedievalVillageProps/Clutter/Bucket/Meshes/SM_Bucket_A"
            b.box("Well", (at.x - 96, at.x + 96), (at.y - 5, at.y + 5), (196, 206), "Wood", solid=False)     # ворот
            b.box("Well", (at.x + 17, at.x + 19), (at.y - 1, at.y + 1), (140, 196), "Dark", solid=False)     # верёвка
            if eal.does_asset_exist(bucket):
                upright(b, "Well", bucket, at.x + 18, at.y, 108, 34, 20)
            for dx in (-90, 90):
                b.box("Well", (at.x + dx - 7, at.x + dx + 7), (at.y - 7, at.y + 7), (0, 230), "Wood",
                      solid=False)
            for side in (-1, 1):
                b.mesh("Well", CUBE, (at.x, at.y + side * 32, 238), (240, 82, 10), "Thatch",
                       unreal.Rotator(pitch=0, yaw=0, roll=side * 28), solid=False)


def house(b, parts, x, y, yaw, scale):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for name, p, r, size, mats in parts:
        base = unreal.Rotator(pitch=r[0], yaw=r[1], roll=r[2])
        rot = unreal.MathLibrary.compose_rotators(base, unreal.Rotator(pitch=0, yaw=yaw, roll=0))
        pos = (x + (p[0] * c - p[1] * s) * scale, y + (p[0] * s + p[1] * c) * scale, p[2] * scale)
        b.prop("Houses", name, pos, scale=tuple(v * scale for v in size), rot=rot, mats=mats)


HUT = (-5000, 7600)      # дом травника: середина, дверь смотрит по +X (к тропе)


def herbalist_house(b, houses, found, scale):
    """Дом травника из тех же модулей, что и деревня, но с открытой дверью: внутрь можно войти."""
    mats = {}
    for sample in houses.values():
        for name, _, _, _, m in sample["parts"]:
            mats.setdefault(name, m)
    wall = "SM_Medieval_Modular_Wall_"
    corner = "SM_Medieval_Modular_Corner_Wall_ueoidegdw_lod3_Var1"
    gable = "SM_Medieval_Modular_Gable_udsreiudw_lod3_Var1"
    beam = "SM_Worn_Wooden_Beam_tgmsdc0fa_lod3"
    narrow = wall + "uewiaiqdw_lod3_Var1"
    # (модель, место, (pitch, yaw, roll), масштаб) в осях дома: дверь по +Y, дом 400x400
    plan = [(corner, (-200, 199, 0), 0, (1, 1, 1)), (corner, (200, 199, 0), -90, (1, 1, 1)),
            (corner, (-200, -201, 0), 90, (1, 1, 1)), (corner, (200, -201, 0), 180, (1, 1, 1)),
            (narrow, (-100, 199, 0), 0, (0.35, 1, 1)), (narrow, (65, 199, 0), 0, (0.35, 1, 1)),
            (wall + "uewibaydw_lod3_Var1", (-200, -100, 0), 90, (1, 1, 1)),
            (wall + "ueoqbdhdw_lod3_Var1", (200, 100, 0), -90, (1, 1, 1)),
            (wall + "ueoqbdhdw_lod3_Var1", (100, -200, 0), 180, (1, 1, 1)),
            (gable, (200, 0, 201), -90, (1, 1, 1)), (gable, (-200, 0, 201), 90, (1, 1, 1)),
            (beam, (-65, 198, 88), 0, (1, 1, 0.8)), (beam, (65, 198, 88), 0, (1, 1, 0.8)),
            (beam, (10, 198, 196), (90, 0, 0), (1, 1, 0.64)),
            ("SM_400x200", (-220, 208, 197), (0, 0, -41), (1.1, 0.73, 1.602)),
            ("SM_400x200", (220, -212, 197), (0, 180, -41), (1.1, 0.73, 1.602))]
    parts = [(name, pos, rot if isinstance(rot, tuple) else (0, rot, 0), size, mats.get(name, []))
             for name, pos, rot, size in plan]
    x, y = HUT
    house(b, parts, x, y, -90, scale)
    # открытая створка: петли на левом косяке, отведена наружу
    hinge = (x + 204 * scale, y + 65 * scale)
    angle = math.radians(35)
    half = 62 * scale
    b.mesh("Herbalist", CUBE, (hinge[0] + math.cos(angle) * half, hinge[1] + math.sin(angle) * half, 96 * scale),
           (half * 2, 7, 190 * scale), "Wood", unreal.Rotator(pitch=0, yaw=35, roll=0), solid=False)

    for label, actor in found.items():
        if label.startswith("Herbalist_") and label.split("_")[1] not in ("Shelf", "Bed"):
            hide(actor, collision=False)
    # невидимые стены и потолок: держат героя и камеру
    out, inn = 200 * scale, 185 * scale
    for bx, by, bz in (((x - out, x - inn), (y - out, y + out), (0, 300)),
                       ((x - out, x + out), (y - out, y - inn), (0, 300)),
                       ((x - out, x + out), (y + inn, y + out), (0, 300)),
                       ((x + inn, x + out), (y - out, y - 65 * scale), (0, 300)),
                       ((x + inn, x + out), (y + 65 * scale, y + out), (0, 300)),
                       ((x - out, x + out), (y - out, y + out), (300, 320))):
        hide(b.box("Herbalist", bx, by, bz, "Dark", shadow=False))


def clear_trees(inside):
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        planted = actor.actor_has_tag(TAG) and label.startswith(("D_Forest_", "D_Bushes_", "D_Trunks_"))
        if not (planted or label.startswith(("Grove_Trunk_", "Village_Trunk_"))):
            continue
        if not inside(actor.get_actor_location()):
            continue
        if planted:
            actors.destroy_actor(actor)
        else:
            hide(actor, collision=False)


def clear_path():
    """Тропа к травнику идёт через рощу: деревья на ней не растут."""
    strips = []
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label().startswith("Path_Herb"):
            at, yaw = actor.get_actor_location(), math.radians(actor.get_actor_rotation().yaw)
            half = actor.get_actor_scale3d().x * 50
            strips.append((at.x, at.y, math.cos(yaw), math.sin(yaw), half))
    clear_trees(lambda p: any(abs((p.x - x) * c + (p.y - y) * s) < half + 150 and
                              abs(-(p.x - x) * s + (p.y - y) * c) < 220 for x, y, c, s, half in strips))


def clear_around(x, y, radius):
    """Поляна у дома травника: деревья вплотную закрывали и дверь, и камеру."""
    clear_trees(lambda at: math.hypot(at.x - x, at.y - y) <= radius)


TILES = "MI_Roof_Tiles_tlmmdikg_2K"
SLATE = "MI_Weathered_Wood_Slate_Roof_sjelciga_2K"
# стены одной ширины взаимозаменяемы: так дома отличаются окнами (двери не меняем: без них нет входа)
W100 = ("Wall_ueojbazdw", "Wall_uewiaiqdw")
W200 = ("Wall_ueoqbdhdw", "Wall_uewibaydw")
# (образец, x, y, поворот, длина, высота, крыша, сдвиг модулей, навес сбоку)
# расстановка: между домами не меньше 2,5 м, тропы и дороги свободны
VILLAGE = (("barn", -7750, 3450, -90, 0.90, 1.00, TILES, 0, False),
           ("cottage", -7800, 1850, -90, 1.10, 0.95, SLATE, 1, True),
           ("cottage", -6600, 1450, 6, 0.80, 1.08, TILES, 2, True),
           ("barn", -4850, 1600, -10, 0.72, 0.94, SLATE, 1, False),
           ("cottage", -5100, 3750, 172, 0.95, 1.10, TILES, 0, False))


def swapped(name, shift):
    for group in (W100, W200):
        for i, key in enumerate(group):
            if key in name:
                return name.replace(key, group[(i + shift) % len(group)])
    return name


def village_house(b, houses, scale, kind, x, y, yaw, length, height, roof, shift, annex):
    sample = houses.get(kind) or houses["cottage"]
    mats = {}
    for other in houses.values():
        for name, _, _, _, m in other["parts"]:
            mats.setdefault(name, m)
    parts = []
    for name, p, r, size, m in sample["parts"]:
        if "Wall" in name:
            name = swapped(name, shift)
            m = mats.get(name, m)
        if name == "SM_400x200":
            m = [roof]
        sx, sy, sz = size
        if abs(r[0]) == 90:                  # коньковые балки тянутся вдоль дома
            sz *= length
        else:
            sz *= height
            if round(r[1]) % 180 == 0:       # продольные стены и скаты крыши
                sx *= length
        parts.append((name, (p[0] * length, p[1], p[2] * height), r, (sx, sy, sz), m))
    if annex:   # дровяной навес у торца
        end = sample["size"][0] * length / 2 - 10
        parts.append(("SM_400x200", (end + 185, 160, 145), (0, -90, -68), (0.8, 0.73, 1.0), [roof]))
        for side in (-150, 150):
            parts.append(("SM_Worn_Wooden_Beam_tgmsdc0fa_lod3", (end + 175, side, 66), (0, 0, 0),
                          (1, 1, 0.6), []))
        for i, side in enumerate((-95, -20, 70)):
            parts.append(("SM_Wooden_Barrel_uc2ichvqx_lod3", (end + 70 + i * 12, side, 0), (0, i * 40, 0),
                          (1.6, 1.6, 1.5), []))
    house(b, parts, x, y, yaw, scale)
    w, d = sample["size"][0] * length * scale * 0.88, sample["size"][1] * scale * 0.82
    hide(b.mesh("Houses", CUBE, (x, y, 150), (w, d, 300), "Dark", unreal.Rotator(pitch=0, yaw=yaw, roll=0),
                shadow=False))
    # где двери на фасаде (мир): туда ведут тропинки
    c, sn = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    found = []
    for name, p, r, size, _ in parts:
        if "Door" in name and abs(r[1]) < 1:
            wide = {"ueoqaewdw": 150, "ueojadodw": 200}.get(name.split("_")[-3], 300)
            u, v = (p[0] + wide * size[0] / 2) * scale, p[1] * scale
            found.append((x + c * u - sn * v, y + sn * u + c * v, -sn, c))
    return found


def village_life(b, houses, scale, doors):
    """Тропинки к дверям и хозяйство у домов: лавки, дрова, бочки, грядки, бельё."""
    roads, keep = [], []
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(("Road_", "Path_Herb")):
            at, size = actor.get_actor_location(), actor.get_actor_scale3d()
            yaw = math.radians(actor.get_actor_rotation().yaw)
            for i in range(9):
                t = (i / 8 - 0.5) * size.x * 100
                roads.append((at.x + math.cos(yaw) * t, at.y + math.sin(yaw) * t, size.y * 50))
        elif actor.get_class().get_name() == "BP_Villager_C":
            route = list(actor.get_editor_property("Points"))
            for i in range(len(route)):
                start, step = route[i - 1], route[i] - route[i - 1]
                for k in range(25):
                    keep.append((start.x + step.x * k / 25, start.y + step.y * k / 25, 50))
        elif label.startswith(("Quest_", "Fence_", "Trough_", "VillageWell", "Signpost")) or \
                actor.get_class().get_name() in ("BP_Marta_C", "PlayerStart"):
            at, extent = actor.get_actor_bounds(False)
            for k in range(-4, 5):
                keep.append((at.x + extent.x * k / 4, at.y, 40))

    trails = []
    for n, found in enumerate(doors):
        for i, (x, y, nx, ny) in enumerate(found[:2]):
            start = (x + nx * 30, y + ny * 30)
            out = (x + nx * 260, y + ny * 260)
            end = min(roads, key=lambda r: math.hypot(r[0] - out[0], r[1] - out[1]))
            mid = ((out[0] + end[0]) / 2 + (rnd(n, i) - 0.5) * 260, (out[1] + end[1]) / 2 + (rnd(n, i + 7) - 0.5) * 260)
            points = [start, out]
            for k in range(1, 9):
                t = k / 8
                points.append(tuple((1 - t) ** 2 * out[j] + 2 * (1 - t) * t * mid[j] + t * t * end[j] for j in (0, 1)))
            width = 95 if i == 0 else 75
            for p, q in zip(points, points[1:]):
                dx, dy = q[0] - p[0], q[1] - p[1]
                length = math.hypot(dx, dy)
                b.mesh("Trails", CUBE, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0.6),
                       (length + width / 3, width, 2), "Dirt",
                       unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(dy, dx)), roll=0), solid=False, shadow=False)
                trails.extend((p[0] + dx * k / 6, p[1] + dy * k / 6, width / 2) for k in range(7))

    frames = []
    for kind, x, y, yaw, length, _, _, _, annex in VILLAGE:
        sample = houses.get(kind) or houses["cottage"]
        frames.append((x, y, math.cos(math.radians(yaw)), math.sin(math.radians(yaw)),
                       sample["size"][0] * length * scale / 2, sample["size"][1] * scale / 2))
    taken = []

    def free(px, py, radius):
        if any(math.hypot(px - qx, py - qy) < radius + r for qx, qy, r in keep + trails + roads + taken):
            return False
        return not any(abs((px - x) * c + (py - y) * s) < w + radius * 0.6 and
                       abs(-(px - x) * s + (py - y) * c) < d + radius * 0.6 for x, y, c, s, w, d in frames)

    def spot(n, u, v, radius):
        """Место в осях дома n (u вдоль фасада, v от центра); занято - ищет рядом."""
        x, y, c, s, _, _ = frames[n]
        for du, dv in ((0, 0), (90, 0), (-90, 0), (180, 0), (-180, 0), (0, 80), (90, 80), (-90, 80),
                       (270, 0), (-270, 0), (0, 170), (180, 120), (-180, 120)):
            uu, vv = u + du, v + (dv if v > 0 else -dv)
            px, py = x + c * uu - s * vv, y + s * uu + c * vv
            if free(px, py, radius):
                taken.append((px, py, radius))
                return px, py
        return None

    def put(n, name, u, v, turn, radius, size=1.0, z=0, roll=0, solid=True):
        at = spot(n, u, v, radius)
        if at:
            b.prop("Yard", name, (at[0], at[1], z), scale=(size, size, size), solid=solid,
                   rot=unreal.Rotator(pitch=0, yaw=VILLAGE[n][3] + turn, roll=roll))
        return at

    barrel = "SM_Wooden_Barrel_uc2ichvqx_lod3"
    bench = "SM_Old_Wooden_Bench_udlufetqx_lod3"
    wood = "SM_Chopped_Wood_Pile_rlCaz_lod3_Var1"
    hay = "SM_Round_Hay_Bale_rlCay_lod3"
    wheel = "SM_Wooden_Wheel_ugciag2ga_lod3_Var1"
    trough = "SM_Old_Wooden_Trough_ugrxdbsfa_lod3_Var1"
    for n, (x, y, c, s, hw, hd) in enumerate(frames):
        front, back = hd + 45, -hd - 60
        if n in (1, 2, 4):
            put(n, bench, -hw * 0.45, front, 0, 80, 0.8)
        if n in (1, 4):
            put(n, wood, -hw - 110, 0, 90 * n, 100, 0.85)
        if n in (0, 3):
            for k, (du, dv) in enumerate(((-hw - 120, 40), (-hw - 130, -110), (-hw - 260, -30))):
                put(n, hay, du, dv, 25 * k, 80, 0.75)
            put(n, wheel, hw * 0.55, hd + 28, 0, 45, 0.9, z=62, roll=78, solid=False)
        if n in (0, 2):
            put(n, trough, hw * 0.35, front + 40, 90, 110, 0.75)
        for k in range(2 + n % 2):      # бочки у дальнего угла фасада
            put(n, barrel, hw * 0.8 + k * 55, front - 5 + (k % 2) * 35, 50 * k, 30, 1.5)
        put(n, wood, hw * 0.3, back - 60, 25 * n, 90, 0.65)
        for k in range(14):             # трава под стенами
            side = front - 30 if k % 2 else back + 30
            u = -hw + rnd(n * 20 + k, 3) * 2 * hw
            px, py = x + c * u - s * side, y + s * u + c * side
            if not any(math.hypot(px - qx, py - qy) < r + 20 for qx, qy, r in trails):
                b.prop("Tufts", "SM_Grass_Clumps_rbojr_Var%d_lod1" % (1 + k % 3), (px, py, 0), rnd(k, n) * 360,
                       (0.8 + rnd(k, n + 9) * 0.6,) * 3, shadow=False)

    for n in (1, 2, 4):                 # грядки с плетнём позади дома
        x, y, c, s, hw, hd = frames[n]
        yaw = VILLAGE[n][3]
        at = spot(n, -hw * 0.45, -hd - 270, 190)
        if not at:
            continue

        def local(u, v):
            return at[0] + c * u - s * v, at[1] + s * u + c * v

        clear_trees(lambda p: math.hypot(p.x - at[0], p.y - at[1]) < 380)
        turn = unreal.Rotator(pitch=0, yaw=yaw, roll=0)
        for row in (-90, -30, 30, 90):
            px, py = local(0, row)
            b.mesh("Garden", CUBE, (px, py, 4), (270, 34, 9), "Dirt", turn, solid=False, shadow=False)
            for k in range(9):
                px, py = local(-120 + k * 30, row)
                b.prop("Garden", "SM_Grass_Clumps_rbojr_Var%d_lod1" % (1 + k % 3), (px, py, 6), k * 67,
                       (0.6, 0.6, 1.6), shadow=False)
        for u, v, along in ((-165, -135, 0), (-165, 135, 0), (-165, -135, 90), (165, -135, 90)):
            px, py = local(u, v)
            b.prop("Garden", "SM_Modular_Fence_ufflaitdw_lod3_Var2", (px, py, 0), yaw + along,
                   (1.1 if along == 0 else 0.9, 1, 0.75))

    for n in (1, 4):                    # бельё на верёвке
        x, y, c, s, hw, hd = frames[n]
        at = spot(n, hw + 330, 40, 130) or spot(n, -hw - 330, 40, 130) or spot(n, hw * 0.4, -hd - 260, 130)
        if not at:
            unreal.log_warning("Одевание: у дома %d не нашлось места для белья" % n)
            continue
        clear_trees(lambda p: math.hypot(p.x - at[0], p.y - at[1]) < 320)
        turn = unreal.Rotator(pitch=0, yaw=VILLAGE[n][3] + 90, roll=0)
        ax, ay = -s, c
        for k in (-1, 1):
            b.box("Yard", (at[0] + ax * 130 * k - 5, at[0] + ax * 130 * k + 5),
                  (at[1] + ay * 130 * k - 5, at[1] + ay * 130 * k + 5), (0, 185), "Wood")
        b.mesh("Yard", CUBE, (at[0], at[1], 178), (260, 2, 2), "Dark", turn, solid=False, shadow=False)
        for k, (shift, wide, long) in enumerate(((-75, 55, 80), (-5, 45, 60), (68, 60, 95))):
            b.mesh("Yard", CUBE, (at[0] + ax * shift, at[1] + ay * shift, 176 - long / 2), (wide, 3, long),
                   "Canvas", turn, solid=False)


def clear_village(houses, scale):
    """Деревья не должны расти сквозь дома."""
    boxes = []
    for kind, x, y, yaw, length, _, _, _, annex in VILLAGE:
        sample = houses.get(kind) or houses["cottage"]
        half_w = sample["size"][0] * length * scale / 2 + (220 if annex else 0)
        half_d = sample["size"][1] * scale / 2
        boxes.append((x, y, math.cos(math.radians(yaw)), math.sin(math.radians(yaw)),
                      half_w + 180, half_d + 180))

    def inside(at):
        return any(abs((at.x - x) * c + (at.y - y) * s) < w and abs(-(at.x - x) * s + (at.y - y) * c) < d
                   for x, y, c, s, w, d in boxes)

    clear_trees(inside)


# ---------------------------------------------------------------- хозяйство травника и каменоломня
def fenced_beds(b, x, y, yaw):
    """Огород с плетнём: четыре грядки."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def local(u, v):
        return x + c * u - s * v, y + s * u + c * v

    turn = unreal.Rotator(pitch=0, yaw=yaw, roll=0)
    for row in (-90, -30, 30, 90):
        px, py = local(0, row)
        b.mesh("Garden", CUBE, (px, py, 4), (270, 34, 9), "Dirt", turn, solid=False, shadow=False)
        for k in range(9):
            px, py = local(-120 + k * 30, row)
            b.prop("Garden", "SM_Grass_Clumps_rbojr_Var%d_lod1" % (1 + (k + row) % 3), (px, py, 6), k * 67,
                   (0.6, 0.6, 1.6), shadow=False)
    for u, v, along in ((-165, -135, 0), (-165, 135, 0), (-165, -135, 90), (165, -135, 90)):
        px, py = local(u, v)
        b.prop("Garden", "SM_Modular_Fence_ufflaitdw_lod3_Var2", (px, py, 0), yaw + along,
               (1.1 if along == 0 else 0.9, 1, 0.75))


def hut_yard(b):
    """У травника: огороды, сушилка трав, котёл на огне, дрова, бочки, пни."""
    x, y = HUT

    def put(name, dx, dy, yaw, size=1.0, solid=True, z=0):
        b.prop("Hut", name, (x + dx, y + dy, z), yaw, (size, size, size), solid=solid)

    put("SM_Old_Wooden_Bench_udlufetqx_lod3", 275, -170, 90, 0.75)
    for dx, dy, size in ((270, 150, 1.6), (270, 225, 1.3), (335, 195, 1.1)):
        put("SM_Wooden_Barrel_uc2ichvqx_lod3", dx, dy, dx, size)
    put("SM_Chopped_Wood_Pile_rlCaz_lod3_Var1", -40, 350, 90, 0.9)
    put("SM_Chopped_Wood_Pile_rlCaz_lod3_Var1", 130, 360, 40, 0.6)
    put("SM_Old_Wooden_Trough_ugrxdbsfa_lod3_Var1", -330, 30, 0, 0.8)
    put("SM_Wooden_Wheel_ugciag2ga_lod3_Var1", -262, -150, 0, 0.8, False, 55)
    fenced_beds(b, x - 60, y - 520, 0)
    fenced_beds(b, x - 450, y + 420, 90)

    # сушилка: жердь на двух столбах и пучки трав
    for dy in (320, 640):
        b.box("Hut", (x + 290, x + 302), (y + dy - 6, y + dy + 6), (0, 190), "Wood")
    b.box("Hut", (x + 291, x + 301), (y + 320, y + 640), (182, 190), "Wood", solid=False)
    for k in range(9):
        b.prop("Hut", "SM_Grass_Clumps_rbojr_Var%d_lod1" % (1 + k % 3), (x + 296, y + 345 + k * 34, 184),
               k * 40, (0.45, 0.45, 2.2), rot=unreal.Rotator(pitch=0, yaw=k * 40, roll=180), shadow=False)

    # костёр с котлом на треноге
    fx, fy = x + 420, y - 390
    put("SM_Campfire_uenpfeifa_lod3_Var1", 420, -390, 0, 0.8, False)
    for k in range(3):
        a = k * 2.094
        b.mesh("Hut", CYL, (fx + math.cos(a) * 38, fy + math.sin(a) * 38, 70), (6, 6, 160), "Wood",
               unreal.Rotator(pitch=math.cos(a) * 28, yaw=0, roll=-math.sin(a) * 28), solid=False)
    b.mesh("Hut", BALL, (fx, fy, 62), (52, 52, 44), "Iron", solid=False)
    b.mesh("Hut", CYL, (fx, fy, 82), (44, 44, 4), "Poison", solid=False, shadow=False)
    for dx, dy, size in ((330, -470, 46), (500, -300, 38), (-330, 250, 52)):   # пни
        b.mesh("Hut", CYL, (x + dx, y + dy, size / 2), (size, size, size), "Bark")
    for k in range(26):                                                        # заросли трав
        px, py = x - 280 + rnd(k, 90) * 620, y + (-1 if k % 2 else 1) * (270 + rnd(k, 91) * 60)
        b.prop("Hut", "SM_Grass_Clumps_rbojr_Var%d_lod1" % (1 + k % 3), (px, py, 0), k * 51,
               (1.0, 1.0, 1.4), shadow=False)


def timber(b):
    """Крепь, стойки и доски из одинаковых кубов - настоящим брусом."""
    names = ("Timber_", "Frame_", "Plank_", "Lair_Prop", "Den_Post", "Den_Lintel", "Rail_", "Portal_", 
             "Board_Leg", "Garden_Post", "Garden_Rail", "Vil_Log", "Vil_Stack", "Vil_Planks")
    if not HAS_PROPS:
        names += ("Table_",)
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) or not actor.get_actor_label().startswith(names):
            continue
        at, ext = actor.get_actor_bounds(False)
        sx, sy, sz = max(ext.x * 2, 6), max(ext.y * 2, 6), max(ext.z * 2, 6)
        if sz >= sx and sz >= sy:
            rot, size = unreal.Rotator(), (sx / 23, sy / 22, sz / 250)
        elif sx >= sy:
            rot, size = unreal.Rotator(pitch=90, yaw=0, roll=0), (sz / 23, sy / 22, sx / 250)
        else:
            rot, size = unreal.Rotator(pitch=0, yaw=0, roll=90), (sx / 23, sz / 22, sy / 250)
        beam = b.prop("Mine", "SM_Worn_Wooden_Beam_tgmsdc0fa_lod3", (at.x, at.y, at.z), scale=size, rot=rot)
        middle, _ = beam.get_actor_bounds(False)
        beam.set_actor_location(unreal.Vector(2 * at.x - middle.x, 2 * at.y - middle.y, 2 * at.z - middle.z),
                                False, False)
        hide(actor)


# ходы каменоломни на уровне земли (как ROOMS в build_greybox.py)
TUNNELS = ((-2800, -1500, -5200, -4800), (-1500, -900, -5200, -4400), (-900, 1500, -4800, -4400),
           (-400, 400, -4400, -3600), (1100, 1900, -5900, -4800), (700, 1100, -5500, -4800),
           (-2000, -1700, -4800, -4000), (-1700, -600, -4300, -4000), (-900, -600, -4400, -4300),
           (-700, -200, -5400, -4800), (1700, 2800, -4800, -4400), (-2000, -1600, -5600, -5200))


def dress_mine(b):
    """Обвалившаяся порода вдоль стен, инструмент, вёдра и редкие фонари."""
    def hollow(px, py):
        return any(x0 < px < x1 and y0 < py < y1 for x0, x1, y0, y1 in TUNNELS)

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    def floored(px, py):
        """Есть ли тут ровный пол: над спуском и провалом камни висели бы в воздухе."""
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(px, py, 150), unreal.Vector(px, py, -600), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
            False, [], unreal.DrawDebugTrace.NONE, True)
        return bool(hit) and -12 < hit.to_tuple()[4].z < 15

    i = 0
    for x0, x1, y0, y1 in TUNNELS:
        sides = (((x0, x1), y0, True, 1), ((x0, x1), y1, True, -1), ((y0, y1), x0, False, 1),
                 ((y0, y1), x1, False, -1))
        for (start, end), line, along_x, inward in sides:
            for t in range(int(start) + 60, int(end) - 40, 130):
                i += 1
                px, py = (t, line) if along_x else (line, t)
                out = (px, py - inward * 40) if along_x else (px - inward * 40, py)
                if hollow(*out) or rnd(i, 95) < 0.25:
                    continue
                if not all(floored(px + (k if along_x else inward * 35), py + (inward * 35 if along_x else k))
                           for k in (-75, 0, 75)):
                    continue
                for k in range(1 + int(rnd(i, 96) * 3)):
                    size = 18 + rnd(i, 97 + k) * (75 if k == 0 else 35)
                    off = inward * (size * 0.2 + k * 16)
                    at = (px + k * 30 - 30, py + off, size * 0.18) if along_x else (px + off, py + k * 30 - 30, size * 0.18)
                    turn = unreal.Rotator(pitch=rnd(i, 100 + k) * 50 - 25, yaw=rnd(i, 103 + k) * 360,
                                          roll=rnd(i, 106 + k) * 50 - 25)
                    if HAS_MINE:
                        b.prop("Mine", om("For_Tro_Rock_S_03"), at, scale=(size / 8, size / 9, size / 9), rot=turn)
                    else:
                        b.mesh("Mine", CUBE, at, (size, size * 0.8, size * 0.6), "Rock", turn, solid=False)
                if HAS_MINE and rnd(i, 118) < 0.16:     # осыпь на полу
                    at = (px, py + inward * 70, -4) if along_x else (px + inward * 70, py, -4)
                    b.prop("Mine", om("Des_Pak_Patch_Ground_Rocky_06"), at, rnd(i, 119) * 360, (0.6, 0.6, 0.8),
                           shadow=False)

    # кирки у стен и вёдра
    for k, (px, py, yaw) in enumerate(((-1460, -4470, 0), (-1340, -4465, 0), (-640, -5370, 90), (-260, -5050, 180),
                                       (-1960, -5560, 90), (1150, -5860, 90), (100, -4440, 0), (-2450, -5170, 90))):
        if HAS_MINE:
            b.prop("Mine", om("His_Med_Tools_Pickaxe_Metal_Old_03"), (px, py, 57),
                   rot=unreal.Rotator(pitch=14 if k % 2 else -12, yaw=yaw, roll=0))
            if k % 3 == 0:
                b.prop("Mine", om("Ind_Min_Tool_Shovel_Old_01"), (px + 55, py, 1), yaw + 25)
            continue
        lean = unreal.Rotator(pitch=14 if k % 2 else -12, yaw=yaw, roll=0)
        b.mesh("Mine", CYL, (px, py, 46), (6, 6, 96), "Wood", lean, solid=False)
        head = 92
        for side in (-1, 1):
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            b.mesh("Mine", CUBE, (px + c * side * 17, py + s * side * 17, head - 4), (36, 6, 8), "Iron",
                   unreal.Rotator(pitch=-side * 20, yaw=yaw, roll=0), solid=False)
    for px, py in ((-1420, -5140), (-600, -4850), (1500, -5830), (-1800, -5540), (1830, -4470)):
        b.prop("Mine", "SM_Wooden_Barrel_uc2ichvqx_lod3", (px, py, 0), px % 90, (0.7, 0.7, 0.55))
    for px, py in ((-1250, -5150), (-300, -5350), (1250, -5000)):
        b.prop("Mine", "SM_Chopped_Wood_Pile_rlCaz_lod3_Var1", (px, py, 0), py % 180, (0.45, 0.45, 0.45))
    for px, py, yaw in ((-1240, -4440, 20), (-850, -4040, 75), (1860, -5300, 100)):
        b.prop("Mine", "SM_Wooden_Wheel_ugciag2ga_lod3_Var1", (px, py, 42), scale=(0.6, 0.6, 0.6),
               rot=unreal.Rotator(pitch=0, yaw=yaw, roll=72))

    # (место, куда смотрит фонарь)
    for px, py, out, high in ((-2300, -4812, 180, 200), (-1180, -5188, 0, 200), (-450, -5388, 0, 200),
                              (500, -4412, 180, 200), (1888, -4900, 90, 200), (-1780, -5588, 0, 200),
                              (-1982, -4560, 270, 200), (1250, -5868, 0, -150)):
        if HAS_MINE:
            face = math.radians(out + 90)
            fx, fy = math.cos(face), math.sin(face)
            b.prop("Mine", om("Ind_War_Light_Bulkhead_Metal_Caged_01"),
                   (px - fx * 12, py - fy * 12, high), out, (1.6, 1.6, 1.6), shadow=False)
        if not HAS_MINE:
            glass = b.mesh("Mine", CUBE, (px, py, high + 5), (11, 11, 16), "Canvas", solid=False, shadow=False)
            for z, size in ((216, (16, 16, 5)), (194, (14, 14, 4))):      # крышка и донце
                b.mesh("Mine", CUBE, (px, py, z + high - 200), size, "Iron", solid=False, shadow=False)
            glass.static_mesh_component.set_material(0, unreal.load_asset("/Game/Greybox/M_Lantern_Greybox"))
        light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(px + (fx * 16 if HAS_MINE else 0), py + (fy * 16 if HAS_MINE else 0), high - 5))
        comp = light.get_component_by_class(unreal.PointLightComponent)
        comp.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        comp.set_intensity(7.0)
        comp.set_light_color(unreal.LinearColor(1.0, 0.45, 0.14, 1.0))
        comp.set_editor_property("attenuation_radius", 600.0)
        comp.set_cast_shadows(False)
        light.set_actor_label("D_Mine_Lamp_%d_%d" % (px, py))
        light.set_folder_path(FOLDER + "Mine")
        light.set_editor_property("tags", [unreal.Name(TAG)])


def rail_line(x):
    """Ось пути: от входа по выработке, изгибом в затопленную штольню и до заваленного выхода."""
    k = min(1.0, max(0.0, (x + 1750.0) / 900.0))
    return -5000.0 + 400.0 * k * k * (3 - 2 * k)


def mine_models(b, found):
    """Рельсы, вагонетки и крепь из Old Mine поверх заглушек."""
    for side in ("L", "R"):
        hide(found["MineRail_" + side], collision=False)
    x, k = -3200.0, 0
    while x < 2600:
        step = 122.5 if -1800 < x < -850 else 245.0
        dx, dy = step, rail_line(x + step) - rail_line(x)
        b.prop("Mine", om("Ind_Min_Rail_Tracks_Wood_Modular_01", "_" + "ABC"[k % 3]), (x, rail_line(x), 0),
               math.degrees(math.atan2(dy, dx)), (math.hypot(dx, dy) / 245.0, 0.7, 0.45), shadow=False)
        x, k = x + step, k + 1
    for label, name, z, yaw, size in (("Minecart_Works", "Ind_Min_Cart_Metal_Old_02", 0, 12, 0.75),
                                      ("Minecart_Lair", "Ind_Min_Cart_Metal_Old_02", 0, -20, 0.75),
                                      ("Lair_Cart_Body", "Ind_Min_Vehicle_Cart_Metal_Old_02", -350, 80, 1.0)):
        at = found[label].get_actor_location()
        hide(found[label])
        b.prop("Mine", om(name), (at.x, at.y, z), yaw, (size,) * 3)
    # бревенчатая крепь целыми секциями там, где в стенах нет проходов
    for x0, y, z in ((-2790, -5000, 0), (-2525, -5000, 0), (-2260, -5000, 0), (1960, -4600, 0), (2225, -4600, 0),
                     (2490, -4600, 0)):
        b.prop("Mine", om("Ind_Min_Tunnel_Wall_Log_Modular_01"), (x0, y, z), 0, (0.93, 1.24, 1.24))
    # боковой штрек и последние метры перед дверью логова
    for y0 in (-4690, -4425):
        b.prop("Mine", om("Ind_Min_Tunnel_Wall_Log_Modular_01"), (-1850, y0, 0), 90, (0.93, 0.95, 1.24))
    b.prop("Mine", om("Ind_Min_Tunnel_Wall_Log_Modular_01"), (1120, -5700, -350), 0, (0.93, 1.24, 1.2))


def village_models(b, found):
    """Телега с зерном, ящики, скамьи, колодец и утварь травника."""
    def swap(label, path, scale, yaw=0, z=None, collision=True):
        actor = found.get(label)
        if not actor:
            return
        o, e = actor.get_actor_bounds(False)
        hide(actor, collision=collision)
        b.prop("Props", mv(path), (o.x, o.y, o.z - e.z if z is None else z), yaw, scale)

    # телега старосты: в квесте это главный предмет
    at = found["Cart"].get_actor_location()
    hide(found["Cart"])
    b.prop("Props", mv("Vehicles/Cart/Cart_A"), (at.x + 40, at.y, 0), 90, (0.95, 0.95, 0.95))
    for k, (dx, dy, dz) in enumerate(((-45, -28, 78), (-42, 28, 78), (8, -30, 76), (12, 26, 78), (60, -6, 76),
                                      (-18, 0, 112), (34, 2, 110))):
        if HAS_SACKS:
            standing(b, "Props", SACK_LYING, at.x + dx, at.y + dy, dz - 2, 68, rnd(k, 131) * 70 - 35)
        else:
            b.mesh("Props", BALL, (at.x + dx, at.y + dy, dz), (66, 48, 44), "Canvas",
                   unreal.Rotator(pitch=rnd(k, 130) * 20 - 10, yaw=rnd(k, 131) * 70 - 35, roll=0), solid=False)

    for n in range(1, 7):
        o, e = found["Crate_%d" % n].get_actor_bounds(False)
        swap("Crate_%d" % n, "Container/Crate/Crate_%s" % "AB"[n % 2], (e.x * 2 / 50, e.x * 2 / 47, e.z * 2 / 47),
             n * 7 % 20 - 10)
    for label, scale in (("Seat_Ilko_Crate", (0.8, 1.6, 1.17)), ("Seat_Guard1", (0.84, 0.9, 0.98)),
                         ("Seat_Guard2", (0.84, 0.9, 0.98))):
        swap(label, "Container/Crate/Crate_A", scale)
    for label in list(found):
        if label.startswith("Table_"):
            hide(found[label], collision=False)
    b.prop("Props", mv("Furniture/Table/Table_B"), (-440, -5340, 0), 90, (1, 0.8, 1.1))
    for dx, name in ((-45, "Clutter/Candle/Support_B"), (40, "Clutter/ClayPot/ClayPot_C")):
        b.prop("Props", mv(name), (-440 + dx, -5340, 84))
    swap("Vil_Bench", "Furniture/Bench/Bench_A", (0.75, 0.8, 1), 90, z=0)
    for label in ("Vil_BenchLeg-45", "Vil_BenchLeg45"):
        if label in found:
            hide(found[label], collision=False)

    # застава
    for name, x, y, yaw in (("Container/Barrel/Barrel_B", 2520, -900, 0), ("Container/Crate/Crate_C", 2760, -990, 70),
                            ("Clutter/FireHolder/FireHolder_A", 2200, -330, 0),
                            ("Clutter/FireHolder/FireHolder_A", 2200, 330, 0),
                            ("Container/Chest/Chest_A", 3420, 560, 30)):
        b.prop("Props", mv(name), (x, y, 0), yaw, (0.9, 0.9, 0.9))

    # утварь в доме травника (дверь смотрит по +X)
    x, y = HUT
    shelf = found["Herbalist_Shelf"].get_actor_location()
    top = shelf.z + 5
    for k, (dy, name) in enumerate(((-70, "ClayPot_A"), (-42, "ClayPot_B"), (45, "ClayPot_C"), (68, "ClayPot_B"))):
        b.prop("Props", mv("Clutter/ClayPot/" + name), (shelf.x, shelf.y + dy, top), k * 50, (0.75, 0.75, 0.75))
    for name, dx, dy, z, yaw, size in (("Furniture/Table/Table_A", -30, 185, 0, 90, 0.95),
                                       ("Furniture/Chair/Chair_A", -20, 122, 0, 90, 0.9),
                                       ("Clutter/Candle/Support_B", -60, 185, 71, 0, 1.0),
                                       ("Clutter/ClayPot/ClayPot_B", 10, 190, 71, 0, 0.6),
                                       ("Clutter/ClayPot/ClayPot_A", -185, 150, 0, 0, 1.2),
                                       ("Clutter/ClayPot/ClayPot_D", -190, -110, 0, 0, 1.2),
                                       ("Clutter/Bucket/Bucket_A", 160, 175, 0, 30, 0.7),
                                       ("Container/Chest/Chest_A", -180, -60, 0, 0, 0.8)):
        b.prop("Props", mv(name), (x + dx, y + dy, z), yaw, (size, size, size))


SCANS = "/Game/Fab/Megascans/3D/Historic_Medieval_Farm_Sack_Burlap_"
SACK_LYING = SCANS + "01_xiwobcw/Raw/SM_xiwobcw_tier_0/StaticMeshes/SM_xiwobcw_tier_0"
SACK_UPRIGHT = SCANS + "02_xiwoaii/Raw/SM_xiwoaii_tier_0/StaticMeshes/SM_xiwoaii_tier_0"
HAS_SACKS = eal.does_asset_exist(SACK_LYING) and eal.does_asset_exist(SACK_UPRIGHT)
TENT = "/Game/Fab/Medieval_Tent/medieval_tent/StaticMeshes/medieval_tent"


def standing(b, folder, path, x, y, low, width, yaw):
    """Модель без искажения пропорций: ширина задана, низ на высоте low, центр в (x, y)."""
    box = pack_mesh(path).get_bounding_box()
    scale = width / max(box.max.x - box.min.x, box.max.y - box.min.y)
    prop = b.prop(folder, path, (x, y, low - box.min.z * scale), yaw, (scale, scale, scale))
    middle, _ = prop.get_actor_bounds(False)
    at = prop.get_actor_location()
    prop.set_actor_location(unreal.Vector(at.x + x - middle.x, at.y + y - middle.y, at.z), False, False)
    return prop


def tents(b):
    """Палатки лагеря роты вместо повёрнутых кубов. Только после terrain(): он двигает лагерь по высоте."""
    if not eal.does_asset_exist(TENT):
        return
    for actor in list(actors.get_all_level_actors()):
        label = actor.get_actor_label()
        if not label.startswith("Camp_Tent_"):
            continue
        o, e = actor.get_actor_bounds(False)
        k = int(label.rsplit("_", 1)[1])
        hide(actor)
        hit = unreal.SystemLibrary.line_trace_single(      # куб был вкопан наполовину, поэтому ищем землю лучом
            unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(),
            unreal.Vector(o.x, o.y, o.z + 1500), unreal.Vector(o.x, o.y, o.z - 2000),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [actor], unreal.DrawDebugTrace.NONE, True)
        ground = hit.to_tuple()[4].z if hit else o.z
        tent = standing(b, "Company", TENT, o.x, o.y, ground - 45, actor.get_actor_scale3d().x * 115, k * 67)
        if eal.does_asset_exist("/Game/Greybox/M_Tent"):
            tent.static_mesh_component.set_material(0, unreal.load_asset("/Game/Greybox/M_Tent"))


SKULL = "/Game/Fab/SkullCut/SM_Skull"


def skull_mesh():
    """В паке не череп, а витрина из пяти с подписями: вырезаем второй слева и сохраняем отдельно."""
    if eal.does_asset_exist(SKULL):
        return True
    path = "/Game/Fab/Free_Pack_-_Human_Skull/free_pack_human_skull/StaticMeshes/free_pack_human_skull"
    if not eal.does_asset_exist(path):
        return False
    source = unreal.load_asset(path)
    box = source.get_bounding_box()
    middle = (box.min.x + box.max.x) / 2
    mesh = unreal.DynamicMesh()
    unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        source, mesh, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    keep = unreal.Box(unreal.Vector(middle - 11.3, -20, box.min.z + 2.6), unreal.Vector(middle - 3.8, 20, 20))
    found = unreal.GeometryScript_MeshSelection.select_mesh_elements_in_box(
        mesh, keep, unreal.GeometryScriptMeshSelectionType.TRIANGLES, True, 3)
    selection = found[-1] if isinstance(found, tuple) else found
    unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(mesh, selection)
    unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(
        mesh, SKULL, unreal.GeometryScriptCreateNewStaticMeshAssetOptions())
    eal.save_asset(SKULL, only_if_is_dirty=False)
    return True


def skull(b, x, y, low, yaw, tilt=0.0):
    prop = standing(b, "Bones", SKULL, x, y, low, 21, yaw)
    prop.static_mesh_component.set_material(0, b.mats["Bone"])
    if tilt:
        prop.set_actor_rotation(unreal.Rotator(pitch=0, yaw=yaw, roll=tilt), False)


def bones_and_bags(b, found):
    """Мешки - сканы Megascans, черепа из пака. Костей нет: складываем из простых форм."""
    has_skull = skull_mesh()
    for k, (label, actor) in enumerate(sorted(found.items())):
        if has_skull and label == "Clue_Skull":
            o, e = actor.get_actor_bounds(False)
            hide(actor)
            skull(b, o.x, o.y, o.z - e.z, 25)
        elif has_skull and label.startswith("Bone_") and int(label.rsplit("_", 1)[1]) % 5 == 2:
            o, e = actor.get_actor_bounds(False)      # черепа в логове, часть завалилась набок
            skull(b, o.x + 26, o.y + 18, o.z - e.z, rnd(k, 142) * 360, (rnd(k, 143) - 0.5) * 70)
        if label.startswith(("Bone_", "Clue_Bone_")):
            o, e = actor.get_actor_bounds(False)
            hide(actor, collision=False)
            length, angle = max(e.x, e.y) * 2, rnd(k, 140) * math.pi
            dx, dy = math.cos(angle) * length / 2, math.sin(angle) * length / 2
            z = o.z - e.z + 4
            if all(has(p) for p in BONES):
                lay(b, "Bones", BONES[k % 2], o.x, o.y, o.z - e.z, max(30.0, length * 0.8), math.degrees(angle))
                continue
            b.mesh("Bones", CYL, (o.x, o.y, z), (6, 6, length), "Bone",
                   unreal.Rotator(pitch=90, yaw=math.degrees(angle), roll=0), solid=False, shadow=False)
            for end in (-1, 1):
                b.mesh("Bones", BALL, (o.x + dx * end, o.y + dy * end, z), (11, 11, 9), "Bone", solid=False,
                       shadow=False)
        elif label.startswith(("Lair_Sack_", "Vil_Sack_", "Vil_ArmSack_")):
            o, e = actor.get_actor_bounds(False)
            hide(actor)
            low = o.z - e.z
            w, d, h = e.x * 2, e.y * 2, e.z * 2
            if HAS_SACKS:
                path = SACK_UPRIGHT if label.startswith("Lair_") else SACK_LYING
                standing(b, "Bags", path, o.x, o.y, low, max(w, d) * 1.05, rnd(k, 141) * 360)
                continue
            b.mesh("Bags", BALL, (o.x, o.y, low + h * 0.34), (w, d, h * 0.75), "Canvas",
                   unreal.Rotator(pitch=0, yaw=rnd(k, 141) * 90, roll=0), solid=False)
            b.mesh("Bags", CYL, (o.x, o.y, low + h * 0.72), (w * 0.2, d * 0.2, h * 0.22), "Canvas", solid=False)
            b.mesh("Bags", CYL, (o.x, o.y, low + h * 0.7), (w * 0.24, d * 0.24, 3), "Dark", solid=False)


def fit(b, actor, path, folder="Props", grow=1.0, turn=0.0):
    """Модель по размеру заглушки; сама заглушка остаётся невидимой преградой."""
    o, e = actor.get_actor_bounds(False)
    box = pack_mesh(path).get_bounding_box()
    sx, sy, sz = (box.max.x - box.min.x), (box.max.y - box.min.y), (box.max.z - box.min.z)
    yaw = 90 if (e.x >= e.y) != (sx >= sy) else 0
    wide, deep = (e.y, e.x) if yaw else (e.x, e.y)
    scale = (wide * 2 * grow / sx, deep * 2 * grow / sy, e.z * 2 * grow / sz)
    prop = b.prop(folder, path, (o.x, o.y, o.z), yaw + turn, scale)
    middle, _ = prop.get_actor_bounds(False)
    at = prop.get_actor_location()
    prop.set_actor_location(unreal.Vector(at.x + o.x - middle.x, at.y + o.y - middle.y, at.z + o.z - middle.z),
                            False, False)
    hide(actor)
    return prop


def blood(b, found):
    """Вместо красных квадратов проекционные пятна и брызги."""
    for k, (label, actor) in enumerate(sorted(found.items())):
        if not label.startswith(("Blood_", "Massacre_Pool", "Massacre_Drop", "Massacre_Drag")):
            continue
        o, e = actor.get_actor_bounds(False)
        hide(actor, collision=False)
        if not eal.does_asset_exist("/Game/Greybox/M_DecalBlood"):
            continue
        b.n += 1
        spot = actors.spawn_actor_from_class(unreal.DecalActor, o, unreal.Rotator(pitch=-90, yaw=rnd(k, 150) * 360,
                                                                                  roll=0))
        spot.set_actor_scale3d(unreal.Vector(1, 1, 1))
        spot.decal.set_decal_material(unreal.load_asset("/Game/Greybox/M_DecalBlood"))
        reach = max(e.x, e.y) * 1.5 + 6
        spot.decal.set_editor_property("decal_size", unreal.Vector(30, reach, reach * (0.65 + rnd(k, 151) * 0.3)))
        spot.decal.set_editor_property("fade_screen_size", 0.001)
        spot.set_actor_label("D_Blood_%04d" % b.n)
        spot.set_folder_path(FOLDER + "Blood")
        spot.set_editor_property("tags", [unreal.Name(TAG)])


def rocks_and_props(b, found):
    """Всё остальное, для чего в паках нашлась модель."""
    if HAS_MINE:
        for k, (label, actor) in enumerate(sorted(found.items())):
            if label.startswith("Spoil_"):
                fit(b, actor, om("For_Tro_Rock_S_03"), "Rocks", 1.2, k * 47 % 4 * 90)
        cart = fit(b, found["Minecart_Outside"], om("Ind_Min_Cart_Metal_Old_01"), "Mine")
        middle, _ = cart.get_actor_bounds(False)
        settle_at(cart, middle.x, middle.y, -6.0)         # колёса на земле, а не над травой
    if HAS_PROPS:
        fit(b, found["Chest_Box"], mv("Container/Chest/Chest_A"), grow=1.15).set_actor_scale3d(
            unreal.Vector(1.3, 1.1, 1.15))
        hide(found["Chest_Lid"])
        for label, actor in found.items():
            if label.startswith("Lantern_") and label.endswith("_Glass"):
                at = actor.get_actor_location()
                b.prop("Props", mv("Clutter/StreetLamp/Lamp_A"), (at.x, at.y, at.z - 22), 0, (0.7, 0.7, 0.7),
                       shadow=False)
        # столб под фонарём у шлагбаума
        at = found["Lantern_Barrier_Glass"].get_actor_location()
        b.box("Props", (at.x - 6, at.x + 6), (at.y - 6, at.y + 6), (0, at.z - 22), "Wood", solid=False)
        at = found["Lantern_Fork_Glass"].get_actor_location()      # на развилке фонарь тоже на столбе
        b.box("Props", (at.x - 6, at.x + 6), (at.y - 6, at.y + 6), (0, at.z - 22), "Wood", solid=False)
        # предметы квеста: меняется только вид, зона взаимодействия остаётся
        quest_look(found, "Quest_Ledger", "Look", mv("Clutter/Book/Book_A_Brown"), 1.6)
        quest_look(found, "Quest_Vial", "Look", mv("Clutter/ClayPot/ClayPot_B"), 0.42)
    for n in (1, 2):
        fit(b, found["Trough_%d" % n], "SM_Old_Wooden_Trough_ugrxdbsfa_lod3_Var1")
    for label, actor in found.items():
        if label.startswith("Campfire_"):
            hide(actor, collision=False)
    hide(found["Use_GuardCampfire"], collision=False)
    for x, y in ((4350, 250), (2600, -900)):
        b.prop("Props", "SM_Campfire_uenpfeifa_lod3_Var1", (x, y, 0), 0, (0.9, 0.9, 0.9))


def quest_look(found, label, component, path, size):
    actor = found.get(label)
    if not actor:
        return
    for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
        if comp.get_name() == component:
            actor.modify()
            comp.modify()
            comp.set_static_mesh(pack_mesh(path))
            comp.set_editor_property("override_materials", [])
            comp.set_world_scale3d(unreal.Vector(size, size, size))
            at = actor.get_actor_location()
            low = 0 if label == "Quest_Ledger" else 120
            comp.set_world_location(unreal.Vector(at.x, at.y, low), False, False)


# ---------------------------------------------------------------- мост, застава, колокольчики, вода
def beam(b, name, at, length, thick, high, yaw=0.0, pitch=0.0, folder="Bridge"):
    """Брус из Old Mine нужного размера, лежащий вдоль yaw; at - середина нижней грани."""
    box = pack_mesh(om(name)).get_bounding_box()
    scale = (length / (box.max.x - box.min.x), thick / (box.max.y - box.min.y), high / (box.max.z - box.min.z))
    return b.prop(folder, om(name), at, scale=scale, rot=unreal.Rotator(pitch=pitch, yaw=yaw, roll=0))


def post(b, x, y, z, height, thick, folder="Bridge"):
    """Стоячий брус от z на высоту height."""
    name = "His_Med_Beam_Wood_Worn_04"
    box = pack_mesh(om(name)).get_bounding_box()
    scale = (thick / (box.max.x - box.min.x), thick / (box.max.y - box.min.y), height / (box.max.z - box.min.z))
    return b.prop(folder, om(name), (x, y, z - box.min.z * scale[2]), scale=scale)


def toll_gate(b, found):
    """Ворота: телеге не проехать, пеший протискивается в калитку."""
    for label in ("Toll_Beam", "Toll_Post_L", "Toll_Post_R"):
        hide(found[label], collision=False)
    x = 2035
    for y in (-305, 140, 305):
        post(b, x, y, 0, 320, 34, "Post")
        hide(b.box("Post", (x - 17, x + 17), (y - 17, y + 17), (0, 320), "Wood"))
    beam(b, "Ind_Min_Beam_Square_Wood_Worn_04", (x, 0, 300), 680, 30, 30, 90, folder="Post")
    for z in (32, 78, 124):
        beam(b, "Ind_Min_Beam_Round_Wood_Worn_01", (x - 6, -82, z), 450, 30, 30, 90, folder="Post")
    for y in (-230, -80, 70):
        post(b, x - 28, y, 0, 170, 16, "Post")
        b.mesh("Post", CONE, (x - 28, y, 184), (19, 19, 30), "Wood", solid=False)
    beam(b, "Ind_Min_Beam_Square_Wood_Worn_04", (x - 24, -82, 80), 460, 10, 16, 90, 0, "Post")
    hide(b.box("Post", (x - 30, x + 10), (-305, 140), (0, 260), "Wood"))

    # частокол по краю берега
    k = 0
    for side in (-1, 1):
        y = 335
        while y < 900:
            k += 1
            height = 215 + rnd(k, 220) * 40
            post(b, 2018 + rnd(k, 221) * 8, side * y, -20, height, 27, "Post")
            b.mesh("Post", CONE, (2022, side * y, height - 4), (30, 30, 38), "Wood", solid=False)
            y += 29
        hide(b.box("Post", (2004, 2036), (side * 320 - (580 if side < 0 else 0), side * 320 + (580 if side > 0 else 0)),
                   (0, 230), "Wood"))

    # караульня
    gx, gy = 2560, -780
    for dx in (-110, 110):
        for dy in (-90, 90):
            post(b, gx + dx, gy + dy, 0, 230 if dy > 0 else 200, 18, "Post")
    b.mesh("Post", CUBE, (gx, gy, 238), (290, 250, 14), "Thatch", unreal.Rotator(pitch=0, yaw=0, roll=-10))
    for k in range(8):
        beam(b, "Ind_Min_Beam_Square_Wood_Worn_03", (gx, gy - 92, 8 + k * 23), 220, 8, 21, folder="Post")
    if HAS_PROPS:
        for name, dx, dy, yaw in (("Furniture/Bench/Bench_A", 0, -55, 90), ("Container/Barrel/Barrel_A", 80, -40, 0),
                                  ("Container/Crate/Crate_B", -75, -45, 15)):
            b.prop("Post", mv(name), (gx + dx, gy + dy, 0), yaw, (0.8, 0.8, 0.8))

    # меловая доска: рама из досок и надпись
    board = found["Board_Chalk"]
    hide(board)
    for k in range(6):
        beam(b, "Ind_Min_Beam_Square_Wood_Worn_03", (2150, 424, 90 + k * 24), 236, 8, 23.5, folder="Post")
    for z in (88, 226):
        beam(b, "Ind_Min_Beam_Square_Wood_Worn_04", (2150, 415, z), 248, 12, 10, folder="Post")
    if eal.does_asset_exist("/Game/Greybox/M_Board"):
        face = b.mesh("Post", PLANE, (2150, 414, 162), (214, 134, 100), "Dark",
                      unreal.Rotator(pitch=0, yaw=180, roll=90), solid=False, shadow=False)
        face.static_mesh_component.set_material(0, unreal.load_asset("/Game/Greybox/M_Board"))


def bells(b, found):
    """Колокольчики-сторожки: не ровной линией, а развешаны по деревьям там и тут."""
    brass = unreal.load_asset("/Game/Greybox/M_Brass")
    for label, actor in found.items():
        if label.startswith("Bell_"):
            hide(actor, collision=False)
    trunks = []
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label().startswith(("D_Forest_", "Grove_Trunk_", "D_Trunks_")):
            p = actor.get_actor_location()
            if 2200 < p.x < 5300 and -2300 < p.y < -1050:
                trunks.append((p.x, p.y))
    spots = ((2420, -1420), (2800, -1180), (3150, -1700), (3480, -1300), (3900, -1850), (4250, -1150),
             (4620, -1550), (4980, -1250), (2650, -1950))
    used, hung = set(), []
    for k, (sx, sy) in enumerate(spots):
        free = [t for t in trunks if t not in used]
        if not free:
            break
        tx, ty = min(free, key=lambda t: math.hypot(t[0] - sx, t[1] - sy))
        used.add((tx, ty))
        angle = rnd(k, 470) * 6.283
        x, y = tx + math.cos(angle) * 46, ty + math.sin(angle) * 46
        z = 105 + rnd(k, 471) * 95
        hung.append((x, y, z + 34))
        b.mesh("Bells", CYL, ((x + tx) / 2, (y + ty) / 2, z + 34), (4, 4, 52), "Bark",
               unreal.Rotator(pitch=90, yaw=math.degrees(angle), roll=0), solid=False, shadow=False)
        b.mesh("Bells", CYL, (x, y, z + 22), (1.6, 1.6, 24), "Canvas", solid=False, shadow=False)
        if has(BELL):
            upright(b, "Bells", BELL, x, y, z - 20, 32, math.degrees(angle))
            continue
        for shape, up, size in ((CONE, 0, (17, 17, 18)), (CYL, -9, (19, 19, 2.5)), (BALL, -12, (5, 5, 5)),
                                (BALL, 7, (7, 7, 6))):
            part = b.mesh("Bells", shape, (x, y, z + up), size, "Iron", solid=False)
            if brass:
                part.static_mesh_component.set_material(0, brass)
    for k, (p, q) in enumerate(zip(hung, hung[1:])):
        if k % 2 or math.dist(p, q) > 800:
            continue        # бечёвка протянута не везде: часть уже оборвана
        sag = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, min(p[2], q[2]) - 38)
        for a, c in ((p, sag), (sag, q)):
            flat = math.hypot(c[0] - a[0], c[1] - a[1])
            length = math.hypot(flat, c[2] - a[2])
            b.mesh("Bells", CYL, tuple((u + v) / 2 for u, v in zip(a, c)), (1.2, 1.2, length), "Canvas",
                   unreal.Rotator(pitch=90 + math.degrees(math.atan2(c[2] - a[2], flat)),
                                  yaw=math.degrees(math.atan2(c[1] - a[1], c[0] - a[0])) + 180, roll=0),
                   solid=False, shadow=False)


def board_notes(b):
    """Клочки бумаги на доске: прибиты криво, друг на друге."""
    for k, (x, z, w, h, tilt) in enumerate(((2033, 120, 22, 32, 7), (2267, 190, 22, 26, -9),
                                            (2266, 112, 18, 24, 14))):
        roll = unreal.Rotator(pitch=tilt, yaw=0, roll=0)
        b.mesh("Board", CUBE, (x, 411.5 - k * 0.3, z), (w, 0.6, h), "Canvas", roll, solid=False, shadow=False)
        for n in range(int(h // 8)):
            b.mesh("Board", CUBE, (x - (n % 3) * 1.5, 410.8 - k * 0.3, z + h / 2 - 7 - n * 7),
                   (w * (0.5 + rnd(k, 480 + n) * 0.3), 0.3, 1.1), "Dark", roll, solid=False, shadow=False)
        b.mesh("Board", BALL, (x, 410, z + h / 2 - 3), (3.5, 3, 3.5), "Iron", solid=False, shadow=False)


def living_water():
    """Стоячую воду реки и водопадов меняет на текущую (материалы из build_water.py)."""
    if not eal.does_asset_exist("/Game/Greybox/M_River"):
        return
    river, fall = unreal.load_asset("/Game/Greybox/M_River"), unreal.load_asset("/Game/Greybox/M_Fall")
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label == "Water_Fall":
            actor.static_mesh_component.set_material(0, fall)
        elif label.startswith(("River_Water", "Bend_Water", "D_Land")) and isinstance(actor, unreal.StaticMeshActor):
            comp = actor.static_mesh_component
            material = comp.get_material(0)
            if not label.startswith("D_Land") or (material and material.get_name() == "MI_D_Water"):
                comp.set_material(0, river)


# ---------------------------------------------------------------- река: утёсы и берега
# русло ниже по течению, как в build_greybox.py
BEND = ((0, 1500), (0, 4500), (-1500, 8500), (-3300, 12500))
STEPS = (3000, 5000, 7000, 9000)
STEP_DROP = 220


def build_cliffs(b):
    """Гора тянется вверх по реке до края карты: отвесные скалы, в обход не пройти.
    Камни стоят только по краю, внутри один сплошной блок: лишнего не рисуем."""
    xs = [-2600 + 500 * k for k in range(10)]
    ys = [-6750 - 520 * k for k in range(6)]
    i = 0
    for row, y in enumerate(ys):
        for col, x in enumerate(xs):
            i += 1
            # наружу смотрят: сторона к горе, край карты и оба бока
            faces = [f for f, edge in (((0, 1), row == 0), ((0, -1), row == len(ys) - 1),
                                       ((-1, 0), col == 0), ((1, 0), col == len(xs) - 1)) if edge]
            if not faces:
                continue
            px, py = x + rnd(i, 50) * 240 - 120, y + rnd(i, 51) * 240 - 120
            if px > 1500:
                py = min(py, -6950)          # не накрыть тайный ход
                px = min(px, 1900)           # на дальнем берегу идёт след патруля
            tall = 1500 + rnd(i, 52) * 1300 + (500 if abs(px) < 900 else 0)
            turn = unreal.Rotator(pitch=rnd(i, 53) * 10 - 5, yaw=rnd(i, 54) * 90, roll=rnd(i, 55) * 10 - 5)
            b.mesh("Cliffs", CUBE, (px, py, -750 + tall / 2), (520 + rnd(i, 56) * 160, 500, tall), "Rock", turn)
            for k, (fx, fy) in enumerate(faces):     # рваный выступ на лицевой стороне
                size = 200 + rnd(i, 57 + k) * 260
                b.mesh("Cliffs", CUBE, (px + fx * 240 + fy * (rnd(i, 60 + k) * 300 - 150),
                                        py + fy * 240 + fx * (rnd(i, 61 + k) * 300 - 150),
                                        -200 + rnd(i, 62 + k) * (tall - 400)), (size, size * 0.8, size), "Rock",
                       unreal.Rotator(pitch=rnd(i, 64 + k) * 36 - 18, yaw=rnd(i, 66 + k) * 90,
                                      roll=rnd(i, 68 + k) * 30 - 15), solid=False)
    b.box("Cliffs", (-2500, 1700), (-9400, -6900), (-750, 1500), "Rock")
    hide(b.box("Cliffs", (-2800, 2150), (Y0, -6900), (-750, 1500), "Dark", shadow=False))
    clear_trees(lambda p: -2950 < p.x < 2350 and p.y < -6600)


def center_x(y):
    for (ax, ay), (bx, by) in zip(BEND, BEND[1:]):
        if y <= by:
            return ax + (bx - ax) * max(0, y - ay) / (by - ay)
    return BEND[-1][0]


def to_river(x, y):
    """Расстояние от точки до середины русла ниже по течению."""
    best = 9e9
    for (ax, ay), (bx, by) in zip(BEND, BEND[1:]):
        dx, dy = bx - ax, by - ay
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


def bank_at(y):
    """Где кончается берег: расстояние от середины русла (у моста 20 м, ниже уже)."""
    return max(900, 2000 - (y - 1500) * 0.45) + min(450, max(0, y - 1500) * 0.45)


def slab(b, a, c, width, look, yaw, folder="Shore"):
    """Пласт берега от кромки a до кромки c."""
    run, rise = math.hypot(c[0] - a[0], c[1] - a[1]), c[2] - a[2]
    pitch = math.atan2(rise, run)
    up = (-math.sin(pitch) * math.cos(math.radians(yaw)), -math.sin(pitch) * math.sin(math.radians(yaw)),
          math.cos(pitch))
    center = [(p + q) / 2 - u * 30 for p, q, u in zip(a, c, up)]
    b.mesh(folder, CUBE, center, (math.hypot(run, rise), width, 60), look,
           unreal.Rotator(pitch=math.degrees(pitch), yaw=yaw, roll=0), shadow=False)


def stones(b, x, y, z, i):
    for k in range(1 + i % 3):
        size = 60 + rnd(i, 70 + k) * (190 if k == 0 else 90)
        b.mesh("Shore", BALL if (i + k) % 3 == 0 else CUBE,
               (x + rnd(i, 73 + k) * 260 - 130, y + rnd(i, 76 + k) * 260 - 130, z + size * 0.12),
               (size, size * 0.75, size * 0.5), "Rock",
               unreal.Rotator(pitch=rnd(i, 79 + k) * 30 - 15, yaw=rnd(i, 82 + k) * 180, roll=rnd(i, 85 + k) * 24 - 12))


def build_banks(b):
    """Вместо отвесных стен и ступенек - пологий песчаный берег с камнями."""
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(("Shore_", "Ramp_River", "Bend_Land", "Bend_Fall")):
            hide(actor, collision=False)

    # у моста: прямые берега
    i = 0
    for side in (-1, 1):
        for k in range(12):
            i += 1
            y = -3300 + k * 400 + 200
            foot = 1440
            under = -90 if abs(y) < 500 else 0      # под мостом берег ниже настила: иначе рвётся навигация
            slab(b, (side * 2000, y, under - 2), (side * foot, y, -350), 402, "Sand", 180 if side > 0 else 0)
            if i % 2:
                stones(b, side * (1660 + rnd(i, 41) * 240), y, -240 + rnd(i, 42) * 120, i)

    # ниже по течению: берег идёт по изгибу реки, каждый уступ на своей высоте
    edges = (1500,) + STEPS + (12400,)
    for level, (y0, y1) in enumerate(zip(edges, edges[1:])):
        drop = level * STEP_DROP
        count = int((y1 - y0) // 400) + 1
        ys = [y0 + (y1 - y0) * k / count for k in range(count + 1)]
        for side in (-1, 1):
            line = []
            for y in ys:
                lo, d = 0.0, 6000.0      # точное деление пополам: грубый шаг ломал берег зубцами
                while d - lo > 1:
                    mid = (lo + d) / 2
                    if to_river(center_x(y) + side * mid, y) < bank_at(y):
                        lo = mid
                    else:
                        d = mid
                line.append((center_x(y) + side * d, y, side))
            for k, ((ax, ay, _), (bx, by, _)) in enumerate(zip(line, line[1:])):
                i += 1
                length = math.hypot(bx - ax, by - ay)
                nx, ny = (by - ay) / length, -(bx - ax) / length   # наружу от реки
                if nx * side < 0:
                    nx, ny = -nx, -ny
                mx, my = (ax + bx) / 2, (ay + by) / 2
                yaw = math.degrees(math.atan2(-ny, -nx))           # вниз к воде
                reach = 680                                        # один уклон у всех: иначе пласты режутся зубцами
                top = (mx + nx * 20, my + ny * 20, -drop + 1 - (i % 2))
                slab(b, top, (mx - nx * reach, my - ny * reach, -drop - 350), length + 80, "Sand", yaw)
                if side < 0 and drop:       # деревенский берег: ровно, а к воде - пологий склон без уступов
                    out = 150 + 2 * drop + 60
                    slab(b, (mx + nx * out, my + ny * out, -1), (mx - nx * 20, my - ny * 20, -drop - 1),
                         length + 160, "Grass", yaw, "Land")
                else:
                    slab(b, (mx + nx * 460, my + ny * 460, -drop - 2), (mx, my, -drop - 2), length * 1.3,
                         "Grass", yaw)
                if i % 3 == 0:
                    stones(b, mx - nx * 380, my - ny * 380, -drop - 250, i)
        # суша за берегом клетками по 2 м
        cy = y0 + 100
        while cy - 100 < y1:
            for side, top in ((-1, -1), (1, -drop - 1)):
                start = None
                for x in range(-9000, 10801, 200):
                    wide = bank_at(cy) + 150 + (2 * drop if side < 0 else 0)
                    land = x < 10600 and to_river(x + 100, cy) >= wide and (x + 100 - center_x(cy)) * side > 0
                    if land and start is None:
                        start = x
                    elif not land and start is not None:
                        b.box("Land", (start, x), (cy - 100, min(cy + 100, y1)), (-1650, top), "Grass")
                        start = None
            cy += 200



def clear_river():
    """Убирает посаженное на песке и над водой."""
    def wet(p):
        return p.y > 1500 and to_river(p.x, p.y) < bank_at(p.y) + 150

    clear_trees(wet)
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith("River_Trunk_") and wet(actor.get_actor_location()):
            hide(actor, collision=False)
        elif actor.actor_has_tag(TAG) and label.startswith("D_Tufts_") and wet(actor.get_actor_location()):
            actors.destroy_actor(actor)


def use_pack(b):
    """Меняет кубы, конусы и шары на модели из пака."""
    here = os.path.dirname(unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path()))
    with open(os.path.join(here, "Scripts", "house_parts.json")) as f:
        houses = json.load(f)
    found = {a.get_actor_label(): a for a in actors.get_all_level_actors() if not a.actor_has_tag(TAG)}

    # деревья: ствол остаётся невидимой преградой
    index = 0
    for label, actor in found.items():
        if "_Crown_" in label:
            hide(actor, collision=False)
        elif "_Trunk_" in label or label.startswith("Tree_"):
            o, e = actor.get_actor_bounds(False)
            crown = found.get(label.replace("_Trunk_", "_Crown_"))
            top = o.z + e.z + 220
            if crown:
                co, ce = crown.get_actor_bounds(False)
                top = co.z + ce.z
            index += 1
            hide(actor)
            b.alder(o.x, o.y, o.z - e.z, max(450, top - (o.z - e.z)), 5000 + index,
                    far=o.y > 4000 or abs(o.x) > 6500)

    # дома деревни: (номер, x, y, дверь смотрит по Y, образец)
    for label, actor in found.items():
        if label.startswith("House_"):
            hide(actor, collision=False)
    scale = 1.15
    doors = [village_house(b, houses, scale, *spec) for spec in VILLAGE]
    village_life(b, houses, scale, doors)
    herbalist_house(b, houses, found, scale)

    for label, actor in found.items():
        o, e = actor.get_actor_bounds(False)
        if label.startswith("Fence_") and label.endswith("_Rail"):
            hide(actor)
            length = e.x * 2
            b.prop("Fences", "SM_Modular_Fence_ufflaitdw_lod3_Var2", (o.x - e.x, o.y, 0), 0, (length / 301, 1, 0.8))
        elif label.startswith("Fence_") and "_Post_" in label:
            hide(actor, collision=False)
        elif label.startswith("Bush_") or label.startswith("Camp_Grove_Bush"):
            hide(actor)
            b.bush(o.x, o.y, o.z - e.z, max(e.x, e.y) * 2, len(label) * 31 + int(o.x))
        elif label.startswith("Barrel"):
            hide(actor)
            b.prop("Barrels", "SM_Wooden_Barrel_uc2ichvqx_lod3", (o.x, o.y, o.z - e.z), 0,
                   (e.x * 2 / 41, e.y * 2 / 41, e.z * 2 / 58))
        elif label == "VillageWell_Ring":
            hide(actor)
            b.prop("Well", "SM_Old_Stone_Well_ufhoagrfa_lod0_Var1", (o.x, o.y, 0), 0, (0.82, 0.82, 1.0))
        elif label == "Quest_Well":
            for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
                comp.set_visibility(False)
            at = actor.get_actor_location()
            b.prop("Well", "SM_Old_Stone_Well_ufhoagrfa_lod0_Var1", (at.x, at.y, 0), 0, (0.6, 0.6, 1.05))

    # мелочи у домов и на околице
    for name, x, y, yaw in (("SM_Round_Hay_Bale_rlCay_lod3", -6650, 420, 20), ("SM_Round_Hay_Bale_rlCay_lod3", -6880, 500, 70),
                            ("SM_Wooden_Barrel_uc2ichvqx_lod3", 2450, -620, 0), ("SM_Campfire_uenpfeifa_lod3_Var1", 6500, -2900, 0)):
        b.prop("Village", name, (x, y, 0), yaw)
    for x in range(-7000, -5500, 300):   # замшелая ограда вокруг могил
        b.prop("Walls", "SM_Mossy_Stone_Wall_ukhgdfyga_lod3_Var1", (x, -2260, 0), 0, solid=True)
    for y in (-2100, -1800):
        b.prop("Walls", "SM_Mossy_Stone_Wall_ukhgdfyga_lod3_Var1", (-7180, y, 0), 90, solid=True)


def lighting():
    """Тёмный закат: низкое рыжее солнце, длинные тени и гнилая дымка от реки."""
    for actor in actors.get_all_level_actors():
        if isinstance(actor, unreal.DirectionalLight):
            actor.set_actor_rotation(unreal.Rotator(pitch=-14, yaw=-138, roll=0), False)
            light = actor.light_component
            light.set_intensity(7.5)
            light.set_light_color(unreal.LinearColor(1.0, 0.7, 0.5, 1))
        elif isinstance(actor, unreal.SkyLight):
            light = actor.light_component
            light.set_editor_property("real_time_capture", True)
            light.set_intensity(5.5)
            light.set_light_color(unreal.LinearColor(0.68, 0.74, 0.95, 1))
            light.set_editor_property("lower_hemisphere_is_black", False)
            light.set_editor_property("lower_hemisphere_color", unreal.LinearColor(0.07, 0.072, 0.06, 1))
        elif isinstance(actor, unreal.SkyAtmosphere):
            sky = actor.get_component_by_class(unreal.SkyAtmosphereComponent)      # тяжёлое закатное небо
            sky.set_editor_property("rayleigh_scattering", unreal.LinearColor(0.175, 0.41, 1.0, 1))
            sky.set_editor_property("rayleigh_scattering_scale", 0.035)
            sky.set_editor_property("mie_scattering_scale", 0.02)
            sky.set_editor_property("sky_luminance_factor", unreal.LinearColor(0.85, 0.85, 0.95, 1))
        elif isinstance(actor, unreal.ExponentialHeightFog):
            fog = actor.component
            actor.set_actor_location(unreal.Vector(0, 0, -200), False, False)
            fog.set_editor_property("fog_density", 0.04)
            fog.set_editor_property("fog_height_falloff", 0.11)
            fog.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.14, 0.11, 0.12, 1))
            fog.set_editor_property("start_distance", 500.0)
        elif actor.get_actor_label() == "Cave_Grade":       # под землёй и так темно: не притемнять ещё раз
            settings = actor.get_editor_property("settings")
            settings.set_editor_property("override_auto_exposure_bias", True)
            settings.set_editor_property("auto_exposure_bias", 1.0)
            actor.set_editor_property("settings", settings)
    mood = actors.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    mood.set_actor_label("D_Mood")
    mood.set_folder_path(FOLDER + "Mood")
    mood.set_editor_property("tags", [unreal.Name(TAG)])
    mood.set_editor_property("unbound", True)
    mood.set_editor_property("priority", -1.0)               # объём каменоломни поверх этого
    settings = mood.get_editor_property("settings")
    for name, value in (("auto_exposure_bias", 1.1), ("color_saturation", unreal.Vector4(0.9, 0.9, 0.9, 1.0)),
                        ("color_contrast", unreal.Vector4(1.07, 1.07, 1.07, 1.0)),
                        ("color_gain", unreal.Vector4(0.98, 0.97, 0.98, 1.0)), ("vignette_intensity", 0.4)):
        settings.set_editor_property("override_" + name, True)
        settings.set_editor_property(name, value)
    mood.set_editor_property("settings", settings)


CLIFF_TEXTURE = ("/Game/Fab/Megascans/3D/Quarry_Cliff_uchwaffda/Medium/uchwaffda_tier_2/Textures/"
                 "T_uchwaffda_2K_B")


def restore_heights():
    """Лагерь и лес за рекой - объекты greybox, clear() их не трогает. build_terrain их сдвигает
    по высоте, поэтому каждый запуск начинаем с высоты из build_greybox, иначе сдвиг копится."""
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if not label.startswith(("Camp_Tent_", "Camp_Smoke_", "River_Trunk_", "River_Crown_")):
            continue
        at = actor.get_actor_location()
        base = -220.0 * sum(at.y > s for s in (3000, 5000, 7000, 9000))
        if label.startswith("Camp_Tent_"):
            z = -440.0
        elif label.startswith("Camp_Smoke_"):
            z = -440.0 + actor.get_actor_scale3d().z * 50.0
        else:
            z = base + (130.0 if label.startswith("River_Trunk_") else 320.0)
        actor.set_actor_location(unreal.Vector(at.x, at.y, z), False, False)


def main():
    clear()
    restore_heights()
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
    build_banks(b)
    planted = build_forest(b)
    if HAS_PACK:
        use_pack(b)
    clear_around(HUT[0] + 150, HUT[1], 850)
    clear_path()
    if HAS_PACK:
        hut_yard(b)
        timber(b)
        dress_mine(b)
    found = {a.get_actor_label(): a for a in actors.get_all_level_actors() if not a.actor_has_tag(TAG)}
    bones_and_bags(b, found)
    real_props(b, found)
    blood(b, found)
    if HAS_PACK:
        rocks_and_props(b, found)
    if HAS_PACK and HAS_MINE:
        toll_gate(b, found)
    bells(b, found)
    board_notes(b)
    if HAS_PACK and HAS_MINE:
        mine_models(b, found)
    if HAS_PACK and HAS_PROPS:
        village_models(b, found)
    if HAS_PACK:
        with open(os.path.join(os.path.dirname(unreal.Paths.convert_relative_path_to_full(
                unreal.Paths.get_project_file_path())), "Scripts", "house_parts.json")) as f:
            clear_village(json.load(f), 1.15)
    build_cliffs(b)
    clear_river()
    living_water()
    if HAS_PACK and HAS_MINE and eal.does_asset_exist(CLIFF_TEXTURE):
        path = os.path.join(os.path.dirname(unreal.Paths.convert_relative_path_to_full(
            unreal.Paths.get_project_file_path())), "Scripts", "build_terrain.py")
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), globals())
        terrain(b, found)
    tents(b)
    if HAS_PACK and HAS_MINE and eal.does_asset_exist(CLIFF_TEXTURE):
        path = os.path.join(os.path.dirname(unreal.Paths.convert_relative_path_to_full(
            unreal.Paths.get_project_file_path())), "Scripts", "build_details.py")
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), globals())
        details(b, found)
    lighting()
    unreal.log("Одето: перекрашено %d, добавлено %d, %s" % (painted, b.n, planted))
    return painted, b.n, planted


result = main()
