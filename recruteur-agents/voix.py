"""Monte l'enregistrement de l'auteur : une phrase par fichier, pauses resserrees. python voix.py enregistrement.wav (48 kHz mono)"""
import sys, os, json, numpy as np, soundfile as sf
H = os.path.dirname(os.path.abspath(__file__)); x, r = sf.read(sys.argv[1]); assert r == 48000 and x.ndim == 1
def splice(x, a, b, n=int(.014 * 48000)):
    i, j0 = int(a * r), int(b * r); j = j0 + max(range(-240, 241, 2), key=lambda k: np.dot(x[i:i + n], x[j0 + k:j0 + k + n]) / (np.linalg.norm(x[j0 + k:j0 + k + n]) + 1e-9)); w = np.linspace(0, 1, n)
    return np.concatenate([x[:i], x[i:i + n] * (1 - w) + x[j:j + n] * w, x[j + n:]]), (j - i) / r
one, d = splice(x, 8.89, 9.20)   # premiere phrase : retire « agent »
# phrase : liste de morceaux [debut, fin, pause apres, nouveau sous titre ?]
P = {
 'a': [(8.39, 12.18 - d, 0, 1)], 'b': [(14.21, 16.19, 0, 1)],
 'c': [(17.99, 19.0, .4, 1), (19.61, 20.35, .45, 1), (21.02, 23.32, .22, 1), (23.9, 25.3, 0, 0)],
 'd': [(27.79, 30.82, .4, 1), (31.24, 32.23, .28, 1), (32.52, 33.61, 0, 0)],
 'e': [(47.05, 48.54, .55, 1), (49.34, 52.34, .55, 1), (53.16, 53.91, .26, 1), (54.19, 56.25, .45, 1), (56.9, 58.38, .27, 1), (58.66, 59.54, 0, 0)],
 'f': [(77.92, 80.82, .5, 1), (81.45, 82.79, .3, 1), (83.52, 84.22, .28, 0), (84.51, 85.64, .3, 1), (85.96, 86.96, 0, 0)],
 'g': [(94.0, 96.34, .5, 1), (97.18, 98.38, .6, 1), (99.34, 100.88, .3, 1), (101.41, 103.72, 0, 0)],
 'h': [(116.45, 117.72, .5, 1), (117.86, 121.57, .5, 1), (122.27, 123.82, .5, 1), (124.32, 125.36, 0, 1)],
 'i': [(127.03, 127.55, .24, 1), (127.79, 128.68, .28, 0), (128.97, 129.72, .4, 0), (130.34, 131.51, .28, 1), (131.8, 132.49, .24, 0), (132.73, 133.47, 0, 0)],
 'j': [(136.34, 136.72, .3, 1), (137.05, 138.49, 0, 0)]}
dur, ch = {}, {}
for k, L in P.items():
    s = one if k == 'a' else x; out = np.zeros(int(.08 * r)); ch[k] = []
    for a, b, p, new in L:
        if new: ch[k].append(0. if not ch[k] else round(len(out) / r - .08, 3))
        A, Z = int((a - .07) * r), int((b + (.06 if k == 'h' and b == 117.72 else .13)) * r); g = s[A:Z].copy(); n = int(.03 * r); g[:n] *= np.linspace(0, 1, n); g[-2 * n:] *= np.linspace(1, 0, 2 * n)
        at = max(0, len(out) - int(.07 * r)); buf = np.zeros(at + len(g)); buf[:len(out)] = out[:len(buf)]; buf[at:] += g; out = np.concatenate([buf, np.zeros(int(max(0, p - .13) * r))])
    sf.write(f'{H}/voice/{k}.wav', out, r); dur[k] = round(len(out) / r, 3)
json.dump(dur, open(f'{H}/voice/dur.json', 'w')); json.dump(ch, open(f'{H}/voice/chunks.json', 'w')); print(dur, sum(dur.values())); print(ch)
