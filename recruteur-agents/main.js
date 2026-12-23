import { COL, SHEET, VOUS, LINES, LCOL, ST, HUBS, build } from './net.js';
const VW = innerWidth, VH = innerHeight, TALL = VH > VW * 1.3;
const TM = await (await fetch('timing.json')).json();
const { L, C, END, DUR } = TM;
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), lerp = (a, b, k) => a + (b - a) * k;
const seg = (t, a, b) => clamp((t - a) / (b - a)), ss = k => k * k * (3 - 2 * k), eo = k => 1 - (1 - k) ** 3, s5 = k => k * k * k * (k * (6 * k - 15) + 10);
const back = k => { const s = 1.7; k -= 1; return k * k * ((s + 1) * k + s) + 1; };
const rnd = s => { let a = s | 0; return () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
const cue = (id, i) => C.filter(c => c.line === id)[i].t0, S = id => L[id][0], E = id => L[id][1];
const PX = TALL ? { cy: 800, w: VW, h: 1120, cap: 1395, plate: 232, m: 64 } : { cy: 505, w: VW, h: 740, cap: 962, plate: 44, m: 44 };

// ---------- reseau et phases
const G = {}; for (const k in LINES) G[k] = build(LINES[k]);
const REVEAL = E('a') + .75;
const len = (k, x, y, from) => G[k].near(x, y, from);
const LW = len('A', 18.5, 15.7), LL = LW + 5.336 + .0, LV = len('A', ...VOUS);
const CP = len('C', 12, 20.6);
const T = {
  D: [[REVEAL + .5, 0], [S('c') + .1, G.D.len]],
  C: [[S('c') + .1, 0], [cue('c', 1) + .75, 9.4], [S('e') - .1, 9.4], [cue('e', 1) - .1, CP]],
  C2: [[cue('e', 1) + .9, 0], [cue('e', 2) + 1.6, G.C2.len]],
  A: [[cue('e', 1) + .9, 0], [cue('e', 2) + .6, len('A', 14.6, 18.5)], [cue('e', 4) - .2, len('A', 17, 18.5)], [cue('e', 4) + 1.4, LW], [E('e') + .2, LL], [cue('f', 2) + .1, G.A.len]],
  S: [[S('g') - .6, 0], [S('g') + .9, 3.4], [cue('g', 2) + .4, 9.8], [E('g') - .8, G.S.len]],
  H: [[S('i') - .5, 0], [cue('i', 1) + .3, 6.2], [E('i') + .1, G.H.len]],
  V: [[S('j') + .1, 0], [END + 1.4, G.V.len]],
};
const pch = {}; for (const k in T) { // interpolation monotone
  const a = T[k], n = a.length, d = [], m = []; for (let i = 0; i < n - 1; i++) d.push((a[i + 1][1] - a[i][1]) / (a[i + 1][0] - a[i][0]));
  for (let i = 0; i < n; i++) m.push(i === 0 || i === n - 1 ? 0 : d[i - 1] * d[i] <= 0 ? 0 : 2 / (1 / d[i - 1] + 1 / d[i])); pch[k] = m;
}
const head = (k, t) => { const a = T[k], n = a.length; if (t <= a[0][0]) return 0; if (t >= a[n - 1][0]) return a[n - 1][1]; let i = 0; while (t > a[i + 1][0]) i++; const h = a[i + 1][0] - a[i][0], u = (t - a[i][0]) / h, m = pch[k]; return (2 * u ** 3 - 3 * u * u + 1) * a[i][1] + (u ** 3 - 2 * u * u + u) * h * m[i] + (3 * u * u - 2 * u ** 3) * a[i + 1][1] + (u ** 3 - u * u) * h * m[i + 1]; };
const when = (k, l) => { let a = T[k][0][0], b = T[k][T[k].length - 1][0]; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; head(k, m) < l - .001 ? a = m : b = m; } return b; };
const stations = ST.map(s => ({ k: s[0], x: s[1], y: s[2], name: s[3], side: s[4], strong: s[5], t: when(s[0], Math.max(.02, len(s[0], s[1], s[2], s[0] === 'A' && s[2] < 13.2 ? LL + .1 : 0))) }));
const hubs = HUBS.map(h => ({ id: h[0], x: h[1], y: h[2], name: h[3], side: h[4], cols: h[5].map(k => LCOL[k]), t: { E: when('C', 9.4), P: when('C', CP), W: when('S', G.S.len - .01), L: when('A', G.A.len - .01), V: when('H', G.H.len - .01) }[h[0]] }));
hubs.find(h => h.id === 'P').t += .1;
const LOOPIN = E('e') + .2, CLOSE = hubs.find(h => h.id === 'L').t;
const T70 = cue('c', 2) + .1, T700 = S('d') + .1, TBAR = cue('h', 1), TB2 = cue('h', 2);
const T19 = stations.find(s => s.name === '2019').t, T25 = stations.find(s => s.name === '2025').t;

// ---------- camera : plans en unites G, fondus continus
const tipAvg = (k, t, a = -.5, b = .9) => { let x = 0, y = 0; for (let i = 0; i <= 8; i++) { const p = G[k].at(head(k, t + lerp(a, b, i / 8))); x += p[0] / 9; y += p[1] / 9; } return [x, y]; };
const DOT = TALL ? [733, 459] : [872, 212];
const cam = (x, y, w, h, tilt = 0, hd = 0, ap = 0) => ({ x, y, z: Math.min(PX.w / w, PX.h / h), tilt, hd, ap });
const SH = [
  [0, 0, t => { const p = tipAvg('D', t); return cam(lerp(p[0], 6.6, .25), p[1] - .7, 7.6, 6, 24, -6 + 10 * seg(t, REVEAL, S('c')), 14); }],
  [S('c') - .9, 1.3, t => { const p = tipAvg('C', t); return cam(lerp(p[0], 6.6, .75), 23, 9.8, 6.4, 20 - 8 * seg(t, S('c'), T70), 5, 9); }],
  [T70 - 1.0, 1.4, t => cam(7.0, 22.5, 11.3, 5.4, 0, 0, 0)],
  [S('d') - .65, 1.2, t => cam(17.4, 27.3, 8.7 - .15 * seg(t, S('d'), E('d')), 7.9, 0, 0, 0)],
  [S('e') - 1.0, 1.4, t => cam(13.1, 21.2, 8, 5.6, 46, lerp(-14, 8, seg(t, S('e') - 1, cue('e', 1) + 1)), 22)],
  [cue('e', 1) + .4, 1.8, t => cam(9.9, 19.1, 17.6, 6.5, 14, 0, 5)],
  [cue('e', 4) - .5, 1.3, t => { const p = tipAvg('A', t); return cam(p[0] - .8, p[1], 8.4, 6.4, 28, 10, 14); }],
  [E('e') - .1, 1.7, t => cam(11, 8.5, lerp(11.2, 10.4, seg(t, LOOPIN, S('g'))), 10, lerp(26, 0, ss(seg(t, LOOPIN, CLOSE))), lerp(-12, 0, ss(seg(t, LOOPIN, CLOSE))), lerp(12, 0, ss(seg(t, LOOPIN, CLOSE))))],
  [S('g') - 1.1, 1.5, t => { const k = ss(seg(t, S('g') + .4, cue('g', 2) + .8)); return cam(lerp(7.4, 11.3, k), 16.5, lerp(11.6, 17, k), 6.4, 14, lerp(-5, 2, k), 7); }],
  [S('h') - 1.1, 1.6, t => cam(18.3, 7.9, 9.4, 8.7, 0, 0, 0)],
  [S('i') - .75, 1.5, t => cam(5.2, lerp(11, 8.6, ss(seg(t, S('i'), cue('i', 1) + .6))), 8.6, 7.4, 22, 6, 10)],
  [cue('i', 1) + .5, 2.4, t => ({ ...cam(11, TALL ? 15.6 : 16.6, 25, 26.5, 20, lerp(-7, 3, seg(t, cue('i', 1), S('j'))), 4) })],
  [S('j') - .7, 2.3, t => { const c = cam(0, 0, 9.4, 7, 0, 0, 0); c.x = VOUS[0] - (DOT[0] - VW / 2) / c.z; c.y = VOUS[1] - (DOT[1] - PX.cy) / c.z; return c; }],
];
const mix = (a, b, k) => ({ x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k), z: Math.exp(lerp(Math.log(a.z), Math.log(b.z), k)), tilt: lerp(a.tilt, b.tilt, k), hd: lerp(a.hd, b.hd, k), ap: lerp(a.ap, b.ap, k) });
function camera(t) { let c = SH[0][2](t); for (let i = 1; i < SH.length; i++) { const [a, d, f] = SH[i]; if (t <= a) break; c = mix(c, f(t), s5(seg(t, a, a + d))); } return c; }

const F = TALL ? 2500 : 1950, rad = Math.PI / 180;
function basis(c) {
  const a = c.tilt * rad, h = c.hd * rad, dx = Math.sin(h), dy = -Math.cos(h), D = F / c.z;
  const f = [Math.sin(a) * dx, Math.sin(a) * dy, -Math.cos(a)], u = [Math.cos(a) * dx, Math.cos(a) * dy, Math.sin(a)], r = [Math.cos(h), Math.sin(h), 0];
  return { f, u, r, D, p: [c.x - f[0] * D, c.y - f[1] * D, -f[2] * D] };
}
const toScreen = (b, x, y) => { const v = [x - b.p[0], y - b.p[1], -b.p[2]], d = (a, e) => a[0] * e[0] + a[1] * e[1] + a[2] * e[2], z = d(v, b.f); return [VW / 2 + F * d(v, b.r) / z, PX.cy - F * d(v, b.u) / z, F / z]; };
function region(b) {
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const [sx, sy] of [[0, 0], [VW, 0], [0, VH], [VW, VH], [VW / 2, 0], [VW / 2, VH]]) {
    const d = [0, 1, 2].map(i => b.f[i] * F + b.r[i] * (sx - VW / 2) + b.u[i] * (PX.cy - sy)); let k = d[2] < -1e-3 ? -b.p[2] / d[2] : 1e9; k = Math.min(k, b.D / F * 2.6);
    const x = b.p[0] + d[0] * k, y = b.p[1] + d[1] * k; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  x0 = Math.max(x0 - .2, -.1); y0 = Math.max(y0 - .2, -.1); x1 = Math.min(x1 + .2, SHEET[2] + .1); y1 = Math.min(y1 + .2, SHEET[3] + .1);
  return [x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0)];
}

// ---------- encre
const ink = document.createElement('canvas'), c = ink.getContext('2d', { willReadFrequently: true });
let Z = 100, TX = [], B0;
const font = (s, w) => { c.font = `${w} ${s * 100}px Inter`; };
function txt(x, y, s, str, { w = 600, col = COL.ink, al = 'left', a = 1, halo = 1, id } = {}) {
  if (a <= .01) return; c.save(); c.globalAlpha *= a; c.translate(x, y); c.scale(.01, .01); font(s, w); c.textAlign = al; c.lineJoin = 'round';
  if (halo) { c.strokeStyle = 'rgba(246,239,226,.94)'; c.lineWidth = 12; c.strokeText(str, 0, 0); }
  c.fillStyle = col; c.fillText(str, 0, 0); const wd = c.measureText(str).width / 100; c.restore();
  if (id && B0) { const x0 = al === 'left' ? x : al === 'right' ? x - wd : x - wd / 2, p = toScreen(B0, x0, y - s * .75), q = toScreen(B0, x0 + wd, y); TX.push({ id, text: str, x0: p[0], y0: p[1], x1: q[0], y1: q[1] }); }
  return wd;
}
const disc = (x, y, r, f) => { c.beginPath(); c.arc(x, y, Math.max(0, r), 0, 7); c.fillStyle = f; c.fill(); };
const ring = (x, y, r, w, s, a = 1) => { c.save(); c.globalAlpha *= a; c.beginPath(); c.arc(x, y, r, 0, 7); c.lineWidth = w; c.strokeStyle = s; c.stroke(); c.restore(); };
function path(g, a, b) { c.beginPath(); const p = g.at(a); c.moveTo(p[0], p[1]); for (let i = 0; i < g.S.length; i++) if (g.S[i] > a && g.S[i] < b) c.lineTo(g.P[i][0], g.P[i][1]); const q = g.at(b); c.lineTo(q[0], q[1]); }
function label(x, y, name, side, s, w, a, r, col) {
  const ls = name.split('|'), d = r + .13, o = { w, a, col }; const n = ls.length;
  const put = (dx, dy, al) => ls.forEach((l, i) => txt(x + dx, y + dy + i * s * 1.12, s, l, { ...o, al }));
  if (side === 's') put(0, d + s * .8, 'center'); else if (side === 'n') put(0, -d - (n - 1) * s * 1.12, 'center'); else if (side === 'e') put(d, s * .36, 'left'); else if (side === 'w') put(-d, s * .36, 'right');
  else if (side === 'ne') put(d * .8, -d * .75, 'left'); else if (side === 'nw') ls.forEach((l, i) => txt(x - d * .6, y - d * .75 - (n - 1 - i) * s * 1.12, s, l, { ...o, al: 'right' })); else if (side === 'se') put(d * .8, d * .7 + s * .75, 'left'); else if (side === 'e2') put(d, -s * .2, 'left'); else if (side === 'v') put(-.62, d + s * .95, 'center');
}
const LWD = .17;
function drawInk(t, z) {
  const small = seg(z, 50, 66), big = clamp((92 / z) ** .7, 1, 1.75);
  // domaines imprimes
  const reg = (x, y, s, a = 1) => txt(x, y, .24, s, { w: 700, col: '#A8968C', a: a * small, halo: 0 });
  reg(2.0, 29.95, 'QUARTIER DES DIPLÔMES'); reg(1.6, 20.35, 'QUARTIER DES COMPÉTENCES', seg(z, 50, 60)); reg(1.6, 14.45, 'ZONE DES ÉQUIPES', 1);
  c.lineCap = 'round'; c.lineJoin = 'round';
  // traces a venir, en pointille tres leger
  // lignes
  for (const k of ['S', 'H', 'D', 'C', 'C2', 'A', 'V']) {
    const h = head(k, t); if (h <= .001) continue; path(G[k], 0, h); c.lineWidth = LWD * (z < 60 ? lerp(1.35, 1, seg(z, 40, 60)) : 1); c.strokeStyle = LCOL[k]; c.stroke();
  }
  // rames
  for (const [k, from, a0, b0] of [['D', S('d'), 0, 0], ['C', S('e') + 3, 0, CP], ['C2', S('f'), 0, 0], ['A', CLOSE + .6, 0, 0], ['S', S('h'), 0, 0], ['H', S('j') - 1, 0, 0]]) {
    const g = G[k], ln = b0 || g.len, a = seg(t, from, from + .6); if (!a) continue;
    for (let s = 0; s < ln; s += 5.5) for (const dir of [1, -1]) {
      let l = ((s + (t - from) * 1.9 * dir + (dir < 0 ? 2.7 : 0)) % ln + ln) % ln; const f = Math.min(1, l / .6, (ln - l) / .6); if (f <= 0) continue; const p = g.at(l);
      c.save(); c.translate(p[0], p[1]); c.rotate(p[2]); c.translate(0, dir * .0); c.globalAlpha = a * f; c.beginPath(); c.roundRect(-.22, -.08, .44, .16, .08); c.fillStyle = '#fff'; c.fill(); c.lineWidth = .03; c.strokeStyle = COL.ink; c.stroke(); c.fillStyle = LCOL[k]; for (const w of [-.12, 0, .12]) c.fillRect(w - .035, -.03, .07, .06); c.restore();
    }
  }
  // arrets
  for (const s of stations) {
    const k = seg(t, s.t, s.t + .28); if (!k) continue; const q = lerp(.6, 1, back(k)); const col = LCOL[s.k];
    const w = seg(t, s.t, s.t + .6); if (w < 1) ring(s.x, s.y, lerp(.12, .55, eo(w)), .05, col, 1 - w);
    disc(s.x, s.y, .165 * q, col); disc(s.x, s.y, .105 * q, '#fff');
    const a = seg(t, s.t + .05, s.t + .35) * (s.strong ? seg(z, 42, 58) : small); label(s.x, s.y, s.name, s.side, s.strong ? .34 : .3, s.strong ? 750 : 600, a, .17, COL.ink);
  }
  for (const h of hubs) {
    const k = seg(t, h.t, h.t + .4); if (!k) continue; const q = lerp(3.4, 1, k * k), dk = k < 1 ? (1 - k) : 0;
    const w = seg(t, h.t + .38, h.t + 1.4); if (w > 0 && w < 1) { ring(h.x, h.y, lerp(.2, 1.6, eo(w)), .07, h.cols[0], 1 - w); ring(h.x, h.y, lerp(.2, 2.5, eo(w)), .05, h.cols[1] || COL.ink, 1 - w); }
    const r = (h.id === 'V' ? .27 : .25) * q * (z < 60 ? 1.25 : 1);
    if (dk) { c.save(); c.globalAlpha = .3 * k; disc(h.x + dk * .9, h.y + dk * .9, r, '#3a2020'); c.restore(); }
    c.save(); c.globalAlpha = Math.min(1, k * 3); disc(h.x, h.y, r, COL.ink); disc(h.x, h.y, r - .075 * q, '#fff');
    if (h.id === 'V') disc(h.x, h.y, r - .13 * q, COL.A); c.restore();
    if (h.id === 'V') { const p = ((t - h.t) / 1.8) % 1; if (k === 1) ring(h.x, h.y, lerp(.27, .95, eo(p)), .05, COL.A, .8 * (1 - p)); }
    label(h.x, h.y, h.name, h.side, .38 * (h.id === 'V' ? Math.max(1.15, big) : big), 800, seg(t, h.t + .35, h.t + .65), r, COL.ink);
  }
  // grand titre dans la boucle
  { const a = seg(t, S('f') + .5, S('f') + 1.1); if (a) { const g = seg(z, 0, 1) * a, y = 7.6; txt(11, y, .62, 'Patrimoine', { w: 800, al: 'center', a: g, halo: 0, id: 'pat1' }); txt(11, y + .8, .62, 'professionnel', { w: 800, al: 'center', a: seg(t, S('f') + .8, S('f') + 1.4), halo: 0, id: 'pat2' }); txt(11, y + 1.6, .62, 'augmenté', { w: 800, col: '#A5701C', al: 'center', a: seg(t, S('f') + 1.1, S('f') + 1.7), halo: 0, id: 'pat3' }); } }
  callout(t, T70, 2.4, 21.95, COL.C, '70 %', 'des employeurs disent', 'recruter sur les compétences', 'NACE, Job Outlook 2026, États Unis');
  callout(t, T19 + .1, 4.4, 16.95, COL.S, '23,7 %', 'de fondateurs seuls', '', '', .8, .4);
  callout(t, T25 + .1, 10.7, 16.95, COL.S, '36,3 %', 'de fondateurs seuls', '', 'Carta, 1er semestre 2025', 1, .4, .28);
  dots(t); bars(t); cartouche(t, z);
  // pointes lumineuses
  for (const k in T) for (let i = 0; i < T[k].length - 1; i++) {
    const h = head(k, t), a = T[k][0][0], b = T[k][T[k].length - 1][0]; if (i || t < a - .3 || t > b + .35) continue; if (k === 'C' && h > 9.38 && h < 9.42 && t > T.C[1][0] + .3 && t < T.C[2][0]) continue;
    const e = Math.min(seg(t, a - .3, a), 1 - seg(t, b, b + .35)), p = G[k].at(h), gr = c.createRadialGradient(p[0], p[1], 0, p[0], p[1], .95); const hx = LCOL[k]; gr.addColorStop(0, hx + '80'); gr.addColorStop(1, hx + '00');
    c.save(); c.globalAlpha = e; disc(p[0], p[1], .95, gr); disc(p[0], p[1], .2, hx); disc(p[0], p[1], .135, '#fff'); c.restore();
  }
}
function callout(t, t0, x, y, col, num, l1, l2, src, sz = 1.05, ls = .34, ss2 = .2) {
  const k = eo(seg(t, t0, t0 + .5)); if (!k) return; const h = sz * .8 + (l1 ? .46 : 0) + (l2 ? .42 : 0) + (src ? .36 : 0);
  c.save(); c.fillStyle = col; c.fillRect(x, y - sz * .74, .1, h * k); c.beginPath(); c.rect(x, y - sz - .3, 9.2 * k, h + 1); c.clip();
  txt(x + .3, y, sz, num, { w: 850, col, id: 'n' + num }); let yy = y + .46; if (l1) txt(x + .3, yy, ls, l1, { w: 650, id: 'l' + num }); if (l2) txt(x + .3, yy += .42, .34, l2, { w: 650, id: 'm' + num }); if (src) txt(x + .3, yy + .4, ss2, src, { w: 500, col: COL.grey, id: 's' + num }); c.restore();
}
function dots(t) {
  if (t < T700) return; const x0 = 14.25, y0 = 25.35, d = .232, hot = [19, 9], one = cue('d', 0) + 1.5;
  for (let r = 0; r < 25; r++) for (let q = 0; q < 28; q++) {
    const k = seg(t, T700 + (q + r) * .017, T700 + (q + r) * .017 + .25); if (!k) continue; const H = q === hot[0] && r === hot[1];
    const X = x0 + q * d, Y = y0 + r * d; if (!H) { c.globalAlpha = lerp(1, .5, seg(t, one, one + .5)); disc(X, Y, .075 * back(k), '#8D7F7C'); c.globalAlpha = 1; } else disc(X, Y, .075 * back(k), '#8D7F7C');
  }
  const k = seg(t, one, one + .35); if (k) { const X = x0 + hot[0] * d, Y = y0 + hot[1] * d; const w = ((t - one) / 1.3) % 1; ring(X, Y, lerp(.15, .8, eo(w)), .05, COL.C, 1 - w); disc(X, Y, .19 * back(k), '#fff'); disc(X, Y, .15 * back(k), COL.C); }
  const a = seg(t, T700, T700 + .4); txt(14.15, 24.05, .3, 'Moins d\'une embauche', { w: 650, a, id: 'd1' }); txt(14.15, 24.95, .86, 'sur 700', { w: 850, col: COL.C, a, id: 'd2' });
  txt(14.15, 31.35, .2, 'Harvard et Burning Glass Institute, 2024, États Unis', { w: 500, col: COL.grey, a, id: 'd3' });
}
function bars(t) {
  const a = seg(t, S('h') - .3, S('h') + .3); if (!a) return; const Y = 11.2, u = .058, x1 = 17.75, x2 = 20.1;
  txt(16.75, 4.15, .34, 'Métiers de l\'informatique', { w: 750, a, id: 'b0' }); txt(16.75, 4.52, .2, 'Anthropic, mars 2026, part des tâches couvertes', { w: 500, col: COL.grey, a, id: 'b1' });
  c.save(); c.globalAlpha = a; c.strokeStyle = COL.ink; c.lineWidth = .05; c.beginPath(); c.moveTo(16.75, Y); c.lineTo(21.4, Y); c.stroke(); c.restore();
  const h1 = 94 * u * s5(seg(t, TBAR + .5, TBAR + 2.3)), h2 = 33 * u * s5(seg(t, TB2 - .1, TB2 + 1.0));
  c.lineCap = 'butt';
  if (h1 > 0) { c.lineWidth = .8; c.strokeStyle = 'rgba(196,143,53,.28)'; c.beginPath(); c.moveTo(x1, Y); c.lineTo(x1, Y - h1); c.stroke(); c.strokeStyle = COL.A; c.lineWidth = .07; c.strokeRect(x1 - .4, Y - h1, .8, h1); }
  if (h2 > 0) { c.lineWidth = .8; c.strokeStyle = COL.C; c.beginPath(); c.moveTo(x2, Y); c.lineTo(x2, Y - h2); c.stroke(); }
  txt(x1, Y - 94 * u - .2, .8, '94 %', { w: 850, col: '#A5701C', al: 'center', a: seg(t, TBAR + 2.0, TBAR + 2.3), id: 'b94' }); txt(x2, Y - 33 * u - .2, .8, '33 %', { w: 850, col: COL.C, al: 'center', a: seg(t, TB2 + .7, TB2 + 1), id: 'b33' });
  txt(x1, Y + .5, .3, 'potentiel', { w: 650, al: 'center', a, id: 'bp' }); txt(x2, Y + .5, .3, 'réel', { w: 650, al: 'center', a, id: 'br' });
  const g = seg(t, TB2 + 1.1, TB2 + 1.7); if (g) { c.save(); c.globalAlpha = g; c.setLineDash([.14, .12]); c.lineWidth = .05; c.strokeStyle = COL.ink; c.beginPath(); c.moveTo(x2, Y - 33 * u - 1.05); c.lineTo(x2, lerp(Y - 33 * u - 1.05, Y - 94 * u, eo(g))); c.stroke(); c.setLineDash([]); c.beginPath(); c.moveTo(x1 + .5, Y - 94 * u); c.lineTo(x2 + .3, Y - 94 * u); c.stroke(); c.restore(); }
  c.lineCap = 'round';
}
function cartouche(t, z) { c.fillStyle = COL.C; c.fillRect(2, .55, 1.1, .09); txt(2, 1.1, .36, 'Le plan de votre valeur', { w: 800, halo: 0 }); txt(2, 1.5, .24, 'Réseau imaginaire, chiffres réels', { w: 500, col: COL.grey, halo: 0 }); }

// ---------- impression : le papier, la lumiere, la profondeur de champ
const cv = document.getElementById('gl'); cv.width = VW; cv.height = VH; const gl = cv.getContext('webgl2', { antialias: false, preserveDrawingBuffer: true });
const VSH = `#version 300 es
in vec2 p;void main(){gl_Position=vec4(p,0,1);}`, FSH = `#version 300 es
precision highp float;uniform sampler2D K,N;uniform vec3 P,Fw,U,R;uniform vec4 V,G;uniform vec2 S;uniform float FL,CY,D,AP,TP,TL;out vec4 o;
void main(){vec2 s=vec2(gl_FragCoord.x-S.x*.5,gl_FragCoord.y-(S.y-CY));vec3 d=Fw*FL+R*s.x+U*s.y;float k=-P.z/min(d.z,-1e-3);vec2 w=P.xy+d.xy*k;
float dep=k*FL;float r=min(26.,AP*abs(dep-D)/dep);
vec3 tb=vec3(.150,.036,.055)*(1.+.10*texture(N,w*.02).r);
vec2 e=max(G.xy-w,w-G.zw);float sd=max(e.x,e.y);
vec3 col;
if(sd>0.){float sh=exp(-sd*2.4);col=tb*(1.-.6*sh);}
else{vec4 n=texture(N,w*.111);float cl=n.r-.5,to=texture(N,w*.42).g-.5,fb=texture(N,w*.42).b;
vec3 pap=vec3(.957,.925,.868)*(1.+.045*cl+.03*to-.03*fb);
vec2 uv=(w-V.xy)/V.zw;vec4 ik=vec4(0);float tp=r/D*dep/FL*D*TP;float l=max(0.,log2(max(tp,1.)));
if(r<.6)ik=texture(K,uv);else{float q=0.;for(int i=0;i<10;i++){float a=float(i)*2.39996,m=sqrt((float(i)+.5)/10.);ik+=textureLod(K,uv+vec2(cos(a),sin(a))*m*r*dep/FL/V.zw,max(0.,l-1.2));}ik/=10.;}
if(uv.x<0.||uv.y<0.||uv.x>1.||uv.y>1.)ik=vec4(0);
float th=1.+.10*to+.05*cl;col=pap*(1.-ik.a)+ik.rgb*th*mix(vec3(1),pap,.35);
float lt=1.035-.07*dot(w-G.xy,normalize(vec2(1,1.4)))/38.;col*=lt;col+=.07*TL*pow(max(0.,1.-abs((s.y/S.y)-.25)*1.6),3.);
col*=1.-.25*smoothstep(-.05,0.,sd);}
vec2 q=gl_FragCoord.xy/S-.5;col*=1.-.36*dot(q,q)*1.2;o=vec4(pow(col,vec3(1.02)),1);}`;
const sh = (ty, s) => { const x = gl.createShader(ty); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(x)); return x; };
const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VSH)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FSH)); gl.linkProgram(pr); gl.useProgram(pr);
gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.bindAttribLocation(pr, 0, 'p'); gl.vertexAttribPointer(gl.getAttribLocation(pr, 'p'), 2, gl.FLOAT, false, 0, 0);
const u = n => gl.getUniformLocation(pr, n);
{ // papier : bruit periodique, trois couches
  const n = 512, d = new Uint8Array(n * n * 4), r = rnd(11), lat = {}; const L2 = f => lat[f] ||= Float32Array.from({ length: f * f }, r);
  const vn = (x, y, f) => { const g = L2(f), X = x * f / n, Yy = y * f / n, i = X | 0, j = Yy | 0, a = ss(X - i), b = ss(Yy - j), q = (p, s) => g[(p % f) + (s % f) * f]; return lerp(lerp(q(i, j), q(i + 1, j), a), lerp(q(i, j + 1), q(i + 1, j + 1), a), b); };
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const i = (y * n + x) * 4; d[i] = 255 * (.4 * vn(x, y, 6) + .3 * vn(x, y, 19) + .3 * vn(x, y, 83)); d[i + 1] = 255 * (.5 * vn(x, y, 128) + .5 * r()); d[i + 3] = 255; }
  for (let k = 0; k < 420; k++) { let x = r() * n, y = r() * n, a = r() * 7, l = 8 + r() * 22; for (let i = 0; i < l; i++) { d[(((y | 0) + n) % n * n + ((x | 0) + n) % n) * 4 + 2] = 170; x += Math.cos(a); y += Math.sin(a); a += (r() - .5) * .25; } }
  gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, n, n, 0, gl.RGBA, gl.UNSIGNED_BYTE, d); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.uniform1i(u('N'), 1);
}
gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); gl.uniform1i(u('K'), 0); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);

function sheet(t) {
  const cm = camera(t), b = basis(cm), rg = region(b); B0 = b; Z = cm.z;
  const dens = Math.min(cm.z * 1.3, 2600 / rg[2], 3000 / rg[3]); const w = Math.ceil(rg[2] * dens), h = Math.ceil(rg[3] * dens);
  if (ink.width !== w || ink.height !== h) { ink.width = w; ink.height = h; } else { c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, w, h); }
  c.globalAlpha = 1; c.setTransform(w / rg[2], 0, 0, h / rg[3], -rg[0] * w / rg[2], -rg[1] * h / rg[3]); drawInk(t, cm.z);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, ink); gl.generateMipmap(gl.TEXTURE_2D);
  gl.viewport(0, 0, VW, VH); gl.uniform3f(u('P'), ...b.p); gl.uniform3f(u('Fw'), ...b.f); gl.uniform3f(u('U'), ...b.u); gl.uniform3f(u('R'), ...b.r); gl.uniform4f(u('V'), ...rg); gl.uniform4f(u('G'), ...SHEET); gl.uniform2f(u('S'), VW, VH);
  gl.uniform1f(u('FL'), F); gl.uniform1f(u('CY'), PX.cy); gl.uniform1f(u('D'), b.D); gl.uniform1f(u('AP'), cm.ap); gl.uniform1f(u('TP'), dens / cm.z); gl.uniform1f(u('TL'), seg(cm.tilt, 25, 60)); gl.drawArrays(gl.TRIANGLES, 0, 3); return b;
}

// ---------- ecran : question, cartel des vagues, sous titres, couverture
const ov = document.getElementById('ov'); ov.width = VW; ov.height = VH; const q = ov.getContext('2d');
const logo = new Image(); logo.src = 'assets/logo_lms.png';
const ringD = (() => { const r = rnd(5), a = []; let j = 0; for (let i = 0; i < 176; i++) { j = j * .72 + (r() - .5) * .055; a.push([i / 176 * 2 * Math.PI, 1 + j + (r() - .5) * .02, .009 + r() * .009, .5 + r() * .42]); } return a; })();
function loopRing(x, y, R, t, grow, alpha = 1) {
  q.save(); q.strokeStyle = 'rgba(230,205,190,.24)'; q.globalAlpha = alpha * grow; q.lineWidth = 2; q.beginPath(); q.arc(x, y, R * .78, 0, 7); q.stroke();
  for (const [a, rr, s, o] of ringD) { const d = ((a + Math.PI / 4 + 4 * Math.PI) % (2 * Math.PI)), dd = Math.min(d, 2 * Math.PI - d) / Math.PI, k = seg(grow, dd * .75, dd * .75 + .25); if (!k) continue; const w = 1 + .008 * Math.sin(t * 1.1 + a * 5); q.globalAlpha = alpha * o * k * (.86 + .14 * Math.sin(t * 2 + a * 9)); q.fillStyle = '#E2D0C4'; q.beginPath(); q.arc(x + Math.cos(a) * R * rr * w, y + Math.sin(a) * R * rr * w, Math.max(1.6, s * R) * back(k), 0, 7); q.fill(); }
  q.restore();
}
function gold(x, y, r, t, a = 1) { q.save(); const p = 1 + .06 * Math.sin(t * 2.6); for (const [m, o] of [[3.9, .13], [2.65, .2], [1.65, .42]]) { q.globalAlpha = a * o; q.fillStyle = '#CC9E5C'; q.beginPath(); q.arc(x, y, r * m * p, 0, 7); q.fill(); } q.globalAlpha = a; q.beginPath(); q.arc(x, y, r, 0, 7); q.fill(); q.restore(); }
function ground() { const g = q.createLinearGradient(0, VH * .1, VW, VH); g.addColorStop(0, '#5C1421'); g.addColorStop(.5, '#47111B'); g.addColorStop(1, '#330D14'); q.fillStyle = g; q.fillRect(0, 0, VW, VH); }
const st = (s, x, y, f, col, { al = 'left', a = 1, ls = 0, id } = {}) => { if (a <= .005) return 0; q.save(); q.globalAlpha *= a; q.font = f; q.fillStyle = col; q.textAlign = al; q.letterSpacing = ls + 'px'; q.fillText(s, x, y); const m = q.measureText(s); q.restore(); if (id) TX.push({ id, text: s, x0: x - m.actualBoundingBoxLeft, y0: y - m.actualBoundingBoxAscent, x1: x + m.actualBoundingBoxRight, y1: y }); return m.width; };
const CR = '#F6EEE0', GD = '#CC9E5C';
const OPEN = TALL ? { x: 540, y: 830, R: 455, fs: 80, lh: 98 } : { x: 540, y: 540, R: 462, fs: 78, lh: 94 };
const O45 = OPEN.R * Math.SQRT1_2, DOT0 = [OPEN.x + O45, OPEN.y - O45];
function opening(t, dot = 1) {
  ground(); loopRing(OPEN.x, OPEN.y, OPEN.R, t, lerp(.35, 1, eo(seg(t, 0, 2.2)))); const ls = [['Et si', 'votre'], ['recruteur'], ['s\'intéressait', 'autant'], ['à vos', '*agents IA'], ['qu\'à vous', '?']];
  const n = 9; let i = 0; const y0 = OPEN.y - 2 * OPEN.lh + OPEN.fs * .36;
  ls.forEach((l, r) => { q.font = `800 ${OPEN.fs}px Inter`; q.letterSpacing = '-1.5px'; const sp = OPEN.fs * .24, ws = l.map(w => q.measureText(w.replace('*', '')).width), tot = ws.reduce((a, b) => a + b) + sp * (l.length - 1); let x = OPEN.x - tot / 2; q.letterSpacing = '0px';
    l.forEach((w, j) => { const a0 = S('a') - .35 + (E('a') - S('a') - .5) * i / n, k = seg(t, a0, a0 + .35); i++; st(w.replace('*', ''), x, y0 + r * OPEN.lh + (1 - eo(k)) * 26, `800 ${OPEN.fs}px Inter`, w[0] === '*' ? GD : CR, { a: k, ls: -1.5 }); x += ws[j] + sp; }); });
  if (dot) gold(...DOT0, 25, t);
}
function cover(t) {
  const k = (a, d = .6) => eo(seg(t, END + a, END + a + d)), P = TALL ? { tg: [90, 236, 31], ring: [540, 652, 273], h: [84, 1160, 212], l: [92, 1282, 100], ep: [90, 1420, 38], nm: 1470, logo: [778, 1376, 232], nx: 1580, m: 90 } : { tg: [72, 104, 25], ring: [733, 351, 196.6], h: [66, 690, 178], l: [74, 790, 86], ep: [72, 884, 30], nm: 924, logo: [806, 846, 208], nx: 1012, m: 72 };
  ground(); loopRing(...P.ring, t, eo(seg(t, END + .25, END + 2.2)));
  const y = a => (1 - k(a)) * 22;
  st('THOUGHTS & INSIGHTS ON HR AND AI', P.tg[0], P.tg[1] + y(.7), `700 ${P.tg[2]}px Inter`, CR, { a: k(.7), ls: P.tg[2] * .11, id: 'c1' }); q.fillStyle = GD; q.fillRect(P.tg[0], P.tg[1] + 24, 90 * k(.9), 4);
  st('Human', P.h[0], P.h[1] + y(.9), `700 ${P.h[2]}px Inter`, CR, { a: k(.9), ls: -P.h[2] * .02, id: 'c2' }); st('in the loop', P.l[0], P.l[1] + y(1.15), `700 ${P.l[2]}px Inter`, GD, { a: k(1.15), ls: -1, id: 'c3' });
  st('Épisode 1', P.ep[0], P.ep[1] + y(1.5), `400 ${P.ep[2]}px Inter`, '#E4CDBE', { a: k(1.5), id: 'c4' }); st('Réda Massoudi', P.ep[0], P.nm + y(1.6), `700 ${P.ep[2] * .92}px Inter`, '#E4CDBE', { a: k(1.6), id: 'c5' });
  q.save(); q.globalAlpha = k(1.7); q.drawImage(logo, P.logo[0], P.logo[1], P.logo[2], P.logo[2] * 452 / 880); q.restore();
  st('Prochain article : ', P.m, P.nx, `400 ${P.ep[2] * .84}px Inter`, '#E4CDBE', { a: k(2.3), id: 'c6' }); q.font = `400 ${P.ep[2] * .84}px Inter`; st('Que reste t il de nous ?', P.m + q.measureText('Prochain article : ').width, P.nx, `700 ${P.ep[2] * .84}px Inter`, GD, { a: k(2.5), id: 'c7' });
  gold(...DOT, TALL ? 24 : 20, t);
}
const WAVES = [[S('c') - .2, '1', 'Du diplôme aux compétences'], [S('e') - .2, '2', 'Des compétences aux agents'], [S('g') - .3, '3', 'L\'équipe d\'une personne']], WEND = S('i') - .6;
function plate(t) {
  const a = Math.min(eo(seg(t, WAVES[0][0], WAVES[0][0] + .5)), 1 - ss(seg(t, WEND, WEND + .5))); if (a <= 0) return; const x = PX.m, y = PX.plate - (1 - a) * 40, h = 92; let i = 0; while (i < 2 && t >= WAVES[i + 1][0]) i++;
  const wd = s => { q.font = '650 31px Inter'; return q.measureText(s).width; }, k = ss(seg(t, WAVES[i][0], WAVES[i][0] + .55)), w0 = wd(WAVES[Math.max(0, i - 1)][2]), w = lerp(i ? w0 : wd(WAVES[i][2]), wd(WAVES[i][2]), k) + 262;
  q.save(); q.globalAlpha = a; q.shadowColor = 'rgba(40,10,15,.35)'; q.shadowBlur = 22; q.shadowOffsetY = 8; q.fillStyle = '#4A111C'; q.beginPath(); q.roundRect(x, y, w, h, 16); q.fill(); q.shadowColor = 'transparent';
  st('VAGUE', x + 30, y + 57, '700 27px Inter', '#E4CDBE', { ls: 3 });
  q.save(); q.beginPath(); q.roundRect(x + 148, y + 13, 50, 66, 8); q.fillStyle = CR; q.fill(); q.clip(); const r = i ? k : 1; for (let d = -1; d <= 0; d++) { const n = i + d; if (n < 0) continue; st(WAVES[n][1], x + 173, y + 64 + (d + 1 - r) * 66, '800 48px Inter', '#8A1C2E', { al: 'center' }); } q.restore();
  if (i && k < 1) st(WAVES[i - 1][2], x + 226, y + 57, '650 31px Inter', CR, { a: 1 - seg(k, 0, .45) }); st(WAVES[i][2], x + 226, y + 57, '650 31px Inter', CR, { a: i ? seg(k, .5, 1) : 1, id: 'w' + i }); q.restore();
}
const wrap = (s, mw) => { const w = s.split(' '), fit = n => { for (let i = 1; i < w.length; i++) { } }; if (q.measureText(s).width <= mw) return [s]; let b = null, bd = 1e9; for (let i = 1; i < w.length; i++) { if (/^[?!:»%]$/.test(w[i]) || /^«$/.test(w[i - 1])) continue; const a = w.slice(0, i).join(' '), z = w.slice(i).join(' '), A = q.measureText(a).width, Zz = q.measureText(z).width; if (Math.max(A, Zz) > mw) continue; const d = Math.abs(A - Zz) - (/[,.:]$/.test(w[i - 1]) ? 170 : 0) + (/^(des|de|la|le|un|une|ce|sur|à|en|70|94|33)$/.test(w[i - 1]) || /^(RH|IA)/.test(w[i]) ? 400 : 0); if (d < bd) { bd = d; b = [a, z]; } } return b || [s]; };
function captions(t) {
  const cu = C.find(x => x.line !== 'a' && t >= x.t0 && t < x.t1); if (!cu) return; const fs = TALL ? 47 : 41, f = `650 ${fs}px Inter`; q.font = f; const ls = wrap(cu.text, VW - 190), lh = fs * 1.28, w = Math.max(...ls.map(l => q.measureText(l).width)) + 72, h = ls.length * lh + 38, a = Math.min(seg(t, cu.t0, cu.t0 + .12), 1), y = PX.cap - h / 2;
  q.save(); q.globalAlpha = a; q.fillStyle = 'rgba(66,16,26,.95)'; q.beginPath(); q.roundRect(VW / 2 - w / 2, y, w, h, 18); q.fill(); ls.forEach((l, i) => st(l, VW / 2, y + 19 + lh * (i + .77), f, CR, { al: 'center' })); q.restore();
}
function render(t) {
  TX = []; q.setTransform(1, 0, 0, 1, 0, 0); q.globalAlpha = 1; q.clearRect(0, 0, VW, VH); const far = Math.hypot(VW, VH);
  if (t < REVEAL) { opening(t); return; }
  if (t < END + 1.1) { const b = sheet(t); const W1 = REVEAL + 1.1;
    if (t < W1) { const k = s5(seg(t, REVEAL, W1)), p = toScreen(b, 3, 31), x = lerp(DOT0[0], p[0], k), y = lerp(DOT0[1], p[1], k) - Math.sin(k * Math.PI) * 90; q.save(); q.beginPath(); q.rect(0, 0, VW, VH); { const R = Math.max(.1, s5(seg(k, .18, 1)) * far * 1.05); q.moveTo(x + R, y); q.arc(x, y, R, 0, 2 * Math.PI, true); q.closePath(); }; q.clip('evenodd'); opening(t, 0); q.restore(); gold(x, y, lerp(25, 16, k), t, 1 - seg(t, W1 - .15, W1)); }
    plate(t); captions(t);
    if (t > END) { const k = s5(seg(t, END, END + 1.1)); q.save(); q.beginPath(); q.arc(...DOT, Math.max(.1, k * far * 1.05), 0, 7); q.clip(); cover(t); q.restore(); } return; }
  cover(t);
}
// ---------- evenements pour le son
const EV = []; for (const s of stations) EV.push({ t: s.t, type: 'stop', k: s.k }); for (const h of hubs) EV.push({ t: h.t + .38, type: 'hub', id: h.id });
for (const k in T) EV.push({ t: T[k][0][0], type: 'tip', k, d: T[k][T[k].length - 1][0] - T[k][0][0], keys: T[k].map(a => a[0]) });
EV.push({ t: REVEAL, type: 'reveal' }, { t: T70, type: 'call' }, { t: T19 + .1, type: 'call' }, { t: T25 + .1, type: 'call' }, { t: T700, type: 'dots' }, { t: cue('d', 0) + 1.5, type: 'one' }, { t: TBAR + .5, type: 'bar', d: 1.8 }, { t: TB2 - .1, type: 'bar', d: 1.1 }, { t: END, type: 'wipe' }); for (const w of WAVES) EV.push({ t: w[0], type: 'plate' });
EV.sort((a, b) => a.t - b.t);
await document.fonts.load('800 80px Inter'); await document.fonts.load('400 30px Inter'); await logo.decode();
Object.assign(window, { DUR, EV, render, TEXTS: t => { render(t); return TX.map(o => ({ ...o })); }, READY: true });
