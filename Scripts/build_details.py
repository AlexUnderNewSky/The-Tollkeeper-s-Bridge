# Мелкие детали поверх уровня: лужи, следы когтей, ключ, логово, печать на двери, записки, трава.
# Выполняется из dress_level.py (в его globals) после terrain(): пользуется его Builder и make_mesh().

DECAL_BLOOD = "/Game/Greybox/M_DecalBlood"
DECAL_PUDDLE = "/Game/Greybox/M_DecalPuddle"
DECAL_CLAW = "/Game/Greybox/M_DecalClaw"


def editor_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def surface(start, end, ignore=()):
    """Первая поверхность на отрезке: (x, y, z) или None."""
    hit = unreal.SystemLibrary.line_trace_single(
        editor_world(), unreal.Vector(*start), unreal.Vector(*end), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
        True, list(ignore), unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    at = hit.to_tuple()[4]
    return at.x, at.y, at.z


def decal(b, folder, material, at, width, height, rot, depth=40.0):
    b.n += 1
    actor = actors.spawn_actor_from_class(unreal.DecalActor, unreal.Vector(*at), rot)
    actor.set_actor_scale3d(unreal.Vector(1, 1, 1))
    comp = actor.decal
    comp.set_decal_material(unreal.load_asset(material))
    comp.set_editor_property("decal_size", unreal.Vector(depth, width / 2.0, height / 2.0))
    comp.set_editor_property("fade_screen_size", 0.001)
    actor.set_actor_label("D_%s_%04d" % (folder, b.n))
    actor.set_folder_path(FOLDER + folder)
    actor.set_editor_property("tags", [unreal.Name(TAG)])
    return actor


def on_floor(b, folder, material, x, y, z, width, height, yaw=0.0, depth=30.0):
    return decal(b, folder, material, (x, y, z), width, height, unreal.Rotator(pitch=-90, yaw=yaw, roll=0), depth)


def on_wall(b, folder, x, y, z, width, height, dx, dy, reach=250.0):
    """Следы когтей на стене, в которую смотрит направление (dx, dy)."""
    hit = surface((x - dx * reach, y - dy * reach, z), (x + dx * reach, y + dy * reach, z))
    if hit:
        x, y = hit[0], hit[1]
    yaw = math.degrees(math.atan2(dy, dx))
    return decal(b, folder, DECAL_CLAW, (x, y, z), height, width, unreal.Rotator(pitch=0, yaw=yaw, roll=90), 45.0)


def claws(b, found):
    for label, actor in found.items():
        if label.startswith(("Claw_Mark_", "Clue_Claw_")):
            hide(actor, collision=False)
    # обе группы - там же, где были бруски: рана на крепи в выработке и на стене у тайного хода
    # по брусу, куда ведёт задание «Следы на брусе», и рядом на камне
    decal(b, "Claws", DECAL_CLAW, (-1535, -4815, 160), 170, 135, unreal.Rotator(pitch=0, yaw=90, roll=90), 60.0)
    on_wall(b, "Claws", -1450, -5150, 165, 160, 140, 0, -1)
    on_wall(b, "Claws", 2462, -6160, 280, 110, 260, 1, 0)
    on_wall(b, "Claws", 2462, -5935, 260, 70, 200, 1, 0)


def puddles(b, found):
    """Вместо водяного прямоугольника в штольне - лужи по неровному полу."""
    hide(found["Water_Flooded"], collision=False)
    for k, x in enumerate(range(-700, 1500, 400)):
        on_floor(b, "Puddles", DECAL_PUDDLE, x, -4600 + (rnd(k, 700) - 0.5) * 60, 0, 620, 420, 90, 14.0)
    for x, y, size in ((-1250, -4700, 260), (1900, -4650, 300), (150, -4100, 380)):
        on_floor(b, "Puddles", DECAL_PUDDLE, x, y, 0, size, size, rnd(x, 701) * 360, 14.0)


def dry_grass():
    path = "/Game/Greybox/MI_D_Straw"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    source = unreal.load_asset("/Game/Greybox/MI_D_Thatch")
    eal.duplicate_asset("/Game/Greybox/MI_D_Thatch", path)
    made = unreal.load_asset(path)
    eal.save_loaded_asset(made)
    return made or source


def scatter_bones(b, folder, cx, cy, floor, rx, ry, count, seed):
    for i in range(count):
        x = cx + (rnd(seed + i, 710) * 2 - 1) * rx
        y = cy + (rnd(seed + i, 711) * 2 - 1) * ry
        if has(BONES[i % 2]):
            lay(b, folder, BONES[i % 2], x, y, floor, 30 + rnd(seed + i, 712) * 26, rnd(seed + i, 713) * 360)
        if i % 5 == 2 and has(SKULL):
            skull(b, x + 18, y + 12, floor, rnd(seed + i, 714) * 360, (rnd(seed + i, 715) - 0.5) * 70)


def nest(b, folder, x, y, floor, rx, ry, seed):
    """Лежка твари: сухая трава, тряпьё и объедки."""
    straw = dry_grass()
    meshes = [unreal.load_asset(p) for p in GRASS_CLUMPS if has(p)]
    for i in range(46 if meshes else 0):
        angle, far = rnd(seed + i, 720) * 6.283, rnd(seed + i, 721) ** 0.5
        px, py = x + math.cos(angle) * rx * far, y + math.sin(angle) * ry * far
        clump = b.mesh(folder, meshes[i % len(meshes)], (px, py, floor - 2), (100, 100, 100), "Thatch",
                       unreal.Rotator(pitch=rnd(seed + i, 722) * 50 - 25, yaw=rnd(seed + i, 723) * 360,
                                      roll=rnd(seed + i, 724) * 50 - 25), solid=False, shadow=False)
        size = 1.3 + rnd(seed + i, 725)
        clump.set_actor_scale3d(unreal.Vector(size, size, size * 0.45))
        for slot in range(clump.static_mesh_component.get_num_materials()):
            clump.static_mesh_component.set_material(slot, straw)
    for i in range(3):
        if HAS_SACKS:
            rag = standing(b, folder, SACK_LYING, x + (rnd(seed + i, 730) - 0.5) * rx,
                           y + (rnd(seed + i, 731) - 0.5) * ry, floor - 4, 60, rnd(seed + i, 732) * 360)
            scale = rag.get_actor_scale3d()
            rag.set_actor_scale3d(unreal.Vector(scale.x, scale.y, scale.z * 0.25))
    scatter_bones(b, folder, x, y, floor + 4, rx * 1.2, ry * 1.2, 9, seed + 40)


def lair(b, found):
    """Ключ у стены и гнездо вместо деревянного ящика."""
    bunk = found.get("Lair_Bunk")
    if bunk:
        o, e = bunk.get_actor_bounds(False)
        hide(bunk, collision=False)
        nest(b, "Lair", o.x, o.y + 10, o.z - e.z, 110, 90, 100)
    spring = found.get("Quest_Spring")
    if not spring:
        return
    at = spring.get_actor_location()
    floor = -350.0
    for comp in spring.get_components_by_class(unreal.StaticMeshComponent):
        if comp.get_name() == "Look":
            spring.modify()
            comp.modify()
            comp.set_visibility(False)
    hit = surface((at.x, at.y + 150, floor + 90), (at.x, at.y - 300, floor + 90), [spring])
    wall = hit[1] if hit else at.y - 90
    stone = om("For_Tro_Rock_S_03") if HAS_MINE else None
    if stone:       # каменная чаша подковой от стены
        for i in range(13):
            angle = -0.35 + i * (3.84 / 12)
            rock = b.prop("Spring", stone, (at.x + math.cos(angle) * 68, at.y + math.sin(angle) * 58, floor - 5),
                          rot=unreal.Rotator(pitch=rnd(i, 740) * 30 - 15, yaw=rnd(i, 741) * 360, roll=0))
            size = 9 + rnd(i, 742) * 7
            rock.set_actor_scale3d(unreal.Vector(1, 1, 1))
            _, e = rock.get_actor_bounds(False)
            k = size * 2.6 / max(e.x, e.y, 1.0)
            rock.set_actor_scale3d(unreal.Vector(k, k, k * 0.85))
            middle, _ = rock.get_actor_bounds(False)
            settle_at(rock, middle.x, middle.y, floor - 5)
            rock.static_mesh_component.set_material(0, unreal.load_asset("/Game/Greybox/M_CaveRock"))
    pool = b.mesh("Spring", CYL, (at.x, at.y - 4, floor + 5), (122, 104, 3), "Water", solid=False, shadow=False)
    if has("/Game/Greybox/M_Stream"):
        pool.static_mesh_component.set_material(0, unreal.load_asset("/Game/Greybox/M_Stream"))
    top, foot = floor + 105, floor + 7
    mouth = wall + 12
    if has("/Game/Greybox/M_Falling"):      # струя из щели в стене
        points = [(at.x, mouth + 34 * t, top - (top - foot) * t * t) for t in [i / 8.0 for i in range(9)]]
        verts, faces, uvs = tube(points, 3.2)
        water = make_mesh("SM_SpringJet", verts, faces, uvs, unreal.load_asset("/Game/Greybox/M_Falling"),
                          nanite=False)
        place(b, "Spring", water, shadow=False)
    if stone:
        for side, dz in ((-1, 0), (1, 6), (0, 22)):
            lip = b.prop("Spring", stone, (at.x + side * 17, wall, top - 14 + dz),
                         rot=unreal.Rotator(pitch=rnd(side + 2, 745) * 30, yaw=rnd(side + 2, 746) * 360, roll=0))
            _, e = lip.get_actor_bounds(False)
            k = 24.0 / max(e.x, e.y, 1.0)
            lip.set_actor_scale3d(unreal.Vector(k, k, k))
    on_floor(b, "Spring", DECAL_PUDDLE, at.x, at.y + 30, floor, 330, 300, 0, 16.0)
    light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(at.x, at.y + 40, floor + 130))
    light.set_actor_label("D_Spring_Light")
    light.set_folder_path(FOLDER + "Spring")
    light.set_editor_property("tags", [unreal.Name(TAG)])
    comp = light.point_light_component
    comp.set_light_color(unreal.LinearColor(0.55, 0.75, 0.8, 1.0))
    comp.set_intensity(1.5)
    comp.set_attenuation_radius(280.0)


def den(b, found):
    """Логово за запечатанной дверью: годы взаперти."""
    floor = -350.0
    nest(b, "Den", -60, -5750, floor, 110, 75, 300)
    if has(SKELETON):
        lay(b, "Den", SKELETON, 230, -5795, floor, 170, 164)
    scatter_bones(b, "Den", 260, -5750, floor, 330, 75, 17, 400)
    for x, y, size, yaw in ((40, -5740, 150, 20), (330, -5720, 110, 200), (600, -5770, 80, 95)):
        on_floor(b, "Den", DECAL_BLOOD, x, y, floor, size, size * 0.8, yaw)
    for x, z, side, width in ((120, -200, 1, 100), (330, -230, -1, 130), (520, -190, 1, 90), (610, -240, -1, 80)):
        on_wall(b, "Den", x, -5750 + side * 90, z, width, 120, 0, side, 60.0)
    light = found.get("Den_Light")
    if light:       # вместо синего зарева - слабый дневной свет из трещины в своде
        light.modify()
        light.set_actor_location(unreal.Vector(60, -5750, -105), False, False)
        comp = light.point_light_component
        comp.modify()
        comp.set_light_color(unreal.LinearColor(0.86, 0.76, 0.6, 1.0))
        comp.set_intensity(2.2)
        comp.set_attenuation_radius(520.0)


def closed_mesh(name, verts, faces, uvs, material, centre):
    return make_mesh(name, verts, oriented(verts, faces, centre), uvs, material, nanite=False)


def ring_mesh(iron):
    """Кольцо-колотушка в плоскости YZ, центр в нуле."""
    big, thick, around, sides = 12.0, 2.2, 28, 8
    verts, faces, uvs, middles = [], [], [], []
    for i in range(around):
        a = i * 6.28318 / around
        for k in range(sides):
            c = k * 6.28318 / sides
            r = big + math.cos(c) * thick
            verts.append((math.sin(c) * thick, math.cos(a) * r, math.sin(a) * r))
            uvs.append((i / float(around), k / float(sides)))
    for i in range(around):
        for k in range(sides):
            p, q = i * sides + k, i * sides + (k + 1) % sides
            s, t = (i + 1) % around * sides + k, (i + 1) % around * sides + (k + 1) % sides
            faces += [(p, q, t), (p, t, s)]

    def tube_centre(m):
        length = math.hypot(m[1], m[2]) or 1.0
        return 0.0, m[1] / length * big, m[2] / length * big

    return closed_mesh("SM_DoorRing", verts, faces, uvs, iron, tube_centre)


SEAL_R = 31.0
# бороздки оттиска в плоскости печати (y, z): ромб и черта; то же самое темнит материал M_DoorWax
SIGIL = (((0, 17), (13, 0)), ((13, 0), (0, -17)), ((0, -17), (-13, 0)), ((-13, 0), (0, 17)), ((-15, 0), (15, 0)))


def to_segment(y, z, a, c):
    dy, dz = c[0] - a[0], c[1] - a[1]
    t = min(1.0, max(0.0, ((y - a[0]) * dy + (z - a[1]) * dz) / (dy * dy + dz * dz)))
    return math.hypot(y - a[0] - dy * t, z - a[1] - dz * t)


def wax_height(y, z, share):
    """Рельеф: натёкший край, валик вокруг оттиска и вдавленный знак."""
    h = 1.0 + 3.6 * smooth(1.0, 0.82, share)                        # край скруглён
    h += 2.6 * math.exp(-((share - 0.74) / 0.075) ** 2)             # валик выдавленного воска
    h -= 1.3 * smooth(0.68, 0.6, share)                             # поле оттиска ниже валика
    cut = min(to_segment(y, z, a, c) for a, c in SIGIL)
    ring = abs(math.hypot(y, z) - SEAL_R * 0.55)
    h -= 1.9 * smooth(3.0, 1.0, cut) + 0.7 * smooth(2.0, 0.6, ring)
    return h + (noise3(y / 7.0, z / 7.0, 13.0) - 0.5) * 1.1


def seal_half(name, sign, wax):
    """Половина сургучной печати с изломом по шву дверей. Лицом в +X."""
    spokes, rings = 36, 22
    verts, uvs, faces = [], [], []
    for i in range(spokes + 1):
        a = -1.5708 + 3.14159 * i / spokes
        whole = math.atan2(math.sin(a), sign * math.cos(a))             # угол на целом круге
        edge = SEAL_R * (1 + (noise3(math.cos(whole) * 2.3, math.sin(whole) * 2.3, 1.0) - 0.5) * 0.3
                         + (noise3(math.cos(whole) * 6.0, math.sin(whole) * 6.0, 4.0) - 0.5) * 0.09)
        for k in range(rings + 1):
            share = k / float(rings)
            y, z = sign * math.cos(a) * edge * share, math.sin(a) * edge * share
            y += sign * (0.8 + noise3(z / 5.0, 2.0, 5.0) * 3.2 * smooth(1.0, 0.7, share))     # излом зигзагом
            verts.append((wax_height(y, z, share), y, z))
            uvs.append((y / 80.0 + 0.5, z / 80.0 + 0.5))
    row = rings + 1
    for i in range(spokes):
        for k in range(rings):
            p = i * row + k
            faces += [(p, p + row, p + row + 1), (p, p + row + 1, p + 1)]
    return closed_mesh(name, verts, faces, uvs, wax, lambda m: (-60.0, m[1], m[2]))


def seal_and_rings(b, found):
    """Кольца на створках и расколотая сургучная печать с руной вместо дисков с брусками."""
    leaves = {side: found.get("Den_Leaf_" + side) for side in ("L", "R")}
    if not all(leaves.values()):
        return
    iron = unreal.load_asset("/Game/Greybox/MI_D_Iron")
    wax = unreal.load_asset("/Game/Greybox/M_DoorWax")
    cord = unreal.load_asset("/Game/Greybox/MI_D_Canvas")
    for label, actor in found.items():
        if label.startswith(("Den_Wax_", "Den_Sign_")):
            hide(actor, collision=False)
    for label, actor in found.items():
        if label.startswith("Den_Band_"):
            actor.modify()
            actor.static_mesh_component.set_material(0, iron)
    ring = ring_mesh(iron)

    def hang(actor, leaf):
        actor.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        actor.attach_to_actor(leaf, "", unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD,
                              unreal.AttachmentRule.KEEP_WORLD, False)

    def part(leaf, mesh, at, size=None, rot=None, look=None):
        if size is None:
            actor = place(b, "Seal", mesh)
            actor.set_actor_location(unreal.Vector(*at), False, False)
        else:
            actor = b.mesh("Seal", mesh, at, size, "Dark", rot, solid=False)
        if look:
            actor.static_mesh_component.set_material(0, look)
        hang(actor, leaf)
        return actor

    for side, sign in (("L", -1), ("R", 1)):        # створка L - к меньшим Y
        leaf = leaves[side]
        seam = -5750.0
        half = seal_half("SM_Seal_" + side, sign, wax)
        part(leaf, half, (713.2, seam, -196.0))
        y = seam + sign * 50
        part(leaf, CYL, (715.0, y, -232), (13, 13, 4), unreal.Rotator(pitch=90, yaw=0, roll=0), iron)
        part(leaf, BALL, (718.0, y, -232), (7, 7, 7), look=iron)
        part(leaf, ring, (720.0, y, -244.0))
        # шнур от кольца под печать: пока цел, дверь не открывали
        if cord:
            for n, (lift, sag) in enumerate(((5.0, 9.0), (-6.0, 15.0))):
                points = [(714.4, y + (seam + sign * 25 - y) * t,
                           -233.0 + (-196.0 + lift + 233.0) * t - math.sin(math.pi * t) * sag)
                          for t in [i / 12.0 for i in range(13)]]
                verts, faces, uvs = tube(points, 1.3, 6)
                rope = make_mesh("SM_SealCord_%s%d" % (side, n), verts, faces, uvs, cord, nanite=False)
                part(leaf, rope, (0.0, 0.0, 0.0))
        for n, (dy, dz, long) in enumerate(((9, -31, 15), (19, -25, 9))):      # потёки
            part(leaf, BALL, (715.0, seam + sign * dy, -196 + dz - long / 3), (4, 5.5 - n, long), look=wax)


def lift_notes(b, found):
    """Записки лежат на том, что под ними, а не висят в воздухе."""
    paper = "/Game/Greybox/M_NoteSheet"
    for label in ("Quest_Note_Ledge", "Quest_Note_Works", "Quest_Note_Body"):
        note = found.get(label)
        if not note:
            continue
        at = note.get_actor_location()
        hit = surface((at.x, at.y, at.z + 45), (at.x, at.y, at.z - 250), [note])
        if not hit:
            continue
        note.modify()
        low = hit[2] + 1.2
        if hit[2] < 100:        # пол шахты неровный и выше своей коллизии (см. build_terrain.py)
            low += max(0.0, noise3(at.x / 65.0, at.y / 65.0, 1.0) - 0.45) * 13 + 1.0
        if label == "Quest_Note_Body":       # в штольне мокро: лист лежит на обломке доски
            b.box("Notes", (at.x - 24, at.x + 24), (at.y - 17, at.y + 17), (hit[2], low + 6), "Wood", solid=False)
            low += 7.0
        note.set_actor_location(unreal.Vector(at.x, at.y, low), False, False)
        note.set_actor_rotation(unreal.Rotator(pitch=0, yaw=rnd(len(label), 750) * 60 - 30, roll=0), False)
        for comp in note.get_components_by_class(unreal.StaticMeshComponent):
            comp.modify()
            comp.set_world_scale3d(unreal.Vector(0.3, 0.22, 0.006))
            comp.set_editor_property("receives_decals", False)     # лужа и кровь не закрашивают лист
            if has(paper):
                comp.set_editor_property("override_materials", [unreal.load_asset(paper)])
    ledge = found.get("Note_1_Ledge")
    if ledge:
        hide(ledge, collision=False)


def satchel(b, found):
    """Кожаная сумка казначея вместо мешка."""
    bag = found.get("Ilko_Bag")
    path = "/Game/Medieval_Assassin_Girl/Meshes/mech_separate/SKM_bag"
    if not bag or not has(path):
        return
    at = bag.get_actor_location()
    hide(bag, collision=False)
    actor = placed(b, "Bags", path, unreal.Rotator(pitch=0, yaw=35, roll=0))
    _, e = actor.get_actor_bounds(False)
    k = 62.0 / max(e.x * 2, e.y * 2, e.z * 2)
    actor.set_actor_scale3d(unreal.Vector(k, k, k))
    hit = surface((at.x, at.y, at.z + 60), (at.x, at.y, at.z - 200), [bag, actor])
    settle_at(actor, at.x, at.y, (hit[2] if hit else 0.0) - 1.0)


def grass_field(b):
    """Пучки травы и камешки по открытой земле. Всё в нескольких инстансированных компонентах."""
    meshes = [unreal.load_asset(p) for p in GRASS_CLUMPS if has(p)]
    stone = unreal.load_asset("/Game/Scene_OldMine/Assets/Megascans/3D_Assets/For_Tro_Rock_S_03/SM_For_Tro_Rock_S_03") \
        if HAS_MINE else None
    if not meshes:
        return
    spots = [[] for _ in meshes]
    pebbles = []
    i = 0
    for gx in range(-8800, 8800, 95):
        for gy in range(-3200, 7800, 95):
            i += 1
            x, y = gx + rnd(i, 760) * 90, gy + rnd(i, 761) * 90
            if abs(x) < 2250 or noise3(x / 520.0, y / 520.0, 4.0) < 0.47 or not clear_spot(x, y):
                continue
            z = ground(x, y)
            turn = unreal.Rotator(pitch=0, yaw=rnd(i, 762) * 360, roll=0)
            if stone and i % 23 == 0:
                size = 3 + rnd(i, 763) * 5
                pebbles.append(unreal.Transform(unreal.Vector(x, y, z - 4), turn, unreal.Vector(size, size, size)))
                continue
            size = 0.55 + rnd(i, 764) * 0.8
            spots[i % len(meshes)].append(unreal.Transform(unreal.Vector(x, y, z - 3), turn,
                                                           unreal.Vector(size, size, size)))
    holder = actors.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0))
    holder.set_actor_label("D_Grass_Field")
    holder.set_folder_path(FOLDER + "Grass")
    holder.set_editor_property("tags", [unreal.Name(TAG)])
    system = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    for mesh, list_ in zip(meshes + ([stone] if stone else []), spots + ([pebbles] if stone else [])):
        root = system.k2_gather_subobject_data_for_instance(holder)[0]
        params = unreal.AddNewSubobjectParams(parent_handle=root,
                                              new_class=unreal.HierarchicalInstancedStaticMeshComponent)
        handle = system.add_new_subobject(params)[0]
        data = system.k2_find_subobject_data_from_handle(handle)
        comp = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
        comp.set_static_mesh(mesh)
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("cast_shadow", False)
        comp.set_cull_distances(4500, 6000)
        comp.add_instances(list_, False, True)


def board_sheet(b):
    """Доска у заставы читается на [E]: тот же лист, что у записок."""
    b.n += 1
    note = actors.spawn_actor_from_class(unreal.load_class(None, "/Game/Blueprints/BP_Note.BP_Note_C"),
                                         unreal.Vector(2150, 385, 120))
    note.set_editor_property("NoteTitle", "Доска у заставы")
    note.set_editor_property("NoteText", "С воза — семь из десяти.\n\nМельник — семь мешков.\nВдова Ганна — три."
                             "\nУгольщик — пять.\nБочар — шесть.\n\nДетям вода бесплатно.")
    note.set_editor_property("Fact", "read_board")
    note.set_actor_label("D_Board_Read")
    note.set_folder_path(FOLDER + "Board")
    note.set_editor_property("tags", [unreal.Name(TAG)])
    for comp in note.get_components_by_class(unreal.StaticMeshComponent):
        comp.set_visibility(False)      # коллизию не трогать: по ней герой находит, что читать


def details(b, found):
    board_sheet(b)
    claws(b, found)
    puddles(b, found)
    lair(b, found)
    den(b, found)
    seal_and_rings(b, found)
    lift_notes(b, found)
    satchel(b, found)
    grass_field(b)
