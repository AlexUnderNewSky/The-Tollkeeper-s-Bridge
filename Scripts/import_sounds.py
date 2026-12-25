"""Импорт звуков: петли для фона, выровненная громкость, связка колокольчиков.

1. Скачанные архивы и файлы положить в Saved/Sounds (в Git не попадают).
2. Tools -> Execute Python Script -> import_sounds.py.

Источники (CC0): OpenGameArt - wind, fireplace sound loop, sea and river wave
sounds, loopable dungeon ambience, 80 CC0 creature SFX 1 и 2; Kenney RPG Audio.
"""
import array
import math
import os
import random
import wave
import zipfile

import unreal

AUDIO = "/Game/Audio/SFX"
INBOX = os.path.abspath(os.path.join(unreal.Paths.project_saved_dir(), "Sounds"))
WORK = os.path.join(INBOX, "out")

# фон: имя -> (файл, откуда брать (с), длина петли (с), громкость RMS dB)
LOOPS = {
    "SFX_Wind": ("wind.zip:wind/Wind.ogg", 0.0, 30.0, -28.0),
    "SFX_River": ("VistulaShort.mp3", 20.0, 45.0, -24.0),
    "SFX_Fire": ("fire.wav", 2.0, 30.0, -22.0),
    "SFX_Cave": ("dungeon_ambient_1.ogg", 0.0, 60.0, -28.0),
}

# разовые: имя -> файл; все приводятся к пику -3 dB
CREATURE1 = "80-CC0-creature-SFX.zip:"
CREATURE2 = "80-CC0-creature-sfx-2.zip:"
KENNEY = "kenney_rpg-audio.zip:Audio/"
SHOTS = {
    "SFX_Beast_Breath": CREATURE1 + "breath.ogg",
    "SFX_Beast_Roar": CREATURE2 + "roar_05.ogg",
    "SFX_Beast_Attack": CREATURE2 + "attack_02.ogg",
    "SFX_Beast_Hurt": CREATURE1 + "hurt_01.ogg",
    "SFX_Swing": KENNEY + "knifeSlice.ogg",
    "SFX_Hit": KENNEY + "chop.ogg",
    "SFX_Dodge": KENNEY + "cloth1.ogg",
    "SFX_Bandage": KENNEY + "clothBelt.ogg",
    "SFX_FireFlask": KENNEY + "metalClick.ogg",
    "SFX_Page": KENNEY + "bookFlip1.ogg",
    "SFX_Coins": KENNEY + "handleCoins.ogg",
    "SFX_Latch": KENNEY + "metalLatch.ogg",
}
SHOTS.update({"SFX_Step_%d" % i: KENNEY + "footstep0%d.ogg" % i for i in range(6)})
BELL_PARTS = ("metalClick.ogg", "metalLatch.ogg", "metalPot1.ogg", "metalPot3.ogg")


def source_path(spec):
    """Путь к файлу на диске; из архива достаётся только нужный файл."""
    if ":" not in spec:
        return os.path.join(INBOX, spec)
    archive, member = spec.split(":")
    target = os.path.join(WORK, "src", os.path.basename(member))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with zipfile.ZipFile(os.path.join(INBOX, archive)) as z, open(target, "wb") as f:
        f.write(z.read(member))
    return target


def import_file(path, name, folder=AUDIO):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return unreal.load_asset(folder + "/" + name)


def read_mono(spec, name):
    """Любой формат -> моно 16 бит через редактор: ffmpeg не нужен."""
    sound = import_file(source_path(spec), "Raw_" + name, AUDIO + "/Raw")
    raw = os.path.join(WORK, name + "_raw.wav")
    task = unreal.AssetExportTask()
    task.object = sound
    task.filename = raw
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError("Не удалось прочитать " + spec)
    unreal.EditorAssetLibrary.delete_asset(AUDIO + "/Raw/Raw_" + name)
    with wave.open(raw) as f:
        rate, channels = f.getframerate(), f.getnchannels()
        data = array.array("h", f.readframes(f.getnframes()))
    mono = [sum(data[i:i + channels]) / channels / 32768.0 for i in range(0, len(data), channels)]
    return mono, rate


def save(name, signal, rate, looping=False):
    path = os.path.join(WORK, name + ".wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(array.array("h", (int(max(-1.0, min(1.0, v)) * 32767) for v in signal)).tobytes())
    sound = import_file(path, name)
    sound.set_editor_property("looping", looping)
    unreal.EditorAssetLibrary.save_loaded_asset(sound, only_if_is_dirty=False)
    return len(signal) / rate


def loop(signal, rate, start, length):
    """Бесшовная петля: хвост плавно переходит в начало."""
    signal = signal[int(start * rate):]
    fade = min(int(2.0 * rate), len(signal) // 4)
    size = min(int(length * rate), len(signal) - fade)
    out = signal[:size]
    for i in range(fade):
        t = i / fade * math.pi / 2
        out[i] = signal[i] * math.sin(t) + signal[size + i] * math.cos(t)
    return out


def rms_to(signal, target):
    rms = math.sqrt(sum(v * v for v in signal) / len(signal)) or 1.0
    gain = 10 ** (target / 20) / rms
    peak = max(map(abs, signal)) or 1.0
    gain = min(gain, 0.95 / peak)
    return [v * gain for v in signal]


def peak_to(signal, target=-3.0):
    peak = max(map(abs, signal)) or 1.0
    return [v * 10 ** (target / 20) / peak for v in signal]


def bells():
    """Ржавая связка на верёвке: редкие пачки коротких высоких звяканий."""
    parts, rate = [], 44100
    for i, name in enumerate(BELL_PARTS):
        signal, rate = read_mono(KENNEY + name, "bell_%d" % i)
        parts.append(peak_to(signal))
    rng = random.Random(7)
    out = [0.0] * int(16 * rate)
    for start in (0.4, 6.8, 11.5):
        t = start
        for _hit in range(rng.randint(5, 9)):
            part = rng.choice(parts)
            pitch, level = rng.uniform(1.9, 2.7), rng.uniform(0.25, 0.8)
            at, size = int(t * rate), int(len(part) / pitch)
            for k in range(min(size, len(out) - at)):
                out[at + k] += part[int(k * pitch)] * level * math.exp(-4.0 * k / size)
            t += rng.uniform(0.05, 0.22)
    return peak_to(out, -6.0), rate


def note(out, rate, freq, start, length, level, partials, decay):
    """Добавить ноту: набор гармоник с мягкой атакой и затуханием."""
    at = int(start * rate)
    for k in range(min(int(length * rate), len(out) - at)):
        t = k / rate
        envelope = min(1.0, t / 0.025) * math.exp(-decay * t) * min(1.0, (length - t) / 0.08)
        out[at + k] += level * envelope * sum(
            a * math.sin(2 * math.pi * freq * m * t) for m, a in partials)


def echo(out, rate):
    for delay, level in ((0.11, 0.25), (0.23, 0.14)):
        step = int(delay * rate)
        for k in range(len(out) - 1, step - 1, -1):
            out[k] += out[k - step] * level
    return out


def jingles():
    """Три сигнала квеста, синтезированы здесь: лицензии не нужны."""
    rate = 44100
    soft = ((1, 1.0), (2, 0.25), (2.76, 0.12))
    horn = ((1, 1.0), (2, 0.6), (3, 0.42), (4, 0.25), (5, 0.15), (6, 0.08))

    update = [0.0] * int(1.1 * rate)            # запись в журнале: два коротких удара
    note(update, rate, 659.3, 0.0, 0.5, 0.5, soft, 6.0)
    note(update, rate, 880.0, 0.14, 0.9, 0.5, soft, 4.0)

    branch = [0.0] * int(2.4 * rate)            # ветка закрыта: взлёт вверх
    for i, freq in enumerate((261.6, 329.6, 392.0)):
        note(branch, rate, freq, i * 0.13, 0.3, 0.35, horn, 3.0)
    for freq in (523.3, 392.0, 329.6):
        note(branch, rate, freq, 0.39, 1.7, 0.28, horn, 1.3)

    final = [0.0] * int(5.0 * rate)             # конец квеста: фанфара с ударом
    for freq, start, length in ((196.0, 0.0, 0.3), (261.6, 0.28, 0.3), (329.6, 0.56, 0.3), (392.0, 0.84, 0.55)):
        note(final, rate, freq, start, length, 0.4, horn, 1.5)
        note(final, rate, freq / 2, start, length, 0.2, horn, 1.5)
    for freq in (130.8, 261.6, 392.0, 523.3, 659.3):
        note(final, rate, freq, 1.45, 3.3, 0.22, horn, 0.8)
    rng = random.Random(3)
    for hit in (0.0, 0.84, 1.45):
        note(final, rate, 62.0, hit, 0.9, 0.9, ((1, 1.0), (1.5, 0.4)), 6.0)
        at = int(hit * rate)
        for k in range(int(0.25 * rate)):
            final[at + k] += rng.uniform(-1, 1) * 0.12 * math.exp(-18.0 * k / rate)

    for name, signal, level in (("SFX_Quest_Update", update, -9.0),
                                ("SFX_Quest_Branch", branch, -5.0),
                                ("SFX_Quest_Done", final, -2.0)):
        save(name, peak_to(echo(signal, rate), level), rate)


def stretch(signal, start_speed, end_speed):
    """Проиграть с плавно меняющейся скоростью: ниже 1 - ниже и длиннее."""
    out, t = [], 0.0
    while t < len(signal) - 1:
        i = int(t)
        out.append(signal[i] + (signal[i + 1] - signal[i]) * (t - i))
        t += start_speed + (end_speed - start_speed) * t / len(signal)
    return out


def mix(out, part, rate, start, level):
    at = int(start * rate)
    fade = min(int(0.04 * rate), len(part) // 4) or 1
    for k in range(min(len(part), len(out) - at)):
        out[at + k] += part[k] * level * min(1.0, k / fade, (len(part) - k) / fade)


def death():
    """Смерть твари: протяжный рык, уходящий вниз, хрип, последний выдох и гул горы."""
    roar, rate = read_mono(CREATURE2 + "roar_05.ogg", "die_roar")
    hurt, _ = read_mono(CREATURE1 + "hurt_01.ogg", "die_hurt")
    breath, _ = read_mono(CREATURE1 + "breath.ogg", "die_breath")
    roar, hurt, breath = peak_to(roar, 0.0), peak_to(hurt, 0.0), peak_to(breath, 0.0)
    out = [0.0] * int(6.5 * rate)
    mix(out, stretch(hurt, 0.62, 0.36), rate, 0.0, 0.9)     # вскрик, который проседает
    mix(out, stretch(roar, 0.55, 0.28), rate, 0.25, 0.85)   # долгий низкий стон
    mix(out, stretch(roar, 0.92, 0.5), rate, 0.35, 0.3)     # второй голос в разлад
    rattle = stretch(breath, 0.5, 0.3)                      # булькающий хрип
    rattle = [v * (0.55 + 0.45 * math.sin(2 * math.pi * 17.0 * k / rate)) for k, v in enumerate(rattle)]
    mix(out, rattle, rate, 2.3, 0.7)
    mix(out, stretch(breath, 0.45, 0.25), rate, 3.9, 0.45)  # последний выдох
    rng, low = random.Random(11), 0.0
    for k in range(len(out)):                               # гул под всем этим
        t = k / rate
        low += (rng.uniform(-1, 1) - low) * 0.006
        out[k] += (low * 2.2 + 0.18 * math.sin(2 * math.pi * (44.0 - 2.5 * t) * t)) * min(1.0, t / 0.4) * math.exp(-0.45 * t)
    for delay, level in ((0.17, 0.3), (0.31, 0.22), (0.53, 0.16)):   # эхо пещеры
        step = int(delay * rate)
        for k in range(step, len(out)):
            out[k] += out[k - step] * level
    tail = int(1.2 * rate)
    for k in range(tail):
        out[len(out) - tail + k] *= 1.0 - k / tail
    return save("SFX_Beast_Die", peak_to(out, -1.0), rate)


def rune_sound():
    """Знак огня: шорох черчения, затем глухой выброс пламени. Синтез, без лицензий."""
    rate, rng = 44100, random.Random(5)
    out, low = [0.0] * int(2.0 * rate), 0.0
    for k in range(len(out)):
        t = k / rate
        low += (rng.uniform(-1, 1) - low) * (0.02 + 0.25 * min(1.0, t))
        draw = low * 0.6 * min(1.0, t / 0.15) * (1.0 if t < 1.0 else math.exp(-9.0 * (t - 1.0)))
        hum = 0.22 * math.sin(2 * math.pi * (180 + 260 * min(t, 1.0)) * t) * min(1.0, t / 0.3) * (t < 1.02)
        burst = 0.0
        if t >= 1.0:
            burst = (low * 2.4 + 0.6 * math.sin(2 * math.pi * 62 * (t - 1.0))) * math.exp(-3.5 * (t - 1.0))
        out[k] = draw + hum + burst
    return save("SFX_Rune", peak_to(out, -4.0), rate)


def attenuation(name, radius, falloff):
    path = "/Game/Audio/" + name
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, "/Game/Audio", unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    asset = unreal.load_asset(path)
    settings = asset.get_editor_property("attenuation")
    settings.set_editor_property("attenuation_shape_extents", unreal.Vector(radius, 0, 0))
    settings.set_editor_property("falloff_distance", float(falloff))
    asset.set_editor_property("attenuation", settings)
    unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)
    return asset


def beast_attenuation():
    """SA_World - тварь внутри горы; SA_Rope - её дыхание снаружи, только у верёвки.
    Откуда играть дыхание, решает BP_Audio."""
    world = attenuation("SA_World", 950, 950)
    attenuation("SA_Rope", 300, 450)
    for name in SHOTS:
        if name.startswith("SFX_Beast_"):
            sound = unreal.load_asset(AUDIO + "/" + name)
            sound.set_editor_property("attenuation_settings", world)
            unreal.EditorAssetLibrary.save_loaded_asset(sound, only_if_is_dirty=False)


def build():
    os.makedirs(WORK, exist_ok=True)
    report = []
    for name, (spec, start, length, level) in LOOPS.items():
        signal, rate = read_mono(spec, name)
        seconds = save(name, rms_to(loop(signal, rate, start, length), level), rate, looping=True)
        report.append("%s %.1f c" % (name, seconds))
    for name, spec in SHOTS.items():
        signal, rate = read_mono(spec, name)
        report.append("%s %.2f c" % (name, save(name, peak_to(signal), rate)))
    death()
    rune_sound()
    signal, rate = bells()
    save("SFX_Bells", signal, rate, looping=True)
    jingles()
    beast_attenuation()
    unreal.EditorAssetLibrary.delete_directory(AUDIO + "/Raw")
    unreal.log("Звуки импортированы: " + ", ".join(report))
    return report


report = build()
