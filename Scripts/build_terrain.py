"""Цельный рельеф вместо кубов: гора, берега с рекой, тропа на уступ, водопад.

Выполняется из dress_level.py (пользуется его Builder и помощниками). Кубы greybox остаются:
они держат коллизию и служат стенами внутри шахты, а снаружи их накрывают сгенерированные сетки.
У самих сеток коллизии нет.
"""
import array

OBJ_DIR = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Terrain")
WATER_TOP = -250.0


def smooth(a, c, x):
    t = max(0.0, min(1.0, (x - a) / float(c - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- шум
def _hash(i, j, k):
    n = (i * 374761393 + j * 668265263 + k * 1274126177) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1103515245) & 0xffffffff
    return ((n >> 8) & 0xffff) / 65535.0


def noise3(x, y, z):
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - i, y - j, z - k
    fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    a = _hash(i, j, k) * (1 - fx) + _hash(i + 1, j, k) * fx
    c = _hash(i, j + 1, k) * (1 - fx) + _hash(i + 1, j + 1, k) * fx
    d = _hash(i, j, k + 1) * (1 - fx) + _hash(i + 1, j, k + 1) * fx
    e = _hash(i, j + 1, k + 1) * (1 - fx) + _hash(i + 1, j + 1, k + 1) * fx
    return (a * (1 - fy) + c * fy) * (1 - fz) + (d * (1 - fy) + e * fy) * fz


# ---------------------------------------------------------------- сетка в ассет
def make_mesh(name, verts, faces, uvs, material, nanite=True):
    """Пишет OBJ с гладкими нормалями и импортирует как StaticMesh."""
    normals = [[0.0, 0.0, 0.0] for _ in verts]
    for f in faces:
        a, c, d = verts[f[0]], verts[f[1]], verts[f[2]]
        ux, uy, uz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
        vx, vy, vz = d[0] - a[0], d[1] - a[1], d[2] - a[2]
        n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        for v in f:
            normals[v][0] += n[0]
            normals[v][1] += n[1]
            normals[v][2] += n[2]
    if not os.path.isdir(OBJ_DIR):
        os.makedirs(OBJ_DIR)
    path = os.path.join(OBJ_DIR, name + ".obj")
    with open(path, "w") as out:
        # OBJ у импортёра правый, с осью Y вверх по V: зеркалим Y и переворачиваем V
        for v in verts:
            out.write("v %.2f %.2f %.2f\n" % (v[0], -v[1], v[2]))
        for uv in uvs:
            out.write("vt %.5f %.5f\n" % (uv[0], 1 - uv[1]))
        for n in normals:
            size = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
            out.write("vn %.4f %.4f %.4f\n" % (n[0] / size, -n[1] / size, n[2] / size))
        for f in faces:
            out.write("f " + " ".join("%d/%d/%d" % (v + 1, v + 1, v + 1) for v in reversed(f)) + "\n")     # после зеркала Y обход обратный
    task = unreal.AssetImportTask()
    for key, value in (("filename", path), ("destination_path", "/Game/Greybox/Terrain"),
                       ("destination_name", name), ("automated", True), ("replace_existing", True),
                       ("save", False)):
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.load_asset("/Game/Greybox/Terrain/" + name)
    settings = mesh.get_editor_property("nanite_settings")
    settings.set_editor_property("enabled", nanite)
    unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_nanite_settings(mesh, settings, True)
    mesh.set_material(0, material)
    eal.save_loaded_asset(mesh)
    return mesh


def place(b, folder, mesh, shadow=True):
    b.n += 1
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator())
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name("NoCollision")
    if not shadow:
        comp.set_editor_property("cast_shadow", False)
    actor.set_actor_label("D_%s_%04d" % (folder, b.n))
    actor.set_folder_path(FOLDER + folder)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    return actor


def walkable(mesh, actor):
    """Коллизия по самим треугольникам: герой ходит ровно по тому, что видит."""
    body = mesh.get_editor_property("body_setup")
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(mesh)
    comp = actor.static_mesh_component
    comp.set_static_mesh(None)
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name("BlockAll")


# ---------------------------------------------------------------- гора
def ramp_lines():
    """Верх каждого марша тропы: (начало, конец) по настоящим кубам уровня."""
    out = []
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label().startswith("Path_Up"):
            p, s = actor.get_actor_location(), actor.get_actor_scale3d()
            f, u = actor.get_actor_forward_vector(), actor.get_actor_up_vector()
            half, lift = s.x * 50, s.z * 50
            a = (p.x - f.x * half + u.x * lift, p.y - f.y * half + u.y * lift, p.z - f.z * half + u.z * lift)
            c = (p.x + f.x * half + u.x * lift, p.y + f.y * half + u.y * lift, p.z + f.z * half + u.z * lift)
            if a[2] > c[2]:
                a, c = c, a
            out.append((actor.get_actor_label(), a, c))
    return [(a, c) for _, a, c in sorted(out)]


def on_line(a, c, x, y):
    """Ближайшая точка марша в плане: (расстояние, высота)."""
    dx, dy = c[0] - a[0], c[1] - a[1]
    t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - a[0] - dx * t, y - a[1] - dy * t), a[2] + (c[2] - a[2]) * t


# куда скала не заходит (x0, x1, y0, y1, z0, z1): входы, водопад, тайный выход с верёвкой, уступ
CUTS = ((-3600, -2450, -5290, -4710, -100, 400), (2460, 3300, -4880, -4320, -100, 400),
        (-385, 385, -3420, -3000, -300, 790), (2300, 2720, -6120, -5980, 470, 640),
        (2420, 2720, -6110, -5990, -20, 480), (-3650, -2900, -5600, -4500, -100, 260),
        (-1760, -1040, -3560, -2380, 1590, 1960))


# порода в сквозную щель рядом со входом в шахту (только в видимую сетку)
FILL = [(-2760, -2150, -6420, -5960, -100, 620)]


def mountain_boxes():
    boxes = []
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if not label.startswith(("Rock_", "D_Cliffs", "Ledge_Buttress", "CliffExit_", "Secret_", "Screen_Rock",
                                 "Big_Rock")):
            continue
        if label == "CliffExit_Dark":
            continue
        o, e = actor.get_actor_bounds(False)
        boxes.append((o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z, actor))
    return boxes


def rock_shell(boxes, x0, x1, y0, y1, ramps, step=55.0, base=-520.0, rough=1.0, tunnels=False):
    """Поверхность чуть снаружи объединения кубов: расстояние до них плюс шум, затем surface nets."""
    mine = [c for c in boxes if c[0] < x1 and c[1] > x0 and c[2] < y1 and c[3] > y0]
    if not mine:
        return [], []
    pad = 750 if rough > 1 else 380     # рваные скалы разрастаются шире: сетка не должна их обрезать
    x0, x1 = max(x0, min(c[0] for c in mine) - pad), min(x1, max(c[1] for c in mine) + pad)
    y0, y1 = max(y0, min(c[2] for c in mine) - pad), min(y1, max(c[3] for c in mine) + pad)
    z1 = max(c[5] for c in mine) + pad
    nx, ny, nz = int((x1 - x0) / step) + 2, int((y1 - y0) / step) + 2, int((z1 - base) / step) + 2

    # высота сплошного столба: всё под крышей считается камнем, внутри шахты сетки нет
    height = [-1e9] * (nx * ny)

    def raise_to(i, j, top):
        if 0 <= i < nx and 0 <= j < ny and top > height[j * nx + i]:
            height[j * nx + i] = top

    for c in mine:
        for i in range(int(math.ceil((c[0] - x0) / step)), int(math.floor((c[1] - x0) / step)) + 1):
            for j in range(int(math.ceil((c[2] - y0) / step)), int(math.floor((c[3] - y0) / step)) + 1):
                raise_to(i, j, c[5])
    for a, c in ramps:          # подпорка под тропой
        for i in range(nx):
            for j in range(ny):
                d, z = on_line(a, c, x0 + i * step, y0 + j * step)
                if d < 120:
                    raise_to(i, j, z - 90)

    slab = nx * ny
    far = 1e6
    dist = array.array("f", [far]) * (slab * nz)
    for k in range(nz):
        z = base + k * step
        for c in range(slab):
            if height[c] >= z:
                dist[k * slab + c] = 0.0
    offsets = []
    for dk in (-1, 0):
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                if (dk, dj, di) < (0, 0, 0):
                    offsets.append((di, dj, dk, step * math.sqrt(di * di + dj * dj + dk * dk)))
    for sign in (1, -1):        # два прохода chamfer
        ks = range(nz) if sign > 0 else range(nz - 1, -1, -1)
        for k in ks:
            for j in (range(ny) if sign > 0 else range(ny - 1, -1, -1)):
                row = k * slab + j * nx
                for i in (range(nx) if sign > 0 else range(nx - 1, -1, -1)):
                    n = row + i
                    best = dist[n]
                    if best == 0.0:
                        continue
                    for di, dj, dk, w in offsets:
                        a, c, d = i + di * sign, j + dj * sign, k + dk * sign
                        if 0 <= a < nx and 0 <= c < ny and 0 <= d < nz:
                            v = dist[d * slab + c * nx + a] + w
                            if v < best:
                                best = v
                    dist[n] = best

    # поле: <0 - камень. Толщина нароста рваная: пласты по высоте и вертикальные трещины
    field = array.array("f", [1.0]) * (slab * nz)
    for n in range(slab * nz):
        d = dist[n]
        if d > 520:
            field[n] = d
            continue
        k, c = divmod(n, slab)
        j, i = divmod(c, nx)
        x, y, z = x0 + i * step, y0 + j * step, base + k * step
        column = 1.0 - abs(noise3(x / 210.0, y / 210.0, z / 900.0) * 2 - 1)
        layer = noise3(x / 700.0, y / 700.0, z / 130.0)
        chunk = noise3(x / 120.0, y / 120.0, z / 120.0)
        thick = 42 + rough * (column * column * 85 + layer * 55 + chunk * 30 - 25)
        if rough > 1:           # одиночные скалы без ступенчатых ярусов: крупные бугры и впадины
            thick += (noise3(x / 430.0, y / 430.0, z / 340.0) ** 2) * 300
        thick = max(40.0, thick)
        if rough <= 1 and -60 < z < 560:    # там, где герой касается скалы, камень не выпирает за куб-коллизию
            thick = min(thick, 12.0 + 62.0 * noise3(x / 170.0, y / 170.0, z / 120.0) + max(0.0, z - 200) * 0.7)
        value = d - thick
        for bx0, bx1, by0, by1, bz0, bz1 in CUTS:
            jag = (chunk - 0.5) * 50
            if bx0 < -2900:             # у входа в шахту - рваный свод, а не прямоугольная ниша
                jag += (noise3(x / 210.0, y / 210.0, z / 160.0) - 0.5) * 110
            inside = min(x - bx0 + jag, bx1 - x - jag, y - by0 + jag, by1 - y - jag, z - bz0, bz1 - z + jag)
            if inside > 0:
                value = max(value, inside)
        for a, e in ramps:      # коридор над тропой
            d2, surf = on_line(a, e, x, y)
            inside = min(165 - d2, z - (surf - 45), surf + 300 - z)
            if inside > 0:
                value = max(value, inside)
        field[n] = value

    verts, index, faces = [], {}, []
    corners = [(di, dj, dk) for dk in (0, 1) for dj in (0, 1) for di in (0, 1)]
    edges = [(a, c) for a in range(8) for c in range(a + 1, 8)
             if sum(abs(corners[a][t] - corners[c][t]) for t in range(3)) == 1]
    off = [dk * slab + dj * nx + di for di, dj, dk in corners]

    def vertex(i, j, k):
        key = (k * slab) + j * nx + i
        if key in index:
            return index[key]
        values = [field[key + o] for o in off]
        sx = sy = sz = 0.0
        count = 0
        for a, c in edges:
            va, vc = values[a], values[c]
            if (va < 0) != (vc < 0):
                t = va / (va - vc)
                sx += corners[a][0] + (corners[c][0] - corners[a][0]) * t
                sy += corners[a][1] + (corners[c][1] - corners[a][1]) * t
                sz += corners[a][2] + (corners[c][2] - corners[a][2]) * t
                count += 1
        index[key] = len(verts)
        verts.append((x0 + (i + sx / count) * step, y0 + (j + sy / count) * step, base + (k + sz / count) * step))
        return index[key]

    for k in range(1, nz - 1):
        for j in range(1, ny - 1):
            for i in range(1, nx - 1):
                n = k * slab + j * nx + i
                inside = field[n] < 0
                for axis, stride in enumerate((1, nx, slab)):
                    if (i, j, k)[axis] + 1 >= (nx, ny, nz)[axis] - 1:
                        continue
                    if inside == (field[n + stride] < 0):
                        continue
                    u, v = ((1, 2), (2, 0), (0, 1))[axis]
                    quad = []
                    for du, dv in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
                        cell = [i, j, k]
                        cell[u] += du
                        cell[v] += dv
                        quad.append(vertex(*cell))
                    if not inside:
                        quad.reverse()
                    faces.append((quad[0], quad[1], quad[2]))
                    faces.append((quad[0], quad[2], quad[3]))
    return verts, outside_only(verts, faces, mine) if tunnels else faces


def outside_only(verts, faces, boxes):
    """Убирает грани, попавшие внутрь шахты: в воздух, у которого над головой камень."""
    cells = {}
    for c in boxes:
        for i in range(int(c[0] // 400), int(c[1] // 400) + 1):
            for j in range(int(c[2] // 400), int(c[3] // 400) + 1):
                cells.setdefault((i, j), []).append(c)
    keep = []
    for f in faces:
        x, y, z = [(verts[f[0]][k] + verts[f[1]][k] + verts[f[2]][k]) / 3 for k in range(3)]
        near = [c for c in cells.get((int(x // 400), int(y // 400)), ()) if c[0] <= x <= c[1] and c[2] <= y <= c[3]]
        roofed = any(c[4] > z + 20 for c in near) and not any(c[4] - 20 <= z <= c[5] + 20 for c in near)
        if not roofed:
            keep.append(f)
    return keep


def mountain(b):
    boxes = mountain_boxes()
    ramps = ramp_lines()
    mat = unreal.load_asset("/Game/Greybox/M_Cliff")
    parts = (("SM_Mountain", (-4200, 3200, -7300, -2000), ramps, 55.0),
             ("SM_Upstream", (-4200, 3200, -10300, -6700), [], 75.0),
             ("SM_FarRock", (300, 5700, 900, 5800), [], 70.0))
    for name, (x0, x1, y0, y1), lines, step in parts:
        fill = FILL if name == "SM_Mountain" else []
        verts, faces = rock_shell(boxes + fill, x0, x1, y0, y1, lines, step=step, tunnels=name == "SM_Mountain",
                                  rough=1.9 if name == "SM_FarRock" else 1.0)
        uvs = [(v[0] / 1000.0, v[1] / 1000.0) for v in verts]
        mesh = make_mesh(name, verts, faces, uvs, mat)
        actor = place(b, "Mountain", mesh)
        if name == "SM_FarRock":        # одиночная скала без проходов: коллизия по форме
            walkable(mesh, actor)
            comp = actor.static_mesh_component      # но залезть на неё нельзя: герой соскальзывает
            comp.set_editor_property("can_character_step_up_on", unreal.CanBeCharacterBase.ECB_NO)
            comp.set_walkable_slope_override(unreal.WalkableSlopeOverride(
                walkable_slope_behavior=unreal.WalkableSlopeBehavior.WALKABLE_SLOPE_UNWALKABLE))
        unreal.log("%s: %d треугольников" % (name, len(faces)))
    for c in boxes:     # то, что лежит целиком внутри оболочки, не рисуем
        actor = c[6]
        label = actor.get_actor_label()
        if label.startswith(("D_Cliffs", "Big_Rock")):
            hide(actor)
        # наружные кубы у подъёма и у входа торчали из камня углами; косяки проходов остаются
        elif label.startswith("Rock_") and (c[1] <= -2000 and c[2] > -6000 or c[0] >= 1500 and c[2] >= -4300) and not any(
                c[0] < x1 and c[1] > x0 and c[2] < y1 and c[3] > y0 and c[4] < z1 and c[5] > z0
                for x0, x1, y0, y1, z0, z1 in CUTS):
            hide(actor)


# ---------------------------------------------------------------- река и берега
def course(y):
    """Середина русла и полуширина до верхней кромки берега."""
    if y <= 1500:
        return 0.0, 2000.0
    k = smooth(1500, 2600, y)
    return center_x(y), 2000.0 * (1 - k) + bank_at(y) * k


def fall_of(y):
    return sum(STEP_DROP * smooth(s - 150, s + 650, y) for s in STEPS)


GRASS_CLUMPS = ["/Game/ElderboomVillage/Meshes/SM_Grass_Clumps_rbojr_Var%d_lod1" % n for n in (1, 2, 3)]
FLAT_THINGS = ("Trail_", "Quest_", "Clue_", "Blood_", "Massacre_", "Garden_", "D_Garden", "D_Graves", "D_Fields",
               "Board_", "D_Yard")
QUIET = {}          # клетка 300x300 -> точки, вокруг которых земля ровная
BUSY = {}           # клетка 300x300 -> прямоугольники, где не растёт трава


def survey():
    """Запоминает, где на земле что-то лежит или стоит."""
    QUIET.clear()
    BUSY.clear()
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(("D_Forest", "D_Trees", "D_Terrain", "D_Mountain", "D_Cliffs", "D_Edge", "D_Land")):
            continue
        o, e = actor.get_actor_bounds(False)
        road = label.startswith(("Road_", "Path_", "D_Road_", "D_Trails_"))
        if label.startswith(FLAT_THINGS):
            QUIET.setdefault((int(o.x // 300), int(o.y // 300)), []).append((o.x, o.y))
        if road:        # дороги идут наискось: меряем по их собственной оси
            scale, at = actor.get_actor_scale3d(), actor.get_actor_location()
            yaw = math.radians(actor.get_actor_rotation().yaw)
            rect = (at.x, at.y, math.cos(yaw), math.sin(yaw), scale.x * 50 + 30, scale.y * 50 + 35)
        elif 0 < e.x < 900 and 0 < e.y < 900 and o.z - e.z < 90:
            rect = (o.x, o.y, 1.0, 0.0, e.x + 25, e.y + 25)
        else:
            continue
        reach = math.hypot(rect[4], rect[5])
        for i in range(int((rect[0] - reach) // 300), int((rect[0] + reach) // 300) + 1):
            for j in range(int((rect[1] - reach) // 300), int((rect[1] + reach) // 300) + 1):
                BUSY.setdefault((i, j), []).append(rect)


def clear_spot(x, y):
    for cx, cy, fx, fy, hx, hy in BUSY.get((int(x // 300), int(y // 300)), ()):
        dx, dy = x - cx, y - cy
        if abs(dx * fx + dy * fy) < hx and abs(dy * fx - dx * fy) < hy:
            return False
    return True


def swell(x, y):
    """Пологие кочки на ровной земле вне мостовой и горы."""
    if abs(x) < 2300 or y < -3300:
        return 0.0
    k = smooth(2300, 2800, abs(x)) * smooth(-3300, -2900, y)
    i, j = int(x // 300), int(y // 300)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for px, py in QUIET.get((i + di, j + dj), ()):
                k = min(k, smooth(90, 280, math.hypot(x - px, y - py)))
    return k * (max(0.0, noise3(x / 430.0, y / 430.0, 9.0) - 0.36) * 38
                + max(0.0, noise3(x / 150.0, y / 150.0, 11.0) - 0.5) * 13)


def ground(x, y):
    return base_ground(x, y) + swell(x, y)


def base_ground(x, y):
    """Высота земли ниже настила: дно, пляж, травяной склон, суша."""
    water = WATER_TOP - fall_of(y)
    cx, bank = course(y)
    side = 1 if x > cx else -1
    d = to_river(x, y) if y > 1500 else abs(x)
    wiggle = (noise3(x / 450.0, y / 450.0, 3.0) - 0.5) * 140 * smooth(1500, 2600, y)
    d += wiggle
    land = -1.0 - (fall_of(y) if side > 0 else 0.0)
    edge = bank - 560                                   # урез воды
    if y <= 1500:           # берег у моста: скруглённая бровка и неровный урез
        d = abs(x) + (noise3(y / 260.0, x / 900.0, 7.0) - 0.5) * 130
        land = -1.0
        z = -350 + (land + 350) * smooth(1380, 2080, d) - 260 * smooth(1440, 1000, d)
        return z + (noise3(x / 90.0, y / 90.0, 2.0) - 0.5) * 22 * smooth(2100, 1900, d)
    if d < edge:
        return water + 4 - 200 * smooth(edge, edge - 420, d)
    if d < bank:
        return water + 4 + 80 * (d - edge) / (bank - edge)
    top = max(550.0, 1.55 * (land - water - 84))
    return water + 84 + (land - water - 84) * smooth(0, top, d - bank)


def grid(xs, ys, z_of, keep, uv_of):
    verts, uvs, faces, index = [], [], [], {}

    def vertex(i, j):
        if (i, j) not in index:
            x, y = xs[i], ys[j]
            z = z_of(x, y)
            index[i, j] = len(verts)
            verts.append((x, y, z))
            uvs.append(uv_of(x, y, z))
        return index[i, j]

    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            if keep((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2):
                a, c, d, e = vertex(i, j), vertex(i + 1, j), vertex(i + 1, j + 1), vertex(i, j + 1)
                faces.append((a, c, d))
                faces.append((a, d, e))
    return verts, faces, uvs


def steps_of(a, c, size):
    n = max(1, int(round((c - a) / float(size))))
    return [a + (c - a) * i / n for i in range(n + 1)]


def river(b):
    def joined(*parts):
        out = []
        for a, c, size in parts:
            out += steps_of(a, c, size)[1 if out else 0:]
        return out

    xs = joined((-11500, -5400, 200), (-5400, -2000, 90), (-2000, 2000, 70), (2000, 2450, 90), (2450, 4200, 100),
                (4200, 12800, 200))
    ys = joined((-11500, -6900, 220), (-6900, -3450, 150), (-3450, 12500, 90), (12500, 14200, 200))

    def land(x, y):         # под горой и над логовом земли нет: там пол шахты
        if y > 12500 and abs(x - course(12500)[0]) < 4400:          # дальше берега строит valley()
            return False
        return outdoors(x, y) or not (-2000 < x < 2450 and -6900 < y < -3450)

    def shore_uv(x, y, z):
        water = WATER_TOP - fall_of(y)
        return ((z - water) / 1000.0, to_river(x, y) / 1000.0 if y > 1500 else abs(x) / 1000.0)

    verts, faces, uvs = grid(xs, ys, ground, land, shore_uv)
    banks = make_mesh("SM_Banks", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Terrain"))
    walkable(banks, place(b, "Terrain", banks))

    n = 0
    for side in (-1, 1):            # камни вдоль уреза, наполовину в земле
        y = -3200.0
        while y < 12300:
            n += 1
            y += 170 + rnd(n, 430) * 420
            cx, bank = course(y)
            d = (1600 if y <= 1500 else bank - 560 + 20) + rnd(n, 431) * 130 - 40
            x = cx + side * d
            if y > 1500:            # на изгибе берег дальше, чем по X: ищем настоящее расстояние
                while abs(x - cx) < 6000 and to_river(x, y) < d:
                    x += side * 20
            size = 6 + rnd(n, 432) * (16 if n % 7 == 0 else 8)
            b.prop("Waterline", om("For_Tro_Rock_S_03"), (x, y, ground(x, y) - size), scale=(size, size, size * 0.8),
                   rot=unreal.Rotator(pitch=rnd(n, 433) * 30 - 15, yaw=rnd(n, 434) * 360, roll=rnd(n, 435) * 30 - 15))

    def wet(x, y):
        cx, bank = course(y)
        d = to_river(x, y) if y > 1500 else abs(x)
        return d < (bank - 260 if y > 1500 else 1750)

    verts, faces, uvs = grid(steps_of(-5200, 2400, 60), steps_of(-3450, 12500, 60),
                             lambda x, y: WATER_TOP - fall_of(y), wet, lambda x, y, z: (x / 1000.0, y / 1000.0))
    place(b, "Terrain", make_mesh("SM_River", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Stream"),
                                  nanite=False), shadow=False)


def settle(b):
    """Убирает старые пласты и заглушки берегов, ставит растительность на новую землю."""
    gone = ("D_Shore", "D_Banks", "Bend_Water", "River_Water", "Bend_Land", "Bend_Fall", "Ramp_River")
    stepped = {}
    y0 = 1500.0
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(gone) or label.startswith(("D_Land", "Bend_Bed", "River_Bed")):
            if label.startswith(("D_Shore", "D_Land")) or not label.startswith("D_"):
                hide(actor)         # коллизия под ногами остаётся
                o, e = actor.get_actor_bounds(False)
                if label.startswith(("D_Shore", "D_Land", "Bend_Land")) and o.y - e.y >= y0 - 50:
                    actor.static_mesh_component.set_collision_profile_name("NoCollision")     # ниже моста держит сетка
            else:
                actors.destroy_actor(actor)
            continue
        if label.startswith("Bank_"):
            hide(actor)
            continue
        if not isinstance(actor, unreal.StaticMeshActor) or label.startswith(("D_Terrain", "D_Mountain")):
            continue
        if not (label.startswith("D_") or label.startswith(("Camp_", "River_Crown", "River_Trunk"))):
            continue
        p = actor.get_actor_location()
        if p.y < 1500 or label.startswith(("D_Bridge", "D_Edge")):
            continue
        cx, bank = course(p.y)
        if to_river(p.x, p.y) < bank + 260:
            if label.startswith(("D_Forest", "D_Trunks", "D_Stones", "D_Trees", "D_Banks")):
                actors.destroy_actor(actor)
                continue
        level = 0
        for s in STEPS:
            level += p.y >= s
        if p.x > cx:        # суша за рекой раньше шла ступенями
            actor.add_actor_world_offset(unreal.Vector(0, 0, level * STEP_DROP - fall_of(p.y)), False, False)

    # деревья, росшие на спрятанных кубах скал, иначе висят в воздухе
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label().startswith(("D_Forest_", "D_Bushes_", "D_Trunks_")):
            p = actor.get_actor_location()
            if 0 < p.x < 9000 and p.y > 1500 and p.z > ground(p.x, p.y) + 300:
                actors.destroy_actor(actor)


# ---------------------------------------------------------------- тропа и уступ
def on_deck(x, y, z):
    return z > 1500 and x > -1712 and -3600 < y < -2350


def chains():
    """Марши тропы, сшитые в непрерывные ломаные; разрыв остаётся разрывом."""
    out = []
    for a, c in ramp_lines():
        if out and math.dist(out[-1][-1], a) < 60:
            p, q = out[-1][-2], out[-1][-1]
            # стык - пересечение осей в плане
            d1, d2 = (q[0] - p[0], q[1] - p[1]), (c[0] - a[0], c[1] - a[1])
            det = d1[0] * d2[1] - d1[1] * d2[0]
            joint = tuple((q[k] + a[k]) / 2 for k in range(3))
            if abs(det) > 1e-3:
                t = ((a[0] - p[0]) * d2[1] - (a[1] - p[1]) * d2[0]) / det
                x, y = p[0] + d1[0] * t, p[1] + d1[1] * t
                if math.hypot(x - q[0], y - q[1]) < 300:
                    joint = (x, y, joint[2])
            out[-1][-1] = joint
            out[-1].append(c)
        else:
            out.append([a, c])
    return out


def walk(line, step):
    """Точки ломаной через step: (x, y, z, направление)."""
    points = []
    for a, c in zip(line, line[1:]):
        flat = math.hypot(c[0] - a[0], c[1] - a[1])
        n = max(1, int(flat / step))
        for i in range(n):
            t = i / float(n)
            points.append([a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, a[2] + (c[2] - a[2]) * t])
    points.append(list(line[-1]))
    out = []
    for i, p in enumerate(points):
        q, r = points[max(0, i - 2)], points[min(len(points) - 1, i + 2)]
        size = math.hypot(r[0] - q[0], r[1] - q[1]) or 1.0
        out.append((p[0], p[1], p[2], (r[0] - q[0]) / size, (r[1] - q[1]) / size))
    return out


def slab(verts, faces, uvs, at, fx, fy, half, depth, seed):
    """Каменная ступень поперёк тропы: неровный брусок с плоскими гранями."""
    x, y, z = at
    corners = []
    for k, (side, along, up) in enumerate((s, a, u) for s in (-1, 1) for a in (-1, 1) for u in (0, 1)):
        w = side * half + (rnd(seed, 500 + k) - 0.5) * 24
        f = along * depth + (rnd(seed, 510 + k) - 0.5) * 12
        h = (7 + (rnd(seed, 520 + k) - 0.5) * 6) if up else -14
        corners.append((x - fy * w + fx * f, y + fx * w + fy * f, z + h))
    middle = [sum(c[k] for c in corners) / 8 for k in range(3)]
    for quad in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (1, 3, 7, 5), (0, 4, 6, 2)):
        start = len(verts)
        verts.extend(corners[i] for i in quad)
        uvs.extend(((0, 0), (1, 0), (1, 1), (0, 1)))
        for tri in oriented(verts, [(start, start + 1, start + 2), (start, start + 2, start + 3)], lambda m: middle):
            faces.append(tri)


def trail(b):
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label().startswith(("Path_Up", "Ledge_Base", "Ledge_Mid", "Ledge_Tip")):
            hide(actor)

    verts, faces, uvs = [], [], []
    # поперечный профиль: (вбок, насколько ниже верха)
    profile = ((-150, 120), (-138, 35), (-128, 3), (-70, 0), (0, 0), (70, 0), (128, 3), (138, 35), (150, 120))
    lines = chains()
    others = [[p for p in walk(line, 40)] for line in lines]

    def crosses(number, x, y, z):
        """Не стоит ли это место на соседнем марше."""
        return any(math.hypot(x - p[0], y - p[1]) < 140 and abs(z - p[2]) < 260
                   for k, line in enumerate(others) if k != number for p in line)

    for number, line in enumerate(lines):
        points = [p for p in walk(line, 38) if not on_deck(p[0], p[1], p[2])]
        start, row = len(verts), len(profile)
        for i, (x, y, z, fx, fy) in enumerate(points):
            for k, (side, drop) in enumerate(profile):
                w = side + (noise3(i * 0.31 + number * 7, k * 1.9, 0) - 0.5) * (30 if drop > 20 else 8)
                px, py = x - fy * w, y + fx * w
                pz = z + 2 - drop + (noise3(px / 60.0, py / 60.0, 5.0) - 0.5) * 6
                if on_deck(px, py, pz):
                    pz = 1580.0         # под настилом, а не сквозь него
                verts.append((px, py, pz))
                uvs.append((px / 300.0, py / 300.0))
        for i in range(len(points) - 1):
            for k in range(row - 1):
                p = start + i * row + k
                faces.append((p, p + row, p + row + 1))
                faces.append((p, p + row + 1, p + 1))
        for end, turn in ((0, 1), (len(points) - 1, -1)):      # торцы
            for k in range(1, row - 1):
                p = start + end * row
                tri = (p, p + k, p + k + 1)
                faces.append(tri if turn > 0 else tri[::-1])

        travelled, next_step, next_post, tops = 0.0, 60.0, 0.0, []
        for i, (x, y, z, fx, fy) in enumerate(points):
            if i:
                travelled += math.hypot(x - points[i - 1][0], y - points[i - 1][1])
            yaw = math.degrees(math.atan2(fy, fx))
            if travelled >= next_step:
                next_step += 74
                slab(verts, faces, uvs, (x, y, z), fx, fy, 112 + rnd(i, 401) * 20, 19 + rnd(i, 402) * 5, i)
            if travelled >= next_post or i == len(points) - 1:
                next_post = travelled + 200
                side = outer_side((x - fx * 100, y - fy * 100, z), (x + fx * 100, y + fy * 100, z))
                px, py = x - fy * 126 * side, y + fx * 126 * side
                if not on_deck(px + 20, py, z + 90) and not crosses(number, px, py, z):
                    post(b, px, py, z - 75, 172 + rnd(i, 403) * 10, 13, folder="Trail")
                    tops.append((px, py, z + 90))
        for p, q in zip(tops, tops[1:]):
            if math.dist(p, q) < 420 and not crosses(number, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, p[2] - 90):
                strut(b, p, q, 9, "Trail")
    for number, line in enumerate(lines):
        points = [p for p in walk(line, 90) if not on_deck(p[0], p[1], p[2])]
        for side in (-1, 1):
            for p, q in zip(points, points[1:]):
                ends = [(v[0] - v[4] * 150 * side, v[1] + v[3] * 150 * side, v[2]) for v in (p, q)]
                mx, my, mz = [(ends[0][k] + ends[1][k]) / 2 for k in range(3)]
                if not crosses(number, mx, my, mz) and not on_deck(mx + 40, my, mz + 60):
                    fence(b, "Trail", ends[0], ends[1], mz - 40, mz + 420, 24.0)
    place(b, "Trail", make_mesh("SM_Trail", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_TrailRock")))
    lookout(b)


def outer_side(a, c):
    """С какой стороны марша обрыв: там, где от горы дальше."""
    mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
    dx, dy = c[0] - a[0], c[1] - a[1]
    flat = math.hypot(dx, dy) or 1.0
    left = (mx - dy / flat * 200, my + dx / flat * 200)
    far = math.hypot(left[0] + 500, left[1] + 4200) > math.hypot(mx + 500, my + 4200)
    return 1 if far else -1


def strut(b, p, q, thick, folder):
    """Жердь от точки p до точки q."""
    flat = math.hypot(q[0] - p[0], q[1] - p[1])
    mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2 - thick / 2.0)
    beam(b, "Ind_Min_Beam_Round_Wood_Worn_01", mid, math.hypot(flat, q[2] - p[2]) + 6, thick, thick,
         math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])),
         math.degrees(math.atan2(q[2] - p[2], flat)), folder=folder)


def lookout(b):
    """Дощатый настил на уступе, перила и подкосы вместо каменной плиты."""
    top = 1600.0
    for x0, x1, y0, y1 in ((-1750, -1050, -3560, -3100), (-1700, -1150, -3100, -2700), (-1600, -1220, -2700, -2400)):
        count = int((y1 - y0) / 42)
        for n in range(count):
            y = y0 + (n + 0.5) * (y1 - y0) / count
            beam(b, "Ind_Min_Beam_Square_Wood_Worn_0%d" % (3 + n % 2),
                 ((x0 + x1) / 2 + rnd(n, 404) * 8 - 4, y, top - 10), x1 - x0 + rnd(n, 405) * 24, (y1 - y0) / count - 2,
                 10, rnd(n, 406) * 2 - 1, folder="Trail")
        for x in (x0 + 25, x1 - 25):
            strut(b, (x, y0, top - 22), (x, y1, top - 22), 26, "Trail")
    rails = (((-1685, -2690), (-1590, -2690), (-1590, -2415), (-1230, -2415), (-1230, -2690), (-1165, -2690),
              (-1165, -3090), (-1065, -3090), (-1065, -3450)),
             ((-1735, -3450), (-1735, -3090)))
    fences = rails + (((-1065, -3450), (-1735, -3450)),)
    for (ax, ay), (cx, cy) in [pair for r in fences for pair in zip(r, r[1:])]:
        wall = b.mesh("Trail", CUBE, ((ax + cx) / 2, (ay + cy) / 2, 1850),
                      (math.hypot(cx - ax, cy - ay) + 20, 24, 500), "Dark",
                      unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(cy - ay, cx - ax)), roll=0),
                      solid=True, shadow=False)
        wall.static_mesh_component.set_visibility(False)
    for (ax, ay), (cx, cy) in [pair for r in rails for pair in zip(r, r[1:])]:
        length = math.hypot(cx - ax, cy - ay)
        count = max(1, int(round(length / 190)))
        for n in range(count + 1):
            post(b, ax + (cx - ax) * n / count, ay + (cy - ay) * n / count, top - 4, 105, 12, folder="Trail")
        strut(b, (ax, ay, top + 98), (cx, cy, top + 98), 9, "Trail")
    for x in (-1550, -1270):
        strut(b, (x, -3200, top - 520), (x, -2440, top - 30), 34, "Trail")
        strut(b, (x, -3200, top - 300), (x, -2850, top - 30), 26, "Trail")


# ---------------------------------------------------------------- водопад
def waterfall(b):
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label() in ("Water_Fall", "Window_Sill"):
            hide(actor)

    verts, faces, uvs = [], [], []
    for layer, (out, width, shift) in enumerate(((0, 390.0, 0.0), (34, 300.0, 0.37), (62, 210.0, 0.71))):
        cols, rows = 16, 40
        start = len(verts)
        for j in range(rows + 1):
            t = j / float(rows)
            z = 790 - 1050 * (t * 0.35 + t * t * 0.65)
            for i in range(cols + 1):
                s = i / float(cols) * 2 - 1
                x = s * width * (1 + t * 0.16) + (noise3(j * 0.21, i * 0.4, layer) - 0.5) * 40
                y = -3230 + out + 150 * math.sqrt(t) + (noise3(i * 0.55, j * 0.12, layer + 9) - 0.5) * 70 - s * s * 40
                if j == 0:
                    y -= 190
                verts.append((x, y, z))
                uvs.append((i / float(cols), t + shift))
        for j in range(rows):
            for i in range(cols):
                p = start + j * (cols + 1) + i
                faces.append((p, p + cols + 1, p + cols + 2))
                faces.append((p, p + cols + 2, p + 1))
    place(b, "Fall", make_mesh("SM_Waterfall", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Falling"),
                               nanite=False), shadow=False)
    for y, x in ((-3260, -170), (-3260, 180), (-3300, 20)):
        b.prop("Fall", om("For_Tro_Rock_S_03"), (x, y, 735), scale=(16, 11, 9), yaw=x)

    # брызги и водяная пыль: по одному квадратику на каплю, летают в материале
    verts, faces, uvs = [], [], []

    def drop(x, y, z, kind, n):
        cx, cy, cz = [math.floor(v / 10) * 10 + 5 for v in (x, y, z)]
        start = len(verts)
        for dx, dz, u, v in ((-1, -1, 0, 0), (1, -1, 1, 0), (1, 1, 1, 1), (-1, 1, 0, 1)):
            verts.append((cx + dx, cy, cz + dz))
            uvs.append((u + 2 * kind, v))
        faces.append((start, start + 1, start + 2))
        faces.append((start, start + 2, start + 3))

    for n in range(520):
        drop(rnd(n, 410) * 820 - 410, -3050 + rnd(n, 411) * 60 - 30 + n % 7 * 10, -245 + rnd(n, 412) * 10, 0, n)
    for n in range(90):
        drop(rnd(n, 420) * 760 - 380, -3070 + rnd(n, 421) * 90, -230 + rnd(n, 422) * 60, 1, n)
    for s in STEPS:
        for n in range(110):
            cx = center_x(s + 250)
            half = bank_at(s) - 600
            drop(cx + (rnd(n, int(s) % 83) * 2 - 1) * half, s + rnd(n, 423) * 500,
                 WATER_TOP - fall_of(s + rnd(n, 423) * 500), 0, n)
    spray = place(b, "Fall", make_mesh("SM_Spray", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Spray"),
                                       nanite=False), shadow=False)
    spray.static_mesh_component.set_editor_property("bounds_scale", 3.0)


# ---------------------------------------------------------------- шахта без серых кубов
def outdoors(x, y):
    """Берег наёмников у подножия горы: ходов там нет, пол и стены шахты наружу не выпускаем."""
    return x > 1550 and y > -4300


def cave(b):
    """Всё, что осталось видно от кубов, получает камень; в ходах - земляной пол."""
    rock = unreal.load_asset("/Game/Greybox/M_CaveRock")
    boxes = []
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if not isinstance(actor, unreal.StaticMeshActor) or label.startswith("D_"):
            continue
        comp = actor.static_mesh_component
        material = comp.get_material(0)
        if label == "Lair_Ramp":                 # спуск в логово: вытоптанная земля и каменные ступени
            comp.set_material(0, unreal.load_asset("/Game/Greybox/M_TrailDirt"))
            verts, faces, uvs = [], [], []
            for i in range(11):
                y = -4820.0 - i * 62
                slab(verts, faces, uvs, (900.0, y, (y + 4800.0) * 0.5 - 5.0), 0.0, -1.0,
                     182 + rnd(i, 601) * 10, 17 + rnd(i, 602) * 4, i + 600)
            place(b, "Terrain", make_mesh("SM_LairSteps", verts, faces, uvs,
                                          unreal.load_asset("/Game/Greybox/M_TrailRock"), nanite=False))
        if material and material.get_name() in ("MI_D_Rock", "MI_D_Stone", "M_CaveRock"):
            comp.set_material(0, rock)
        if label.startswith(("Rock_", "Den_Rock", "Secret_", "CliffExit_")):
            o, e = actor.get_actor_bounds(False)
            boxes.append((o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z))

    cells = {}
    for c in boxes:
        for i in range(int(c[0] // 400), int(c[1] // 400) + 1):
            for j in range(int(c[2] // 400), int(c[3] // 400) + 1):
                cells.setdefault((i, j), []).append(c)

    def near(x, y):
        return [c for c in cells.get((int(x // 400), int(y // 400)), ()) if c[0] <= x <= c[1] and c[2] <= y <= c[3]]

    def indoor(z, x0, x1, y0, y1):
        def keep(x, y):
            if not (x0 < x < x1 and y0 < y < y1):
                return False
            if 690 < x < 1110 and -5510 < y < -4790 and z > 0:
                return False        # проём спуска в логово
            here = near(x, y)
            return any(c[4] > z + 150 for c in here) and not any(c[4] < z + 20 < c[5] for c in here)
        return keep

    # кубы берега спрятаны, но под горой они служили стенами логова: без них видно небо
    for actor in actors.get_all_level_actors():
        if not actor.get_actor_label().startswith("Bank_"):
            continue
        o, e = actor.get_actor_bounds(False)
        y1, top = min(o.y + e.y, -3450.0), min(o.z + e.z, -12.0)
        if y1 > o.y - e.y:
            wall = b.mesh("Terrain", CUBE, (o.x, (o.y - e.y + y1) / 2, (o.z - e.z + top) / 2),
                          (e.x * 2, y1 - o.y + e.y, top - o.z + e.z), "Dark", solid=False, shadow=False)
            wall.static_mesh_component.set_material(0, rock)
    soil = unreal.load_asset("/Game/Greybox/M_TrailDirt")
    for name, z, x0, x1, y0, y1, extra in (
            ("SM_MineFloor", 1.5, -2600, 2450, -6900, -3450, (-2600, -1950, -5290, -4710)),
            ("SM_LairFloor", -348.5, 700, 2420, -6120, -4780, None)):
        keep = indoor(z, x0, x1, y0, y1)

        def both(x, y, keep=keep, extra=extra):
            if outdoors(x, y):
                return False
            return keep(x, y) or bool(extra and extra[0] < x < extra[1] and extra[2] < y < extra[3])

        verts, faces, uvs = grid(steps_of(x0, x1, 50), steps_of(y0, y1, 50),
                                 lambda x, y, z=z: z + max(0.0, noise3(x / 65.0, y / 65.0, 1.0) - 0.45) * 13,
                                 both, lambda x, y, z: (x / 300.0, y / 300.0))
        if faces:
            floor = unreal.load_asset("/Game/Greybox/M_MineFloor") if name == "SM_MineFloor" else soil
            place(b, "Terrain", make_mesh(name, verts, faces, uvs, floor))


def rock_at(b, folder, pos, width, seed, material):
    """Камень из Old Mine заданной ширины; низ чуть утоплен."""
    name = om("For_Tro_Rock_S_03")
    box = pack_mesh(name).get_bounding_box()
    size = width / max(box.max.x - box.min.x, box.max.y - box.min.y)
    squash = 0.7 + rnd(seed, 441) * 0.4
    prop = b.prop(folder, name, (pos[0], pos[1], pos[2] - box.min.z * size * squash - width * 0.12),
                  scale=(size, size, size * squash),
                  rot=unreal.Rotator(pitch=rnd(seed, 442) * 20 - 10, yaw=rnd(seed, 443) * 360,
                                     roll=rnd(seed, 444) * 20 - 10))
    prop.static_mesh_component.set_material(0, material)
    return prop


def fence(b, folder, p, q, low, high, thick=50.0):
    """Невидимая стена от точки до точки."""
    wall = b.mesh(folder, CUBE, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (low + high) / 2),
                  (math.hypot(q[0] - p[0], q[1] - p[1]) + thick, thick, high - low), "Dark",
                  unreal.Rotator(pitch=0, yaw=math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])), roll=0),
                  solid=True, shadow=False)
    wall.static_mesh_component.set_visibility(False)


def shore_wall(b):
    """Река чумная: невидимые стены по верхней бровке обоих берегов и по парапетам моста."""
    cls = unreal.load_class(None, "/Game/Blueprints/BP_FactZone.BP_FactZone_C")

    def level(x, y):
        return -1.0 - (fall_of(y) if y > 1500 and x > course(y)[0] else 0.0)

    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    def safe(x, y):
        water = WATER_TOP - fall_of(y)
        if ground(x, y) < water + 8:
            return False
        hit = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, level(x, y) + 400), unreal.Vector(x, y, water - 900),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
        return bool(hit) and hit.to_tuple()[5].z > water - 10

    lines = []
    for side in (-1, 1):
        lines.append([(side * 1970.0, -3420.0), (side * 1970.0, -2900.0), (side * 1970.0, -340.0)])
        line = [(side * 1970.0, 340.0), (side * 1970.0, 1500.0)]
        y = 1850.0
        while y <= 12700:
            cx, bank = course(y)
            x = cx + side * (bank + 3200)
            # идём к реке до самой воды
            while abs(x - cx) > bank - 560 and safe(x - side * 40, y):
                x -= side * 40
            line.append((x, y))
            y += 175
        lines.append(line)
    lines.append([(1970.0, -9500.0), (1970.0, -6000.0)])       # выше по течению
    lines.append([(-130.0, -3125.0), (130.0, -3125.0)])         # окно грота за водопадом
    for line in lines:
        for p, q in zip(line, line[1:]):
            floors = [level(*p), level(*q)]
            top = 900 if max(p[1], q[1]) <= -2900 else 2400     # под горой выше идёт тропа
            bed = WATER_TOP - max(fall_of(p[1]), fall_of(q[1]))     # вода ниже по течению опускается
            fence(b, "Waterline", p, q, min(min(floors), bed) - 450, max(floors) + top)
            # герой упёрся в преграду - один раз подумает про реку (строка bark_river в DT_Barks)
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            side = 1 if mx > course(my)[0] else -1
            yaw = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
            zone = actors.spawn_actor_from_class(cls, unreal.Vector(mx + side * 70, my, ground(mx, my) + 100))
            half = zone.get_actor_bounds(False)[1]
            zone.set_actor_scale3d(unreal.Vector(math.dist(p, q) / 2 / half.x, 75 / half.y, 1.0))
            zone.set_actor_rotation(unreal.Rotator(pitch=0, yaw=yaw, roll=0), False)
            zone.set_editor_property("FactName", "touched_river")
            zone.set_actor_label("D_River_Zone_%d" % int(my + side * 100000))
            zone.set_folder_path(FOLDER + "Waterline")
            zone.set_editor_property("tags", [unreal.Name(TAG)])
    # валуны по кромке у моста с обоих берегов: видно, почему к воде не подойти
    stone = om("For_Tro_Rock_S_03")
    span = unreal.load_asset(stone).get_bounding_box()
    wide = max(span.max.x - span.min.x, 1.0)
    n = 0
    for side in (-1, 1):
        upstream = -3350.0 if side > 0 else -1450.0        # у наёмников - до самой горы
        for start, stop in ((upstream, -390.0), (390.0, 1450.0)):
            y = start
            while y <= stop:
                n += 1
                size = (70.0 + rnd(n, 701) * 75.0) / wide
                x = side * 1975.0 + (rnd(n, 702) - 0.5) * 70
                b.prop("Waterline", stone, (x, y, -12.0 - rnd(n, 703) * 10), scale=(size, size, size * (0.8 + rnd(n, 704) * 0.4)),
                       rot=unreal.Rotator(pitch=rnd(n, 705) * 24 - 12, yaw=rnd(n, 706) * 360, roll=rnd(n, 707) * 24 - 12))
                y += 75.0 + rnd(n, 708) * 60
    for side in (-1, 1):        # с моста через парапет не перепрыгнуть
        fence(b, "Waterline", (-1970.0, side * 292.0), (1970.0, side * 292.0), -20, 2400, 24.0)


def collapse(b):
    """Обвал: груда камней и переломанная крепь вместо четырёх кубов."""
    rock = unreal.load_asset("/Game/Greybox/M_CaveRock")
    n = 0
    for actor in actors.get_all_level_actors():
        if not actor.get_actor_label().startswith("Collapse_Rubble"):
            continue
        o, e = actor.get_actor_bounds(False)
        hide(actor)
        for level, (count, spread, width, lift) in enumerate(((5, 0.85, 1.0, 0.0), (4, 0.5, 0.9, 0.75),
                                                              (2, 0.2, 0.75, 1.35), (7, 1.35, 0.4, 0.0))):
            for k in range(count):
                n += 1
                angle = k * 6.283 / count + rnd(n, 451)
                reach = e.x * spread * (0.55 + rnd(n, 452) * 0.45)
                rock_at(b, "Rocks", (o.x + math.cos(angle) * reach, o.y + math.sin(angle) * reach,
                                     lift * e.x * 0.8), e.x * width * (0.75 + rnd(n, 453) * 0.45), n, rock)
    for p, q in (((2560, -4820, 10), (2700, -4560, 290)), ((2540, -4380, 15), (2900, -4640, 190)),
                 ((2500, -4700, 25), (2860, -4760, 45))):
        strut(b, p, q, 24, "Rocks")


def tube(points, radius, sides=8):
    verts, faces, uvs = [], [], []
    for i, p in enumerate(points):
        a, c = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        d = [c[k] - a[k] for k in range(3)]
        size = math.sqrt(sum(v * v for v in d)) or 1.0
        d = [v / size for v in d]
        up = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
        u = [d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]]
        size = math.sqrt(sum(v * v for v in u))
        u = [v / size for v in u]
        w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        for k in range(sides):
            angle = k * 6.28318 / sides
            twist = radius * (1 + 0.18 * math.sin(k * 2 + i * 1.7))
            verts.append(tuple(p[j] + (u[j] * math.cos(angle) + w[j] * math.sin(angle)) * twist for j in range(3)))
            uvs.append((k / float(sides), i / 4.0))
    for i in range(len(points) - 1):
        for k in range(sides):
            a, c = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, c, c + sides))
            faces.append((a, c + sides, a + sides))
    return verts, faces, uvs


def oriented(verts, faces, centre):
    """Разворачивает грани нормалью от centre(вершина)."""
    out = []
    for f in faces:
        a, c, d = verts[f[0]], verts[f[1]], verts[f[2]]
        u, v = [c[k] - a[k] for k in range(3)], [d[k] - a[k] for k in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        mid = [(a[k] + c[k] + d[k]) / 3 for k in range(3)]
        away = [mid[k] - centre(mid)[k] for k in range(3)]
        out.append(f if sum(n[k] * away[k] for k in range(3)) >= 0 else f[::-1])
    return out


def leftovers(b):
    """Обрывок верёвки, моток и шлем наёмника вместо брусков и шарика."""
    for actor in actors.get_all_level_actors():
        if actor.get_actor_label() in ("Rope_Torn", "Rope_Fallen", "Rope_Coil", "Merc_Helmet"):
            hide(actor, collision=False)
    canvas = unreal.load_asset("/Game/Greybox/MI_D_Canvas")
    hang = [(2466 + math.sin(i * 0.9) * 2, -6050 + math.sin(i * 0.5) * 3, 505 - i * 14) for i in range(13)]
    fallen = [(2505 + i * 12, -6072 + math.sin(i * 0.7) * 14, 4.5) for i in range(17)]
    coil = [(2535 + math.cos(i * 0.5) * (30 - i * 0.2), -6030 + math.sin(i * 0.5) * (30 - i * 0.2), 4 + i * 0.22)
            for i in range(46)]
    for name, line in (("SM_RopeHang", hang), ("SM_RopeFallen", fallen), ("SM_RopeCoil", coil)):
        verts, faces, uvs = tube(line, 3.4)

        def axis(m, line=line):
            return min(line, key=lambda p: sum((p[k] - m[k]) ** 2 for k in range(3)))

        place(b, "Trail", make_mesh(name, verts, oriented(verts, faces, axis), uvs, canvas, nanite=False))

    verts, faces, uvs = [], [], []
    cx, cy, cz, rows, cols = 2600.0, -5959.0, 3.0, 7, 16
    for j in range(rows + 1):
        rise = j / float(rows) * 1.5708
        r = 16 * math.cos(rise) if j else 19.5          # нижний ряд - поля
        z = cz + 17 * math.sin(rise) - (2 if j == 0 else 0)
        for i in range(cols):
            angle = i * 6.28318 / cols
            verts.append((cx + r * math.cos(angle), cy + r * math.sin(angle), z))
            uvs.append((i / float(cols), j / float(rows)))
    for j in range(rows):
        for i in range(cols):
            a, c = j * cols + i, j * cols + (i + 1) % cols
            faces.append((a, c, c + cols))
            faces.append((a, c + cols, a + cols))
    faces = oriented(verts, faces, lambda m: (cx, cy, cz - 4))
    place(b, "Trail", make_mesh("SM_Helmet", verts, faces, uvs, unreal.load_asset("/Game/Greybox/MI_D_Iron"),
                                nanite=False))

    # упавшая шляпа у тропы: тулья и широкие поля
    hat = next((x for x in actors.get_all_level_actors() if x.get_actor_label() == "Trail_1_Hat"), None)
    if hat:
        at = hat.get_actor_location()
        hide(hat, collision=False)
        rings = ((33.0, 1.0), (30.0, 3.0), (17.0, 3.5), (15.0, 14.0), (9.0, 20.0), (0.5, 21.0))
        verts, faces, uvs, cols = [], [], [], 16
        for j, (r, z) in enumerate(rings):
            for i in range(cols):
                angle = i * 6.28318 / cols
                wave = 2.5 * math.sin(angle * 2 + 1.0) if j < 2 else 0.0
                verts.append((at.x + r * math.cos(angle), at.y + r * math.sin(angle), max(0.5, z + wave)))
                uvs.append((i / float(cols), j / 5.0))
        for j in range(len(rings) - 1):
            for i in range(cols):
                p, q = j * cols + i, j * cols + (i + 1) % cols
                faces.append((p, q, q + cols))
                faces.append((p, q + cols, p + cols))
        place(b, "Trail", make_mesh("SM_Hat", verts, oriented(verts, faces, lambda m: (at.x, at.y, -20.0)), uvs,
                                    unreal.load_asset("/Game/Greybox/MI_D_Bark"), nanite=False))


# заделанный боковой лаз: порода вместо пустоты
CRAWL = ((-1200, -1100, -5600, -5200), (-1200, 600, -5800, -5600), (-500, -100, -6100, -5800),
         (600, 1100, -5700, -5600))


def fill_crawl(b):
    rock = unreal.load_asset("/Game/Greybox/M_CaveRock")

    def inside(p):
        return p.z > -40 and any(x0 < p.x < x1 and y0 < p.y < y1 for x0, x1, y0, y1 in CRAWL)

    for actor in actors.get_all_level_actors():
        if not inside(actor.get_actor_location()):
            continue
        light = actor.get_component_by_class(unreal.PointLightComponent)
        if light:
            light.set_visibility(False)
        elif actor.get_actor_label().startswith(("D_Mine", "D_Props", "D_Rocks", "D_Bones", "D_Bags")):
            actors.destroy_actor(actor)
    for x0, x1, y0, y1 in CRAWL:
        block = b.mesh("Terrain", CUBE, ((x0 + x1) / 2, (y0 + y1) / 2, 225), (x1 - x0, y1 - y0, 450),
                       "Dark", solid=True)
        block.static_mesh_component.set_material(0, rock)


def rough_mine(b):
    """Стены и своды как после кайла: бугры, пласты, осыпь у подножия."""
    boxes, planks = [], []
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(("Rock_", "Den_Rock", "Secret_", "CliffExit_", "Plug_", "Plank_")) or \
                label.startswith("D_Terrain"):
            o, e = actor.get_actor_bounds(False)
            box = (o.x - e.x, o.x + e.x, o.y - e.y, o.y + e.y, o.z - e.z, o.z + e.z)
            if label.startswith("Plank_"):
                planks.append(box)
            elif not label.startswith("D_Terrain") or any(abs(o.x - (r[0] + r[1]) / 2) < 5 and
                                                          abs(o.y - (r[2] + r[3]) / 2) < 5 for r in CRAWL):
                boxes.append(box)
    cells = {}
    for c in boxes:
        for i in range(int((c[0] - 1) // 400), int((c[1] + 1) // 400) + 1):
            for j in range(int((c[2] - 1) // 400), int((c[3] + 1) // 400) + 1):
                cells.setdefault((i, j), []).append(c)

    def near(x, y):
        return cells.get((int(x // 400), int(y // 400)), ())

    def solid(x, y, z):
        return any(c[0] <= x <= c[1] and c[2] <= y <= c[3] and c[4] <= z <= c[5] for c in near(x, y))

    def roofed(x, y, z):
        return any(c[0] <= x <= c[1] and c[2] <= y <= c[3] and c[4] > z for c in near(x, y))

    def inmine(x, y):
        return -2600 < x < 2450 and -6900 < y < -3450 and not outdoors(x, y)

    def bump(x, y, z):
        d = 2 + 30 * max(0.0, noise3(x / 135.0, y / 135.0, z / 135.0) - 0.25)
        d += 22 * abs(noise3(x / 270.0, y / 270.0, z / 40.0) - 0.5)
        return min(36.0, d + 9 * noise3(x / 32.0, y / 32.0, z / 32.0))

    verts, faces, uvs, feet = [], [], [], []

    def patch(corners, away):
        start = len(verts)
        verts.extend(corners)
        uvs.extend((c[0] / 300.0, c[2] / 300.0) for c in corners)
        for tri in oriented(verts, [(start, start + 1, start + 2), (start, start + 2, start + 3)], away):
            faces.append(tri)

    def spread(a, c, size):
        n = max(1, int(math.ceil((c - a) / size)))
        return [a + (c - a) * i / float(n) for i in range(n + 1)]

    for c in boxes:
        # стены
        for axis, sign in ((0, -1), (0, 1), (1, -1), (1, 1)):
            plane = c[axis * 2 + (1 if sign > 0 else 0)]
            other = 1 - axis
            z0, z1 = max(c[4], -350.0), min(c[5], 430.0)
            if z1 - z0 < 20:
                continue

            def at(t, z, out, axis=axis, sign=sign, plane=plane):
                p = [0.0, 0.0, z]
                p[axis] = plane + sign * out
                p[1 - axis] = t
                return p

            cache = {}

            def vertex(t, z, at=at, axis=axis, c=c, other=other):
                if (t, z) not in cache:
                    base = at(t, z, 0)
                    d = bump(*base)
                    # у внешнего угла бугры сходят на нет, иначе в стыке щель
                    for step in (-40, 40):
                        if not solid(*at(t + step, z + 1, -6)):
                            d = min(d, 3.0)
                    if any(q[0] - 6 <= base[0] <= q[1] + 6 and q[2] - 6 <= base[1] <= q[3] + 6
                           and q[4] - 6 <= base[2] <= q[5] + 6 for q in planks):
                        d = min(d, 2.0)
                    inside = c[other * 2] < t < c[other * 2 + 1]
                    jt = (noise3(base[0] / 47.0, base[1] / 47.0, z / 47.0) - 0.5) * 18 if inside else 0.0
                    jz = (noise3(base[0] / 39.0 + 9, base[1] / 39.0, z / 39.0) - 0.5) * 16 if z0 < z < z1 else 0.0
                    cache[(t, z)] = tuple(at(t + jt, z + jz, d))
                return cache[(t, z)]

            ts, zs = spread(c[other * 2], c[other * 2 + 1], 34), spread(z0, z1, 34)
            for t0, t1 in zip(ts, ts[1:]):
                for a, z_top in zip(zs, zs[1:]):
                    probe = at((t0 + t1) / 2, (a + z_top) / 2, 8)
                    if not inmine(probe[0], probe[1]) or solid(*probe) or not roofed(*probe):
                        continue

                    def away(mid, at=at, axis=axis, sign=sign):
                        back = list(mid)
                        back[axis] -= sign * 100
                        return back

                    patch([vertex(t0, a), vertex(t1, a), vertex(t1, z_top), vertex(t0, z_top)], away)
                    foot = at((t0 + t1) / 2, a, 16)
                    if a == z0 and (abs(foot[2]) < 2 or abs(foot[2] + 350) < 2):
                        feet.append(foot)
        # своды
        if -40 <= c[4] <= 420:
            def under(x, y, c=c):
                d = bump(x, y, c[4])
                if not (solid(x - 40, y, c[4] + 3) and solid(x + 40, y, c[4] + 3)
                        and solid(x, y - 40, c[4] + 3) and solid(x, y + 40, c[4] + 3)):
                    d = min(d, 4.0)
                return (x, y, c[4] - d)

            xs, ys = spread(c[0], c[1], 45), spread(c[2], c[3], 45)
            for x0, x1 in zip(xs, xs[1:]):
                for y0, y1 in zip(ys, ys[1:]):
                    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                    if inmine(mx, my) and not solid(mx, my, c[4] - 8):
                        patch([under(x0, y0), under(x1, y0), under(x1, y1), under(x0, y1)],
                              lambda m: (m[0], m[1], m[2] + 100))

    rock = unreal.load_asset("/Game/Greybox/M_CaveRock")
    if faces:
        place(b, "Terrain", make_mesh("SM_MineWalls", verts, faces, uvs, rock))
    n, last = 0, []
    for i, p in enumerate(feet):
        if rnd(i, 530) > 0.3 or (690 < p[0] < 1110 and -5510 < p[1] < -4790 and p[2] > -40):
            continue
        if any(math.dist(p, q) < 75 for q in last):
            continue
        last.append(p)
        n += 1
        rock_at(b, "Rocks", (p[0], p[1], p[2]), 20 + rnd(i, 531) ** 2 * 55, i, rock)


# ---------------------------------------------------------------- дороги
def roads(b):
    """Вместо ровных брусков - грунтовка с рваной обочиной, уходящей в траву."""
    soil = unreal.load_asset("/Game/Greybox/M_Road")
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if label.startswith(("D_Fields", "D_Garden", "D_Graves")):
            actor.static_mesh_component.set_material(0, soil)
    verts, faces, uvs, count = [], [], [], 0
    for actor in actors.get_all_level_actors():
        label = actor.get_actor_label()
        if not label.startswith(("Road_", "Path_Herb", "D_Road_", "D_Trails_")):
            continue
        scale = actor.get_actor_scale3d()
        if scale.z > 0.06:
            continue
        at, yaw = actor.get_actor_location(), math.radians(actor.get_actor_rotation().yaw)
        length, width = scale.x * 100, scale.y * 100
        fx, fy = math.cos(yaw), math.sin(yaw)
        hide(actor, collision=False)
        count += 1
        steps = max(1, int(length / 35))
        across = (-1.3, -0.85, -0.45, 0.0, 0.45, 0.85, 1.3)
        start, row = len(verts), len(across)
        for i in range(steps + 1):
            t = -length / 2 + length * i / float(steps)
            for k, side in enumerate(across):
                w = side * width / 2
                x, y = at.x + fx * t - fy * w, at.y + fy * t + fx * w
                edge = (noise3(x / 75.0, y / 75.0, 6.0) - 0.5) * min(width, 220) * 0.34 if abs(side) > 0.5 else 0.0
                x, y = x - fy * edge * (1 if side > 0 else -1), y + fx * edge * (1 if side > 0 else -1)
                z = 2.6 if abs(side) < 0.9 else -3.0
                if abs(side) < 0.5:
                    z += (noise3(x / 55.0, y / 55.0, 8.0) - 0.5) * 1.6
                verts.append((x, y, z + swell(x, y) + (count % 5) * 0.06 - (fall_of(y) if x > course(y)[0] and y > 1500 else 0.0)))
                uvs.append((abs(side), t / 200.0))
        for i in range(steps):
            for k in range(row - 1):
                p = start + i * row + k
                for tri in ((p, p + row, p + row + 1), (p, p + row + 1, p + 1)):
                    faces.extend(oriented(verts, [tri], lambda m: (m[0], m[1], m[2] - 100)))
    if faces:
        place(b, "Terrain", make_mesh("SM_Roads", verts, faces, uvs, soil, nanite=False), shadow=False)


# ---------------------------------------------------------------- каменный мост
def stone_bridge(b, found):
    """Арки на трёх быках, мощёный настил и каменный парапет."""
    hide(found["Bridge_Deck"])
    for label, actor in found.items():
        if label.startswith(("Parapet_L", "Parapet_R")):
            hide(actor)
    piers = []
    for n in (1, 2, 3):
        hide(found["Pier_%d" % n])
        piers.append(found["Pier_%d" % n].get_actor_location().x)

    verts, faces, uvs = [], [], []

    def quad(p, toward):
        start = len(verts)
        verts.extend(p)
        uvs.extend(((0, 0), (1, 0), (1, 1), (0, 1)))
        u, v = [p[1][k] - p[0][k] for k in range(3)], [p[2][k] - p[0][k] for k in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        order = (0, 1, 2, 3) if sum(n[k] * toward[k] for k in range(3)) >= 0 else (3, 2, 1, 0)
        faces.append((start + order[0], start + order[1], start + order[2]))
        faces.append((start + order[0], start + order[2], start + order[3]))

    def block(x0, x1, y0, y1, z0, z1):
        quad(((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), (0, -1, 0))
        quad(((x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)), (0, 1, 0))
        quad(((x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)), (-1, 0, 0))
        quad(((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (1, 0, 0))
        quad(((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), (0, 0, 1))
        quad(((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)), (0, 0, -1))

    block(-2040, 2040, -304, 304, -24, 0.6)                             # настил
    supports = [(-2150, -1660)] + [(x - 75, x + 75) for x in piers] + [(1660, 2150)]
    for x0, x1 in supports:
        block(x0, x1, -300, 300, -760, -235)
    for x0, x1 in (supports[0], supports[-1]):
        block(x0, x1, -300, 300, -235, -24)
    for x in piers:                                                     # верх быка и ледорез
        block(x - 62, x + 62, -300, 300, -235, -24)
        for a, c in (((x - 75, -300), (x, -420)), ((x, -420), (x + 75, -300))):
            quad(((a[0], a[1], -760), (c[0], c[1], -760), (c[0], c[1], -170), (a[0], a[1], -170)),
                 (a[0] + c[0] - 2 * x, -200, 0))
        quad(((x - 75, -300, -170), (x, -420, -170), (x + 75, -300, -170), (x, -300, -130)), (0, -1, 3))
    for (_, left), (right, _) in zip(supports, supports[1:]):           # своды
        parts = 14
        line = []
        for i in range(parts + 1):
            u = i / float(parts)
            line.append((left + (right - left) * u, -250 + 185 * math.sqrt(max(0.0, 1 - (2 * u - 1) ** 2))))
        for (ax, az), (cx, cz) in zip(line, line[1:]):
            for y, way in ((-300, -1), (300, 1)):
                quad(((ax, y, az), (cx, y, cz), (cx, y, -24), (ax, y, -24)), (0, way, 0))
            quad(((ax, -300, az), (cx, -300, cz), (cx, 300, cz), (ax, 300, az)), (0, 0, -1))
    for side in (-1, 1):                                                # парапет из отдельных блоков
        x, k = -2000.0, 0
        while x < 1990:
            k += 1
            length = min(2000 - x, 150 + rnd(k, 460 + side) * 70)
            high = 74 + rnd(k, 462 + side) * 9
            y0, y1 = sorted((side * 270, side * 300))
            block(x + 2, x + length - 2, y0, y1, 0, high)
            block(x, x + length, y0 - 5, y1 + 5, high, high + 13)
            x += length
        for px in [-1985] + piers + [1985]:
            y0, y1 = sorted((side * 262, side * 310))
            block(px - 34, px + 34, y0, y1, -170, 112)
    place(b, "Bridge", make_mesh("SM_Bridge", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Masonry"),
                                 nanite=False))


def plug_gaps(b):
    """Щели, найденные обходом карты: через них с тропы выбирались на скалы."""
    for line, low, high in ((((-2440, -3860), (-2510, -3975), (-2630, -3930)), 850, 1750),
                            (((-2110, -3805), (-1900, -3795)), 700, 1500),
                            (((-1860, -2855), (-1785, -2780), (-1695, -2695)), 1400, 2100)):
        for p, q in zip(line, line[1:]):
            fence(b, "Trail", p, q, low, high, 24.0)


def around(extra):
    """Обход прямоугольника карты, расширенного на extra: (x, y, наружу x, наружу y, путь)."""
    x0, x1, y0, y1 = X0 - extra, X1 + extra, Y0 - extra, Y1 + extra
    corners = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    normals = ((0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0))
    ring = []
    run = 0.0
    for side in range(4):
        (ax, ay), (cx, cy) = corners[side], corners[(side + 1) % 4]
        nx, ny = normals[side]
        length = math.hypot(cx - ax, cy - ay)
        for k in range(int(length // 160)):
            t = k / (length // 160)
            ring.append((ax + (cx - ax) * t, ay + (cy - ay) * t, nx, ny, run + length * t))
        run += length
        turn = math.atan2(ny, nx)
        for k in range(8):                                  # угол скругляется веером
            a = turn + math.pi / 2 * k / 8
            ring.append((cx, cy, math.cos(a), math.sin(a), run))
            run += 260.0
    return ring


def band(b, name, verts, uvs, count, width, material, skip=None):
    """Замкнутая лента из count профилей по width точек, гранями вверх."""
    faces = []
    for k in range(count):
        m = (k + 1) % count
        if skip and skip(k, m):
            continue
        for i in range(width - 1):
            a, c, d, e = k * width + i, m * width + i, m * width + i + 1, k * width + i + 1
            for face in ((a, c, d), (a, d, e)):
                p, q, r = verts[face[0]], verts[face[1]], verts[face[2]]
                up = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
                faces.append(face if up > 0 else (face[0], face[2], face[1]))
    place(b, "Terrain", make_mesh(name, verts, faces, uvs, material), shadow=False)


def valley(b, edge, away, name, lead=0.0):
    """Река и берега продолжаются за край карты и заворачивают за гряду: вода не обрывается в пустоту."""
    water = WATER_TOP - fall_of(edge)
    middle = course(edge)[0]
    steps = [i * 500.0 for i in range(19)]
    across = [middle - 4500 + i * 120 for i in range(76)]
    profile = [ground(x, edge) for x in across]
    verts, faces, uvs = [], [], []
    for run in steps:
        bend = 1900.0 * smooth(1000, 8000, run)
        for x, z in zip(across, profile):
            rise = (noise3(x / 700.0, run / 700.0, 5.0) - 0.5) * 260 * smooth(0, 1500, run)
            height = z + rise * smooth(500, 900, abs(x - middle))
            verts.append((x + bend, edge + away * run, height))
            uvs.append(((height - water) / 1000.0, run / 1000.0))
    n = len(across)
    for j in range(len(steps) - 1):
        for i in range(n - 1):
            a, c = j * n + i, (j + 1) * n + i
            for tri in ((a, c, c + 1), (a, c + 1, a + 1)):
                faces.extend(oriented(verts, [tri], lambda m: (m[0], m[1], m[2] - 100)))
    place(b, "Terrain", make_mesh(name, verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Terrain")),
          shadow=False)
    verts, faces, uvs = [], [], []
    for run in ([-lead] if lead else []) + steps:      # lead: вода начинается раньше, чем кончаются берега
        bend = 1900.0 * smooth(1000, 8000, run)
        for k, side in enumerate((-1700.0, 1700.0)):
            verts.append((middle + side + bend, edge + away * run, water - 2))
            uvs.append((k, run / 1000.0))
    for j in range(len(verts) // 2 - 1):
        a = j * 2
        for tri in ((a, a + 2, a + 3), (a, a + 3, a + 1)):
            faces.extend(oriented(verts, [tri], lambda m: (m[0], m[1], m[2] - 100)))
    place(b, "Terrain", make_mesh(name + "_Water", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Stream"),
                                  nanite=False), shadow=False)


def ridge(b):
    """Гряда вокруг карты (за невидимой стеной, без коллизии), за ней дальние горы - задник."""
    material = unreal.load_asset("/Game/Greybox/M_Ridge")
    ring = around(0.0)
    rows = (-300, -100, 100, 320, 560, 820, 1100, 1400, 1700, 2050, 2450, 2900, 3400)
    n = len(rows)
    verts, uvs, gaps = [], [], []
    for x, y, nx, ny, s in ring:
        open_side = 1.0                                     # река уходит за край - там гряда расступается
        if ny < -0.9:
            open_side = smooth(1900, 4200, abs(x - course(Y0)[0]))
        elif ny > 0.9:
            open_side = smooth(bank_at(Y1) - 400, bank_at(Y1) + 2200, abs(x - course(Y1)[0]))
        tall = 420 + 1900 * noise3(s / 2600.0, 0.5, 4.0) ** 1.5 + 420 * noise3(s / 700.0, 1.5, 4.0)
        foot = -90.0 - (fall_of(y) if y > 1500 and x > course(y)[0] else 0.0)
        for d in rows:
            away = d + (noise3(s / 800.0, d / 500.0, 9.0) - 0.5) * 420 * smooth(-100, 500, d)
            px, py = x + nx * away, y + ny * away
            rise = smooth(-300, 1700, d) * (1.0 - 0.45 * smooth(2000, 3400, d))
            bumps = ((noise3(px / 560.0, py / 560.0, 1.0) - 0.5) * 560
                     + (noise3(px / 190.0, py / 190.0, 2.0) - 0.5) * 170) * smooth(-100, 600, d)
            z = foot + (tall * rise + bumps) * open_side - 800 * (1.0 - open_side)
            verts.append((px, py, z))
            uvs.append((s / 1000.0, d / 1000.0))
        gaps.append(open_side)
    band(b, "SM_Ridge", verts, uvs, len(ring), n, material, lambda k, m: gaps[k] <= 0.0 and gaps[m] <= 0.0)
    for k in range(0, len(ring), 2):                        # ели по склону ломают силуэт
        if gaps[k] < 0.9:
            continue
        for j in range(3):
            i = 3 + int(rnd(k, 200 + j) * (n - 4))
            px, py, z = verts[k * n + i]
            if rnd(k, 210 + j) < 0.75:
                b.fir(px, py, z - 60, k * 7 + j, far=True)

    valley(b, 12500.0, 1, "SM_ValleyDown")               # там, где кончается вода river()
    valley(b, -11500.0, -1, "SM_ValleyUp", 1500.0)

    low = WATER_TOP - fall_of(Y1) - 420                     # дно ниже русла, чтобы под грядой не было неба
    ring = around(0.0)
    offsets = (0, 3500, 7000, 8200, 9500, 11000, 13000)
    verts, uvs = [], []
    for x, y, nx, ny, s in ring:
        tall = 2100 + 3600 * noise3(s / 3800.0, 2.5, 6.0) ** 1.4 + 900 * noise3(s / 1100.0, 3.5, 6.0)
        for i, d in enumerate(offsets):
            px, py = x + nx * d, y + ny * d
            rise = (0.0, 0.0, 0.0, 0.3, 0.72, 1.0, 0.55)[i]
            bumps = (noise3(px / 1400.0, py / 1400.0, 7.0) - 0.5) * 1100 * (rise > 0)
            verts.append((px, py, low + tall * rise + bumps))
            uvs.append((s / 1000.0, d / 1000.0))
    band(b, "SM_Backdrop", verts, uvs, len(ring), len(offsets), material)


def terrain(b, found):
    survey()
    mountain(b)
    river(b)
    settle(b)
    cave(b)
    fill_crawl(b)
    rough_mine(b)
    roads(b)
    stone_bridge(b, found)
    shore_wall(b)
    trail(b)
    waterfall(b)
    collapse(b)
    leftovers(b)
    plug_gaps(b)
    ridge(b)
