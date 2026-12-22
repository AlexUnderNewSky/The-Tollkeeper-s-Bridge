"""Greybox для The Tollkeeper's Bridge.

Запуск: Tools -> Execute Python Script (нужен плагин Python Editor Script Plugin).
Повторный запуск удаляет и строит заново всё с тегом GB_Script, поэтому ручные
правки таких объектов пропадут. Размеры меняй здесь, в см.

Оси: X идёт вдоль моста (деревня -X, дальний берег +X), Z = 0 это настил моста.
"""
import math

import unreal

MAP_PATH = "/Game/Maps/L_TollkeepersBridge"
TEMPLATE = "/Engine/Maps/Templates/Template_Default"  # шаблон Basic
TAG = "GB_Script"

BRIDGE_LEN = 4000
BRIDGE_W = 600
BANK_SIZE = 3000
RIVER_Z = -700          # дно реки
TUNNEL_Z = -400         # пол туннеля
TUNNEL_W = 300
TUNNEL_H = 300
CLIFF_Z = 500           # высота скальной тропы
CLIFF_Y = -1025

HALF = BRIDGE_LEN / 2

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cube = unreal.load_asset("/Engine/BasicShapes/Cube")
cylinder = unreal.load_asset("/Engine/BasicShapes/Cylinder")


def open_map():
    for name in ("Maps", "Blueprints", "Greybox", "UI", "Audio"):
        unreal.EditorAssetLibrary.make_directory("/Game/" + name)
    if unreal.EditorAssetLibrary.does_asset_exist(MAP_PATH):
        ok = levels.load_level(MAP_PATH)
    else:
        ok = levels.new_level_from_template(MAP_PATH, TEMPLATE)
    if not ok:
        raise RuntimeError("Не удалось открыть или создать " + MAP_PATH)


def clear_old():
    # Floor из шаблона и кубы, поставленные руками под теми же именами
    replaced = {"Floor", "Bridge_Deck", "Bank_Village", "Bank_Far"}
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) or actor.get_actor_label() in replaced:
            actors.destroy_actor(actor)


def register(actor, label, folder):
    actor.set_actor_label(label)
    actor.set_folder_path("Greybox/" + folder)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    return actor


def mesh(label, folder, asset, center, size, rot=None, solid=True):
    actor = actors.spawn_actor_from_class(
        unreal.StaticMeshActor, unreal.Vector(*center), rot or unreal.Rotator())
    comp = actor.static_mesh_component
    comp.set_static_mesh(asset)
    actor.set_actor_scale3d(unreal.Vector(*(s / 100 for s in size)))
    if not solid:
        comp.set_collision_profile_name("NoCollision")
    return register(actor, label, folder)


def box(label, folder, x, y, z, **kw):
    """Блок по границам: x=(от, до), y=(от, до), z=(низ, верх)."""
    center = [(a + b) / 2 for a, b in (x, y, z)]
    size = [abs(b - a) for a, b in (x, y, z)]
    return mesh(label, folder, cube, center, size, **kw)


def ramp(label, folder, start, end, width, thick=30):
    """Пандус, верхняя грань которого идёт из точки start в точку end."""
    dx, dy, dz = (e - s for s, e in zip(start, end))
    run = math.hypot(dx, dy)
    yaw = math.atan2(dy, dx)
    pitch = math.atan2(dz, run)
    up = (-math.sin(pitch) * math.cos(yaw),
          -math.sin(pitch) * math.sin(yaw),
          math.cos(pitch))
    center = [(s + e) / 2 - u * thick / 2 for s, e, u in zip(start, end, up)]
    rot = unreal.Rotator(pitch=math.degrees(pitch), yaw=math.degrees(yaw), roll=0)
    return mesh(label, folder, cube, center, (math.hypot(run, dz), width, thick), rot)


def marker(label, x, y, floor_z, height=180):
    """Заглушка персонажа или предмета без коллизии."""
    return mesh(label, "Markers", cylinder, (x, y, floor_z + height / 2),
                (60, 60, height), solid=False)


def point(label, x, y, floor_z):
    actor = actors.spawn_actor_from_class(
        unreal.TargetPoint, unreal.Vector(x, y, floor_z + 100))
    register(actor, label, "Patrols")


def build_main():
    bank_y = (-BANK_SIZE / 2, BANK_SIZE / 2)
    box("Bridge_Deck", "Bridge", (-HALF, HALF), (-BRIDGE_W / 2, BRIDGE_W / 2), (-50, 0))
    box("Bank_Village", "Banks", (-HALF - BANK_SIZE, -HALF), bank_y, (RIVER_Z - 50, 0))
    box("Bank_Far", "Banks", (HALF, HALF + BANK_SIZE), bank_y, (RIVER_Z - 50, 0))
    box("River_Bed", "Banks", (-HALF, HALF), bank_y, (RIVER_Z - 50, RIVER_Z))
    for side, y in (("L", -1525), ("R", 1525)):
        box("River_Wall_" + side, "Banks", (-HALF, HALF), (y - 25, y + 25),
            (RIVER_Z - 50, RIVER_Z + 200))


def build_tunnel():
    inner = HALF - 300                      # по 300 см на площадки у входов
    half_w = TUNNEL_W / 2
    outer = half_w + 30
    top = TUNNEL_Z + TUNNEL_H
    box("Tunnel_Floor", "Tunnel", (-inner, inner), (-outer, outer), (RIVER_Z, TUNNEL_Z))
    box("Tunnel_Wall_L", "Tunnel", (-inner, inner), (-outer, -half_w), (TUNNEL_Z, top))
    box("Tunnel_Wall_R", "Tunnel", (-inner, inner), (half_w, outer), (TUNNEL_Z, top))
    box("Tunnel_Roof", "Tunnel", (-inner, inner), (-outer, outer), (top, -50))

    for name, sign in (("Village", -1), ("Far", 1)):
        landing_x = sorted((sign * inner, sign * HALF))
        ramp_x = sign * (HALF - 100)
        box("Landing_" + name, "Tunnel", landing_x, (-200, 300),
            (TUNNEL_Z - 30, TUNNEL_Z))
        ramp("Ramp_Tunnel_" + name, "Tunnel",
             (ramp_x, 300, TUNNEL_Z), (ramp_x, 1300, 0), 200)
        box("Landing_Top_" + name, "Tunnel", (ramp_x - 100, ramp_x + 100),
            (1300, 1500), (-30, 0))

    # выбраться из реки обратно к деревне
    ramp("Ramp_River", "Tunnel", (-HALF + 100, -1200, RIVER_Z),
         (-HALF + 100, -200, TUNNEL_Z), 200)

    for i, x in enumerate((-1100, 0, 1100), 1):
        light = actors.spawn_actor_from_class(
            unreal.PointLight, unreal.Vector(x, 0, top - 60))
        register(light, "Tunnel_Light_%d" % i, "Tunnel")

    # Шорткат: решётка на дальнем выходе. Коллизия выключена до этапа 3,
    # чтобы маршрут можно было пройти пешком.
    box("Shortcut_Gate", "Shortcut", (HALF - 300, HALF), (310, 330),
        (TUNNEL_Z, TUNNEL_Z + 300), solid=False)


def build_cliff():
    y = (CLIFF_Y - 125, CLIFF_Y + 125)
    ramp("Cliff_Up", "Cliff", (-HALF - 1500, CLIFF_Y, 0), (-HALF, CLIFF_Y, CLIFF_Z), 250)
    box("Cliff_Ledge", "Cliff", (-HALF, HALF), y, (CLIFF_Z - 50, CLIFF_Z))
    ramp("Cliff_Down", "Cliff", (HALF, CLIFF_Y, CLIFF_Z), (HALF + 1500, CLIFF_Y, 0), 250)
    box("Cliff_Overlook", "Cliff", (-150, 150), (y[1], -450), (CLIFF_Z - 50, CLIFF_Z))
    box("Drop_Cargo", "Cliff", (-75, 75), (-75, 75), (525, 675))


def build_markers():
    marker("NPC_Marta", -3800, 400, 0)
    marker("NPC_Varga", 600, 0, 0)
    marker("NPC_Deserter", -1850, -100, TUNNEL_Z)
    marker("Enemy_Guard_1", 300, -200, 0)
    marker("Enemy_Guard_2", 300, 200, 0)
    marker("Enemy_Creature", 600, 0, TUNNEL_Z, height=250)
    box("Cart", "Markers", (-2700, -2450), (-100, 100), (0, 150), solid=False)
    box("Checkpoint_Barrier", "Markers", (800, 830), (-300, 300), (0, 200), solid=False)

    for label, x, y, z in (
            ("Patrol_Guard1_A", -600, -200, 0), ("Patrol_Guard1_B", 700, -200, 0),
            ("Patrol_Guard2_A", 700, 200, 0), ("Patrol_Guard2_B", -600, 200, 0),
            ("Patrol_Creature_A", -900, 0, TUNNEL_Z),
            ("Patrol_Creature_B", 1500, 0, TUNNEL_Z)):
        point(label, x, y, z)


def place_player_start():
    starts = [a for a in actors.get_all_level_actors()
              if isinstance(a, unreal.PlayerStart)]
    location = unreal.Vector(-3500, 0, 100)
    if starts:
        starts[0].set_actor_location_and_rotation(location, unreal.Rotator(), False, False)
    else:
        actors.spawn_actor_from_class(unreal.PlayerStart, location)


open_map()
with unreal.ScopedEditorTransaction("Build greybox"):
    clear_old()
    build_main()
    build_tunnel()
    build_cliff()
    build_markers()
    place_player_start()
levels.save_current_level()
unreal.log("Greybox построен и сохранён: " + MAP_PATH)
