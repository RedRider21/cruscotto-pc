// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 RedRider21
'use strict';
/* Dopo cruscotto.js: ciò che sul cellulare è diverso. Le funzioni sostituite qui sono quelle globali di cruscotto.js. */
let nato = Infinity; const impronte = new Map();
requestAnimationFrame(() => requestAnimationFrame(t => { nato = t; if (sbloccato) sblocco('ok'); }));  // la schermata iniziale si conta da quando si vede

/* ---- mappa dei processi: si disegna solo quando è sullo schermo, per non consumare batteria ---- */
let mappaVisibile = false;
const riquadroMappa = document.querySelector('.p1'), mappaBase = disegnaMappa, impulsiBase = disegnaImpulsi, sottoBase = sotto;
disegnaMappa = () => { if (mappaVisibile && D && D.processi) mappaBase(); };
disegnaImpulsi = t => { if (mappaVisibile && D && D.processi) impulsiBase(t); };
new IntersectionObserver(v => { mappaVisibile = v[v.length - 1].isIntersecting; ridisegna(); }).observe($('mappa'));
/* Il dito è meno preciso del mouse: se non c'è un cerchio proprio sotto, vale il più vicino. */
sotto = ev => { const n = sottoBase(ev); if (n) return n; const q = $('mappa').getBoundingClientRect(); let m = null, md = 24; for (const k of nodi.values()) { const d = Math.hypot(k.x - ev.clientX + q.left, k.y - ev.clientY + q.top) - k.r; if (d < md) { md = d; m = k; } } return m; };
function ingrandisci(si) { riquadroMappa.classList.toggle('grande', si); bGrande.textContent = si ? 'Riduci' : 'Ingrandisci'; document.body.classList.toggle('fermo', si); sugg(); energia = 1; ridisegna(); if (!si) riquadroMappa.scrollIntoView(); }
const bGrande = el('button', '', 'Ingrandisci'); bGrande.onclick = () => ingrandisci(!riquadroMappa.classList.contains('grande')); riquadroMappa.querySelector('h2').append(bGrande);
const tuttoBase = tutto;
tutto = () => { riquadroMappa.classList.toggle('senza', !D.processi); bGrande.hidden = !D.processi; tuttoBase(); };
riquadroMappa.querySelector('.corpo').append(el('p', 'aiuto avvisoMappa', 'Per vedere la mappa attiva «Processi» per questo PC, da «Gestisci PC».'));

/* ---- schermata iniziale e sblocco ---- */
let sbloccato = false;
window.sblocco = stato => {
  sbloccato = stato === 'ok'; const c = $('copertina');
  $('copSblocca').hidden = stato !== 'no'; $('copStato').textContent = stato === 'no' ? 'Bloccato' : '';
  if (!sbloccato) { document.querySelectorAll('dialog[open]').forEach(d => d.close()); c.hidden = false; c.classList.remove('via'); return; }
  if (nato === Infinity) return;
  setTimeout(() => { if (!sbloccato) return; c.classList.add('via'); setTimeout(() => { if (sbloccato) { c.hidden = true; prossimaImpronta(); } }, 350); }, Math.max(0, 2000 - (performance.now() - nato)));
};
$('copSblocca').onclick = () => { $('copSblocca').hidden = true; manda('sblocca'); };

/* ---- finestre in più ---- */
function finestra(id, titolo) { const d = el('dialog'); d.id = id; d.append(el('h3', '', titolo)); document.body.append(d); return d; }
function bottone(testo, f, classe) { const b = el('button', classe || '', testo); b.type = 'button'; b.onclick = f; return b; }
function fondo(d, ...b) { const f = el('div', 'fondo'); f.append(...b); d.append(f); }

const dk = finestra('dchiave', 'Chiave di questo telefono'), comando = el('code', 'codice');
let testoComando = '';
const copiato = (b, testo) => { manda('copia', testo); const t = b.textContent; b.textContent = 'Copiato ✓'; setTimeout(() => b.textContent = t, 1500); };
dk.append(el('p', 'aiuto', 'Per farsi riconoscere, il telefono usa una chiave invece della password. Su ogni PC o server da controllare, entra con il tuo utente ed esegui una volta questo comando:'), comando,
  el('p', 'aiuto', 'Contiene solo la parte pubblica: quella segreta resta nel telefono e non può essere copiata. Se perdi il telefono, cancella dal file ~/.ssh/authorized_keys di ogni PC la riga che finisce con «cruscotto-pc-telefono».'), el('p', 'aiuto attenzione'));
fondo(dk, bottone('Condividi', () => manda('condividi', testoComando)), bottone('Copia', e => copiato(e.target, testoComando)), bottone('Chiudi', () => dk.close(), 'pieno'));
window.chiave = ({riga}) => {
  comando.textContent = testoComando = `mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\\n%s\\n' '${riga}' >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys`;
  dk.querySelector('.attenzione').textContent = imp.protetto ? '' : '⚠ Questo telefono non ha un blocco schermo: chi lo prende può aprire il cruscotto. Imposta un PIN o l\'impronta digitale.';
  if (!dk.open) dk.showModal();
};

const di = finestra('dimpronta', 'È proprio il tuo PC?'), diTesto = el('p', 'aiuto'), diCodice = el('code', 'codice'), diCome = el('p', 'aiuto'), diComando = el('code', 'codice');
let inEsame = null;
di.append(diTesto, diCodice, diCome, diComando);
fondo(di, bottone('Non ora', () => di.close()), bottone('Corrisponde, collega', () => { manda('accetta', {id: inEsame, impronta: impronte.get(inEsame).impronta}); impronte.delete(inEsame); di.close(); prossimaImpronta(); mostra(); }, 'pieno'));
function mostraImpronta(id) {
  const q = impronte.get(id), tipo = q.tipo.includes('ed25519') ? 'ed25519' : q.tipo.includes('ecdsa') ? 'ecdsa' : 'rsa'; inEsame = id;
  diTesto.textContent = `Primo collegamento a «${pc.get(id).nome}». Il PC si presenta con questa impronta:`; diCodice.textContent = q.impronta;
  diCome.textContent = 'Confrontala con quella che ottieni sul PC con questo comando. Se è diversa, non collegarti: qualcuno potrebbe essersi messo in mezzo.';
  diComando.textContent = `ssh-keygen -lf /etc/ssh/ssh_host_${tipo}_key.pub`; if (!di.open) di.showModal();
}
function prossimaImpronta() { if (sbloccato && !document.querySelector('dialog[open]')) for (const [id, q] of impronte) if (!q.vista) { q.vista = true; return mostraImpronta(id); } }
window.impronta = q => { if (!pc.has(q.id)) return; impronte.set(q.id, {...q, vista: false}); mostra(); prossimaImpronta(); };

/* ---- schede dei PC e benvenuto ---- */
const schedeBase = schede;
schede = () => {
  for (const id of impronte.keys()) if (!pc.has(id) || pc.get(id).stato === 'ok') impronte.delete(id);
  schedeBase();
  [...pc.keys()].forEach((id, i) => { if (impronte.has(id)) { const b = $('tutti').children[i]; b.disabled = false; b.onclick = () => mostraImpronta(id); b.append(el('span', 'tocca', 'Tocca per controllare e collegare')); } });
  $('statoTesto').textContent = pc.size ? 'Tocca un PC per vederne i dettagli' : '';
  if (pc.size) return;
  $('statoTitolo').textContent = 'Nessun PC ancora';
  const w = el('div', 'benvenuto'), passo = (n, t, s, b, f) => { const p = el('div', 'passo'), d = el('div'); d.append(el('b', '', t), el('span', '', s)); if (b) d.append(bottone(b, f, 'pieno')); p.append(el('i', '', n), d); return p; };
  w.append(el('h3', '', 'Benvenuto'), el('p', 'aiuto', 'Da qui controlli i tuoi PC e server Linux, senza installarci nulla: bastano SSH attivo e Python 3.'),
    passo(1, 'Autorizza il telefono', 'Esegui un comando su ogni PC da controllare.', 'Mostra il comando', () => manda('chiave')),
    passo(2, 'Aggiungi il PC', 'Nome, utente e indirizzo.', 'Aggiungi un PC', () => { $('bPc').onclick(); $('bAggiungi').onclick(); }),
    passo(3, 'Conferma l\'identità', 'Al primo collegamento confronti l\'impronta del PC. Poi fa tutto da solo.'),
    el('p', 'aiuto', 'Fuori casa, il telefono e i PC devono essere nella stessa VPN, per esempio Tailscale.'));
  $('tutti').replaceChildren(w);
};
const apriBase = apri;
apri = id => { apriBase(id); document.documentElement.dataset.vista = id === 'tutti' ? 'tutti' : 'uno'; scrollTo(0, 0); };
const schedaBase = scheda;
scheda = () => { schedaBase(); if (D.processi && scelto == null) $('scheda').textContent = 'Tocca un processo, nella mappa o nella classifica, per vederne i dettagli.'; };
const scegliBase = scegli;
scegli = pid => { scegliBase(pid); if (pid != null) document.querySelector('.p2').scrollIntoView({behavior: 'smooth'}); };
$('mappa').onclick = ev => { const n = sotto(ev); scegliBase(n ? n.p.pid : null); };  // dalla mappa si resta sulla mappa
/* Il tasto Indietro chiude la finestra aperta, poi torna all'elenco, poi esce. */
window.indietro = () => { const d = document.querySelector('dialog[open]'); if (d) { d.close(); return true; } if (riquadroMappa.classList.contains('grande')) { ingrandisci(false); return true; } if (!sbloccato || vista === 'tutti' || vista == null) return false; apri('tutti'); return true; };

/* ---- comandi e impostazioni ---- */
const comandi = document.querySelector('.comandi'); comandi.prepend(Object.assign(bottone('‹ Tutti i PC', () => apri('tutti')), {id: 'bIndietro'}));
comandi.append(Object.assign(bottone('Chiave', () => manda('chiave')), {id: 'bChiave'}));
$('notaGtk').remove(); for (const n of ['notifiche', 'nucleo', 'avvio', 'gtk']) F.elements[n].closest('label').remove();
{ const l = el('label', '', 'Sblocco con impronta o PIN del telefono'), i = el('input'); i.type = 'checkbox'; i.name = 'blocco'; l.append(i); F.elements.suono.closest('label').after(l); }
/* ---- avvisi ad app chiusa ---- */
{
  const l = el('label', '', 'Controlla i PC'), m = el('select'); m.name = 'guardia';
  for (const [v, t] of [[0, 'Spento'], [10, 'Ogni 10 minuti'], [15, 'Ogni 15 minuti'], [30, 'Ogni 30 minuti'], [60, 'Ogni ora']]) { const o = el('option', '', t); o.value = v; m.append(o); }
  l.append(m); F.querySelector('h4:last-of-type').before(el('h4', '', 'Avvisi ad app chiusa'), l, el('p', 'aiuto', 'Più è frequente, più consuma batteria. Usa le soglie qui sopra; i processi si controllano solo ad app aperta.'));
}
const guardiaTesto = el('span'), guardiaBottone = bottone('', () => { if (!imp.guardia) { const n = {...imp, guardia: 15}; impostazioni(n); manda('salva', n); } manda('permessi'); }), guardia = el('div', 'guardia');
guardia.append(guardiaTesto, guardiaBottone); $('tutti').before(guardia);
const impostazioniBase = impostazioni;
window.impostazioni = c => {
  impostazioniBase(c); const manca = !c.guardia ? '' : !c.notifichePermesse ? '⚠ Android blocca le notifiche: gli avvisi non arrivano.' : !c.batteriaLibera ? '⚠ Android può diradare i controlli per risparmiare batteria.' : '';
  guardia.hidden = !c.pc.length; guardia.classList.toggle('manca', !!manca);
  guardiaTesto.textContent = !c.guardia ? 'Avvisi ad app chiusa: spenti' : manca || `Avvisi ad app chiusa: ogni ${c.guardia} minuti` + (c.ultimoControllo ? ` · ultimo alle ${new Date(c.ultimoControllo).toLocaleTimeString('it-IT', {hour: '2-digit', minute: '2-digit'})}` : '');
  guardiaBottone.textContent = c.guardia ? 'Risolvi' : 'Attiva'; guardiaBottone.hidden = !!c.guardia && !manca;
};
/* Lo stato attuale lo dicono i dati dal vivo: qui questi avvisi sono solo storia. */
window.avvisiArrivati = (a, apriElenco) => {
  avvisi = avvisi.filter(x => !x.fuori).concat(a.map(x => ({...x, fuori: true, visto: true, fine: x.fine || x.t}))).sort((x, y) => y.t - x.t); mostraAvvisi();
  if (apriElenco) { document.querySelectorAll('dialog[open]').forEach(d => d.close()); $('davv').showModal(); }
};
$('dpc').querySelector('.aiuto').textContent = 'PC e server Linux, letti via SSH in sola lettura. Prima autorizza il telefono: pulsante «Chiave».';
const rigaBase = rigaPc;
rigaPc = p => { const r = rigaBase(p), a = r.querySelector('[data-k=indirizzo]'); a.pattern = '[A-Za-z0-9_][A-Za-z0-9._\\-]*@[A-Za-z0-9][A-Za-z0-9.:_\\-]*'; a.autocapitalize = 'off'; a.autocomplete = 'off'; a.spellcheck = false; a.inputMode = 'email'; r.querySelector('[data-k=porta]').placeholder = 'Porta (22)';
  const l = el('label', 'acceso', 'Sempre acceso: avvisa se non risponde'), i = el('input'); i.type = 'checkbox'; i.dataset.k = 'acceso'; i.checked = !p || p.acceso !== false; l.prepend(i); r.querySelector('button').before(l); return r; };
$('bPc').onclick = () => { $('righe').replaceChildren(); imp.pc.forEach(p => rigaPc(p)); errorePc.textContent = ''; $('dpc').showModal(); };
$('dpc').querySelector('form').onsubmit = () => { const v = (r, k) => r.querySelector(`[data-k=${k}]`); manda('salva', {...imp, pc: [...$('righe').children].map(r => ({nome: v(r, 'nome').value, indirizzo: v(r, 'indirizzo').value, porta: Number(v(r, 'porta').value) || null, processi: v(r, 'processi').checked, acceso: v(r, 'acceso').checked}))}); };
/* La WebView non mostra i messaggi dei campi sbagliati: li scriviamo noi. */
const errorePc = el('p', 'attenzione'); $('dpc').querySelector('.fondo').before(errorePc);
$('dpc').addEventListener('invalid', e => { errorePc.textContent = e.target.dataset.k === 'porta' ? 'La porta va da 1 a 65535.' : 'Scrivi l\'indirizzo come utente@indirizzo, per esempio mario@192.168.1.20'; }, true);
const erroreImp = el('p', 'attenzione'); F.querySelector('.fondo').before(erroreImp);
F.addEventListener('invalid', e => { erroreImp.textContent = `Valore non valido: ${e.target.closest('label').textContent.trim()} va da ${e.target.min} a ${e.target.max}.`; }, true);
$('imp').addEventListener('close', () => erroreImp.textContent = '');
document.addEventListener('scroll', () => sugg(), true);
caricata = true; manda('pronto');
