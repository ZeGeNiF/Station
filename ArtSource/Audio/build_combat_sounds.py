# Боевые звуки Station: только настоящие CC0-записи из Assets/Audio/Sounds, без синтеза и эха.
# Запуск: blender -b --factory-startup --python ArtSource/Audio/build_combat_sounds.py
import aud, numpy as np, os, wave, base64, glob
SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
SND = os.path.join(HERE, "..", "..", "Assets", "Audio", "Sounds")
OUT = os.path.join(HERE, "preview")
I, C, S, L = "Impacts/", "Creatures/", "SciFi/", "Loops/"

def load(rel, pitch=1.0):
    s = aud.Sound(os.path.join(SND, rel + ".ogg")); rate = s.specs[0]
    d = np.asarray(s.data(), dtype=np.float64)
    d = d.mean(axis=1) if d.ndim > 1 else d
    d = np.interp(np.linspace(0, len(d) - 1, int(len(d) * SR / rate / pitch)), np.arange(len(d)), d)
    return d / (np.abs(d).max() + 1e-9)

# Слои: (запись, высота, громкость, сдвиг в секундах). sec — жёсткая длина, хвост плавно гаснет.
def build(name, title, sec, level, layers):
    o = np.zeros(int(sec * SR))
    for rel, pitch, gain, at in layers:
        x = load(rel, pitch); i = int(at * SR); x = x[:len(o) - i]; o[i:i + len(x)] += x * gain
    f = int(sec * SR * .35); o[-f:] *= np.linspace(1, 0, f) ** 1.5
    # Громкость равняем по самым громким 50 мс, пик не выше 0.7.
    w = int(.05 * SR); loud = np.sqrt(np.convolve(o ** 2, np.ones(w) / w, "valid").max())
    o *= min(level / loud, .7 / np.abs(o).max())
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes((o * 32767).astype("<i2").tobytes())
    e = np.cumsum(o ** 2) / (o ** 2).sum()
    print(f"SND {name:16s} {sec:.2f}s 95%={np.searchsorted(e, .95)/SR:.2f}s loud={np.sqrt(np.convolve(o**2, np.ones(w)/w, 'valid').max()):.2f} peak={np.abs(o).max():.2f}")
    return name, title

for p in glob.glob(os.path.join(OUT, "*.wav")): os.remove(p)
A = [
 build("hit_1", "Удар рукой или ногой, вариант 1", .30, .17, [(I+"impactPunch_medium_002", .95, 1, 0), (I+"impactPlate_light_001", .9, .25, 0)]),
 build("hit_2", "Удар рукой или ногой, вариант 2", .30, .17, [(I+"impactPunch_medium_003", 1, 1, 0), (I+"impactPlate_light_003", .85, .25, 0)]),
 build("hit_3", "Удар рукой или ногой, вариант 3", .30, .17, [(I+"impactPunch_medium_004", .9, 1, 0), (I+"impactMetal_medium_004", .8, .2, 0)]),
 build("finisher", "Последний удар комбо", .45, .21, [(I+"impactPunch_heavy_001", .85, 1, 0), (I+"impactPlate_medium_000", .8, .45, 0), (I+"impactWood_heavy_002", .9, .35, .01)]),
 build("hammer", "Молот", .50, .22, [(I+"impactMetal_medium_003", .6, .8, 0), (I+"impactPunch_heavy_003", .75, 1, 0), (S+"impactMetal_004", .85, .5, 0)]),
 build("saw_cut", "Пила режет (временная запись из проекта)", 1.3, .13, [(L+"saw", 1.25, 1, 0), (S+"slime_001", 1, .25, .05)]),
 build("saw_armor", "Пила отскочила от брони", .40, .17, [(I+"impactMetal_light_003", 1.1, .8, 0), (I+"impactMetal_light_000", .85, .6, .045), (I+"impactPlate_medium_001", 1.1, .8, 0)]),
 build("armor", "Удар не пробил броню босса", .35, .16, [(I+"impactPlate_medium_001", .8, 1, 0), (I+"impactMetal_medium_000", .8, .6, 0)]),
 build("explosion", "Взрывная модификация", .95, .24, [(S+"explosionCrunch_000", .9, 1, 0), (S+"explosionCrunch_002", 1.2, .35, 0)]),
 build("roar_1", "Рёв босса, вариант 1", 1.5, .20, [(C+"monster_06", .55, 1, 0), (C+"troll_02", .55, .5, .05)]),
 build("roar_2", "Рёв босса, вариант 2", 1.3, .20, [(C+"roar_03", .45, 1, 0), (C+"monster_03", .6, .7, .04)]),
 build("slam", "Удар босса по полу", .75, .24, [(I+"impactMining_002", .7, 1, 0), (I+"impactPlate_heavy_000", .7, .7, 0), (S+"explosionCrunch_002", 1, .25, .01)]),
]
def b64(p): return base64.b64encode(open(p, "rb").read()).decode()
rows = "".join(f'<div class="r"><span>{t}</span><audio controls src="data:audio/wav;base64,{b64(os.path.join(OUT, n + ".wav"))}"></audio></div>' for n, t in A)
open(os.path.join(OUT, "послушать.html"), "w", encoding="utf-8").write(f'''<!DOCTYPE html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Звуки боя, версия 2</title><style>body{{background:#15171c;color:#e8e6e1;font:16px/1.4 system-ui,sans-serif;max-width:680px;margin:32px auto;padding:0 16px}}h1{{font-size:22px}}.r{{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;justify-content:space-between;padding:10px 0;border-bottom:1px solid #30343d}}</style><h1>Звуки боя, версия 2</h1>{rows}</html>''')
