"""Greybox для The Tollkeeper's Bridge.

Запуск: Tools -> Execute Python Script (нужен плагин Python Editor Script Plugin).
Повторный запуск удаляет и строит заново всё с тегом GB_Script, поэтому ручные
правки таких объектов пропадут. Размеры меняй здесь, в см.

Оси: X идёт вдоль моста (деревня -X, берег заставы +X), Z = 0 это настил моста.
"""
import math

import unreal

MAP_PATH = "/Game/Maps/L_TollkeepersBridge"
TEMPLATE = "/Engine/Maps/Templates/Template_Default"  # шаблон Basic
TAG = "GB_Script"

BRIDGE_LEN = 4000
BRIDGE_W = 600
BANK_SIZE = 3000        # глубина берега по X
RIVER_Z = -700          # дно реки
WATER_Z = -250          # поверхность воды
BANK_Z = -750           # низ берегов
BANK_MIN, BANK_MAX = -9500, 1500  # ширина берегов; скала вверх по реке, в -Y

# Скала-каменоломня: круглый массив поперёк реки, далеко от моста
CELL = 100
MINE_H = 300
ROCK_X, ROCK_Y = 0, -5000
ROCK_RX, ROCK_RY = 2800, 1800
FALL_Y = ROCK_Y + ROCK_RY           # лицевая сторона, отсюда падает водопад
LEDGE_Z = 1600                      # уступ, с которого пускают вагонетку

# Ходы внутри скалы на уровне земли: (x0, x1, y0, y1), кратно CELL
ROOMS = {
    "Adit":     (-2800, -1500, -5200, -4800),  # вход со стороны деревни
    "Works":    (-1500, -900, -5200, -4400),   # старая выработка
    "Gallery":  (-900, 1500, -4800, -4400),    # затопленная штольня: прямой путь в логово
    "Grotto":   (-400, 400, -4400, -3600),     # грот за водопадом
    "Window":   (-100, 100, -3600, -3100),     # проём к воде
    "Hall":     (1100, 1900, -5900, -4800),    # верхний зал над логовом
    "Ramp":     (700, 1100, -5500, -4800),     # спуск в логово
    "Crawl_Link": (700, 1100, -5700, -5600),
    "Drift_N":  (-2000, -1700, -4800, -4000),  # обходные штреки
    "Drift_E":  (-1700, -600, -4300, -4000),
    "Drift_S":  (-900, -600, -4400, -4300),
    "Store":    (-700, -200, -5400, -4800),    # склад инструмента
    "Collapse": (1700, 2800, -4800, -4400),    # заваленный выход к наёмникам
    "Secret_A": (1200, 1600, -6200, -5900),    # тайный ход
    "Secret_B": (1600, 2400, -6200, -5900),    # его выход в лес
    # обходной лаз: горлышки в 100 см пропускают героя, но не тварь
    "Crawl_In":    (-1200, -1100, -5600, -5200),
    "Crawl":       (-1200, 600, -5800, -5600),
    "Crawl_Niche": (-500, -100, -6100, -5800),
    "Crawl_Out":   (600, 700, -5700, -5600),
    "Camp":     (-2000, -1600, -5600, -5200),  # стоянка Илко
}
DEPTH = 350                                # насколько логово ниже штолен
CORRIDOR = (700, 1400, -5900, -5500)       # после спуска направо: коридор
ARENA = (1400, 2400, -6100, -5000)         # и зал, где дерутся
MOUTHS = ((-2800, -5000), (2750, -4600), (2300, -6050), (0, -3200))

# тропа на уступ и рельсы от уступа до барьера
# тропа по боку горы на уступ: точки (x, y, z) снизу вверх
PATH_UP = ((-3300, -1900, 0), (-3150, -3100, 550), (-2500, -3850, 1050),
           (-2150, -3300, 1300), (-1690, -2900, LEDGE_Z))
GAP_LEG, GAP = 3, 170   # на этом участке расщелина, которую надо перепрыгнуть
TRAIL = ((-3400, -700), (-4150, -1600), (-4200, -3400), (-3700, -4900), (-2850, -5000))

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
    end = HALF + BANK_SIZE
    box("Bank_Village", "Banks", (-end, -HALF), (BANK_MIN, BANK_MAX), (BANK_Z, 0))
    build_far_bank()
    box("River_Bed", "Banks", (-HALF, HALF), (BANK_MIN, BANK_MAX), (RIVER_Z - 50, RIVER_Z))
    for side, y in (("L", BANK_MIN - 25),):
        box("River_Wall_" + side, "Banks", (-HALF, HALF), (y - 25, y + 25),
            (RIVER_Z - 50, RIVER_Z + 400))


    # площадка за краем берега: деревня стоит в стороне от дороги
    box("Bank_Hamlet", "Banks", (-8600, -HALF - BANK_SIZE), (-2600, 6500), (BANK_Z, 0))


def build_far_bank():
    """Дальний берег с выемкой под арену."""
    end = HALF + BANK_SIZE
    ax0, ax1, ay0, ay1 = ARENA
    for name, x, y, z in (("Bank_Far", (HALF, end), (ay1, BANK_MAX), (BANK_Z, 0)),
                          ("Bank_Far_South", (HALF, end), (BANK_MIN, ay0), (BANK_Z, 0)),
                          ("Bank_Far_East", (ax1, end), (ay0, ay1), (BANK_Z, 0)),
                          ("Bank_Far_Under", (HALF, ax1), (ay0, ay1), (BANK_Z, -DEPTH))):
        box(name, "Banks", x, y, z)


def build_bridge():
    """Старый каменный мост: тонкий настил, узкие опоры, обвалившиеся перила."""
    half_w = BRIDGE_W / 2
    box("Bridge_Deck", "Bridge", (-HALF, HALF), (-half_w, half_w), (-50, 0))
    for i, x in enumerate((-1000, 0, 1000), 1):
        box("Pier_%d" % i, "Bridge", (x - 75, x + 75), (-half_w, half_w), (RIVER_Z, -50))
    for side, y in (("L", (-half_w, -half_w + 30)), ("R", (half_w - 30, half_w))):
        for i, x in enumerate(((-2000, -1200), (-900, 200), (500, 2000)), 1):
            box("Parapet_%s%d" % (side, i), "Bridge", x, y, (0, 90))

    # выбраться из реки обратно к деревне
    x = -HALF + 100
    ramp("Ramp_River", "Banks", (x, 1500, RIVER_Z), (x, 500, 0), 200)
    box("Ramp_River_Top", "Banks", (-HALF, -HALF + 200), (420, 500), (-30, 0))


def water_material():
    path = "/Game/Greybox/M_Water_Greybox"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_Water_Greybox", "/Game/Greybox", unreal.Material,
        unreal.MaterialFactoryNew())
    color = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color.set_editor_property("constant", unreal.LinearColor(0.03, 0.12, 0.1, 1))
    unreal.MaterialEditingLibrary.connect_material_property(
        color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def build_water():
    water = box("River_Water", "Banks", (-HALF, HALF), (ROCK_Y, BANK_MAX),
                (WATER_Z - 5, WATER_Z), solid=False)
    water.static_mesh_component.set_material(0, water_material())


def area_cells(area):
    x0, x1, y0, y1 = area
    return {(x, y) for x in range(x0, x1, CELL) for y in range(y0, y1, CELL)}


def rock_radius(x, y):
    """0 в центре скалы, 1 на её краю."""
    return math.hypot((x - ROCK_X) / ROCK_RX, (y - ROCK_Y) / ROCK_RY)


def room_cells():
    cells = set()
    for x0, x1, y0, y1 in ROOMS.values():
        for x in range(x0, x1, CELL):
            for y in range(y0, y1, CELL):
                cells.add((x, y))
    return cells


def rock_heights():
    """Высота скалы в каждой клетке: ступени от края к вершине."""
    heights = {}
    for x in range(ROCK_X - ROCK_RX, ROCK_X + ROCK_RX, CELL):
        for y in range(ROCK_Y - ROCK_RY, ROCK_Y + ROCK_RY, CELL):
            r = rock_radius(x + CELL / 2, y + CELL / 2)
            if r > 1:
                continue
            bump = ((x // 500) * 7 + (y // 400) * 13) % 3 * 90
            step = 1900 if r < 0.45 else 1450 if r < 0.7 else 1000 if r < 0.88 else 600
            # расщелина, из которой выходит водопад
            if abs(x + CELL / 2) < 400 and y > FALL_Y - 700:
                step, bump = 800, 0
            heights[(x, y)] = step + bump
    add_flank(heights)
    return heights


def add_flank(heights):
    """Бок горы под тропой: под самой тропой ровно, дальше склон сходит на нет."""
    for x in range(-4100, -1100, CELL):
        for y in range(-4600, -1800, CELL):
            cx, cy = x + CELL / 2, y + CELL / 2
            under, slope = [], 0
            for a, b in zip(PATH_UP, PATH_UP[1:]):
                dx, dy = b[0] - a[0], b[1] - a[1]
                t = max(0, min(1, ((cx - a[0]) * dx + (cy - a[1]) * dy) / (dx * dx + dy * dy)))
                d = math.hypot(cx - a[0] - t * dx, cy - a[1] - t * dy)
                z = a[2] + (b[2] - a[2]) * t - 90
                if d < 220:
                    under.append(z)
                elif d < 650:
                    slope = max(slope, z * (1 - (d - 220) / 430))
            height = min(under) if under else slope
            height = int(height // 50) * 50
            if under and (x, y) in heights:
                heights[(x, y)] = max(height, 0)     # тропа врезана в массив
            elif height > max(60, heights.get((x, y), 0)):
                heights[(x, y)] = height


def merge_cells(cells):
    """Склеивает клетки в крупные прямоугольники (x0, x1, y0, y1)."""
    left, rects = set(cells), []
    while left:
        x0, y0 = min(left)
        y1 = y0
        while (x0, y1) in left:
            y1 += CELL
        x1 = x0
        while all((x1, y) in left for y in range(y0, y1, CELL)):
            left -= {(x1, y) for y in range(y0, y1, CELL)}
            x1 += CELL
        rects.append((x0, x1, y0, y1))
    return rects


def segment_distance(x, y, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


def near_line(x, y, points, limit):
    return any(segment_distance(x, y, a, b) < limit for a, b in zip(points, points[1:]))


def build_massif():
    heights, rooms = rock_heights(), room_cells()
    layers = {}
    for cell, height in heights.items():
        bottom = MINE_H if cell in rooms else 0      # над ходами только потолок
        layers.setdefault((bottom, height), set()).add(cell)
    index = 0
    for (bottom, height), cells in sorted(layers.items()):
        for x0, x1, y0, y1 in merge_cells(cells):
            index += 1
            box("Rock_%03d" % index, "Rock", (x0, x1), (y0, y1), (bottom, height))

    # пол ходов над рекой
    over_river = {c for c in set(heights) | rooms if -HALF <= c[0] < HALF}
    lair, hole = area_cells(CORRIDOR) | area_cells(ARENA), area_cells(ROOMS["Ramp"])
    for i, (x0, x1, y0, y1) in enumerate(merge_cells(over_river - lair - hole), 1):
        box("Rock_Base_%02d" % i, "Rock", (x0, x1), (y0, y1), (RIVER_Z, 0))
    for i, (x0, x1, y0, y1) in enumerate(merge_cells({c for c in lair | hole if c[0] < HALF}), 1):
        box("Rock_Deep_%02d" % i, "Rock", (x0, x1), (y0, y1), (RIVER_Z, -DEPTH))
    # перекрытие над логовом там, где сверху ход
    slab = {c for c in lair if c in rooms or c not in heights}
    for i, (x0, x1, y0, y1) in enumerate(merge_cells(slab), 1):
        box("Rock_Slab_%02d" % i, "Rock", (x0, x1), (y0, y1), (-30, 0))


def build_boulders():
    """Глыбы по краю и по склонам, чтобы массив читался как скала."""
    rooms = [(x + CELL / 2, y + CELL / 2) for x, y in room_cells()]
    index = 0
    for ring, (scale, z, count) in enumerate((
            (1.02, 80, 44), (0.9, 620, 32), (0.72, 1200, 24), (0.45, 1800, 16))):
        for i in range(count):
            angle = 2 * math.pi * i / count + ring * 0.13
            x = ROCK_X + math.cos(angle) * ROCK_RX * scale
            y = ROCK_Y + math.sin(angle) * ROCK_RY * scale
            size = 220 + (i * 97 + ring * 53) % 260
            if any(math.hypot(x - mx, y - my) < 600 for mx, my in MOUTHS):
                continue
            if near_line(x, y, PATH_UP, size):
                continue
            # глыбы не должны прорастать сквозь уступ
            if -1900 < x < -900 and -3900 < y < -2300 and z + size * 0.6 > LEDGE_Z - 70:
                continue
            if z - size * 0.8 < MINE_H and any(
                    math.hypot(x - rx, y - ry) < size * 0.8 for rx, ry in rooms):
                continue
            index += 1
            rot = unreal.Rotator(pitch=(i * 23) % 36 - 18, yaw=(i * 67) % 90,
                                 roll=(i * 41) % 30 - 15)
            mesh("Boulder_%03d" % index, "Rock", cube, (x, y, z),
                 (size, size * 0.8, size * 0.7), rot)


def build_quarry():
    # деревянная крепь и портал у входа
    for i, x in enumerate((-2800, -2300, -1800), 1):
        for side, y in (("L", -5170), ("R", -4830)):
            box("Timber_%d%s" % (i, side), "Quarry", (x - 20, x + 20),
                (y - 20, y + 20), (0, MINE_H))
        box("Timber_%dTop" % i, "Quarry", (x - 20, x + 20), (-5200, -4800),
            (MINE_H - 40, MINE_H))

    for side, y in (("L", -5040), ("R", -4960)):
        box("MineRail_" + side, "Quarry", (-3200, -1000), (y - 5, y + 5), (0, 8),
            solid=False)
    for name, x, y in (("Outside", -3150, -4700), ("Works", -1200, -4550),
                       ("Lair", 1780, -4950)):
        box("Minecart_" + name, "Quarry", (x - 75, x + 75), (y - 50, y + 50), (20, 110))

    box("Window_Sill", "Quarry", (-100, 100), (FALL_Y - 40, FALL_Y - 10), (0, 100))

    # тайный ход выступает из скалы: обшиваем его камнем
    for label, y, z in (("Secret_Wall_L", (-6260, -6200), (0, MINE_H)),
                        ("Secret_Wall_R", (-5900, -5840), (0, MINE_H)),
                        ("Secret_Roof", (-6260, -5840), (MINE_H, MINE_H + 90))):
        box(label, "Quarry", (2000, 2400), y, z)

    # выход к наёмникам: портал виден, но завален
    for label, x, y, z in (
            ("Portal_Post_L", (2780, 2840), (-4880, -4800), (0, 380)),
            ("Portal_Post_R", (2780, 2840), (-4400, -4320), (0, 380)),
            ("Portal_Beam", (2780, 2840), (-4900, -4300), (330, 400))):
        box(label, "Quarry", x, y, z)
    for i, (x, y, size, height) in enumerate((
            (2720, -4600, 420, 300), (2930, -4500, 220, 190),
            (2960, -4720, 160, 120), (3120, -4580, 110, 70)), 1):
        box("Collapse_Rubble_%d" % i, "Quarry", (x - size / 2, x + size / 2),
            (y - size / 2, y + size / 2), (0, height))

    box("Water_Flooded", "Quarry", ROOMS["Gallery"][:2], ROOMS["Gallery"][2:],
        (10, 15), solid=False).static_mesh_component.set_material(0, water_material())

    for i, (x, y) in enumerate(((-2200, -5000), (-1200, -4700), (0, -4000), (0, -4600), (1500, -5100),
                                (900, -5100), (1400, -6050), (-300, -5850),
                                (-1850, -4400), (-1100, -4150), (-450, -5100)), 1):
        light = actors.spawn_actor_from_class(
            unreal.PointLight, unreal.Vector(x, y, MINE_H - 60))
        register(light, "Quarry_Light_%d" % i, "Quarry")



def dirt_material():
    path = "/Game/Greybox/M_Dirt_Greybox"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_Dirt_Greybox", "/Game/Greybox", unreal.Material, unreal.MaterialFactoryNew())
    color = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color.set_editor_property("constant", unreal.LinearColor(0.07, 0.05, 0.035, 1))
    unreal.MaterialEditingLibrary.connect_material_property(
        color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def wood_material():
    path = "/Game/Greybox/M_Wood_Greybox"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_Wood_Greybox", "/Game/Greybox", unreal.Material, unreal.MaterialFactoryNew())
    color = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color.set_editor_property("constant", unreal.LinearColor(0.16, 0.08, 0.03, 1))
    unreal.MaterialEditingLibrary.connect_material_property(
        color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def wood(label, x, y, z, solid=True):
    actor = box(label, "Quarry", x, y, z, solid=solid)
    actor.static_mesh_component.set_material(0, wood_material())
    return actor


def plank_wall(prefix, x0, x1, y0, y1, floor):
    """Три доски внахлёст вдоль стены и стойки по краям."""
    for i, z in enumerate((25, 105, 185), 1):
        wood("%s_Board%d" % (prefix, i), (x0, x1), (y0, y1), (floor + z, floor + z + 65), solid=False)
    for i, (px, py) in enumerate(((x0, y0), (x1, y1)), 1):
        wood("%s_Stud%d" % (prefix, i), (px - 9, px + 9), (py - 9, py + 9),
             (floor, floor + 270), solid=False)


def build_mine_wood():
    """Спуск, крепь и убранство брошенной каменоломни."""
    rooms = set().union(*(area_cells(a) for a in ROOMS.values()))
    # обшивка стен досками: участками по три метра, через один
    index = 0
    for name in ("Adit", "Works", "Drift_N", "Drift_E", "Store", "Hall", "Corridor", "Arena"):
        lair = name in ("Corridor", "Arena")
        x0, x1, y0, y1 = {"Corridor": CORRIDOR, "Arena": ARENA}[name] if lair else ROOMS[name]
        inside = area_cells((x0, x1, y0, y1))
        opened = area_cells(CORRIDOR) | area_cells(ARENA) | area_cells(ROOMS["Ramp"]) if lair else rooms
        floor = -DEPTH if lair else 0
        for x in range(x0, x1, 300):
            for side, y, edge in (("S", y0, y0 - CELL), ("N", y1 - 8, y1)):
                end = min(x + 300, x1)
                if (x // 300) % 2 == 0 and not any((c, edge) in opened for c in range(x, end, CELL)):
                    index += 1
                    plank_wall("Plank_%02d%s" % (index, side), x + 10, end - 10, y, y + 8, floor)
        for y in range(y0, y1, 300):
            for side, x, edge in (("W", x0, x0 - CELL), ("E", x1 - 8, x1)):
                end = min(y + 300, y1)
                if name == "Adit" and side == "W":
                    continue          # здесь вход с улицы
                if (y // 300) % 2 == 0 and not any((edge, c) in opened for c in range(y, end, CELL)):
                    index += 1
                    plank_wall("Plank_%02d%s" % (index, side), x, x + 8, y + 10, end - 10, floor)

    # спуск: пандус из досок и перила вокруг проёма
    rx0, rx1, ry0, ry1 = ROOMS["Ramp"]
    mid = (rx0 + rx1) / 2
    ramp("Lair_Ramp", "Quarry", (mid, ry0, -DEPTH), (mid, ry1, 0), rx1 - rx0, thick=40
         ).static_mesh_component.set_material(0, wood_material())
    for i, y in enumerate(range(ry0, ry1 - 100, 150), 1):
        wood("Rail_Post_%d" % i, (rx1 - 8, rx1 + 8), (y - 8, y + 8), (0, 100))
    wood("Rail_Bar", (rx1 - 5, rx1 + 5), (ry0, ry1 - 150), (85, 100))

    # рамы крепи: (название, где стоит, ось прохода, пол, высота)
    frames = (("DriftA", (-1850, -4500), "y", 0, MINE_H), ("DriftB", (-1400, -4150), "x", 0, MINE_H),
              ("DriftC", (-900, -4150), "x", 0, MINE_H), ("RampTop", (mid, -4820), "y", 0, MINE_H),
              ("HallA", (1250, -4600), "x", 0, MINE_H), ("GalleryA", (-300, -4600), "x", 0, MINE_H),
              ("LairDoor", (1400, -5700), "x", -DEPTH, 320))
    for name, (x, y), axis, floor, height in frames:
        half = 190 if name == "RampTop" or axis == "x" else 140
        posts = ((x - half, y), (x + half, y)) if axis == "y" else ((x, y - half), (x, y + half))
        for i, (px, py) in enumerate(posts, 1):
            wood("Frame_%s_%d" % (name, i), (px - 14, px + 14), (py - 14, py + 14), (floor, floor + height))
        (ax, ay), (bx, by) = posts
        wood("Frame_%s_Top" % name, (ax - 14, bx + 14), (ay - 14, by + 14),
             (floor + height - 35, floor + height), solid=False)

    # склад и штреки: ящики, бочки, стол
    for i, (x, y, size) in enumerate(((-640, -5330, 80), (-550, -5340, 60), (-640, -5240, 55),
                                      (-1950, -4080, 90), (-1850, -4060, 60), (1820, -4880, 75)), 1):
        wood("Crate_%d" % i, (x - size / 2, x + size / 2), (y - size / 2, y + size / 2), (0, size))
    for i, (x, y) in enumerate(((-280, -5320), (-280, -5230), (-1650, -5150), (-700, -4060)), 1):
        mesh("Barrel_%d" % i, "Quarry", cylinder, (x, y, 50), (70, 70, 100)
             ).static_mesh_component.set_material(0, wood_material())
    wood("Table_Top", (-520, -360), (-5380, -5300), (75, 85))
    for i, (x, y) in enumerate(((-510, -5370), (-370, -5370), (-510, -5310), (-370, -5310)), 1):
        wood("Table_Leg_%d" % i, (x - 5, x + 5), (y - 5, y + 5), (0, 75), solid=False)

    # арена: опоры по краям, чтобы середина осталась под бой
    f = -DEPTH
    for i, (x, y) in enumerate(((1550, -6050), (2150, -6050), (1550, -5060), (2150, -5060)), 1):
        wood("Lair_Prop_%d" % i, (x - 18, x + 18), (y - 18, y + 18), (f, f + 320))
    for i, x in enumerate((1550, 2150), 1):
        wood("Lair_PropTop_%d" % i, (x - 18, x + 18), (-6090, -5010), (f + 285, f + 320), solid=False)
    wood("Chest_Dais", (2240, 2390), (-5670, -5430), (f, f + 4), solid=False)
    wood("Lair_Bunk", (1420, 1540), (-6090, -5930), (f, f + 40))
    wood("Lair_Cart_Body", (1700, 1860), (-5090, -5010), (f + 30, f + 90))
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    for i, (x, y) in enumerate(((2330, -5340), (2270, -5290), (2320, -5980), (1430, -5080)), 1):
        mesh("Lair_Sack_%d" % i, "Quarry", sphere, (x, y, f + 30), (80, 70, 70), solid=False)
    for i in range(30):
        x, y = 1480 + (i * 137) % 850, -6040 + (i * 89) % 980
        mesh("Bone_%02d" % i, "Quarry", cube, (x, y, f + 4), (45 + i * 7 % 30, 8, 8),
             unreal.Rotator(pitch=0, yaw=i * 47, roll=0), solid=False)
    for i, (x, y) in enumerate(((900, -5700), (1700, -5300), (1700, -5850), (2250, -5550)), 1):
        light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, f + 250))
        light.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.5, 0.2, 1.0))
        register(light, "Lair_Light_%d" % i, "Quarry")


def build_cliff():
    """Уступ над ущельем, тропа к нему и водопад."""
    for i, (a, b) in enumerate(zip(PATH_UP, PATH_UP[1:]), 1):
        if i == GAP_LEG:
            cut = GAP / math.dist(a[:2], b[:2])
            a = tuple(p + (q - p) * cut for p, q in zip(a, b))
        ramp("Path_Up_%d" % i, "Cliff", a, b, 260, thick=60)
    # уступ сужается к концу и нависает над рекой
    for label, x, y in (("Ledge_Base", (-1750, -1050), (-3700, -3100)),
                        ("Ledge_Mid", (-1700, -1150), (-3100, -2700)),
                        ("Ledge_Tip", (-1600, -1220), (-2700, -2400))):
        box(label, "Cliff", x, y, (LEDGE_Z - 70, LEDGE_Z))
    box("Ledge_Buttress", "Cliff", (-1600, -1200), (-3700, -3200), (RIVER_Z, LEDGE_Z - 70))

    # старая свалка под уступом: сюда годами скидывали пустую породу
    for i, (x, y, size) in enumerate((
            (-1500, -2500, 260), (-1250, -2350, 180), (-1750, -2400, 200),
            (-1400, -2150, 130), (-1600, -2750, 320)), 1):
        rot = unreal.Rotator(pitch=i * 7, yaw=i * 31, roll=i * 5)
        mesh("Spoil_%d" % i, "Cliff", cube, (x, y, WATER_Z + size * 0.2),
             (size, size, size * 0.6), rot)

    water = box("Water_Fall", "Cliff", (-400, 400), (FALL_Y - 10, FALL_Y + 10),
                (WATER_Z, 800), solid=False)
    water.static_mesh_component.set_material(0, water_material())


def build_spur():
    """Выступ, за которым прячется вход в каменоломню."""
    for i, (x, y, z, w, d, h, yaw) in enumerate((
            (-3250, -4300, 250, 650, 420, 520, 12),
            (-3500, -4200, 120, 300, 300, 300, 40),
            (-2950, -4380, 420, 380, 340, 300, -25)), 1):
        rot = unreal.Rotator(pitch=i * 5 - 10, yaw=yaw, roll=i * 4 - 8)
        mesh("Screen_Rock_%d" % i, "Rock", cube, (x, y, z), (w, d, h), rot)


def build_shore():
    """Неровные берега: скалы, отмели и камни вместо ровных стен."""
    index = 0
    for sign in (-1, 1):
        y, step = ROCK_Y + 1500, 0
        while y < BANK_MAX:
            step += 1
            seed = step * 37 + (sign + 1) * 11
            length = 350 + seed % 4 * 130
            mid = y + length / 2
            y += length
            # у деревни оставляем свободным пандус из реки
            if sign < 0 and 250 < mid + length / 2 and mid - length / 2 < 1650:
                continue
            index += 1
            kind = seed % 3
            out = 180 + seed % 5 * 90          # насколько выступает в реку
            x = sign * (HALF - out / 2)
            rot = unreal.Rotator(pitch=seed % 9 - 4, yaw=seed % 31 - 15, roll=seed % 7 - 3)
            if kind == 0 and abs(mid) > 700:   # утёс выше берега
                top = 60 + seed % 4 * 70
            elif kind == 1:                    # отмель у самой воды
                top = WATER_Z + 40
                out += 250
                x = sign * (HALF - out / 2)
            else:                              # уступ посередине стены
                top = -110 - seed % 3 * 30
            mesh("Shore_%02d" % index, "Shore", cube, (x, mid, (RIVER_Z + top) / 2),
                 (out, length * 1.15, top - RIVER_Z), rot)
            # камни в воде и на кромке, чтобы сломать прямую линию
            size = 120 + seed % 5 * 45
            mesh("Shore_Stone_%02d" % index, "Shore", cube,
                 (sign * (HALF - out - size * 0.3), mid + seed % 200 - 100, WATER_Z),
                 (size, size * 0.8, size * 0.6),
                 unreal.Rotator(pitch=seed % 40 - 20, yaw=seed % 90, roll=seed % 30 - 15))


# русло ниже по течению: поворачивает к деревенской стороне
BEND = ((0, 1500), (0, 4500), (-1500, 8500), (-3300, 12500))
END_Y = 12500           # где кончается земля ниже по течению


def half_width(y):
    """От ширины у моста плавно сужается до 9 метров в каждую сторону."""
    return max(900, HALF - (y - BANK_MAX) * 0.45)


def bend_side(x, y):
    """Расстояние до русла и сторона: True значит берег наёмников."""
    distance, a, b = min((segment_distance(x, y, a, b), a, b)
                         for a, b in zip(BEND, BEND[1:]))
    cross = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])
    return distance, cross < 0


# река спускается уступами: на каждой границе всё ниже на STEP_DROP
STEPS = (3000, 5000, 7000, 9000)
STEP_DROP = 220


def drop_at(y):
    return STEP_DROP * sum(y > edge for edge in STEPS)


def build_downstream():
    """Дно, вода, водопады и берега за мостом. Всё уходит вниз по течению."""
    size = 2 * CELL
    columns = range(-9000 // size, 10600 // size)
    material = water_material()

    def is_land(i, y):
        x = (i + 0.5) * size
        wobble = ((i * 7 + int(y // size) * 13) % 4) * 90
        return bend_side(x, y)[0] > half_width(y) + wobble

    def water_box(label, x, y, z):
        water = box(label, "Downstream", x, y, z, solid=False)
        water.static_mesh_component.set_material(0, material)

    edges = (BANK_MAX,) + STEPS + (END_Y,)
    index = 0
    for level, (y0, y1) in enumerate(zip(edges, edges[1:])):
        drop = level * STEP_DROP
        box("Bend_Bed_%d" % level, "Downstream", (-9000, 10600), (y0, y1),
            (RIVER_Z - drop - 50, RIVER_Z - drop))
        water_box("Bend_Water_%d" % level, (-9000, 10600), (y0, y1),
                  (WATER_Z - drop - 5, WATER_Z - drop))
        land = {(i * CELL, j * CELL) for i in columns
                for j in range(y0 // size, y1 // size)
                if is_land(i, (j + 0.5) * size)}
        for x0, x1, cy0, cy1 in merge_cells(land):
            index += 1
            box("Bend_Land_%03d" % index, "Downstream", (x0 * 2, x1 * 2),
                (max(cy0 * 2, y0), cy1 * 2), (RIVER_Z - drop - 50, -drop))
        if y1 in STEPS and any(not is_land(i, y1 - size / 2) for i in columns):
            wet = [i for i in columns if not is_land(i, y1 - size / 2)]
            water_box("Bend_Fall_%d" % (level + 1), (min(wet) * size, (max(wet) + 1) * size),
                      (y1 - 10, y1 + 10), (WATER_Z - drop - STEP_DROP, WATER_Z - drop))


BIG_ROCK = (2800, 3300, 1500)   # центр скалы у моста и высота её вершины
CAMP = (8200, 7000)             # центр лагеря роты


def build_big_rock():
    """Скала из многих глыб: широкое основание, неровная вершина."""
    cx, cy, top = BIG_ROCK
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    bottom, index = -500, 0
    layers = ((950, 0.0, 7), (750, 0.25, 6), (540, 0.5, 5), (340, 0.72, 4), (150, 0.9, 2))
    for level, (radius, height, count) in enumerate(layers):
        z = bottom + (top - bottom) * height
        for i in range(count):
            index += 1
            seed = index * 37
            angle = 2 * math.pi * i / count + level * 0.9
            x = cx + math.cos(angle) * radius * 0.65
            y = cy + math.sin(angle) * radius * 0.5
            size = radius * (0.75 + seed % 5 * 0.09) + 180
            rot = unreal.Rotator(pitch=seed % 36 - 18, yaw=seed % 90, roll=seed % 28 - 14)
            mesh("Big_Rock_%02d" % index, "Company", sphere if index % 4 == 0 else cube,
                 (x, y, z), (size, size * 0.8, size * 0.85), rot)


def build_company_camp():
    cx, cy = CAMP
    base = -drop_at(cy)
    for i, (dx, dy) in enumerate(((-600, -300), (0, 0), (700, -400),
                                  (-300, 500), (400, 700), (1000, 300)), 1):
        mesh("Camp_Tent_%d" % i, "Company", cube, (cx + dx, cy + dy, base),
             (380, 260, 260), unreal.Rotator(pitch=0, yaw=i * 25 % 90, roll=45), solid=False)
    for i, (dx, dy, height) in enumerate(((-200, 200, 1300), (500, 100, 1100),
                                          (800, 900, 1200)), 1):
        mesh("Camp_Smoke_%d" % i, "Company", cylinder, (cx + dx, cy + dy, base + height / 2),
             (130, 130, height), solid=False)


def build_river_forest():
    """Лес идёт прямо вперёд по Y, не повторяя изгиб реки."""
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    index = 0
    for row in range(18):
        for col in range(8):
            x = 1100 + col * 420 + (row % 2) * 210 + (col * 53 + row * 31) % 150
            y = 4900 + row * 220 + (col * 37 + row * 71) % 120
            distance, far_side = bend_side(x, y)
            if not far_side or distance < half_width(y) + 500:
                continue
            index += 1
            ground = -drop_at(y)
            crown = 280 + (index * 47) % 90
            mesh("River_Trunk_%03d" % index, "Downstream", cylinder, (x, y, ground + 130),
                 (60, 60, 260))
            mesh("River_Crown_%03d" % index, "Downstream", sphere, (x, y, ground + 320),
                 (crown, crown, crown), solid=False)


def build_forest():
    """Лес и кусты по дороге к скале. Расстановка всегда одна и та же."""
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    trees = bushes = 0
    heights = rock_heights()
    for sign, y_from, y_to in ((-1, -8800, -900), (1, -9200, -1400)):
        for col in range(8):
            for row in range(30):
                x = sign * (2150 + col * 370 + (row * 137) % 190)
                y = y_from + row * 290 + (col * 211) % 170
                if y > y_to or abs(x) > HALF + BANK_SIZE - 80:
                    continue
                if (rock_radius(x, y) < 1.18
                        or (int(x // CELL) * CELL, int(y // CELL) * CELL) in heights):
                    continue
                if any(math.hypot(x - mx, y - my) < 350 for mx, my in MOUTHS):
                    continue
                if 2400 < x < 3500 and -6600 < y < -5500:   # площадка под отвесным выходом
                    continue
                # тропы и рельсы свободны
                if (near_line(x, y, PATH_UP, 260)
                        or near_line(x, y, TRAIL, 170)):
                    continue
                if (col + row * 3) % 5 < 3:
                    trees += 1
                    width = 50 + (trees * 17) % 45
                    height = 420 + (trees * 73) % 260
                    mesh("Tree_%03d" % trees, "Forest", cylinder, (x, y, height / 2),
                         (width, width, height))
                else:
                    bushes += 1
                    width = 130 + (bushes * 29) % 120
                    mesh("Bush_%03d" % bushes, "Forest", sphere, (x, y, width * 0.25),
                         (width, width, width * 0.7), solid=False)


def build_camp_screen():
    """Густой ельник ниже по реке: с берега телеги лагерь и дымы не видны, только с уступа."""
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    index = 0
    for row, y in enumerate((850, 1050, 1250, 1450)):
        for col in range(40):
            x = 2100 + col * 200 + (row % 2) * 100 + (col * 37 + row * 11) % 60
            if rock_radius(x, y) < 1.1:
                continue
            index += 1
            top = 700 + (index * 67) % 140
            crown = 300 + (index * 43) % 80
            mesh("Screen_Trunk_%03d" % index, "Downstream", cylinder, (x, y, 150),
                 (70, 70, 300))
            mesh("Screen_Crown_%03d" % index, "Downstream", sphere, (x, y, (top + 120) / 2),
                 (crown, crown, top - 120), solid=False)
    # сквозь чащу не пройти: невидимая стена за вторым рядом
    wall = box("Screen_Wall", "Downstream", (2000, 9400), (1540, 1580), (0, 400))
    wall.set_actor_hidden_in_game(True)
    wall.set_is_temporarily_hidden_in_editor(True)


def build_markers():
    # герой приходит с телегой со стороны заставы (+X), деревня за мостом
    marker("NPC_Varga", 2150, 150, 0)
    marker("Enemy_Guard_1", 4260, 220, 0, height=130)   # сидят у костра
    marker("Enemy_Guard_2", 4430, 310, 0, height=130)
    box("Cart", "Markers", (2025, 2275), (-550, -350), (0, 150), solid=False)
    box("Checkpoint_Barrier", "Markers", (2020, 2050), (-300, 300), (0, 200), solid=False)

    # точки взаимодействия квеста: (имя, x, y, пол, размеры)
    for label, x, y, z, size in (
            ("Note_1_Ledge", -1400, -2900, LEDGE_Z, (40, 30, 10)),   # записки рудокопов
            ("Use_GuardCampfire", 2600, -900, 0, (80, 80, 30))):      # разведка
        box(label, "Markers", (x - size[0] / 2, x + size[0] / 2),
            (y - size[1] / 2, y + size[1] / 2), (z, z + size[2]), solid=False)

    for label, x, y, z in (
            ("Patrol_Guard1_A", 2100, -200, 0), ("Patrol_Guard1_B", 2900, -200, 0),
            ("Patrol_Guard2_A", 2900, 300, 0), ("Patrol_Guard2_B", 2100, 300, 0),
            ("Patrol_Creature_A", -600, -4600, 0),
            ("Patrol_Creature_B", 1300, -5200, 0)):
        point(label, x, y, z)


def build_trail():
    """След пропавшего селянина: от деревни к каменоломне и внутрь."""
    for label, x, y, z, size in (
            ("Trail_1_Hat", -3400, -700, 0, (40, 40, 15)),
            ("Trail_2_Shoe", -4150, -1600, 0, (30, 15, 15)),
            ("Trail_3_Cloth", -4200, -3400, 0, (50, 10, 40)),
            ("Trail_4_Lantern", -3700, -4900, 0, (25, 25, 35)),
            ("Trail_5_Body", 500, -4600, 0, (180, 60, 30))):
        box(label, "Trail", (x - size[0] / 2, x + size[0] / 2),
            (y - size[1] / 2, y + size[1] / 2), (z, z + size[2]), solid=False)


def build_traces():
    """Чем кончилась вылазка Илко: кровь от тайника до выхода и брошенная сумка."""
    blood = unreal.load_asset("/Game/Greybox/M_Creature")
    drops = ((900, -4720), (500, -4640), (100, -4580), (-300, -4620), (-650, -4650),
             (-950, -4740), (-1100, -4840), (-1350, -4950), (-1800, -5000), (-2350, -5060))
    for i, (x, y) in enumerate(drops, 1):
        size = 25 + (i * 17) % 30
        drop = box("Blood_%02d" % i, "Trail", (x - size, x + size), (y - size * 0.6, y + size * 0.6),
                   (0, 2), solid=False)
        if blood:
            drop.static_mesh_component.set_material(0, blood)
    box("Ilko_Bag", "Trail", (-1215, -1145), (-4905, -4855), (0, 40), solid=False)


def build_plugs():
    """Боковой лаз убран: его устья заложены породой, чтобы не перенумеровывать скалу."""
    for label, x, y in (("Plug_CrawlIn", (-1200, -1100), (-5320, -5200)),
                        ("Plug_CrawlOut", (600, 700), (-5700, -5600))):
        box(label, "Quarry", x, y, (0, 450))


def build_patrol():
    """След от норы на юг и место, где тварь настигла патруль Варги."""
    blood = unreal.load_asset("/Game/Greybox/M_Creature")
    wood = unreal.load_asset("/Game/Greybox/M_Wood_Greybox")
    iron = unreal.load_asset("/Game/Greybox/MI_Hero_Metal")

    def part(label, asset, center, size, material, pitch=0, yaw=0, roll=0):
        actor = mesh(label, "Trail", asset, center, size,
                     unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll), solid=False)
        if material:
            actor.static_mesh_component.set_material(0, material)
        return actor

    # борозда: тело волокли, поэтому две полосы и капли между ними
    path = ((2640, -6160), (2720, -6550), (2800, -6950), (2830, -7350),
            (2870, -7750), (2950, -8100), (3080, -8380))
    n = 0
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
        length = math.hypot(x1 - x0, y1 - y0)
        steps = int(length // 130)
        for i in range(steps):
            n += 1
            t = (i + 0.5) / steps
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            side = 22 if n % 2 else -22
            part("Massacre_Drag_%02d" % n, cube, (x - side * 0.3, y + (n % 3 - 1) * 9, 1),
                 (100 - (n * 13) % 35, 16, 2), blood, yaw=yaw + (n % 5 - 2) * 4)
            part("Massacre_Drop_%02d" % n, cylinder, (x + side, y + 30, 1),
                 (18 + (n * 17) % 22, 18 + (n * 7) % 20, 2), blood)

    for i, (x, y, size) in enumerate(((3090, -8500, 190), (3290, -8330, 150),
                                      (3200, -8440, 90)), 1):
        part("Massacre_Pool_%d" % i, cylinder, (x, y, 2), (size, size * 0.75, 2), blood, yaw=i * 50)

    for i, (skin, x, y, yaw, roll) in enumerate(((3, 3060, -8520, 35, 90),
                                                (2, 3330, -8300, 200, -90)), 1):
        asset = unreal.load_asset("/Game/Knight2/Mesh/Full/SK_Knight2_skin_%d" % skin)
        if not asset:   # пак из Fab не лежит в репозитории
            part("Massacre_Body_%d" % i, cylinder, (x, y, 30), (60, 60, 170), None, roll=roll, yaw=yaw)
            continue
        body = actors.spawn_actor_from_class(
            unreal.SkeletalMeshActor, unreal.Vector(x, y, 18),
            unreal.Rotator(pitch=0, yaw=yaw, roll=roll))
        body.skeletal_mesh_component.set_skinned_asset_and_update(asset)
        register(body, "Massacre_Body_%d" % i, "Trail")
        if skin == 2:   # тело этого набора без одежды: надеваем части
            for name in ("hauberk_short", "belt_1", "strap_1"):
                extra = actors.spawn_actor_from_class(
                    unreal.SkeletalMeshActor, unreal.Vector(x, y, 18),
                    unreal.Rotator(pitch=0, yaw=yaw, roll=roll))
                extra.skeletal_mesh_component.set_skinned_asset_and_update(
                    unreal.load_asset("/Game/Knight2/Mesh/Parts/SK_%s" % name))
                register(extra, "Massacre_Body_%d_%s" % (i, name), "Trail")

    # мечи и щит лежат там, где выпали из рук
    for i, (x, y, yaw) in enumerate(((2990, -8350, 25), (3400, -8450, 110)), 1):
        turn = math.radians(yaw)
        part("Massacre_Blade_%d" % i, cube, (x, y, 4), (90, 7, 3), iron, yaw=yaw)
        hx, hy = x - 55 * math.cos(turn), y - 55 * math.sin(turn)
        part("Massacre_Grip_%d" % i, cube, (hx, hy, 5), (26, 6, 5), wood, yaw=yaw)
        gx, gy = x - 43 * math.cos(turn), y - 43 * math.sin(turn)
        part("Massacre_Guard_%d" % i, cube, (gx, gy, 5), (6, 30, 6), iron, yaw=yaw)
    shield = unreal.load_asset("/Game/Knight2/Mesh/Weapon_shield/SM_shield")
    if shield:
        actor = actors.spawn_actor_from_object(shield, unreal.Vector(3150, -8240, 8),
                                               unreal.Rotator(pitch=0, yaw=60, roll=90))
        register(actor, "Massacre_Shield", "Trail")
    # опрокинутый фонарь ещё тлеет: его видно с тропы
    part("Massacre_Lantern", cylinder, (3220, -8580, 12), (22, 22, 34), wood, roll=90, yaw=20)
    light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(3220, -8540, 60))
    light.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.4, 0.12, 1.0))
    light.point_light_component.set_intensity(8.0)
    light.point_light_component.set_attenuation_radius(700.0)
    register(light, "Massacre_Light", "Trail")


def build_post():
    """Застава на своём берегу: меловая доска у моста."""
    # меловая доска у въезда на мост
    for i, x in enumerate((2060, 2240), 1):
        box("Board_Leg_%d" % i, "Post", (x - 8, x + 8), (412, 428), (0, 90), solid=False)
    box("Board_Chalk", "Post", (2040, 2260), (410, 430), (90, 230))


def build_campfire():
    """Костёр заставы: сюда садятся стражники, отсюда слышен их разговор."""
    mesh("Campfire_Ring", "Post", cylinder, (4350, 250, 6), (110, 110, 12), solid=False)
    for i, yaw in enumerate((20, 80, 140), 1):
        mesh("Campfire_Log_%d" % i, "Post", cube, (4350, 250, 20), (80, 14, 14),
             unreal.Rotator(pitch=0, yaw=yaw, roll=0), solid=False)
    light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(4350, 250, 90))
    light.point_light_component.set_light_color(unreal.LinearColor(1.0, 0.45, 0.1, 1.0))
    light.point_light_component.set_intensity(12.0)
    register(light, "Campfire_Light", "Post")


def build_camp_grove():
    """Ельник вокруг костра стражи: подслушивать идут в лес, вход на поляну со стороны дороги."""
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    cx, cy = 4350, 250
    trees = bushes = 0
    for ring, (radius, count) in enumerate(((430, 14), (580, 18), (720, 20))):
        for i in range(count):
            angle = math.radians(i * 360.0 / count + ring * 11 + (i * 37) % 9)
            r = radius + (i * 53 + ring * 29) % 50 - 25
            x, y = cx + r * math.cos(angle), cy + r * math.sin(angle)
            # проход с запада, дорога телеги и ельник лагеря свободны
            if (x < cx and abs(y - cy) < 150) or y < -300 or y > 760 or x > 4960:
                continue
            trees += 1
            width = 40 + (trees * 17) % 30
            height = 340 + (trees * 73) % 200
            mesh("Camp_Grove_Trunk_%02d" % trees, "Forest", cylinder, (x, y, height / 2),
                 (width, width, height))
            mesh("Camp_Grove_Crown_%02d" % trees, "Forest", sphere, (x, y, height + 60),
                 (210 + trees * 13 % 90, 220, 230), solid=False)
    for x, y in ((3830, 20), (3790, 470), (3960, -120), (3930, 620), (3640, 420)):
        bushes += 1
        width = 120 + (bushes * 29) % 90
        mesh("Camp_Grove_Bush_%d" % bushes, "Forest", sphere, (x, y, width * 0.25),
             (width, width, width * 0.7), solid=False)


def build_den():
    """Логово за дверью: здесь тварь лежала под печатью, пока дверь не открыли."""
    wood = unreal.load_asset("/Game/Greybox/M_Wood_Greybox")
    iron = unreal.load_asset("/Game/Greybox/MI_Hero_Metal")
    wax = unreal.load_asset("/Game/Greybox/MI_SealWax")

    # в западной стене зала прорубаем коридор: одну глыбу заменяем на куски вокруг него
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label == "Rock_Base_06" or label.startswith("Plank_23W_"):
            actors.destroy_actor(actor)
    for label, x, y, z in (("Far", (-1300, -200), (-6300, -3400), (-700, 0)),
                           ("North", (-200, 700), (-5650, -3400), (-700, 0)),
                           ("South", (-200, 700), (-6300, -5850), (-700, 0)),
                           ("Floor", (-200, 700), (-5850, -5650), (-700, -350)),
                           ("Roof", (-200, 700), (-5850, -5650), (-80, 0))):
        box("Den_Rock_" + label, "Quarry", x, y, z)

    def part(label, asset, center, size, material, pitch=0, yaw=0, roll=0, solid=False):
        actor = mesh(label, "Quarry", asset, center, size,
                     unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll), solid=solid)
        actor.static_mesh_component.set_material(0, material)
        actor.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        return actor

    for side, y in (("L", -5856), ("R", -5644)):
        part("Den_Post_%s" % side, cube, (706, y, -215), (24, 24, 270), wood)
    part("Den_Lintel", cube, (706, -5750, -66), (24, 240, 28), wood)
    # две створки закрыты; по половине расколотой печати на каждой
    for side, y, sign, roll in (("L", -5800, 1, 35), ("R", -5700, -1, -40)):
        leaf = part("Den_Leaf_%s" % side, cube, (706, y, -216), (14, 98, 266), wood, solid=True)
        leaf.tags = list(leaf.tags) + ["DenLeaf" + side]
        extra = [part("Den_Band_%s%d" % (side, i), cube, (715, y, z), (5, 94, 16), iron)
                 for i, z in enumerate((-300, -140), 1)]
        extra.append(part("Den_Wax_" + side, cylinder, (716, y + sign * 30, -200), (44, 44, 7),
                          wax, pitch=90))
        extra.append(part("Den_Sign_" + side, cube, (721, y + sign * 30, -200), (4, 34, 8),
                          iron, roll=roll))
        for actor in extra:
            actor.attach_to_actor(leaf, "", unreal.AttachmentRule.KEEP_WORLD,
                                  unreal.AttachmentRule.KEEP_WORLD,
                                  unreal.AttachmentRule.KEEP_WORLD, False)
    light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(-100, -5750, -150))
    light.point_light_component.set_light_color(unreal.LinearColor(0.35, 0.5, 0.9, 1.0))
    light.point_light_component.set_intensity(3.0)
    light.point_light_component.set_attenuation_radius(500.0)
    register(light, "Den_Light", "Quarry")


def build_village_well():
    """Деревенский колодец посреди двора: высох сам."""
    x, y = -5900, 2600
    mesh("VillageWell_Ring", "Village", cylinder, (x, y, 45), (220, 220, 90))
    for i, dx in enumerate((-100, 100), 1):
        box("VillageWell_Post_%d" % i, "Village", (x + dx - 8, x + dx + 8), (y - 8, y + 8),
            (0, 250), solid=False)
    box("VillageWell_Roof", "Village", (x - 140, x + 140), (y - 70, y + 70), (250, 270),
        solid=False)


def build_herbalist():
    """Дом травника за рощей: тропа из деревни, склянка на дальней полке."""
    dx, dy = -1280, 6450
    for label, (x0, x1), (y0, y1), z in (
            ("Back", (-3920, -3900), (950, 1350), (0, 260)),
            ("Side_L", (-3900, -3520), (950, 970), (0, 260)),
            ("Side_R", (-3900, -3520), (1330, 1350), (0, 260)),
            ("Front_L", (-3540, -3520), (970, 1090), (0, 260)),
            ("Front_R", (-3540, -3520), (1210, 1330), (0, 260)),
            ("Lintel", (-3540, -3520), (1090, 1210), (210, 260)),
            ("Shelf", (-3900, -3840), (1070, 1230), (110, 120)),
            ("Bed", (-3800, -3620), (970, 1060), (0, 45))):
        box("Herbalist_" + label, "Village", (x0 + dx, x1 + dx), (y0 + dy, y1 + dy), z)


def strip(label, a, b, width, color=None):
    """Полоса дороги по земле из точки a в точку b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    actor = mesh(label, "Village", cube, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 1),
                 (math.hypot(dx, dy) + width / 5, width, 2),
                 unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(dy, dx)), roll=0),
                 solid=False)
    actor.static_mesh_component.set_material(0, color or dirt_material())


def bezier(a, c, b, steps=14):
    """Точки плавной дуги из a в b, тянущейся к c."""
    return [tuple((1 - t) ** 2 * p + 2 * (1 - t) * t * q + t ** 2 * r for p, q, r in zip(a, c, b))
            for t in (i / steps for i in range(steps + 1))]


def road(label, points, width):
    for i, (a, b) in enumerate(zip(points, points[1:]), 1):
        strip("%s_%02d" % (label, i), a, b, width)


def build_village_houses():
    """Деревня в стороне от дороги: развилка, съезд и дома вокруг двора с колодцем."""
    # основная дорога: от моста прямо, в конце уходит вправо
    road("Road_Main", ((-2000, 0), (-5800, 0)), 320)
    road("Road_Bend", bezier((-5800, 0), (-7200, 0), (-7900, -1900)), 320)
    # съезд в деревню: плавно отделяется влево
    road("Road_Turn", bezier((-3900, 0), (-5750, 0), (-5900, 2150)), 240)
    box("Signpost_Post", "Village", (-4020, -3990), (330, 360), (0, 210))
    box("Signpost_Arm", "Village", (-4005, -3991), (350, 470), (170, 205), solid=False)

    # (номер, центр x, центр y, куда смотрит дверь по Y)
    houses = ((1, -5300, 3300, -1), (2, -6100, 3500, -1), (3, -5250, 1900, 1),
              (4, -6550, 1750, 1), (5, -7000, 2150, 1), (6, -7450, 2650, 1))
    for n, x, y, face in houses:
        name = "House_%d" % n
        box(name + "_Walls", "Village", (x - 210, x + 210), (y - 170, y + 170), (0, 260))
        for side, dy in (("L", -200), ("R", 200)):
            ramp("%s_Roof_%s" % (name, side), "Village",
                 (x, y + dy, 250), (x, y, 400), 470, thick=20)
        front = y + face * 170
        box(name + "_Door", "Village", (x - 55, x + 55), (front - 6, front + 6), (0, 210),
            solid=False)
        box(name + "_Window", "Village", (x + 100, x + 170), (front - 5, front + 5), (110, 170),
            solid=False)
    for i, (x0, x1, y) in enumerate(((-5100, -4850, 2900), (-5850, -5550, 3200),
                                     (-5750, -5500, 2000), (-6650, -6350, 2200)), 1):
        box("Fence_%d_Rail" % i, "Village", (x0, x1), (y - 5, y + 5), (70, 85), solid=False)
        for j, px in enumerate((x0, (x0 + x1) // 2, x1), 1):
            box("Fence_%d_Post_%d" % (i, j), "Village", (px - 7, px + 7), (y - 7, y + 7), (0, 95),
                solid=False)
    for i, (x, y) in enumerate(((-5600, 2400), (-6400, 2900)), 1):
        box("Trough_%d" % i, "Village", (x - 90, x + 90), (y - 30, y + 30), (0, 45))
    # деревья между дорогой и деревней: с моста дворы видны не сразу
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    for i, (x, y) in enumerate(((-5000, 800), (-4700, 1400), (-4850, 2100), (-6300, 650),
                                (-6700, 900), (-7300, 1300), (-4500, 650), (-7900, 1900)), 1):
        mesh("Village_Trunk_%d" % i, "Village", cylinder, (x, y, 150), (40, 40, 300))
        mesh("Village_Crown_%d" % i, "Village", sphere, (x, y, 380),
             (260 + i * 13 % 90, 260, 240), solid=False)


PATH_HERB = ((-6050, 2650), (-6650, 3150), (-7000, 4200), (-7200, 5800), (-6800, 7500), (-5900, 8400),
             (-4600, 8300), (-4450, 7600), (-4770, 7600))


def build_grove():
    """Роща между деревней и домом травника, тропа сквозь неё."""
    for i, (a, b) in enumerate(zip(PATH_HERB, PATH_HERB[1:]), 1):
        strip("Path_Herb_%d" % i, a, b, 130)
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    n = 0
    for row, y in enumerate(range(3850, 6400, 300)):
        for col, x in enumerate(range(-8450, -5050, 320)):
            x += (row * 137 + col * 61) % 160 - 80
            jy = y + (row * 53 + col * 97) % 150 - 75
            if near_line(x, jy, PATH_HERB, 250) or math.hypot(x + 5000, jy - 7600) < 800:
                continue
            n += 1
            height = 320 + (n * 37) % 160
            mesh("Grove_Trunk_%d" % n, "Grove", cylinder, (x, jy, height / 2), (45, 45, height))
            mesh("Grove_Crown_%d" % n, "Grove", sphere, (x, jy, height + 90),
                 (260 + n * 13 % 110, 270, 260), solid=False)


def build_forest_bells():
    """Колокольчики на верёвке вдоль опушки: предупредить, что из леса идёт тварь."""
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    y, xs = -1350, list(range(2100, 4901, 350))
    for i, x in enumerate(xs):
        box("Bell_Post_%d" % i, "Post", (x - 6, x + 6), (y - 6, y + 6), (0, 130), solid=False)
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        box("Bell_Rope_%d" % i, "Post", (a, b), (y - 2, y + 2), (120, 123), solid=False)
        mesh("Bell_%d" % i, "Post", sphere, ((a + b) / 2, y, 100), (22, 22, 28), solid=False)


def build_cliff_exit():
    """Ход Илко со стороны наёмников: дыра высоко в стене, снаружи не залезть."""
    for label, y, z in (("Low", (-6260, -5840), (0, 480)),
                        ("Left", (-6260, -6110), (480, 620)),
                        ("Right", (-5990, -5840), (480, 620)),
                        ("Top", (-6260, -5840), (620, 760))):
        box("CliffExit_" + label, "Quarry", (2400, 2460), y, z)
    box("CliffExit_Dark", "Quarry", (2340, 2360), (-6110, -5990), (480, 620))
    box("Rope_Torn", "Quarry", (2462, 2470), (-6056, -6044), (330, 490), solid=False)
    box("Rope_Fallen", "Quarry", (2520, 2680), (-6080, -6060), (0, 8), solid=False)
    box("Rope_Coil", "Quarry", (2500, 2560), (-6090, -6030), (0, 16), solid=False)
    box("Chest_Box", "Quarry", (2280, 2350), (-5600, -5500), (-DEPTH, 60 - DEPTH))  # сундук
    box("Chest_Lid", "Quarry", (2275, 2355), (-5605, -5495), (60 - DEPTH, 75 - DEPTH))
    sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
    mesh("Merc_Helmet", "Quarry", sphere, (2600, -5960, 10), (45, 45, 35), solid=False)
    for i, y in enumerate((-6180, -6140, -5940), 1):
        box("Claw_Mark_%d" % i, "Quarry", (2460, 2464), (y, y + 10), (140, 420), solid=False)


def place_player_start():
    starts = [a for a in actors.get_all_level_actors()
              if isinstance(a, unreal.PlayerStart)]
    location = unreal.Vector(3300, -150, 100)
    rotation = unreal.Rotator(pitch=0, yaw=180, roll=0)   # лицом к мосту и деревне
    if starts:
        starts[0].set_actor_location_and_rotation(location, rotation, False, False)
    else:
        actors.spawn_actor_from_class(unreal.PlayerStart, location, rotation)


open_map()
with unreal.ScopedEditorTransaction("Build greybox"):
    clear_old()
    build_main()
    build_bridge()
    build_massif()
    build_boulders()
    build_quarry()
    build_mine_wood()
    build_water()
    build_cliff()
    build_spur()
    build_shore()
    build_downstream()
    build_big_rock()
    build_company_camp()
    build_camp_screen()
    build_river_forest()
    build_forest()
    build_markers()
    build_post()
    build_campfire()
    build_camp_grove()
    # build_village_well()  # removed: the only well is the guards' one
    build_herbalist()
    build_village_houses()
    build_grove()
    build_forest_bells()
    build_cliff_exit()
    build_den()
    build_plugs()
    build_patrol()
    build_trail()
    build_traces()
    place_player_start()
levels.save_current_level()
unreal.log("Greybox построен и сохранён: " + MAP_PATH)
