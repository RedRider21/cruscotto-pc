#!/usr/bin/env python3
"""Prova del cruscotto vero in una finestra fuori schermo, con impostazioni a parte.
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
from gi.repository import GLib, Gtk, WebKit2  # noqa: E402

foto = sys.argv[1] if len(sys.argv) > 1 else None
esiti, avvisi = [], []


def ok(nome, vero, nota=""):
    esiti.append(bool(vero))
    print("ok " if vero else "NO ", nome, nota)


def attendi(sec):
    fine = time.time() + sec
    while time.time() < fine:
        if Gtk.events_pending():
            Gtk.main_iteration()
        else:
            time.sleep(.005)


def js(codice):
    out = []
    p.vista.run_javascript(f"JSON.stringify({codice})", None, lambda v, r: out.append(v.run_javascript_finish(r).get_js_value().to_string()))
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

    def finito(v, r):
        v.get_snapshot_finish(r).write_to_png(os.path.join(foto, nome))
        fatto.append(1)
    p.vista.get_snapshot(WebKit2.SnapshotRegion.VISIBLE, WebKit2.SnapshotOptions.NONE, None, finito)
    limite = time.time() + 8
    while not fatto and time.time() < limite:
        attendi(.05)


ok("impostazioni fuori limite corrette", c.pulisci({"cpu": 999, "tema": "x", "intervallo": 0}) == {**c.BASE, "pc": [], "cpu": 100, "intervallo": 1})
f = Gtk.OffscreenWindow()
f.set_default_size(1500, 940)
p = c.Cruscotto(avvisi.append)
f.add(p.vista)
f.show_all()
attendi(1.5)
js("(window.errori=[],addEventListener('error',e=>errori.push(e.message)),1)")
attendi(7.5)
ok("dati arrivati più volte", js("storia.length") >= 3, js("storia.length"))
ok("processi nella mappa", js("nodi.size") > 20, js("nodi.size"))
ok("RAM uguale a quella di sistema", abs(js("D.ram.perc") - psutil.virtual_memory().percent) < 3)
v = {q["pid"]: q for q in js("D.processi")}
io = psutil.Process()
ok("processi coerenti con psutil", io.pid in v and abs(v[io.pid]["ram"] / io.memory_info().rss - 1) < .2 and v[io.pid]["padre"] == io.ppid() and abs(len(v) - len(psutil.pids())) < 15)
d = js("D")
ok("disco e temperatura coerenti con psutil", abs(d["dischi"][0]["perc"] - psutil.disk_usage("/").percent) < 1 and abs(d["temp"]["gradi"] - psutil.sensors_temperatures()["coretemp"][0].current) < 20)
ok("frequenza CPU plausibile", 200 < js("D.cpu.mhz") < 7000, js("D.cpu.mhz"))
ok("nessun pannello più largo della finestra", js("document.documentElement.scrollWidth<=innerWidth"))
scatta("scuro.png")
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
GLib.timeout_add(6000, Gtk.main_quit)
Gtk.main()
print("costo: CPU %.1f%% del PC, RAM %d MB" % (sum(q.cpu_percent() for q in tutti) / psutil.cpu_count(), sum(q.memory_info().rss for q in tutti) / 1048576))
ok("nessuna porta aperta", not [k for q in tutti for k in q.connections("inet")])
ok("nessun errore JavaScript", js("errori") == [], js("errori"))
p.chiudi()
print(f"{sum(esiti)}/{len(esiti)}")
os._exit(0 if all(esiti) else 1)
