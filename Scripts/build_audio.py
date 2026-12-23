"""Расстановка фоновых звуков по карте.

Запуск: Tools -> Execute Python Script при открытой L_TollkeepersBridge,
после import_sounds.py. Повторный запуск безопасен (тег GB_Audio).
Звуки боя, шагов и твари проигрывает BP_Audio, он ставится здесь же.
"""
import unreal

TAG = "GB_Audio"
SFX = "/Game/Audio/SFX/"

levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# зоны фона: (имя, звук, центр, полуразмеры коробки, затухание, громкость)
ZONES = (
    ("Amb_Wind", "SFX_Wind", (-2000, 2000, 200), (7200, 4500, 1200), 1200, 0.6),
    ("Amb_Cave", "SFX_Cave", (-200, -4900, 0), (2500, 1200, 500), 500, 0.8),
)
# источники в точке: (имя, звук, место, радиус полной громкости, затухание, громкость)
POINTS = (
    ("Snd_Campfire", "SFX_Fire", (2660, 440, 60), 150, 900, 0.9),
    ("Snd_River_Bridge", "SFX_River", (0, 500, -250), 600, 2200, 0.8),
    ("Snd_River_Falls", "SFX_River", (0, -3150, 100), 400, 1800, 1.0),
    ("Snd_River_Down", "SFX_River", (0, 4200, -300), 500, 2000, 0.7),
    ("Snd_Bells_Forest_1", "SFX_Bells", (2800, -1350, 110), 150, 1300, 0.8),
    ("Snd_Bells_Forest_2", "SFX_Bells", (4300, -1350, 110), 150, 1300, 0.7),
    ("Snd_Bells_Quarry", "SFX_Bells", (-3000, -4850, 220), 150, 1100, 0.6),
)


def register(actor, label):
    actor.set_actor_label(label)
    actor.set_folder_path("Audio")
    actor.set_editor_property("tags", [unreal.Name(TAG)])


def ambient(label, sound, location, volume, falloff, shape, extents, spatial):
    actor = actors.spawn_actor_from_class(unreal.AmbientSound, unreal.Vector(*location))
    register(actor, label)
    audio = actor.get_component_by_class(unreal.AudioComponent)
    audio.set_sound(unreal.load_asset(SFX + sound))
    audio.set_editor_property("volume_multiplier", volume)
    audio.set_editor_property("override_attenuation", True)
    settings = audio.get_editor_property("attenuation_overrides")
    settings.set_editor_property("attenuation_shape", shape)
    settings.set_editor_property("attenuation_shape_extents", unreal.Vector(*extents))
    settings.set_editor_property("falloff_distance", float(falloff))
    settings.set_editor_property("spatialize", spatial)
    audio.set_editor_property("attenuation_overrides", settings)


def build():
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)
    for label, sound, center, extents, falloff, volume in ZONES:
        ambient(label, sound, center, volume, falloff, unreal.AttenuationShape.BOX, extents, False)
    for label, sound, location, radius, falloff, volume in POINTS:
        ambient(label, sound, location, volume, falloff, unreal.AttenuationShape.SPHERE, (radius, 0, 0), True)
    director = unreal.load_class(None, "/Game/Blueprints/BP_Audio.BP_Audio_C")
    register(actors.spawn_actor_from_class(director, unreal.Vector(0, 0, 500)), "Audio_Director")
    levels.save_current_level()
    unreal.log("Звуки расставлены: %d" % (len(ZONES) + len(POINTS)))


build()
