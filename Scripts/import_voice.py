"""Импорт озвучки: только громкость и подключение.

Шумоподавление и прочая чистка делаются заранее в Audacity; скрипт отрезает
только то, что до первого слова.

1. Положить исходные файлы (wav или mp3) в Saved/Voice/in. Имя = строка таблицы.
2. Tools -> Execute Python Script -> import_voice.py.

Тип реплики берётся из имени: bark_* - мысли вслух, shout_* - крик,
всё остальное - разговор. Обрабатываются всегда исходники, поэтому
повторный запуск не накладывает обработку дважды.
"""
import array
import math
import os
import wave

import unreal

# прибавка в dB сверх выровненного файла; менять здесь и запускать скрипт снова
BOOST = {
    "Thought": -10.0,  # про себя
    "Dialogue": -19.0, # разговор
    "Shout": -16.0,    # крик
}
SPEECH = -21.0         # общая громкость речи до прибавки
CEILING = -1.0         # пики выше этого мягко прижимаются

AUDIO = "/Game/Audio"
CHARACTER = "/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter.BP_ThirdPersonCharacter_C"
WORK = os.path.abspath(os.path.join(unreal.Paths.project_saved_dir(), "Voice"))
INBOX = os.path.join(WORK, "in")


def category(row):
    if row.startswith("bark_"):
        return "Thought"
    return "Shout" if row.startswith("shout_") else "Dialogue"


def db(value):
    return 20 * math.log10(max(value, 1e-9))


def speech_level(samples, block):
    """Громкость только там, где говорят: паузы тише пика на 25 dB не считаются."""
    powers = [sum(v * v for v in samples[i:i + block]) / block / 32768.0 ** 2
              for i in range(0, max(1, len(samples) - block), block)]
    gate = max(powers) * 10 ** (-25 / 10)
    voiced = [p for p in powers if p >= gate]
    return db(math.sqrt(sum(voiced) / len(voiced)))


def limit(x, ceiling):
    knee = ceiling * 0.75
    if abs(x) <= knee:
        return x
    over = knee + (ceiling - knee) * math.tanh((abs(x) - knee) / (ceiling - knee))
    return math.copysign(over, x)


def trim(signal, rate):
    """Отрезает всё до первого слова (щелчки, вдохи). Конец не трогает:
    тихие последние слоги легко принять за тишину."""
    block = rate // 50
    levels = [db(math.sqrt(sum(v * v for v in signal[i:i + block]) / block))
              for i in range(0, len(signal) - block, block)]
    gate = max(levels) - 18
    speech = [i for i in range(len(levels) - 4) if sum(x > gate for x in levels[i:i + 5]) >= 4]
    if not speech:
        return signal
    start = max(0, speech[0] * block - rate // 33)
    cut = signal[start:]
    fade = rate // 33
    for k in range(min(fade, len(cut))):
        cut[k] *= k / fade
        cut[-1 - k] *= k / fade
    return cut


def measure(signal, rate):
    samples = [v * 32768.0 for v in signal]
    return speech_level(samples, int(rate * 0.05))


def process_wav(source, target, boost):
    with wave.open(source) as f:
        params = f.getparams()
        samples = array.array("h", f.readframes(f.getnframes()))
    if params.sampwidth != 2 or params.nchannels != 1:
        raise RuntimeError("Нужен 16-битный моно звук: " + source)
    rate = params.framerate
    signal = [v / 32768.0 for v in samples]
    before = measure(signal, rate)
    ceiling = 10 ** (CEILING / 20)
    signal = trim(signal, rate)
    # все реплики приводятся к одной громкости речи, BOOST отсчитывается от неё
    match = 10 ** ((SPEECH - measure(signal, rate)) / 20)
    signal = [limit(v * match, ceiling) for v in signal]
    gain = 10 ** (boost / 20)
    signal = [limit(v * gain, ceiling) for v in signal]
    with wave.open(target, "wb") as f:
        f.setparams(params)
        f.writeframes(array.array("h", (int(v * 32767) for v in signal)).tobytes())
    return before, measure(signal, rate)


def import_file(path, name):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = AUDIO
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return unreal.load_asset(AUDIO + "/" + name)


def export_wav(sound, path):
    task = unreal.AssetExportTask()
    task.object = sound
    task.filename = path
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    if not unreal.Exporter.run_asset_export_task(task):
        raise RuntimeError("Не удалось прочитать звук " + sound.get_name())


def sound_class(kind):
    path = "%s/SC_Voice%s" % (AUDIO, kind)
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        "SC_Voice" + kind, AUDIO, unreal.SoundClass, unreal.SoundClassFactory())
    unreal.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False)
    return asset


def process(row, sound):
    """Обработать загруженный исходник и записать результат в VO_<row>."""
    raw = os.path.join(WORK, row + "_raw.wav")
    fixed = os.path.join(WORK, row + ".wav")
    export_wav(sound, raw)
    kind = category(row)
    before, after = process_wav(raw, fixed, BOOST[kind])
    voice = import_file(fixed, "VO_" + row)
    voice.set_editor_property("sound_class_object", sound_class(kind))
    unreal.EditorAssetLibrary.save_loaded_asset(voice, only_if_is_dirty=False)
    unreal.log("%s (%s): громче на %.1f dB" % (row, kind, after - before))
    return voice, (row, kind, round(after - before, 1))


def build():
    os.makedirs(INBOX, exist_ok=True)
    jobs = {}
    for name in sorted(os.listdir(INBOX)):
        row, ext = os.path.splitext(name)
        if ext.lower() in (".wav", ".mp3"):
            jobs[row] = import_file(os.path.join(INBOX, name), "VO_" + row)
    if not jobs:
        unreal.log_warning("В %s нет файлов" % INBOX)
        return []

    results = [process(row, sound) for row, sound in jobs.items()]

    # подключить к персонажу: реплика находится по имени VO_<строка>
    character = unreal.get_default_object(unreal.load_class(None, CHARACTER))
    lines = {v.get_name(): v for v in character.get_editor_property("VoiceLines")}
    lines.update({voice.get_name(): voice for voice, _info in results})
    character.set_editor_property("VoiceLines", list(lines.values()))
    unreal.EditorAssetLibrary.save_asset(CHARACTER.split(".")[0], only_if_is_dirty=False)
    return [info for _voice, info in results]


report = build()
