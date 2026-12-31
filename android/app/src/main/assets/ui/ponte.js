// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
'use strict';
/* Prima di cruscotto.js: collega la pagina ad Android e mostra la schermata iniziale. */
document.documentElement.dataset.cellulare = '1';
let caricata = false;  // il «pronto» di cruscotto.js arriva troppo presto: lo rimanda cellulare.js quando ha finito
window.webkit = {messageHandlers: {cruscotto: {postMessage: t => { if (caricata) Android.manda(t); }}}};
{
  const N = 'http://www.w3.org/2000/svg', c = document.createElement('div'), s = document.createElementNS(N, 'svg');
  const agg = (tag, dati, i) => { const e = document.createElementNS(N, tag); for (const k in dati) e.setAttribute(k, dati[k]); e.style.setProperty('--i', i); s.append(e); };
  const p = (g, r) => `${54 + r * Math.cos(g * Math.PI / 180)},${54 + r * Math.sin(g * Math.PI / 180)}`;
  s.setAttribute('viewBox', '20 20 68 68'); c.id = 'copertina';
  for (let i = 0; i < 10; i++) agg('path', {class: 'arco', d: `M${p(142 + i * 25.8, 28)} A28,28 0 0 1 ${p(162.5 + i * 25.8, 28)}`, stroke: i < 6 ? '#00c9a0' : i < 8 ? '#fbb315' : '#ff6b2c'}, i);
  agg('path', {class: 'battito', pathLength: 100, d: 'M35,54 L44,54 L49,40 L57,66 L62,49 L65,54 L73,54'}, 0);
  agg('path', {class: 'filo', d: 'M44,78 L64,78'}, 10);
  [[44, 3.6, '#00c9a0'], [54, 4.6, '#fff'], [64, 3.6, '#ff6b2c']].forEach(([x, r, f], i) => agg('circle', {class: 'nodo', cx: x, cy: 78, r, fill: f}, 10 + i * 2));
  const t = document.createElement('b'), u = document.createElement('p'), v = document.createElement('p'), b = document.createElement('button');
  t.textContent = 'CRUSCOTTO PC'; u.textContent = 'I tuoi PC e server, sempre sotto controllo'; v.id = 'copStato'; b.id = 'copSblocca'; b.textContent = 'Sblocca'; b.hidden = true;
  c.append(s, t, u, v, b); document.body.append(c);
}
