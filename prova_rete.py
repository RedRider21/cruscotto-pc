#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Prova dei PC remoti con un sostituto di ssh: il vero ssh controlla solo gli argomenti (ssh -G),
poi la raccolta gira in un processo separato di questo PC. Non prova cifratura e chiavi. Uso: prova_rete.py [cartella per le immagini]"""
import getpass
import os
import subprocess
import sys
import tempfile
import time

d = tempfile.mkdtemp(prefix="cruscotto-rete-")
os.environ["CRUSCOTTO_CONFIG"], os.environ["XDG_CONFIG_HOME"] = d + "/config.json", d
porta = 2222
os.mkdir(d + "/bin")
with open(d + "/bin/ssh", "w") as f:
    f.write(f"""#!/bin/sh
/usr/bin/ssh -F none -G "$@" >{d}/argomenti || exit 255
case " $* " in *" -p 1 "*) echo 'ssh: connect to host x port 1: Connection refused' >&2; exit 255;; esac
if [ "$(cat {d}/modo)" != ok ]; then cat {d}/modo >&2; exit 255; fi
for ultimo; do :; done
cd / && exec sh -c "exec $ultimo"
""")
os.chmod(d + "/bin/ssh", 0o755)
os.environ["PATH"] = d + "/bin:" + os.environ["PATH"]


def modo(testo):
    with open(d + "/modo", "w") as f:
        f.write(testo)


modo("Host key verification failed.")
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


for cattivo in ("-oProxyCommand=x", "a b", "x;id", "u@-h", "$(id)", ""):
    if c.pulisci_pc({"indirizzo": cattivo}):
        ok("indirizzo pericoloso rifiutato", False, cattivo)
ok("indirizzi pericolosi rifiutati", len(esiti) == 0)
ok("campi scambiati riparati", c.pulisci_pc({"nome": "pi@10.0.0.2", "indirizzo": "pi"})["indirizzo"] == "pi@10.0.0.2")
ok("nome uguale all'indirizzo lasciato com'è", c.pulisci_pc({"nome": "nas", "indirizzo": "nas"})["indirizzo"] == "nas")
io = getpass.getuser() + "@127.0.0.1"
c.scrivi_config(c.pulisci({"intervallo": 1, "pc": [{"nome": "Server prova", "indirizzo": io, "porta": porta, "processi": True}]}))
f = c.Gtk.Window()
f.set_default_size(1500, 940)
p = c.Cruscotto(avvisi.append)
c.grafica.mostra(f, p.vista)
print("GTK", c.grafica.GTK)
attendi(1.5)
js("(window.errori=[],addEventListener('error',e=>errori.push(e.message)),1)")
R = f"pc.get({json.dumps(io + '#' + str(porta))})"
ok("PC sconosciuto: rifiutato e spiegato", aspetta(f"{R}.testo.includes('impronta')", 10), js(f"{R}.testo"))
modo("ok")
ok("collegato dopo il riconoscimento", aspetta(f"{R}.stato==='ok'", 25))
ok("si apre su tutti i PC", js("vista==='tutti' && $('tutti').children.length===2"))
js("($('tutti').children[1].click(),1)")
ok("cruscotto remoto con processi", aspetta("vista!=='locale' && nodi.size>20", 5), js("nodi.size"))
js("(document.querySelector('.voce').click(),1)")
ok("dettaglio dal PC remoto", aspetta("info && info.pid===scelto && !!info.utente", 5))
js("($('bPausa').click(),1)")
attendi(1)
n = js("storia.length")
attendi(2.5)
ok("pausa anche sul remoto", js("storia.length") == n)
js("($('bPausa').click(),1)")
ok("ripresa", aspetta(f"storia.length>{n}", 4))
# dall'interfaccia: togliere i processi e aggiungere un PC che non risponde
js("($('bPc').click(),1)")
js("($('righe').children[0].querySelector('[data-k=processi]').checked=false,1)")
js("(r=>(r.querySelector('[data-k=nome]').value='PC spento',r.querySelector('[data-k=indirizzo]').value='127.0.0.1',r.querySelector('[data-k=porta]').value=1,1))(rigaPc())")
scatta("gestisci.png")
js("($('dpc').querySelector('.pieno').click(),1)")
ok("solo stato della macchina", aspetta(f"{R}.stato==='ok' && {R}.D.processi===null && {R}.D.nProcessi>20", 10))
scatta("solo-stato.png")
js("(apri('tutti'),1)")
ok("prima lettura con CPU misurata", js(f"{R}.D.cpu.nuclei.some(v=>v>0)"))
ok("PC senza SSH segnalato", aspetta("[...pc.values()][2].testo.includes('SSH')", 8), js("[...pc.values()][2].testo"))
import psutil  # noqa: E402
figli = psutil.Process().children(recursive=True)
agenti = [q for q in figli if q.name().startswith("python") and "raccolta" in " ".join(q.cmdline())]
ok("agente in esecuzione", len(agenti) == 1, len(agenti))
modo("ssh: connect to host x port 22: Connection timed out")
agenti[0].kill()
ok("caduta segnalata", aspetta(f"{R}.stato==='errore'", 15) and len([a for a in avvisi if "Non più collegato" in a]) == 1, avvisi)
js("(apri('tutti'),1)")
ok("avviso visibile in finestra", js("$('banda').children.length") >= 1)
scatta("tutti.png")
modo("ok")
ok("ricollegato da solo", aspetta(f"{R}.stato==='ok'", 15))
ok("avviso chiuso al ritorno", js("avvisi.find(a=>a.testo.includes('collegato')).fine>0"))
ok("scelta dal menu", js("($('scelta').value='locale',$('scelta').onchange(),vista==='locale' && $('scelta').options.length===4)"))
ok("PC locale sempre aggiornato", js("pc.get('locale').storia.length") > 10)
ok("nessun errore JavaScript", js("errori") == [], js("errori"))
p.chiudi()
attendi(1.5)
ok("chiusura: nessun agente rimasto", not [q for q in psutil.Process().children(recursive=True) if "raccolta" in " ".join(q.cmdline())])
print(f"{sum(esiti)}/{len(esiti)}")
os._exit(0 if all(esiti) else 1)
