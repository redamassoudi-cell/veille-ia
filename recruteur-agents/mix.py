"""Musique originale, bruitages et voix. Lit events.json (instants de l'image) et timing.json."""
import sys, os, json
import numpy as np
LIB = os.environ['LIB']; sys.path.insert(0, f'{LIB}/core/audio')
import sampler as S, sfx as X
import soundfile as sf
H = os.path.dirname(os.path.abspath(__file__))
TM = json.load(open(f'{H}/timing.json')); EV = json.load(open(f'{H}/events.json'))['ev']
L, C, END, DUR, B = TM['L'], TM['C'], TM['END'], TM['DUR'], TM['B']; SR = 48000; rg = np.random.default_rng(4)
s = lambda k: L[k][0]
e = lambda k: L[k][1]
cue = lambda k, i: [c for c in C if c['line'] == k][i]['t0']
REV = [x['t'] for x in EV if x['type'] == 'reveal'][0]
CLOSE = [x['t'] for x in EV if x['type'] == 'hub' and x['id'] == 'L'][0]
# sol majeur : G, D/F#, Em, C
CH = [[43, 50, 55, 59, 62], [42, 50, 57, 62, 66], [40, 47, 55, 59, 64], [48, 55, 60, 64, 67]]
bar = 4 * B; T0 = .6
chord = lambda t: CH[int(max(0, t - T0 + 1e-6) // bar) % 4]
M = []


def n(t, i, p, d, v, pan=0, g=1, **k):
    M.append(dict(t=round(float(max(0, t)), 4), inst=i, pitch=p, dur=d, vel=v, pan=pan, gain=g, **k))


on = lambda t, a, b: a - 1e-3 <= t < b - 1e-3
quiet = [(s('d') - .9, cue('d', 0) + 1.4), (s('e') - 1.1, s('e')), (e('i') + .5, s('j') + .3)]
hush = lambda t: any(a <= t < b for a, b in quiet)
# socle : violoncelles puis altos, un accord par mesure
for t in np.arange(T0, END - .1, bar):
    c = chord(t); lv = .30 if t < REV else .42 if t < s('d') else .3 if t < s('e') else .45 if t < s('h') else .36 if t < s('i') else .55
    if hush(t + .5): lv *= .45
    n(t, 'cellos', c[0], bar + .5, lv, .15, .42, attack=.5, release=.9); n(t, 'cellos', c[1], bar + .5, lv, .25, .32, attack=.6, release=.9)
    if t >= s('e') and not hush(t + .5):
        n(t, 'violas', c[3], bar + .5, lv, -.25, .34, attack=.6, release=.9); n(t, 'violas', c[4], bar + .5, lv * .9, -.35, .26, attack=.6, release=.9)
# ostinatos : une voix par ligne du plan
for i, t in enumerate(np.arange(T0, DUR - 1, B / 2)):
    c = chord(t); h = hush(t); k = i % 8
    if on(t, REV + .4, END - .3) and not h and not on(t, s('h') - .6, s('i')) and t < s('j'):
        n(t, 'marimba', [c[2], c[4], c[3], c[4], c[2] + 12, c[4], c[3], c[4]][k], .5, .5 if k % 4 == 0 else .34, -.35, .55)
    if (on(t, s('c'), s('d') - .9) or on(t, s('e'), s('h') - .6) or on(t, s('i'), e('i') + .4)) and k in (0, 3, 6):
        n(t, 'cellos_pizz', c[0], .6, .6, .2, .62)
    if on(t, cue('e', 4), s('h') - .6) or on(t, cue('i', 1), e('i') + .4):
        n(t, 'harp', c[[1, 2, 3, 4, 2, 3, 4, 3][k]] + 12, 1.2, .42, .4, .5)
    if on(t, s('h') - .6, s('i')) and k % 2 == 0: n(t, 'marimba', c[0] + 12, .3, .3, -.2, .4)
for t in np.arange(T0, DUR, bar):
    c = chord(t)
    if on(t, s('g') - bar / 2, s('h') - .6):
        n(t, 'flute', c[4] + 12, B * 2.6, .5, -.15, .3, attack=.08); n(t + 3 * B, 'flute', c[3] + 12, B * .95, .45, -.15, .26, attack=.05)
    if on(t, s('i') - bar / 2, e('i') + .3): n(t, 'horn', c[2], bar * .95, .5, .1, .34, attack=.12)
# ouverture : une note par ligne de la question, sans resolution
for i, p in enumerate([67, 71, 74, 78, 81]): n(s('a') - .35 + (e('a') - s('a') - .5) * i / 5, 'vibraphone', p, 2.2, .45, (-.3, .3)[i % 2], .55)


def motif(t, v=.6):   # deux notes, montantes
    n(t, 'glockenspiel', 86, 2, v, .15, .42, release=1.5); n(t + B * .5, 'glockenspiel', 91, 2.5, v * .9, -.1, .42, release=2)


motif(s('e') - .15); motif(s('g') - .3); motif(CLOSE + .38 + B, .5)
for i, p in enumerate([67, 71, 74, 79, 83, 86]): n(CLOSE + .38 + i * .06, 'harp', p, 2.5, .55, .3 - .1 * i, .5)
for i, p in enumerate([62, 67, 69]): n(s('j') + i * B, 'vibraphone', p, 2.6, .42, 0, .6)
# retour a la couverture
w = END + .55
for p, g in ((43, .5), (50, .42), (55, .4)): n(w, 'cellos', p, DUR - w - 1.6, .55, .1, g, attack=.12, release=1.5)
for p in (59, 62, 67): n(w, 'violas', p, DUR - w - 1.6, .5, -.2, .32, attack=.2, release=1.5)
n(w, 'horn', 62, 3.2, .5, .1, .3, attack=.1, release=1)
for i, p in enumerate([55, 62, 67, 71, 74, 79, 83, 86]): n(w + i * .075, 'harp', p, 3, .55, .4 - .1 * i, .5)
motif(w + 1.2, .55); motif(w + 3.6, .38)
# arrets et correspondances
ST = {'D': 'marimba', 'C': 'marimba', 'C2': 'marimba', 'A': 'glockenspiel', 'S': 'vibraphone', 'H': 'vibraphone'}; cnt = {}
for x in EV:
    if x['type'] == 'stop':
        i = ST[x['k']]; q = cnt[x['k']] = cnt.get(x['k'], -1) + 1; c = chord(x['t'])
        n(x['t'], i, c[2 + q % 3] + (24 if i == 'glockenspiel' else 12), 1.2, .62, (-.3, 0, .3)[q % 3], .36 if i == 'glockenspiel' else .6)
    if x['type'] == 'hub':
        c = chord(x['t']); n(x['t'], 'cellos_pizz', c[0], 1.2, .85, 0, .8); n(x['t'], 'vibraphone', c[4] + 12, 2, .5, .1, .5)
N = int(DUR * SR); mus = S.render(M, DUR, master=False)[:N]; mus = S.room(mus, .45, .22)
fx = np.zeros((N, 2), np.float32)


def felt(d):   # pointe feutre sur papier
    x = X.bp(X.noise(d), 1400, 5200); t = np.arange(len(x)) / SR
    return X.norm(x * (.7 + .3 * np.sin(2 * np.pi * 3.1 * t + np.sin(t * 5))) * np.clip(np.minimum(t / .15, (d - t) / .25), 0, 1))


def sweep(d, a, b):
    t = np.arange(int(d * SR)) / SR; f = a * (b / a) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.clip(np.minimum(t / .08, (d - t) / .12), 0, 1)


for x in EV:
    t, k = x['t'], x['type']
    if k == 'tip': X.add(fx, felt(min(x['d'], DUR - t - .1)), t, .035, {'D': -.2, 'C2': -.4, 'A': .3}.get(x['k'], 0))
    if k == 'hub': X.add(fx, X.thump(1, 62), t, .42); X.add(fx, X.pop(1), t, .07)
    if k == 'call': X.add(fx, X.step(1), t, .12, -.2); X.add(fx, X.whoosh(.35, 1), t - .1, .06, -.2)
    if k == 'plate':
        for i in range(6): X.add(fx, X.click(.8 + .1 * i, 1), t + .1 + i * .07, .07, -.4)
    if k == 'dots':
        for i in range(52): X.add(fx, X.click(1.5 + .5 * rg.random(), 1), t + i * .017, .035 + .02 * rg.random(), i / 26 - 1)
    if k == 'one': X.add(fx, X.ding(1), t, .13, .2); X.add(fx, X.thump(1, 55), t, .3)
    if k == 'bar': X.add(fx, sweep(x['d'], 196, 196 * (3 if x['d'] > 1.5 else 1.5)), t, .055)
    if k in ('reveal', 'wipe'): X.add(fx, X.whoosh(1.1, 1), t, .22); X.add(fx, X.thump(1, 50), t + .85, .3)
X.add(fx, X.norm(X.lp(X.noise(DUR), 900)), 0, .012)   # air de la piece
rms = lambda x: np.sqrt(np.mean(x ** 2)); mus *= .085 / rms(mus)
from scipy.ndimage import gaussian_filter1d   # main sur le curseur : les passages fins restent audibles au telephone
lv = np.sqrt(gaussian_filter1d((mus ** 2).mean(1)[::480], 150)) + .012; mus *= np.interp(np.arange(N), np.arange(len(lv)) * 480, (lv / .085) ** -.5)[:, None]
# voix : voice/<id>.wav, une par phrase ; absente, le film reste musical
voix = np.zeros((N, 2), np.float32); has = False
for l in L:
    f = f'{H}/voice/{l}.wav'
    if not os.path.exists(f): continue
    import soxr
    v, r = sf.read(f, dtype='float32'); v = v.mean(1) if v.ndim > 1 else v; v = soxr.resample(v, r, SR)
    v = X.compress(X.hp(v, 75), .18, 3); v *= .13 / (np.sqrt(np.mean(v[np.abs(v) > .02] ** 2)) + 1e-9); X.add(voix, v, L[l][0], .8); has = True
if has:
    from scipy.ndimage import uniform_filter1d
    # la musique s'efface des que la parole commence (anticipation .25 s) et se creuse dans la bande des consonnes
    act = np.convolve((np.abs(voix).max(1)[::480] > .01).astype(np.float32), np.ones(61), 'same') > 0
    g = np.interp(np.arange(N), np.arange(len(act)) * 480, np.clip(uniform_filter1d(act.astype(np.float32), 25), 0, 1))[:, None].astype(np.float32)
    for c in (0, 1): mus[:, c] -= .65 * g[:, 0] * X.bp(mus[:, c], 500, 4500)
    mus *= 1 - .85 * g; fx *= 1 - .84 * g
    sp = g[:, 0] > .99; print('voix / fond pendant la parole (dB) :', round(20 * np.log10(rms(voix[sp]) / rms((mus + fx)[sp])), 1))
out = mus + fx + voix
for c in (0, 1): out[:, c] = X.hp(out[:, c], 38)
f = int(1.4 * SR); out[-f:] *= (np.linspace(1, 0, f) ** 1.5)[:, None]
out = np.tanh(out * 1.05); sf.write(f'{H}/out/mix.wav', out * min(1, .89 / np.abs(out).max()), SR)
print('avec voix' if has else 'sans voix', 'niveau par 5 s :', [round(20 * np.log10(rms(out[int(t * SR):int((t + 5) * SR)]) + 1e-9), 1) for t in range(0, int(DUR) - 5, 5)])
