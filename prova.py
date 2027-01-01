#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Prova del cruscotto vero in una finestra, con impostazioni a parte. Per non vederla: xvfb-run -a python3 prova.py
Uso: prova.py [cartella per le immagini]"""
import json
import os
import sys
import tempfile
import time

lavoro = tempfile.mkdtemp(prefix="cruscotto-")
os.environ["CRUSCOTTO_CONFIG"] = os.path.join(lavoro, "config.json")
os.environ["XDG_CONFIG_HOME"] = lavoro
import cruscotto as c  # noqa: E402
import psutil  # noqa: E402
from gi.repository import GLib  # noqa: E402

CICLO = GLib.MainContext.default()
foto = sys.argv[1] if len(sys.argv) > 1 else None
esiti, avvisi = [], []


def ok(nome, vero, nota=""):
    esiti.append(bool(vero))
    print("ok " if vero else "NO ", nome, nota)


def attendi(sec):
    fine = time.time() + sec
    while time.time() < fine:
        if CICLO.pending():
            CICLO.iteration(False)
        else:
            time.sleep(.005)


def js(codice):
    out = []
    c.grafica.esegui(p.vista, f"JSON.stringify({codice})", out.append)
    limite = time.time() + 8
    while not out:
        if time.time() > limite:
            sys.exit("la pagina non risponde: " + codice)
        attendi(.02)
    return json.loads(out[0]) if out[0] != "undefined" else None


def scatta(nome):
    if not foto:
        return
    fatto = []
    c.grafica.fotografa(p.vista, os.path.join(foto, nome), lambda: fatto.append(1))
    limite = time.time() + 8
    while not fatto and time.time() < limite:
        attendi(.05)


ok("impostazioni fuori limite corrette", c.pulisci({"cpu": 999, "tema": "x", "intervallo": 0}) == {**c.BASE, "pc": [], "cpu": 100, "intervallo": 1})
f = c.Gtk.Window()
f.set_default_size(1500, 1040)
p = c.Cruscotto(avvisi.append)
c.grafica.mostra(f, p.vista)
print("GTK", c.grafica.GTK)
attendi(1.5)
js("(window.errori=[],addEventListener('error',e=>errori.push(e.message)),1)")
attendi(7.5)
ok("dati arrivati più volte", js("storia.length") >= 3, js("storia.length"))
ok("processi nella mappa", js("nodi.size") > 20, js("nodi.size"))
ok("RAM uguale a quella di sistema", abs(js("D.ram.perc") - psutil.virtual_memory().percent) < 3)
ok("valori accanto alle percentuali", js("[...document.querySelectorAll('#spie small,#nuclei small')].filter(e=>/^[\\d.,]+( [KMGT]?B)? \\/ [\\d.,]+ [KMGT]?B$/.test(e.textContent)).length") >= 3, js("[...document.querySelectorAll('#spie small')].map(e=>e.textContent)"))
ok("unità scritta una volta sola", js("[suTotale(5e9,16e9),suTotale(5e8,16e9)]") == ["4,7 / 14,9 GB", "477 MB / 14,9 GB"], js("[suTotale(5e9,16e9),suTotale(5e8,16e9)]"))
v = {q["pid"]: q for q in js("D.processi")}
io = psutil.Process()
ok("processi coerenti con psutil", io.pid in v and abs(v[io.pid]["ram"] / io.memory_info().rss - 1) < .2 and v[io.pid]["padre"] == io.ppid() and abs(len(v) - len(psutil.pids())) < 15)
chiusure = []
p.esci = lambda: chiusure.append(1)
js("($('bChiudi').click(),1)")
attendi(.5)
ok("il pulsante Chiudi chiude una volta sola", chiusure == [1], chiusure)
d = js("D")
ok("disco e temperatura coerenti con psutil", abs(d["dischi"][0]["perc"] - psutil.disk_usage("/").percent) < 1 and abs(d["temp"]["gradi"] - psutil.sensors_temperatures()["coretemp"][0].current) < 20)
ok("frequenza CPU plausibile", 200 < js("D.cpu.mhz") < 7000, js("D.cpu.mhz"))
ok("nessun pannello più largo della finestra", js("document.documentElement.scrollWidth<=innerWidth"))
scatta("scuro.png")
ok("riquadro sicurezza", js("$('sicurezza').children.length===3 && $('nSic').textContent.includes('porte TCP')"), js("$('nSic').textContent"))
ok("riquadro salute", js("$('salute').children.length") >= 5, js("$('salute').innerText"))
for q in ("disco", "rete"):
    js(f"(document.querySelector('[data-ord={q}]').click(),1)")
    ok("classifica per " + q, js("$('classifica').textContent").count("processi del tuo utente") == 1)
js("(document.querySelector('[data-ord=cpu]').click(),1)")
adesso = int(time.time())
p.storico.db.executemany("INSERT OR REPLACE INTO minuti VALUES('locale',?,?,?,?,?,?)",
                         [(adesso - 60 * i, 20 + i % 700 / 20, 40, 6e9, 1e5, 2e4) for i in range(5, 8000) if not 300 < i < 500])
for ore in (24, 168):
    js(f"(document.querySelector('[data-ore=\"{ore}\"]').click(),1)")
    attendi(.7)
    ok(f"storico di {ore} ore", js("passato && passato.ore") == ore and js("passato.punti.length") > 100, js("passato.punti.length"))
    scatta(f"storico{ore}.png")
js("(document.querySelector('[data-ore=\"0\"]').click(),1)")
p.nascondi(True)
attendi(.3)
n = js("[storia.length,$('statoTesto').textContent]")
attendi(4.5)
m = js("[storia.length,$('statoTesto').textContent]")
ok("nascosta: legge ma non disegna", m[0] > n[0] and m[1] == n[1], [n, m])
p.nascondi(False)
attendi(.4)
ok("di nuovo visibile: si aggiorna", js("$('statoTesto').textContent") != m[1])
js("(document.querySelector('.voce').click(),1)")
attendi(.6)
ok("dettaglio del processo", js("info && info.pid===scelto"))
js("($('bTema').click(),1)")
attendi(2.5)
ok("tema chiaro salvato", c.leggi_config()["tema"] == "chiaro" and js("document.documentElement.dataset.tema") == "chiaro")
js("(scegli(null),1)")
scatta("chiaro.png")
js("($('bImp').click(),F.elements.ram.value=10,F.elements.intervallo.value=1,F.elements.avvio.checked=true,1)")
attendi(.3)
scatta("impostazioni.png")
js("(F.querySelector('.pieno').click(),1)")
attendi(5)
ok("soglia RAM: un solo avviso", len([a for a in avvisi if ": RAM " in a]) == 1, avvisi)
ok("avvio automatico creato", os.path.exists(c.AVVIO))
js("(impostazioni({...imp,avvio:false,intervallo:2,ram:90}),manda('salva',imp),1)")
attendi(.5)
ok("avvio automatico tolto", not os.path.exists(c.AVVIO))
js("($('bPausa').click(),1)")
attendi(.5)
n = js("storia.length")
attendi(2.5)
ok("pausa ferma le letture", js("storia.length") == n)
js("($('bPausa').click(),1)")
attendi(2)
ok("ripresa", js("storia.length") > n)
io = psutil.Process()
tutti = [io] + io.children(recursive=True)
[q.cpu_percent() for q in tutti]
fine = GLib.MainLoop()
GLib.timeout_add(6000, fine.quit)
fine.run()
print("costo: CPU %.1f%% del PC, RAM %d MB" % (sum(q.cpu_percent() for q in tutti) / psutil.cpu_count(), sum(q.memory_info().rss for q in tutti) / 1048576))
ok("nessuna porta aperta", not [k for q in tutti for k in q.connections("inet")])
ok("nessun errore JavaScript", js("errori") == [], js("errori"))
p.chiudi()
print(f"{sum(esiti)}/{len(esiti)}")
os._exit(0 if all(esiti) else 1)
