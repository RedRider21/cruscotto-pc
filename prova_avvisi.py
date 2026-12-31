#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Prova degli avvisi con letture finte date alla finestra vera. Uso: prova_avvisi.py [cartella per le immagini]"""
import os
import sys
import tempfile
import time

d = tempfile.mkdtemp(prefix="cruscotto-avvisi-")
os.environ["CRUSCOTTO_CONFIG"], os.environ["XDG_CONFIG_HOME"] = d + "/config.json", d
import cruscotto as c  # noqa: E402
from gi.repository import GLib  # noqa: E402
import json  # noqa: E402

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
    out, limite = [], time.time() + 8
    c.grafica.esegui(p.vista, f"JSON.stringify({codice})", out.append)
    while not out:
        if time.time() > limite:
            sys.exit("la pagina non risponde: " + codice)
        attendi(.02)
    return json.loads(out[0]) if out[0] != "undefined" else None


def aspetta(codice, sec):
    limite = time.time() + sec
    while time.time() < limite:
        if js(codice):
            return True
        attendi(.2)
    return False


def scatta(nome):
    if foto:
        fatto, limite = [], time.time() + 8
        c.grafica.fotografa(p.vista, os.path.join(foto, nome), lambda: fatto.append(1))
        while not fatto and time.time() < limite:
            attendi(.05)


f = c.Gtk.Window()
f.set_default_size(1500, 940)
p = c.Cruscotto(avvisi.append)
c.grafica.mostra(f, p.vista)
print("GTK", c.grafica.GTK)
attendi(4)
js("(window.errori=[],addEventListener('error',e=>errori.push(e.message)),$('bPausa').click(),1)")
attendi(1)
# base tranquilla, senza ridisegnare a ogni lettura; ogni lettura finta avanza di 2 secondi
avvisi.clear()
js("(window.B=JSON.parse(JSON.stringify(D)),B.cpu.perc=5,B.ram.perc=30,B.ram.swap=0,B.temp.gradi=45,B.dischi.length=1,B.dischi[0].perc=40,B.rete.su=0,B.guasti=['vecchio.service'],B.processi.forEach(q=>q.cpu=0),window.T=0,pc.get('locale').guasti=null,pc.get('locale').oltre={},avvisi=[],"
   "window.dai=(n,f)=>{vista='nessuno';for(let i=0;i<n;i++){const x=JSON.parse(JSON.stringify(B));T+=2;x.ora=B.ora+T;if(f)f(x,i);dati({id:'locale',d:x})}vista='locale';return avvisi.length},1)")


def caso(nome, letture, modifica, atteso, dopo=5):
    """L'anomalia deve dare un solo avviso, con il testo atteso, e poi rientrare."""
    prima = js("avvisi.length")
    js(f"dai({letture},(x,i)=>{{{modifica}}})")
    n, testo = js("avvisi.length") - prima, js("avvisi[0]?avvisi[0].testo:''")
    js(f"dai({dopo})")
    ok(nome, n == 1 and atteso in testo and js("avvisi.every(a=>a.fine)"), f"{n}: {testo}")


js("dai(5)")
ok("tutto normale: nessun avviso", js("avvisi.length") == 0)
js("dai(2,x=>x.cpu.perc=99)")
js("dai(4)")
ok("picco breve: nessun avviso", js("avvisi.length") == 0)
caso("CPU", 10, "x.cpu.perc=97", "CPU a 97%")
caso("valore ballerino: un solo avviso", 20, "x.temp.gradi=i%2||i<3?90:80", "Temp. a 90")
caso("disco pieno", 5, "x.dischi[0].perc=95", "pieno al 95%")
caso("swap", 5, "x.ram.swapTotale=100;x.ram.swap=90", "scambio al 90%")
caso("invio in rete continuo", 40, "x.rete.su=30*1048576", "Invio continuo")
caso("disco che si riempie", 90, "x.dischi[0].libero=5e9-i*2e7", "si sta riempiendo", 320)
caso("processo bloccato", 155, "x.processi[3].cpu=25", "di un core da 5 min")
caso("disco che si guasta", 2, "x.salute.dischi=[{nome:'sda',sano:false}]", "sta per guastarsi")
caso("errori nel file system", 2, "x.salute.errori=3", "file system")
caso("disco in sola lettura", 2, "x.solaLettura=true", "sola lettura")
js("(B.guasti=['vecchio.service','nuovo.service'],1)")
caso("servizio in errore, solo quello nuovo", 3, "", "nuovo.service")
js("(B.avvio=B.ora+T-20,1)")
caso("riavvio del PC", 3, "", "riavviato")
ok("notifiche inviate, una per avviso", len(avvisi) == js("avvisi.length"), len(avvisi))
js("dai(4,x=>x.ram.perc=96)")
js("(apri('locale'),1)")
ok("fascia e pulsante", js("$('banda').children.length===3 && $('bAvv').textContent.includes('Avvisi 13')"), js("$('bAvv').textContent"))
scatta("fascia.png")
js("($('bAvv').click(),1)")
attendi(.3)
scatta("avvisi.png")
js("($('bVisti').click(),1)")
ok("segnati come visti", js("$('banda').children.length===0"))
ok("nessun errore JavaScript", js("errori") == [], js("errori"))
p.chiudi()
print(f"{sum(esiti)}/{len(esiti)}")
os._exit(0 if all(esiti) else 1)
