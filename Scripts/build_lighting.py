"""Свет и туман: вечер перед закатом, дымка над рекой, тёмная каменоломня.

Запуск: Tools -> Execute Python Script при открытой L_TollkeepersBridge.
Запускать после build_greybox.py: тот заново создаёт лампы каменоломни.
Повторный запуск безопасен: свои объекты (тег GB_Light) строятся заново.
"""
import unreal

TAG = "GB_Light"
FIRE = unreal.LinearColor(1.0, 0.5, 0.18, 1.0)
LAMP = unreal.LinearColor(1.0, 0.7, 0.46, 1.0)    # под землёй: приглушённый огонь

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cube = unreal.load_asset("/Engine/BasicShapes/Cube")

# лампы greybox: имя -> яркость (кд). Ярче там, куда надо идти.
MINE = {
    "Quarry_Light_1": 5.0,    # штольня от входа
    "Quarry_Light_2": 4.0,    # старая выработка
    "Quarry_Light_3": 2.0,    # грот
    "Quarry_Light_4": 3.0,    # затопленная штольня
    "Quarry_Light_5": 2.0,    # верхний зал
    "Quarry_Light_6": 6.0,    # спуск в логово
    "Quarry_Light_7": 1.0,    # тайный ход
    "Quarry_Light_8": 0.6,    # лаз
    "Quarry_Light_9": 1.5,    # обходные штреки
    "Quarry_Light_10": 1.5,
    "Quarry_Light_11": 2.5,   # склад
    "Lair_Light_1": 4.0,      # коридор
    "Lair_Light_2": 5.0,      # арена
    "Lair_Light_3": 5.0,
    "Lair_Light_4": 6.0,      # над сундуком
}

# фонари-ориентиры: (имя, x, y, z, яркость, радиус, виден ли сам фонарь)
LANTERNS = (
    ("Lantern_Mine_Door", -2860, -4830, 210, 10.0, 1100, True),
    ("Lantern_Barrier", 2035, -320, 230, 10.0, 900, True),
    ("Lantern_Fork", -4005, 420, 215, 8.0, 900, True),
    ("Lantern_Well", -5900, 2600, 250, 5.0, 800, True),
    ("Window_Herbalist", -4960, 7600, 180, 14.0, 900, False),
    ("Lantern_Herbalist_Door", -4740, 7445, 210, 8.0, 900, True),
    ("Window_House", -5250, 2040, 140, 3.0, 450, False),
)


def lantern_material():
    path = "/Game/Greybox/M_Lantern_Greybox"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "M_Lantern_Greybox", "/Game/Greybox", unreal.Material, unreal.MaterialFactoryNew())
    color = unreal.MaterialEditingLibrary.create_material_expression(
        material, unreal.MaterialExpressionConstant3Vector, -300, 0)
    color.set_editor_property("constant", unreal.LinearColor(6.0, 2.6, 0.7, 1))
    unreal.MaterialEditingLibrary.connect_material_property(
        color, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    unreal.MaterialEditingLibrary.recompile_material(material)
    unreal.EditorAssetLibrary.save_asset(path)
    return material


def register(actor, label):
    actor.set_actor_label(label)
    actor.set_folder_path("Lighting")
    actor.set_editor_property("tags", [unreal.Name(TAG)])


def tune_point(actor, candelas, radius, color=FIRE):
    light = actor.point_light_component
    light.set_mobility(unreal.ComponentMobility.MOVABLE)   # запекать свет не нужно
    light.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    light.set_intensity(candelas)
    light.set_light_color(color)
    light.set_attenuation_radius(radius)


def lantern(label, x, y, z, candelas, radius, visible):
    light = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(x, y, z))
    register(light, label)
    tune_point(light, candelas, radius)
    if visible:
        glow = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z + 18))
        register(glow, label + "_Glass")
        mesh = glow.static_mesh_component
        mesh.set_static_mesh(cube)
        mesh.set_material(0, lantern_material())
        mesh.set_collision_profile_name("NoCollision")
        mesh.set_editor_property("cast_shadow", False)
        glow.set_actor_scale3d(unreal.Vector(0.14, 0.14, 0.2))


def sky(found):
    sun = found["DirectionalLight"]
    sun.set_actor_rotation(unreal.Rotator(pitch=-12, yaw=55, roll=0), False)
    light = sun.get_component_by_class(unreal.DirectionalLightComponent)
    light.set_intensity(5.0)
    light.set_light_color(unreal.LinearColor(1.0, 0.74, 0.54, 1.0))

    ambient = found["SkyLight"].get_component_by_class(unreal.SkyLightComponent)
    ambient.set_editor_property("real_time_capture", True)
    ambient.set_intensity(1.3)
    ambient.set_light_color(unreal.LinearColor(0.5, 0.65, 1.0, 1.0))   # тени холоднее солнца

    # облака дороги для слабых ПК, небо и дымку даёт туман
    cloud = found["VolumetricCloud"].get_component_by_class(unreal.VolumetricCloudComponent)
    cloud.set_visibility(False)

    atmosphere = found["SkyAtmosphere"].get_component_by_class(unreal.SkyAtmosphereComponent)
    atmosphere.set_editor_property("rayleigh_scattering", unreal.LinearColor(0.3, 0.45, 0.8, 1.0))
    atmosphere.set_editor_property("rayleigh_scattering_scale", 0.033)
    atmosphere.set_editor_property("mie_scattering_scale", 0.02)

    fog_actor = found["ExponentialHeightFog"]
    fog_actor.set_actor_location(unreal.Vector(0, 0, -150), False, False)
    fog = fog_actor.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fog.set_editor_property("fog_density", 0.07)
    fog.set_editor_property("fog_height_falloff", 0.07)
    fog.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.17, 0.15, 0.18, 1.0))
    fog.set_editor_property("start_distance", 1500.0)
    fog.set_editor_property("fog_max_opacity", 1.0)
    fog.set_editor_property("enable_volumetric_fog", False)


def cave_grade():
    """Холод под землёй: не цветом ламп, а обработкой кадра внутри объёма каменоломни."""
    volume = actors.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(-200, -4900, 0))
    register(volume, "Cave_Grade")
    _, extent = volume.get_actor_bounds(False)
    volume.set_actor_scale3d(unreal.Vector(2600 / extent.x, 1300 / extent.y, 420 / extent.z))
    volume.set_editor_property("unbound", False)
    volume.set_editor_property("blend_radius", 600.0)     # холод наступает не рывком
    settings = volume.get_editor_property("settings")
    for name, value in (("white_temp", 4600.0),
                        ("color_saturation", unreal.Vector4(0.8, 0.8, 0.8, 1.0)),
                        ("color_gain_shadows", unreal.Vector4(0.88, 0.96, 1.12, 1.0))):
        settings.set_editor_property("override_" + name, True)
        settings.set_editor_property(name, value)
    volume.set_editor_property("settings", settings)


def build():
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)
    found = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    sky(found)
    for label, candelas in MINE.items():
        if label in found:
            tune_point(found[label], candelas, 900, LAMP)
    if "Campfire_Light" in found:
        tune_point(found["Campfire_Light"], 30.0, 1400)
    for row in LANTERNS:
        lantern(*row)
    cave_grade()
    levels.save_current_level()
    unreal.log("Свет настроен: %d фонарей" % len(LANTERNS))


build()
