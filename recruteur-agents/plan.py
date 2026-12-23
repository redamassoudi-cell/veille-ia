"""Voix -> minutage. Lit script.json et voice/dur.json (duree de chaque phrase), ecrit timing.json et les sous titres.
Chaque phrase demarre sur un temps de la musique (100 a la minute). Remplacer la voix = relancer ce script."""
import json, math, os
H = os.path.dirname(os.path.abspath(__file__)); B = .6
S = json.load(open(f'{H}/script.json')); D = json.load(open(f'{H}/voice/dur.json'))
CH = json.load(open(f'{H}/voice/chunks.json')) if os.path.exists(f'{H}/voice/chunks.json') else {}
t = 0; L = {}; C = []
for l in S:
    s = math.ceil((t + l['gap']) / B - 1e-6) * B if l['id'] != 'a' else .6
    d = D[l['id']]; e = s + d; L[l['id']] = [round(s, 3), round(e, 3)]
    n = [len(c) + 6 for c in l['chunks']]; tot = sum(n); k = 0; cs = CH.get(l['id'])
    for i, c in enumerate(l['chunks']):
        a = s + (cs[i] if cs else d * k / tot); k += n[i]
        b = s + (cs[i + 1] if cs and i + 1 < len(cs) else d * k / tot)
        C.append(dict(t0=round(a, 3), t1=round(b, 3), text=c, line=l['id']))
    t = e
for i, c in enumerate(C):
    nx = C[i + 1]['t0'] if i + 1 < len(C) else 1e9
    c['t1'] = round(min(c['t1'] + .7, nx), 3)
END = math.ceil((t + 1.5) / B) * B
json.dump(dict(B=B, L=L, C=C, END=round(END, 3), DUR=round(END + 7.8, 3)), open(f'{H}/timing.json', 'w'), ensure_ascii=False, indent=1)
json.dump([dict(t0=c['t0'], t1=c['t1'], text=c['text']) for c in C], open(f'{H}/out/cues.json', 'w'), ensure_ascii=False)
print(L, 'END', END, 'DUR', END + 7.8)
