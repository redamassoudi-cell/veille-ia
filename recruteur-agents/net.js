// Le plan : unites G, y vers le bas. Tous les segments a 0, 45 ou 90 degres.
export const COL = { D: '#2F4260', C: '#9A1F35', A: '#C48F35', S: '#2B716A', H: '#6A4A86', ink: '#2A1519', paper: '#F6EFE2', grey: '#6E5F5C' };
export const SHEET = [0, 0, 22, 33.4];
const o = 4.5, s = 1.864, X = 11, Y = 8.5;
export const VOUS = [X + (o + s) / 2, Y - (o + s) / 2];
export const LINES = {
  D: [[3, 31], [9, 31], [12, 28], [12, 24]],
  C: [[2.6, 24], [12, 24], [12, 20.6]],
  C2: [[12, 20.6], [9.9, 18.5], [2.2, 18.5]],
  A: [[12, 20.6], [14.1, 18.5], [17, 18.5], [18.5, 17], [18.5, 13.364], [X + o, Y + s], [X + o, Y - s], [X + s, Y - o], [X - s, Y - o], [X - o, Y - s], [X - o, Y + s], [X - s, Y + o], [X + s, Y + o], [X + o, Y + s]],
  S: [[2.2, 15.7], [18.5, 15.7]],
  H: [[2.6, 13], [2.6, 4.6], [4.9, 2.3], [VOUS[0] - (VOUS[1] - 2.3), 2.3], VOUS],
  V: [VOUS, [VOUS[0] + (VOUS[1] - 2.9), 2.9], [20.6, 2.9]],
};
export const LCOL = { D: COL.D, C: COL.C, C2: COL.C, A: COL.A, S: COL.S, H: COL.H, V: COL.A };
// station : [ligne, x, y, nom, cote, taille?]
export const ST = [
  ['D', 3, 31, 'Lycée', 's'], ['D', 5.6, 31, 'Licence', 's'], ['D', 8.2, 31, 'Master', 's'], ['D', 10.5, 29.5, 'Concours', 'e'], ['D', 12, 27.2, 'Premier poste', 'w'],
  ['C', 2.6, 24, 'Certifications', 's'], ['C', 5.6, 24, 'Savoir faire', 's'], ['C', 8.7, 24, 'Réalisations', 's'],
  ['C2', 9.2, 18.5, 'Gestion de projet', 's'], ['C2', 6.1, 18.5, 'Finance', 's'], ['C2', 4.0, 18.5, 'Droit social', 'n'], ['C2', 2.2, 18.5, 'Je sais faire', 's', 1],
  ['A', 14.6, 18.5, 'Conversation', 's'], ['A', 17, 18.5, 'Agent', 's'],
  ['A', X + o, Y, 'Agents métier', 'w'], ['A', X, Y - o, 'Workflows', 's'], ['A', X - (o + s) / 2, Y - (o + s) / 2, 'Outils', 'se'], ['A', X - o, Y, 'Données', 'e'], ['A', X - (o + s) / 2, Y + (o + s) / 2, 'Méthodes', 'ne'], ['A', X, Y + o, 'Savoir métier', 'n'],
  ['S', 2.2, 15.7, 'Équipe', 'n'], ['S', 5.6, 15.7, '2019', 'n', 1], ['S', 12, 15.7, '2025', 'n', 1],
  ['H', 2.6, 13, 'Recrutement', 'e'], ['H', 2.6, 11, 'Formation', 'e'], ['H', 2.6, 9, 'Rétention', 'e'], ['H', 2.6, 7, 'Organisation', 'e'],
];
// correspondances : [id, x, y, nom, cote, lignes, grande]
export const HUBS = [
  ['E', 12, 24, 'Embauche', 'nw', ['D', 'C'], 1], ['P', 12, 20.6, 'Mêmes compétences', 'e', ['C', 'A', 'C2'], 1],
  ['W', 18.5, 15.7, 'Équipe|d\'une personne', 'nw', ['A', 'S'], 1], ['L', X + o, Y + s, 'Écosystème', 'w', ['A', 'A'], 1], ['V', VOUS[0], VOUS[1], 'Vous', 'v', ['H', 'A'], 1],
];
const R = .5;
export function build(pts) { // polyligne a coins arrondis, echantillonnee par longueur
  const P = []; const push = (x, y) => { const q = P[P.length - 1]; if (!q || Math.hypot(q[0] - x, q[1] - y) > 1e-4) P.push([x, y]); };
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    if (i) { const q = pts[i - 1], dx = Math.abs(p[0] - q[0]), dy = Math.abs(p[1] - q[1]); if (dx > .01 && dy > .01 && Math.abs(dx - dy) > .01) throw Error('hors grille ' + q + ' > ' + p); }
    if (!i || i === pts.length - 1) { push(...p); continue; }
    const a = pts[i - 1], b = pts[i + 1], la = Math.hypot(a[0] - p[0], a[1] - p[1]), lb = Math.hypot(b[0] - p[0], b[1] - p[1]), r = Math.min(R, la / 2, lb / 2);
    const A = [p[0] + (a[0] - p[0]) / la * r, p[1] + (a[1] - p[1]) / la * r], B = [p[0] + (b[0] - p[0]) / lb * r, p[1] + (b[1] - p[1]) / lb * r];
    for (let k = 0; k <= 10; k++) { const t = k / 10, u = 1 - t; push(u * u * A[0] + 2 * u * t * p[0] + t * t * B[0], u * u * A[1] + 2 * u * t * p[1] + t * t * B[1]); }
  }
  const S = [0]; for (let i = 1; i < P.length; i++) S.push(S[i - 1] + Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]));
  const len = S[S.length - 1];
  const at = l => { l = Math.max(0, Math.min(len, l)); let i = 1; while (i < S.length - 1 && S[i] < l) i++; const k = (l - S[i - 1]) / (S[i] - S[i - 1] || 1); return [P[i - 1][0] + (P[i][0] - P[i - 1][0]) * k, P[i - 1][1] + (P[i][1] - P[i - 1][1]) * k, Math.atan2(P[i][1] - P[i - 1][1], P[i][0] - P[i - 1][0])]; };
  const near = (x, y, from = 0) => { let b = 1e9, bl = 0; for (let l = from; l <= len; l += .02) { const q = at(l), d = Math.hypot(q[0] - x, q[1] - y); if (d < b - 1e-6) { b = d; bl = l; } } return bl; };
  return { P, S, len, at, near };
}
