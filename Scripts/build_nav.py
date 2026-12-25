"""Навигационная сетка для пути на миникарте.

Запуск: Tools -> Execute Python Script при открытой L_TollkeepersBridge,
после build_greybox.py. Повторный запуск безопасен (тег GB_Nav).
"""
import unreal

TAG = "GB_Nav"
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

for actor in actors.get_all_level_actors():
    if actor.actor_has_tag(TAG):
        actors.destroy_actor(actor)

# брус заставы держит героя, но не должен рвать путь на миникарте: застава на дороге, а не стена
for actor in actors.get_all_level_actors():
    if actor.get_actor_label() == "Toll_Beam":
        actor.static_mesh_component.set_editor_property("can_ever_affect_navigation", False)

volume = actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume, unreal.Vector(-1500, 0, 700))
volume.set_actor_label("Nav_Bounds")
volume.set_folder_path("Nav")
volume.set_editor_property("tags", [unreal.Name(TAG)])
# кисть объёма 200x200x200: вся карта с логовом внизу и уступом наверху
volume.set_actor_scale3d(unreal.Vector(80, 95, 18))
# навигация не замечает смену масштаба: регистрируем заново копией
copy = actors.duplicate_actor(volume)
actors.destroy_actor(volume)
copy.set_actor_location(unreal.Vector(-1500, 0, 700), False, False)
copy.set_actor_label("Nav_Bounds")
copy.set_folder_path("Nav")
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")

# между вторым и третьим пролётом подъёма сетка рвётся, хотя игрок проходит
link = actors.spawn_actor_from_class(unreal.NavLinkProxy, unreal.Vector(0, 0, 0))
point = unreal.NavigationLink()
point.set_editor_property("left", unreal.Vector(-2532, -3812, 1031))
point.set_editor_property("right", unreal.Vector(-2383, -3662, 1150))
point.set_editor_property("snap_radius", 80.0)
point.set_editor_property("snap_height", 120.0)
link.set_editor_property("point_links", [point])
bridge = actors.duplicate_actor(link)
actors.destroy_actor(link)
bridge.set_actor_location(unreal.Vector(0, 0, 0), False, False)
bridge.set_actor_label("Nav_Climb")
bridge.set_folder_path("Nav")
bridge.set_editor_property("tags", [unreal.Name(TAG)])
unreal.SystemLibrary.execute_console_command(world, "RebuildNavigation")
