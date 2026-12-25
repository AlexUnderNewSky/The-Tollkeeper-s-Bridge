"""Делает морф открытого рта (jawOpen) персонажам, у которых его нет.

Запуск: Tools -> Execute Python Script. Меняет модели из паков Viking и
Elf_Blacksmith (в репозиторий они не идут), поэтому после свежей установки
паков скрипт нужно запустить ещё раз. Повторный запуск перезаписывает морф.
"""
import math

import unreal

NAME = "jawOpen"
AU = unreal.GeometryScript_AssetUtils
MQ = unreal.GeometryScript_MeshQueries


def smooth(a, b, v):
    u = max(0.0, min(1.0, (v - a) / (b - a)))
    return u * u * (3 - 2 * u)


def load(path):
    mesh = unreal.load_asset(path)
    dyn = unreal.DynamicMesh()
    AU.copy_mesh_from_skeletal_mesh(mesh, dyn, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD())
    found = MQ.get_all_vertex_positions(dyn, False)
    listed = [x for x in found if isinstance(x, unreal.GeometryScriptVectorList)][0]
    points = [(v.x, v.y, v.z) for v in unreal.GeometryScript_List.convert_vector_list_to_array(listed)]
    return mesh, dyn, points


def jaw_turn(point, pivot, degrees):
    """Опускает точку вокруг оси челюсти (модель смотрит по +Y)."""
    a = math.radians(degrees)
    y, z = point[1] - pivot[1], point[2] - pivot[2]
    return (point[0], pivot[1] + y * math.cos(a) + z * math.sin(a), pivot[2] - y * math.sin(a) + z * math.cos(a))


def save(mesh, dyn, moved):
    for i, p in moved.items():
        unreal.GeometryScript_MeshEdits.set_vertex_position(dyn, i, unreal.Vector(*p), True)
    options = unreal.GeometryScriptCopyMorphTargetToAssetOptions()
    options.set_editor_property("overwrite_existing_target", True)
    AU.copy_morph_target_to_skeletal_mesh(dyn, mesh, NAME, options, unreal.GeometryScriptMeshWriteLOD())
    unreal.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False)
    for slot in mesh.materials:      # без этой галочки морф в игре не виден
        base = slot.material_interface.get_base_material()
        if not base.get_editor_property("used_with_morph_targets"):
            unreal.MaterialEditingLibrary.set_base_material_usage(
                base, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS)
            unreal.EditorAssetLibrary.save_loaded_asset(base, only_if_is_dirty=False)
    unreal.log("%s: морф %s, сдвинуто вершин %d" % (mesh.get_name(), NAME, len(moved)))


def viking():
    """Костей и весов челюсти нет: берём всё ниже линии губ (z = 164.7).

    Полости рта у модели тоже нет, поэтому переход мягкий: челюсть с бородой
    уходит вниз, а губа только чуть тянется и не рвётся.
    """
    path = "/Game/Viking/Mesh/SK_Viking"
    mesh, dyn, points = load(path)
    # у этой модели морф не привязывается к LOD0, пока геометрию не записать заново
    AU.copy_mesh_to_skeletal_mesh(dyn, mesh, unreal.GeometryScriptCopyMeshToAssetOptions(),
                                  unreal.GeometryScriptMeshWriteLOD())
    mesh, dyn, points = load(path)
    face = set()
    for t in range(MQ.get_num_triangle_i_ds(dyn)):
        material = unreal.GeometryScript_Materials.get_triangle_material_id(dyn, t)
        material = material[0] if isinstance(material, tuple) else material
        if material in (0, 1, 4):   # волосы, мех бороды, кожа головы
            tri = MQ.get_triangle_indices(dyn, t)
            tri = tri[0] if isinstance(tri, tuple) else tri
            face.update((tri.x, tri.y, tri.z))
    moved = {}
    for i in face:
        x, y, z = points[i]
        if not (146.0 < z < 164.8 and y > 3.0 and abs(x) < 6.5):
            continue
        weight = ((1 - smooth(162.6, 164.8, z)) * (1 - smooth(1.6, 5.5, abs(x)))
                  * smooth(4.0, 9.0, y) * smooth(146.0, 157.0, z))
        if weight > 0.01:
            moved[i] = jaw_turn(points[i], (0.0, 0.0, 166.0), 7.0 * weight)
    save(mesh, dyn, moved)


def elf():
    """У эльфа есть кость челюсти: берём её веса."""
    mesh, dyn, points = load("/Game/Elf_Blacksmith/Mesh/SeparatedMesh/Body/SK_head")
    probe = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(
        unreal.SkeletalMeshActor, unreal.Vector(0, 0, 9000))
    comp = probe.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(mesh)
    jaw = {comp.get_bone_index("jaw_jnt"), comp.get_bone_index("jaw_jnt_01")}
    pivot = comp.get_socket_transform("jaw_jnt", unreal.RelativeTransformSpace.RTS_COMPONENT).translation
    unreal.get_editor_subsystem(unreal.EditorActorSubsystem).destroy_actor(probe)
    moved = {}
    for i in range(len(points)):
        found = unreal.GeometryScript_BoneWeights.get_vertex_bone_weights(dyn, i)
        weights = [x for x in found if isinstance(x, unreal.Array)]
        if not weights:
            continue
        weight = sum(w.weight for w in weights[0] if w.bone_index in jaw)
        if weight > 0.01:
            moved[i] = jaw_turn(points[i], (0.0, pivot.y, pivot.z), 9.0 * min(1.0, weight))
    save(mesh, dyn, moved)


def marta():
    """Морфы у головы уже есть, не хватает только галочки у материалов."""
    mesh = unreal.load_asset("/Game/Medieval_Assassin_Girl/Meshes/mech_separate/SKM_head")
    for slot in mesh.materials:
        base = slot.material_interface.get_base_material()
        if not base.get_editor_property("used_with_morph_targets"):
            unreal.MaterialEditingLibrary.set_base_material_usage(
                base, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS)
            unreal.EditorAssetLibrary.save_loaded_asset(base, only_if_is_dirty=False)


viking()
elf()
marta()
