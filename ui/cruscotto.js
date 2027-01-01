// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
'use strict';
const $ = id => document.getElementById(id);
const manda = (azione, dati) => webkit.messageHandlers.cruscotto.postMessage(JSON.stringify({azione, dati}));
const el = (tag, classe, testo) => { const e = document.createElement(tag); if (classe) e.className = classe; if (testo != null) e.textContent = testo; return e; };
const num = (n, d = 0) => n.toLocaleString('it-IT', {minimumFractionDigits: d, maximumFractionDigits: d});
const byte = n => { const u = ['B', 'KB', 'MB', 'GB', 'TB']; let i = 0; while (n >= 1000 && i < 4) { n /= 1024; i++; } return num(n, i > 1 && n < 100 ? 1 : 0) + ' ' + u[i]; };
/* «4,7 / 15,3 GB»: l'unità si scrive una volta sola quando è la stessa. */
const suTotale = (a, b) => { const [x, y] = [byte(a), byte(b)], u = y.split(' ')[1]; return (x.endsWith(' ' + u) ? x.slice(0, -u.length - 1) : x) + ' / ' + y; };
const ora = t => new Date(t * 1000).toLocaleTimeString('it-IT');
const durata = s => { const g = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60); return g ? `${g}g ${h}h` : h ? `${h}h ${m}m` : `${m}m`; };

const GRUPPI = {browser: ['Browser', 'c1'], sviluppo: ['Sviluppo', 'c2'], desktop: ['Desktop', 'c3'], ufficio: ['Ufficio', 'c4'], rete: ['Rete', 'c5'], sistema: ['Sistema', 'c6'], altro: ['Altro', 'c7'], nucleo: ['Nucleo Linux', 'tenue']};
let imp = {}, D = null, C = {}, ordine = 'cpu', scelto = null, fermo = false, primo = true, vista = null, storia = [], registro = [], oltre = {};
const spenti = new Set(), nodi = new Map(), pc = new Map(), STORIA = 150;
let archi = [], energia = 1;

/* Ogni PC ha i suoi dati; quelli del PC aperto stanno nelle variabili globali che i riquadri disegnano. */
const nuovoPc = (nome, id) => ({nome, id, liberi: {}, guasti: null, D: null, storia: [], registro: [], oltre: {}, primo: true, stato: 'collegamento', testo: ''});
function carica(id) { const s = pc.get(id) || nuovoPc(''); ({D, storia, registro, oltre, primo} = s); return s; }
function con(id, f) { const s = carica(id); f(s); s.D = D; s.primo = primo; carica(vista); }
function colori() { const s = getComputedStyle(document.documentElement); for (const k of ['sup', 'dentro', 'testo', 'tenue', 'griglia', 'bordo', 'spento', 'male', 'attento', 'c1', 'c2', 'c3', 'c4', 'c5', 'c6', 'c7']) C[k] = s.getPropertyValue('--' + k).trim(); }
function tela(id, fondo) {
  const c = $(id), r = devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
  if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); }
  const x = c.getContext('2d'); x.setTransform(r, 0, 0, r, 0, 0); x.globalAlpha = 1; if (fondo) { x.fillStyle = C[fondo]; x.fillRect(0, 0, w, h); } else x.clearRect(0, 0, w, h); x.font = '11px "DejaVu Sans Mono",monospace'; x.textBaseline = 'middle';
  return [x, w, h];
}
function annota(tipo, testo, grave) { registro.unshift({t: D ? D.ora : Date.now() / 1000, tipo, testo, grave}); registro.length = Math.min(registro.length, 200); }

/* ---- 01 mappa ---- */
const visibile = p => !spenti.has(p.gruppo) && (p.gruppo !== 'nucleo' || imp.nucleo);
function centri(w, h) {
  const presenti = Object.keys(GRUPPI).filter(g => [...nodi.values()].some(n => n.p.gruppo === g)), out = {};
  presenti.forEach((g, i) => { const a = i / presenti.length * 2 * Math.PI - 2.2; out[g] = [w * .56 + Math.cos(a) * w * .29, h * .49 + Math.sin(a) * h * .3]; });
  return out;
}
function aggiornaMappa() {
  const vivi = new Set(), [w, h] = [$('mappa').clientWidth, $('mappa').clientHeight];
  const nuovi = [];
  for (const p of D.processi || []) {
    if (!visibile(p)) continue;
    const k = p.pid + ':' + p.nato; vivi.add(k);
    const n = nodi.get(k);
    if (n) n.p = p; else { const q = {k, p, vx: 0, vy: 0, x: null, y: null}; nodi.set(k, q); nuovi.push(q); }
  }
  let cambiati = nuovi.length;
  for (const k of nodi.keys()) if (!vivi.has(k)) { nodi.delete(k); cambiati++; }
  const c = centri(w, h);
  for (const n of nuovi) { const [x, y] = c[n.p.gruppo]; const a = Math.random() * 6.28, r = 15 + Math.random() * 60; n.x = x + Math.cos(a) * r; n.y = y + Math.sin(a) * r; }
  const perPid = new Map([...nodi.values()].map(n => [n.p.pid, n]));
  archi = []; for (const n of nodi.values()) { const q = perPid.get(n.p.padre); if (q) archi.push([q, n]); n.r = Math.max(2.5, Math.min(16, Math.sqrt(n.p.ram / 1048576) * .55)); }
  if (cambiati) energia = Math.max(energia, Math.min(1, .15 + cambiati / 40));
}
function forze(w, h) {
  if (energia < .02) return;
  const a = [...nodi.values()], c = centri(w, h);
  for (let i = 0; i < a.length; i++) {
    const n = a[i], [cx, cy] = c[n.p.gruppo];
    n.vx += (cx - n.x) * .012 * energia; n.vy += (cy - n.y) * .016 * energia;
    for (let j = i + 1; j < a.length; j++) {
      const m = a[j]; let dx = n.x - m.x, dy = n.y - m.y; const d2 = dx * dx + dy * dy + .1; if (d2 > 4900) continue;
      const f = Math.min(3, (n.r + m.r + 14) * 2.2 / d2) * energia; dx *= f * .5; dy *= f * .5; n.vx += dx; n.vy += dy; m.vx -= dx; m.vy -= dy;
    }
  }
  for (const [p, q] of archi) { const k = p.p.gruppo === q.p.gruppo ? .012 : .0006, dx = (q.x - p.x) * k * energia, dy = (q.y - p.y) * k * energia; p.vx += dx * .3; p.vy += dy * .3; q.vx -= dx; q.vy -= dy; }
  for (const n of a) { n.vx *= .82; n.vy *= .82; n.x = Math.max(n.r + 4, Math.min(w - n.r - 4, n.x + n.vx)); n.y = Math.max(n.r + 26, Math.min(h - n.r - 24, n.y + n.vy)); }
  energia *= .975;
}
function assesta() { const c = $('mappa'); for (let i = 0; i < 300 && energia >= .02; i++) forze(c.clientWidth, c.clientHeight); }
function disegnaMappa() {
  const [x, w, h] = tela('mappa', 'sup'); if (energia > .9) assesta(); else forze(w, h);
  for (const [p, q] of archi) { x.globalAlpha = .38; x.strokeStyle = C[GRUPPI[q.p.gruppo][1]]; x.lineWidth = 1; x.beginPath(); x.moveTo(p.x, p.y); x.lineTo(q.x, q.y); x.stroke(); }
  for (const n of nodi.values()) {
    x.globalAlpha = 1; x.fillStyle = C[GRUPPI[n.p.gruppo][1]]; x.strokeStyle = C.sup; x.lineWidth = 2; x.beginPath(); x.arc(n.x, n.y, n.r, 0, 7); x.stroke(); x.fill();
    if (n.p.pid === scelto) { x.strokeStyle = C.testo; x.beginPath(); x.arc(n.x, n.y, n.r + 5, 0, 7); x.stroke(); }
  }
  x.textAlign = 'center'; const c = centri(w, h);
  for (const g in c) {
    const miei = [...nodi.values()].filter(n => n.p.gruppo === g), cx = miei.reduce((s, n) => s + n.x, 0) / miei.length, su = Math.max(14, Math.min(...miei.map(n => n.y - n.r)) - 13);
    const e = GRUPPI[g][0], l = x.measureText(e).width + 16; x.fillStyle = C.dentro; x.strokeStyle = C[GRUPPI[g][1]]; x.lineWidth = 1; x.beginPath(); x.rect(cx - l / 2, su - 9, l, 18); x.fill(); x.stroke(); x.fillStyle = C.testo; x.fillText(e, cx, su);
  }
}
function disegnaImpulsi(t) {
  const [x] = tela('impulsi'); if (!imp.fluidita) return; x.fillStyle = C.testo;
  for (const [p, q] of archi) if (q.p.cpu >= .1) {
    const s = (t / 1000 * Math.min(1.6, .35 + q.p.cpu / 15) + q.p.pid % 97 / 97) % 1;
    x.beginPath(); x.arc(p.x + (q.x - p.x) * s, p.y + (q.y - p.y) * s, 1.8, 0, 7); x.fill();
  }
}
function legenda() {
  const box = $('legenda'), conta = {}; box.hidden = !D.processi; for (const p of D.processi || []) conta[p.gruppo] = (conta[p.gruppo] || 0) + 1;
  box.replaceChildren(...Object.entries(GRUPPI).filter(([g]) => conta[g] && (g !== 'nucleo' || imp.nucleo)).map(([g, [nome, col]]) => {
    const b = el('button', spenti.has(g) ? 'no' : ''), p = el('span', 'punto'); p.style.background = `var(--${col})`; b.append(p, el('span', '', nome), el('span', '', conta[g]));
    b.title = 'Mostra o nascondi'; b.onclick = () => { spenti.has(g) ? spenti.delete(g) : spenti.add(g); aggiornaMappa(); energia = 1; legenda(); ridisegna(); }; return b;
  }));
}
function sotto(ev) { const r = $('mappa').getBoundingClientRect(), mx = ev.clientX - r.left, my = ev.clientY - r.top; let best = null, bd = 1e9; for (const n of nodi.values()) { const d = Math.hypot(n.x - mx, n.y - my) - n.r; if (d < 8 && d < bd) { bd = d; best = n; } } return best; }
function sugg(ev, testo) { const s = $('sugg'); if (!testo) { s.hidden = true; return; } s.textContent = testo; s.hidden = false; s.style.left = Math.min(ev.clientX + 14, innerWidth - s.offsetWidth - 6) + 'px'; s.style.top = Math.min(ev.clientY + 14, innerHeight - s.offsetHeight - 6) + 'px'; }
$('mappa').onmousemove = ev => { const n = sotto(ev); $('mappa').style.cursor = n ? 'pointer' : 'default'; sugg(ev, n && `${n.p.nome}\nPID ${n.p.pid} · CPU ${num(n.p.cpu, 1)}% · RAM ${byte(n.p.ram)}`); };
$('mappa').onmouseleave = () => sugg();
$('mappa').onclick = ev => { const n = sotto(ev); scegli(n ? n.p.pid : null); };

/* ---- 02 flusso e scheda ---- */
let fase = 0;
function disegnaFlusso(dt) {
  const [x, w, h] = tela('flusso', 'sup'), bw = Math.min(128, w * .28), bh = 44; if (!D) return;
  x.fillStyle = C.griglia; for (let i = 10; i < w; i += 18) for (let j = 10; j < h; j += 18) x.fillRect(i, j, 1, 1);
  const T = {
    rete: [.16, .22, 'Rete', `${D.rete.connessioni ?? '–'} connessioni`, 'c5'], cpu: [.5, .22, 'CPU', num(D.cpu.perc) + '%', 'c1'],
    gpu: [.84, .22, 'Grafica', D.gpu && D.gpu.mhz != null ? D.gpu.mhz + ' MHz' : 'n.d.', 'c7'], ram: [.32, .78, 'RAM', `${byte(D.ram.usata)} · ${num(D.ram.perc)}%`, 'c3'], disco: [.74, .78, 'Disco', D.dischi[0] ? `${byte(D.dischi[0].usato)} · ${num(D.dischi[0].perc)}%` : 'n.d.', 'c2']};
  const lim = (v, m) => Math.max(m / 2 + 3, Math.min(w - m / 2 - 3, v)), P = k => [lim(T[k][0] * w, bw), T[k][1] * h];
  const linea = (a, b, dx, v, etich) => {
    const [ax, ay] = P(a), [bx, by] = P(b); x.strokeStyle = C.bordo; x.lineWidth = 1.5; x.beginPath(); x.moveTo(ax + dx, ay); x.lineTo(bx + dx, by); x.stroke();
    if (v > 0 && imp.fluidita) { const n = Math.min(6, 1 + Math.floor(Math.log10(v + 1))); x.fillStyle = C.testo; for (let i = 0; i < n; i++) { const s = (fase + i / n) % 1; x.beginPath(); x.arc(ax + dx + (bx - ax) * s, ay + (by - ay) * s, 2.2, 0, 7); x.fill(); } }
    return etich;
  };
  fase = (fase + dt / 2200) % 1;
  linea('rete', 'cpu', 0, D.rete.giu + D.rete.su); linea('cpu', 'gpu', 0, 0); linea('cpu', 'ram', 0, 0); linea('ram', 'disco', 0, D.disco.letti + D.disco.scritti);
  for (const k in T) {
    const [px, py] = P(k), [, , nome, val, col] = T[k]; x.fillStyle = C.dentro; x.fillRect(px - bw / 2, py - bh / 2, bw, bh); x.strokeStyle = C.bordo; x.lineWidth = 1; x.strokeRect(px - bw / 2, py - bh / 2, bw, bh);
    x.fillStyle = C[col]; x.fillRect(px - bw / 2, py - bh / 2, 4, bh); x.textAlign = 'left'; x.fillStyle = C.testo; x.fillText(nome, px - bw / 2 + 12, py - 9); x.fillStyle = C.tenue; x.fillText(val, px - bw / 2 + 12, py + 9, bw - 16);
  }
  x.fillStyle = C.testo; x.textAlign = 'left'; const [rx, ry] = P('rete'), [dx, dy] = P('disco');
  x.fillText(`↓ ${byte(D.rete.giu)}/s`, rx - bw / 2, ry + bh / 2 + 12); x.fillText(`↑ ${byte(D.rete.su)}/s`, rx - bw / 2, ry + bh / 2 + 26);
  x.fillText(`letti ${byte(D.disco.letti)}/s`, dx - bw / 2, dy - bh / 2 - 26); x.fillText(`scritti ${byte(D.disco.scritti)}/s`, dx - bw / 2, dy - bh / 2 - 12);
}
let info = null;
function scegli(pid) { scelto = pid; info = null; if (pid != null) manda('dettaglio', {id: vista, pid}); scheda(); ridisegna(); }
window.dettaglio = d => { if (d.id === vista && d.pid === scelto) { info = d; scheda(); } };
function scheda() {
  const s = $('scheda'); if (!D.processi) { s.replaceChildren(el('span', '', SENZA)); return; } if (scelto == null) { s.replaceChildren(el('span', '', 'Fai clic su un processo, nella mappa o nella classifica, per vederne i dettagli.')); return; }
  const p = D.processi.find(q => q.pid === scelto); if (!p || (info && info.finito)) { s.replaceChildren(el('span', '', `Il processo ${scelto} è terminato.`)); return; }
  const kv = el('div', 'kv'), r = (a, b) => kv.append(el('span', '', a), el('span', '', b)); r('PID', p.pid); r('CPU / RAM', `${num(p.cpu, 1)}% / ${byte(p.ram)}`);
  if (info) { r('Utente', info.utente); r('Thread', info.thread); r('Avviato', new Date(info.nato * 1000).toLocaleString('it-IT')); r('Comando', info.comando || '(nessuno)'); }
  s.replaceChildren(el('b', '', p.nome), kv);
}

/* ---- 03 classifica e dischi ---- */
const SENZA = 'Per questo PC si legge solo lo stato della macchina. I processi si attivano da «Gestisci PC».';
function classifica() {
  if (!D.processi) $('classifica').replaceChildren(el('span', '', SENZA)); else {
  const io = ordine === 'disco' || ordine === 'rete', quanto = p => io ? (p[ordine] || [0, 0])[0] + (p[ordine] || [0, 0])[1] : p[ordine];
  const a = D.processi.filter(p => (p.gruppo !== 'nucleo' || imp.nucleo) && (!io || quanto(p))).sort((p, q) => quanto(q) - quanto(p)).slice(0, 12), max = ordine === 'cpu' ? Math.max(10, a[0].cpu) : a.length ? quanto(a[0]) : 1;
  const dettagli = p => io && p[ordine] ? (ordine === 'disco' ? `\nLetti ${byte(p.disco[0])}/s · scritti ${byte(p.disco[1])}/s` : `\nRicevuti ${byte(p.rete[0])}/s · inviati ${byte(p.rete[1])}/s`) : '';
  $('classifica').replaceChildren(...a.map(p => { const v = el('div', 'voce'), b = el('div', 'barra'), i = el('i'); i.style.width = Math.min(100, quanto(p) / max * 100) + '%'; b.append(i); v.append(el('span', '', p.nome), b, el('span', '', ordine === 'cpu' ? num(p.cpu, 1) + '%' : byte(quanto(p)) + (io ? '/s' : ''))); v.title = `PID ${p.pid}${dettagli(p)}`; v.onclick = () => scegli(p.pid); return v; }));
  if (io) $('classifica').append(el('p', 'aiuto', (a.length ? '' : 'Nessuna attività in questo momento. ') + (ordine === 'disco' ? 'Linux mostra solo i processi del tuo utente.' : 'Solo TCP e processi del tuo utente: non conta i video via QUIC.')));
  }
  $('dischi').replaceChildren(...D.dischi.map(d => { const v = el('div', 'disco'), t = el('div'), b = el('div', 'barra'), i = el('i'); i.style.width = d.perc + '%'; if (d.perc >= imp.disco) i.style.background = 'var(--male)'; b.append(i); t.append(el('b', '', d.punto), el('span', '', (d.perc >= imp.disco ? '⚠ ' : '') + num(d.perc) + '%')); v.append(t, b, el('small', '', `${suTotale(d.usato, d.totale)} · ${byte(d.libero)} liberi`)); return v; }));
}
document.querySelectorAll('[data-ord]').forEach(b => b.onclick = () => { ordine = b.dataset.ord; document.querySelectorAll('[data-ord]').forEach(c => c.classList.toggle('si', c === b)); if (D) classifica(); });

/* ---- 04 andamento ---- */
let periodo = 0, passato = null, chiesto = 0;  // periodo: 0 = dal vivo, altrimenti ore da leggere dallo storico
function chiediStorico() { if (periodo && vista !== 'tutti' && Date.now() - chiesto > 60000) { chiesto = Date.now(); manda('storico', {id: vista, ore: periodo}); } }
window.storico = s => { if (s.id === vista && s.ore === periodo) { passato = s; ridisegna(); } };
document.querySelectorAll('[data-ore]').forEach(b => b.onclick = () => { periodo = Number(b.dataset.ore); passato = null; chiesto = 0; puntato = {}; document.querySelectorAll('[data-ore]').forEach(c => c.classList.toggle('si', c === b)); chiediStorico(); if (D) tutto(); });
const quando = t => new Date(t * 1000).toLocaleString('it-IT', periodo === 168 ? {weekday: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit'} : {hour: '2-digit', minute: '2-digit'});
function disegnaPassato(id) {
  const g = GRAFICI[id], [x, w, h] = tela(id, 'dentro'), p = passato ? passato.punti : [], sx = id === 'gB' ? 74 : 40, base = h - 20, alto = base - 8;
  x.fillStyle = C.tenue; if (!p.length) { x.textAlign = 'center'; x.fillText(passato ? 'Ancora nessun dato: si registra mentre il cruscotto è aperto' : 'Lettura…', w / 2, h / 2, w - 10); return; }
  const m = id === 'gA' ? 100 : Math.max(10240, ...p.flatMap(s => [s.giu, s.su])) * 1.1, px = t => sx + (t - passato.da) / (passato.a - passato.da) * (w - sx - 4), py = v => base - v / m * alto;
  for (const q of [0, .5, 1]) { const y = base - q * alto; x.textAlign = 'right'; x.strokeStyle = q ? C.griglia : C.bordo; x.lineWidth = 1; x.beginPath(); x.moveTo(sx, y); x.lineTo(w, y); x.stroke(); x.fillStyle = C.tenue; x.fillText(g.f(m * q), sx - 6, Math.max(6, y)); }
  x.textAlign = 'center'; for (const q of [.15, .5, .85]) { const t = passato.da + q * (passato.a - passato.da); x.fillText(periodo === 168 ? new Date(t * 1000).toLocaleDateString('it-IT', {weekday: 'short', day: '2-digit'}) : quando(t), px(t), h - 7); }
  for (const [, k, c] of g.serie) { x.strokeStyle = x.fillStyle = C[c]; x.lineWidth = 2; x.lineJoin = 'round'; x.beginPath(); p.forEach((s, i) => { const unito = i && s.t - p[i - 1].t < passato.passo * 1.6; unito ? x.lineTo(px(s.t), py(s[k])) : x.moveTo(px(s.t), py(s[k])); if (!unito) x.lineTo(px(s.t) + 1, py(s[k])); }); x.stroke(); }
  if (puntato[id] == null) return;
  const t = passato.da + (puntato[id] - sx) / (w - sx - 4) * (passato.a - passato.da), s = p.reduce((a, b) => Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a);
  x.strokeStyle = C.tenue; x.lineWidth = 1; x.beginPath(); x.moveTo(px(s.t), 0); x.lineTo(px(s.t), base); x.stroke(); return s;
}
const GRAFICI = {gA: {serie: [['CPU', 'cpu', 'c1'], ['RAM', 'ram', 'c2']], f: v => num(v) + '%', max: () => 100, leg: 'legA'}, gB: {serie: [['Ricevuti', 'giu', 'c1'], ['Inviati', 'su', 'c2']], f: v => byte(v) + '/s', max: () => Math.max(10240, ...storia.flatMap(s => [s.giu, s.su])) * 1.1, leg: 'legB'}};
let puntato = {};
const inValore = (k, s) => k === 'ram' ? ` (${byte(s.usata)})` : '';
function disegnaGrafico(id) {
  if (periodo) return disegnaPassato(id);
  const g = GRAFICI[id], [x, w, h] = tela(id, 'dentro'), m = g.max(), sx = id === 'gB' ? 74 : 40, base = h - 6, alto = base - 8, px = i => w - 4 - (storia.length - 1 - i) * (w - sx - 4) / (STORIA - 1), py = v => base - v / m * alto;
  x.textAlign = 'right'; for (const q of [0, .5, 1]) { const y = base - q * alto; x.strokeStyle = q ? C.griglia : C.bordo; x.lineWidth = 1; x.beginPath(); x.moveTo(sx, y); x.lineTo(w, y); x.stroke(); x.fillStyle = C.tenue; x.fillText(g.f(m * q), sx - 6, Math.max(6, Math.min(h - 6, y))); }
  for (const [, k, c] of g.serie) { x.strokeStyle = C[c]; x.lineWidth = 2; x.lineJoin = 'round'; x.beginPath(); storia.forEach((s, i) => i ? x.lineTo(px(i), py(s[k])) : x.moveTo(px(i), py(s[k]))); x.stroke(); }
  if (puntato[id] != null) { const i = Math.max(0, Math.min(storia.length - 1, storia.length - 1 - Math.round((w - 4 - puntato[id]) / ((w - sx - 4) / (STORIA - 1))))), s = storia[i]; if (s) { x.strokeStyle = C.tenue; x.lineWidth = 1; x.beginPath(); x.moveTo(px(i), 0); x.lineTo(px(i), base); x.stroke(); for (const [, k, c] of g.serie) { x.fillStyle = C[c]; x.strokeStyle = C.dentro; x.lineWidth = 2; x.beginPath(); x.arc(px(i), py(s[k]), 4, 0, 7); x.stroke(); x.fill(); } return s; } }
}
for (const id in GRAFICI) {
  $(id).onmousemove = ev => { puntato[id] = ev.offsetX; const s = disegnaGrafico(id), g = GRAFICI[id]; sugg(ev, s && (periodo ? quando(s.t) : ora(s.t)) + g.serie.map(([n, k]) => `\n${n}: ${g.f(s[k])}${inValore(k, s)}`).join('')); };
  $(id).onmouseleave = () => { delete puntato[id]; sugg(); disegnaGrafico(id); };
}
function legendaGrafici() { const s = storia[storia.length - 1]; for (const id in GRAFICI) { const g = GRAFICI[id]; $(g.leg).replaceChildren(...g.serie.map(([n, k, c]) => { const e = el('span'), i = el('i'); i.style.background = `var(--${c})`; e.append(i, `${n} ${g.f(s[k])}${inValore(k, s)}`); return e; })); } }

/* ---- 05 temperatura ---- */
function disegnaGauge() {
  const [x, w, h] = tela('gauge', 'sup'); if (!D) return; x.textAlign = 'center';
  if (!D.temp) { x.fillStyle = C.tenue; x.fillText('Nessun sensore disponibile', w / 2, h / 2); return; }
  const r = Math.min(w, h * 1.12) / 2 - 6, cx = w / 2, cy = h * .53, N = 40, inizio = Math.PI * .75, arco = Math.PI * 1.5, tot = 110, v = D.temp.gradi, sop = v >= imp.temp;
  for (let i = 0; i < N; i++) { const g = i / N * tot, a = inizio + i / N * arco; x.strokeStyle = g < v ? (g >= imp.temp ? C.male : C.c4) : C.spento; x.lineWidth = Math.max(8, r * .17); x.beginPath(); x.arc(cx, cy, r - x.lineWidth / 2, a + .012, a + arco / N - .025); x.stroke(); }
  const a = inizio + imp.temp / tot * arco; x.strokeStyle = C.testo; x.lineWidth = 2; x.beginPath(); x.moveTo(cx + Math.cos(a) * r * .76, cy + Math.sin(a) * r * .76); x.lineTo(cx + Math.cos(a) * (r + 3), cy + Math.sin(a) * (r + 3)); x.stroke();
  x.fillStyle = C.testo; x.font = `bold ${Math.round(r * .38)}px "DejaVu Sans Mono",monospace`; x.fillText(num(v) + '°', cx, cy - 4); x.font = '11px "DejaVu Sans Mono",monospace'; x.fillStyle = C.tenue; x.fillText(sop ? '⚠ oltre soglia' : 'nella norma', cx, cy + r * .33); x.fillText(`soglia ${imp.temp}°`, cx, cy + r * .33 + 16);
}

/* ---- 06, 07, testata ---- */
function misura(nome, perc, testo, col, valore) { const r = el('div', 'mis'), b = el('div', 'barra'), i = el('i'); i.style.width = Math.min(100, perc) + '%'; i.style.background = `var(--${col})`; b.append(i); const t = el('span', '', testo); if (valore) t.append(el('small', '', valore)); r.append(el('span', '', nome), b, t); return r; }
function processore() {
  const r = [];  // prima la memoria: con molte CPU finirebbe fuori vista
  r.push(misura('RAM', D.ram.perc, num(D.ram.perc) + '%', 'c2', suTotale(D.ram.usata, D.ram.totale)));
  if (D.ram.swapTotale) r.push(misura('Swap', D.ram.swap / D.ram.swapTotale * 100, num(D.ram.swap / D.ram.swapTotale * 100) + '%', 'c2', suTotale(D.ram.swap, D.ram.swapTotale)));
  r.push(...D.cpu.nuclei.map((v, i) => misura('CPU ' + (i + 1), v, num(v) + '%', 'c1')));
  $('nuclei').classList.toggle('due', !imp.senzaLocale && r.length > 7); $('nuclei').replaceChildren(...r); $('mhz').textContent = D.cpu.mhz ? num(D.cpu.mhz) + ' MHz' : '';
}
function valori(d) {
  const disco = d.dischi.reduce((a, q) => !a || q.perc > a.perc ? q : a, null);
  return [['cpu', 'CPU', d.cpu.perc, '%', d.cpu.mhz ? num(d.cpu.mhz / 1000, 1) + ' GHz' : ''], ['ram', 'RAM', d.ram.perc, '%', suTotale(d.ram.usata, d.ram.totale)], ['temp', 'Temp.', d.temp ? d.temp.gradi : null, '°C', ''], ['disco', 'Disco', disco ? disco.perc : null, '%', disco ? suTotale(disco.usato, disco.totale) : '']].map(([k, nome, val, u, valore]) => ({k, nome, val, u, valore, alto: val != null && val >= imp[k]}));
}
/* ---- 08 sicurezza, 09 salute ---- */
const manca = v => v && v.attesa ? 'lettura in corso…' : null;
function sicurezza() {
  const s = D.sicurezza, box = titolo => { const e = el('div', 'riquadro'); e.append(el('b', '', titolo)); return e; }, riga = (a, b, t) => { const e = el('div'); e.append(el('span', '', a), el('span', '', b)); e.title = t || `${a} ${b}`; return e; };
  if (!s || s.attesa || !s.porte) { $('sicurezza').replaceChildren(el('span', '', manca(s) || 'Dati non disponibili su questo PC.')); $('nSic').textContent = ''; return; }
  const gruppi = new Map(), esposte = s.porte.filter(p => p.esposta);
  for (const p of esposte) { const k = (p.prog || p.servizio || (D.processi ? 'altro utente' : 'porta')) + '|' + p.proto; gruppi.set(k, [...(gruppi.get(k) || []), p.porta]); }
  const a = box(`Porte aperte verso fuori (${esposte.length})`), dentro = s.porte.length - esposte.length;
  for (const [k, v] of [...gruppi].sort((x, y) => x[0].endsWith('udp') - y[0].endsWith('udp'))) { const [n, proto] = k.split('|'); a.append(riga(n, `${proto.toUpperCase()} ${v.slice(0, 2).join(', ')}${v.length > 2 ? ` +${v.length - 2}` : ''}`, `${n} · ${proto.toUpperCase()} ${v.join(', ')}`)); }
  if (!gruppi.size) a.append(el('small', '', 'Nessuna.')); a.append(el('small', '', `Altre ${dentro} solo interne. Il firewall può comunque bloccarle.`));
  const b = box('Chi è collegato'), c = box('Collegamenti con Internet' + (s.esterne && s.esterne.length ? ` (${s.esterne.length})` : ''));
  if (!s.sessioni) for (const e of [b, c]) e.append(el('small', '', SENZA)); else {
    for (const u of s.sessioni) b.append(riga(u.utente, u.da && !u.da.startsWith(':') ? 'da ' + u.da : 'dal PC', `${u.utente} · ${u.dove} ${u.da}`)); if (!s.sessioni.length) b.append(el('small', '', 'Nessuno.'));
    for (const e of s.esterne || []) c.append(riga(e.entra ? `⚠ da ${e.ip}` : e.prog || 'altro utente', (e.entra ? `verso la porta ${e.porta}` : `${e.ip}:${e.porta}`) + (e.n > 1 ? ` ×${e.n}` : ''))); if (!(s.esterne || []).length) c.append(el('small', '', 'Nessuno in questo momento.'));
  }
  $('sicurezza').replaceChildren(a, b, c); $('nSic').textContent = `${esposte.filter(p => p.proto === 'tcp').length} porte TCP esposte`;
}
const statoDisco = d => d.sano === false || d.errori > 0;
function salute() {
  const r = [], voce = (nome, testo, male) => { const e = el('div'); e.append(el('span', '', nome), el('span', male ? 'male' : '', (male ? '⚠ ' : '') + testo)); r.push([e, male]); }, s = D.salute;
  if (!s) { $('salute').replaceChildren(el('span', '', 'Dati non disponibili su questo PC.')); return; }
  for (const d of s.dischi) voce('Disco ' + d.nome, d.sano == null ? (d.scheda ? 'scheda SD: non fornisce dati di salute' : s.smart ? 'il disco non fornisce dati' : 'n.d.: serve il pacchetto cruscotto-pc su quel PC') : [d.sano ? 'sano' : 'STA PER GUASTARSI: salva subito i dati', d.usura != null ? `usura ${d.usura}%` : '', d.errori != null ? `${d.errori} errori` : '', d.ore != null ? `${num(d.ore)} ore` : ''].filter(Boolean).join(' · '), statoDisco(d));
  if (s.errori != null) voce('File system', s.errori ? `${num(s.errori)} errori registrati: controlla il disco` : 'nessun errore', s.errori > 0);
  const p = D.pressione; voce('Attese', p ? `CPU ${num(p.cpu || 0)}% · memoria ${num(p.memory || 0)}% · disco ${num(p.io || 0)}%` : 'non misurate da questo sistema', p && ((p.memory || 0) >= 20 || (p.io || 0) >= 40));
  const a = D.aggiornamenti; voce('Aggiornamenti', manca(a) || (!a ? 'n.d.' : (a.totale ? `${a.totale} in attesa` + (a.sicurezza ? `, ${a.sicurezza} di sicurezza` : '') : 'nessuno in attesa') + (a.riavvio ? ' · serve un riavvio' : '') + (a.elenco && D.ora - a.elenco > 7 * 86400 ? ` · elenco vecchio di ${durata(D.ora - a.elenco)}` : '')), a && (a.sicurezza > 0 || a.riavvio));
  const c = D.container; if (c && !c.attesa && c.length) { const m = c.filter(q => q.male); voce('Container', `${c.filter(q => q.attivo).length} attivi su ${c.length}` + (m.length ? ` · da vedere: ${m.map(q => q.nome).join(', ')}` : ''), m.length > 0); r[r.length - 1][0].title = c.map(q => `${q.nome}: ${q.stato}`).join('\n'); } else voce('Container', manca(c) || (c ? 'nessuno' : 'nessuno visibile'));
  const b = D.batteria; if (b) voce('Batteria', b.salute == null ? `carica ${b.perc}%` : `tiene il ${b.salute}% di quando era nuova` + (b.cicli ? ` · ${b.cicli} cicli` : ''), b.salute != null && b.salute < 50);
  $('salute').replaceChildren(...r.map(q => q[0])); const male = r.filter(q => q[1]).length; $('nSal').textContent = male ? `⚠ ${male} da vedere` : '✓ tutto bene';
}
/* ---- avvisi ---- */
let avvisi = [];
function segnala(s, testo) {
  const a = {t: Date.now() / 1000, id: s.id, pc: s.nome, testo, fine: null, visto: false}; avvisi.unshift(a); avvisi.length = Math.min(avvisi.length, 200);
  annota('AVVISO', testo, true); manda('avviso', `${s.nome}: ${testo}`); mostraAvvisi(); return a;
}
/* Un avviso parte dopo n letture anomale di fila e si chiude dopo altrettante (al più 3) normali: niente raffiche sui valori ballerini. */
function allarme(s, k, attivo, testo, n = 3) {
  const o = oltre[k] || (oltre[k] = {n: 0, m: 0, a: null}); o.n = attivo ? o.n + 1 : 0; o.m = attivo ? 0 : o.m + 1;
  if (!o.a && o.n >= n) o.a = segnala(s, testo()); else if (o.a && o.m >= Math.min(n, 3)) { o.a.fine = Date.now() / 1000; annota('rientro', o.a.testo); o.a = null; mostraAvvisi(); }
}
const letture = sec => Math.max(2, Math.ceil(sec / imp.intervallo));
function valuta(s, prima) {
  for (const {k, nome, val, u, alto, valore} of valori(D)) if (k !== 'disco') allarme(s, k, alto, () => `${nome} a ${num(val)}${u}${k === 'ram' ? ` (${valore})` : ''}, soglia ${imp[k]}${u}`);
  for (const d of D.dischi) {
    allarme(s, 'disco' + d.punto, d.perc >= imp.disco, () => `Disco ${d.punto} pieno al ${num(d.perc)}%, liberi ${byte(d.libero)}`);
    // riempimento anomalo: al ritmo degli ultimi 10 minuti si esaurisce entro 2 ore
    const v = s.liberi[d.punto] || (s.liberi[d.punto] = []); v.push([D.ora, d.libero]); while (D.ora - v[0][0] > 600) v.shift();
    const dt = D.ora - v[0][0], ritmo = dt > 120 ? (v[0][1] - d.libero) / dt : 0;
    allarme(s, 'ritmo' + d.punto, ritmo > 0 && d.libero / ritmo < 7200, () => `Il disco ${d.punto} si sta riempiendo in fretta: pieno tra circa ${durata(d.libero / ritmo)}`);
  }
  const swap = D.ram.swapTotale ? D.ram.swap / D.ram.swapTotale * 100 : 0;
  allarme(s, 'swap', swap >= imp.swap, () => `Memoria di scambio al ${num(swap)}%: la RAM non basta`);
  allarme(s, 'invio', D.rete.su >= imp.invio * 1048576, () => `Invio continuo in rete: ${byte(D.rete.su)}/s da oltre un minuto`, letture(60));
  allarme(s, 'ro', !!D.solaLettura, () => 'Il disco di sistema è in sola lettura: possibile guasto del disco', 1);
  for (const d of D.salute ? D.salute.dischi : []) allarme(s, 'smart' + d.nome, statoDisco(d), () => d.sano === false ? `Il disco ${d.nome} sta per guastarsi: salva subito i dati` : `Il disco ${d.nome} ha ${d.errori} settori o dati danneggiati`, 1);
  for (const k of Object.keys(oltre)) if (k.startsWith('smart') && !(D.salute && D.salute.dischi.some(d => 'smart' + d.nome === k))) allarme(s, k, false, null, 1);  // disco scollegato
  allarme(s, 'fs', !!(D.salute && D.salute.errori), () => `Errori nel file system (${D.salute.errori}): possibile guasto del disco`, 1);
  if (D.sicurezza && D.sicurezza.porte) {  // solo TCP: le porte UDP temporanee cambiano di continuo
    const ora = new Map(D.sicurezza.porte.filter(p => p.esposta && p.proto === 'tcp').map(p => [p.porta, p])); s.porte = s.porte || new Set(ora.keys());
    for (const [n, p] of ora) if (!s.porte.has(n)) { s.porte.add(n); annota('porta', `Nuova porta raggiungibile da fuori: ${n}${p.prog ? ` (${p.prog})` : ''}`, true); }
  }
  if (D.guasti) { if (s.guasti) for (const g of D.guasti) if (!s.guasti.includes(g)) segnala(s, `Servizio in errore: ${g}`).fine = D.ora; if (!s.guasti && D.guasti.length) annota('servizi', 'Già in errore: ' + D.guasti.join(', ')); s.guasti = D.guasti; }
  if (prima && D.ora - D.avvio < prima.ora - prima.avvio - 60) segnala(s, 'Il PC è stato riavviato').fine = D.ora;
  if (D.processi) {
    const vivi = new Set();
    for (const p of D.processi) { const uso = p.cpu * D.cpu.nuclei.length, k = 'p:' + p.pid + ':' + p.nato; if (uso >= imp.processo || oltre[k]) { vivi.add(k); allarme(s, k, uso >= imp.processo, () => `${p.nome} (${p.pid}) usa la CPU al ${num(uso)}% di un core da ${imp.minuti} min`, letture(imp.minuti * 60)); if (!oltre[k].n && !oltre[k].a) delete oltre[k]; } }
    for (const k of Object.keys(oltre)) if (k.startsWith('p:') && !vivi.has(k)) { if (oltre[k].a) { oltre[k].a.fine = D.ora; mostraAvvisi(); } delete oltre[k]; }
  }
}
function cartello(a, banda) {
  const e = el('div', 'avviso' + (a.fine && !banda ? ' chiuso' : '')), d = el('div'); d.append(el('b', '', (a.fine ? '' : '⚠ ') + a.pc), el('span', '', ' · ' + a.testo), el('small', '', ora(a.t) + (a.fine ? a.fine - a.t > 1 ? ` · rientrato alle ${ora(a.fine)}` : '' : ' · in corso')));
  const b = el('button', '', 'Apri'); b.type = 'button'; b.onclick = () => { a.visto = true; $('davv').close(); if (pc.has(a.id) && pc.get(a.id).D) apri(a.id); mostraAvvisi(); }; e.append(d, b);
  if (banda) { const v = el('button', '', 'Visto'); v.onclick = () => { a.visto = true; mostraAvvisi(); }; e.append(v); } return e;
}
function mostraAvvisi() {
  const nuovi = avvisi.filter(a => !a.visto), corso = avvisi.filter(a => !a.fine).length;
  $('bAvv').textContent = nuovi.length ? `⚠ Avvisi ${nuovi.length}` : corso ? `Avvisi (${corso} in corso)` : 'Avvisi'; $('bAvv').classList.toggle('attivi', nuovi.length > 0);
  $('banda').replaceChildren(...nuovi.slice(0, 3).map(a => cartello(a, true)));
  $('elencoAvvisi').replaceChildren(...(avvisi.length ? avvisi.map(a => cartello(a)) : [el('span', '', 'Nessun avviso da quando il cruscotto è aperto.')]));
}
function soglie() {
  const s = pc.get(vista), v = valori(D), fuori = v.filter(q => q.alto).map(q => q.nome);
  $('spie').replaceChildren(...v.map(({nome, val, u, alto, valore}) => { const e = el('div', 'spia' + (alto ? ' att' : '')); e.append(el('b', '', nome), val == null ? 'n.d.' : alto ? `⚠ ${num(val)}${u}` : `✓ ${num(val)}${u}`); if (valore) e.append(el('small', '', valore)); return e; }));
  $('statoTitolo').textContent = (s.stato === 'errore' ? '⚠ Non collegato' : s.stato === 'collegamento' ? 'Collegamento in corso…' : fermo ? 'In pausa' : fuori.length ? '⚠ Oltre soglia: ' + fuori.join(', ') : '✓ Tutto nella norma');
  $('statoTesto').textContent = s.stato === 'errore' ? `${s.testo} · dati fermi alle ${ora(D.ora)}` : `Aggiornato alle ${ora(D.ora)} · ogni ${D.ogni || imp.intervallo} s`;
}
/* ---- tutti i PC ---- */
function schede() {
  let bene = 0;
  $('tutti').replaceChildren(...[...pc].map(([id, s]) => {
    const v = s.D ? valori(s.D) : [], fuori = v.filter(q => q.alto).map(q => q.nome), ok = s.stato === 'ok', b = el('button', 'pc' + (s.stato === 'errore' || fuori.length ? ' male' : ok ? ' bene' : ''));
    if (ok && !fuori.length) bene++;
    b.append(el('b', '', s.nome), el('span', '', ok ? (fuori.length ? '⚠ Oltre soglia: ' + fuori.join(', ') : '✓ Tutto nella norma') : s.stato === 'errore' ? '⚠ Non collegato' : 'Collegamento in corso…'));
    if (s.stato === 'errore') b.append(el('small', '', s.testo));
    if (s.D) { const g = el('div', ok ? '' : 'vecchi'); g.append(...v.map(q => { const r = misura(q.nome, q.val || 0, q.val == null ? 'n.d.' : num(q.val) + q.u, 'c1', q.valore); if (q.alto) r.querySelector('i').style.background = 'var(--male)'; return r; })); b.append(g, el('small', '', ok ? `Acceso da ${durata(s.D.ora - s.D.avvio)} · ${s.D.nProcessi} processi` : `Dati fermi alle ${ora(s.D.ora)}`)); }
    b.disabled = !s.D; b.onclick = () => apri(id); return b;
  }));
  $('numeri').replaceChildren(); $('statoTitolo').textContent = fermo ? 'In pausa' : `${bene} PC su ${pc.size} nella norma`; $('statoTesto').textContent = 'Fai clic su un PC per aprirne il cruscotto';
}
function apri(id) {
  $('scelta').value = id; vista = id; scelto = null; info = null; passato = null; chiesto = 0; nodi.clear(); archi = []; energia = 1; sugg(); carica(id);
  document.querySelector('main').hidden = id === 'tutti'; $('tutti').hidden = id !== 'tutti'; mostra();
}
let nascosta = false;
window.nascondi = si => { if (nascosta === si) return; nascosta = si; if (!si && vista != null) mostra(); };
function mostra() {
  if (nascosta) return;  // i controlli e gli avvisi vanno avanti, si risparmia solo il disegno
  if (vista === 'tutti') return schede(); if (D) { tutto(); soglie(); return mostraRegistro(); }
  const s = pc.get(vista); $('statoTitolo').textContent = `${s.nome} · ` + (s.stato === 'errore' ? '⚠ Non collegato' : 'Collegamento in corso…'); $('statoTesto').textContent = s.testo;
}
function eventi(prima) {
  if (primo) { annota('avvio', `Cruscotto aperto, ${D.nProcessi} processi attivi`); primo = false; return; }
  if (!D.processi || !prima) return;
  const k = p => p.pid + ':' + p.nato, a = new Map(prima.map(p => [k(p), p])), b = new Set(D.processi.map(k));
  for (const p of D.processi) if (p.gruppo !== 'nucleo' && !a.has(k(p))) annota('avviato', `${p.nome} (${p.pid})`);
  for (const [c, p] of a) if (p.gruppo !== 'nucleo' && !b.has(c)) annota('terminato', `${p.nome} (${p.pid})`);
}
function mostraRegistro() { $('registro').replaceChildren(...registro.map(r => { const d = el('div', r.grave ? 'grave' : ''); d.append(el('span', '', ora(r.t)), el('span', '', r.tipo), el('span', '', r.testo)); return d; })); $('nReg').textContent = registro.length === 1 ? '1 evento' : `${registro.length} eventi`; }
function testata() {
  const v = [['PROCESSI', D.nProcessi], ['CONNESSIONI', D.rete.connessioni ?? 'n.d.'], ['CARICO', num(D.carico, 2)], ['ACCESO DA', durata(D.ora - D.avvio)]]; if (D.batteria) v.push(['BATTERIA', D.batteria.perc + '%']);
  $('numeri').replaceChildren(...v.map(([a, b]) => { const d = el('div'); d.append(el('dt', '', a), el('dd', '', b)); return d; }));
}

function tutto() { aggiornaMappa(); legenda(); $('nMappa').textContent = D.processi ? `${nodi.size} processi` : 'solo stato della macchina'; classifica(); legendaGrafici(); processore(); testata(); scheda(); sicurezza(); salute(); chiediStorico(); $('periodi').hidden = !imp.storico; $('tCrit').textContent = D.temp && D.temp.critica ? `critica ${num(D.temp.critica)}°` : ''; $('finestraTempo').textContent = periodo ? '' : `ultimi ${durata(STORIA * (D.ogni || imp.intervallo))}`; ridisegna(); }
function ridisegna() { if (!D) return; disegnaMappa(); disegnaImpulsi(performance.now()); disegnaFlusso(0); disegnaGrafico('gA'); disegnaGrafico('gB'); disegnaGauge(); }
window.dati = ({id, d}) => {
  if (!pc.has(id)) return;
  con(id, s => {
    const prima = D; D = d; s.stato = 'ok'; if (oltre.rete) allarme(s, 'rete', false, null, 1);
    storia.push({t: d.ora, cpu: d.cpu.perc, ram: d.ram.perc, usata: d.ram.usata, giu: d.rete.giu, su: d.rete.su}); if (storia.length > STORIA) storia.shift(); eventi(prima && prima.processi); valuta(s, prima);
  });
  if (vista === id || vista === 'tutti') mostra();
  if (vista === id && !imp.fluidita && energia >= .02) { assesta(); disegnaMappa(); }
};
window.statoPc = ({id, stato, testo}) => {
  if (!pc.has(id)) return;
  con(id, s => {
    if (stato === 'errore' && s.stato === 'ok') allarme(s, 'rete', true, () => 'Non più collegato: ' + testo, 1);
    if (stato !== 'collegamento' || s.stato !== 'errore') s.stato = stato; if (testo) s.testo = testo;  // durante i nuovi tentativi resta visibile il motivo
  });
  if (vista === id || vista === 'tutti') mostra();
};
window.nonSalvato = e => { $('statoTitolo').textContent = '⚠ Impostazioni non salvate'; $('statoTesto').textContent = e; };
window.impostazioni = c => {
  const cambia = imp.intervallo && imp.intervallo !== c.intervallo; imp = c; document.documentElement.dataset.tema = c.tema; colori();
  const elenco = [...(c.senzaLocale ? [] : [['locale', c.nomePc || 'Questo PC']]), ...c.pc.map(p => [p.id, p.nome])], vecchi = new Map(pc); pc.clear();
  for (const [id, nome] of elenco) { const s = vecchi.get(id) || nuovoPc(nome, id); s.nome = nome; if (cambia) s.storia.splice(0, s.storia.length - 1); pc.set(id, s); }
  const insieme = c.senzaLocale || pc.size > 1;  // sul cellulare non c'è un PC «locale»
  $('scelta').replaceChildren(...(insieme ? [['tutti', 'Tutti i PC']] : []).concat(elenco).map(([id, nome]) => { const o = el('option', '', nome); o.value = id; return o; }));
  if (vista == null || (vista === 'tutti' ? !insieme : !pc.has(vista))) apri(insieme ? 'tutti' : 'locale'); else mostra();
  $('scelta').value = vista; mostraAvvisi();
};

const F = $('imp').querySelector('form');
$('bTema').onclick = () => { impostazioni({...imp, tema: imp.tema === 'scuro' ? 'chiaro' : 'scuro'}); manda('salva', imp); };
$('bChiudi').onclick = () => manda('chiudi');
$('bPausa').onclick = () => { fermo = !fermo; $('bPausa').textContent = fermo ? 'Riprendi' : 'Pausa'; manda('pausa', fermo); mostra(); };
$('bImp').onclick = () => { for (const i of F.elements) if (i.name) i.type === 'checkbox' ? i.checked = imp[i.name] : i.value = imp[i.name]; for (const o of F.elements.gtk?.options || []) o.disabled = o.value > 0 && !imp.gtkPossibili.includes(Number(o.value)); if ($('notaGtk')) $('notaGtk').textContent = `In uso: GTK ${imp.gtkInUso}. Se la cambi, il cruscotto si riavvia da solo.`; $('imp').showModal(); };
$('bAnnulla').onclick = () => $('imp').close();
F.onsubmit = () => { const n = {...imp}; for (const i of F.elements) if (i.name) n[i.name] = i.type === 'checkbox' ? i.checked : Number(i.value); impostazioni(n); manda('salva', n); };
$('scelta').onchange = () => { const v = $('scelta').value; if (v !== 'tutti' && !pc.get(v).D) { apri('tutti'); $('statoTesto').textContent = `${pc.get(v).nome} non ha ancora inviato dati`; } else apri(v); };
$('bAvv').onclick = () => { mostraAvvisi(); $('davv').showModal(); };
$('bVisti').onclick = () => { avvisi.forEach(a => a.visto = true); mostraAvvisi(); };
function rigaPc(p = {}) {
  const r = el('div', 'rigapc'), campo = (k, sug, pat) => { const i = el('input'); i.dataset.k = k; i.placeholder = i.title = sug; i.value = p[k] ?? ''; if (pat) i.pattern = pat; return i; };
  const a = campo('indirizzo', 'utente@192.168.1.10', '([A-Za-z0-9_][A-Za-z0-9._\\-]*@)?[A-Za-z0-9][A-Za-z0-9.:_\\-]*'); a.required = true;
  const porta = campo('porta', 'Porta'); porta.type = 'number'; porta.min = 1; porta.max = 65535;
  const l = el('label', '', 'Processi'), q = el('input'); q.type = 'checkbox'; q.dataset.k = 'processi'; q.checked = !!p.processi; l.prepend(q);
  const t = el('button', '', 'Togli'); t.type = 'button'; t.onclick = () => r.remove(); r.append(campo('nome', 'Nome a piacere'), a, porta, l, t); $('righe').append(r); return r;
}
$('bPc').onclick = () => { $('righe').replaceChildren(); imp.pc.forEach(rigaPc); $('dpc').showModal(); };
$('bAggiungi').onclick = () => rigaPc().querySelector('input').focus();
$('bAnnullaPc').onclick = () => $('dpc').close();
$('dpc').querySelector('form').onsubmit = () => { const v = r => k => r.querySelector(`[data-k=${k}]`); manda('salva', {...imp, pc: [...$('righe').children].map(v).map(g => ({nome: g('nome').value, indirizzo: g('indirizzo').value, porta: Number(g('porta').value) || null, processi: g('processi').checked}))}); };
addEventListener('resize', () => { energia = 1; ridisegna(); });

let ultimo = 0;
function giro() {
  setTimeout(giro, 1000 / (imp.fluidita || 2)); if (!D || fermo || nascosta || document.hidden || !imp.fluidita) return;
  const t = performance.now(), dt = Math.min(200, t - ultimo); ultimo = t; if (energia >= .02) disegnaMappa(); disegnaImpulsi(t); disegnaFlusso(dt);
}
setInterval(() => { $('orologio').textContent = new Date().toLocaleString('it-IT', {day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit'}); }, 1000);
colori(); giro(); manda('pronto');
