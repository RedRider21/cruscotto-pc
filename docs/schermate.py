#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Rifà le schermate del sito (docs/img/) con un PC inventato: nessun dato di questo computer.
Uso: CRUSCOTTO_GTK=3 python3 -W ignore docs/schermate.py"""
import json, math, os, random, sys, tempfile, time
QUI = os.path.dirname(os.path.abspath(__file__))
CASA = tempfile.mkdtemp()
os.environ["CRUSCOTTO_CONFIG"] = os.path.join(CASA, "c.json")
sys.path.insert(0, os.path.dirname(QUI))
sys.dont_write_bytecode = True
import cruscotto as c
import raccolta
G, ORA = 1 << 30, time.time()
caso = random.Random(7)
PC = [{"id": "nas", "nome": "Server di casa", "indirizzo": "utente@192.0.2.20", "porta": 22, "processi": True},
      {"id": "pi", "nome": "Raspberry", "indirizzo": "utente@192.0.2.30", "porta": 22, "processi": True}]
json.dump({"pc": PC, "notifiche": False}, open(os.environ["CRUSCOTTO_CONFIG"], "w"))

NOMI = """systemd NetworkManager dbus-daemon cron sshd cupsd avahi-daemon rsyslogd polkitd udisksd wpa_supplicant bluetoothd
firefox Web_Content Web_Content Web_Content Web_Content WebExtensions Privileged_Cont Socket_Process chrome chrome chrome chrome
code code code node python3 git bash bash docker containerd mariadbd php
cinnamon nemo gnome-terminal- Xorg pipewire wireplumber gvfsd ibus-daemon csd-power csd-media nm-applet blueman-applet
libreoffice thunderbird vlc gimp spotify telegram-desktop evince tracker-miner-f at-spi-bus-laun xdg-desktop-por""".split()
processi = [dict(pid=1, padre=0, nome="systemd", gruppo=raccolta.gruppo("systemd", False), nato=1, ram=12 << 20, cpu=0.0),
            dict(pid=2, padre=0, nome="kthreadd", gruppo="nucleo", nato=1, ram=0, cpu=0.0)]
for i in range(70):
    processi.append(dict(pid=10 + i, padre=2, nome="kworker/%d" % i, gruppo="nucleo", nato=1, ram=0, cpu=0.0))
capi = {}
for i, n in enumerate(NOMI[1:]):
    n, pid = n.replace("_", " "), 900 + i * 37
    padre = capi.get(n, capi.get("firefox", 1) if n.startswith(("Web", "Priv", "Socket")) else capi.get("cinnamon", 1))
    capi.setdefault(n, pid)
    processi.append(dict(pid=pid, padre=padre, nome=n, gruppo=raccolta.gruppo(n, False), nato=pid,
                         ram=int(caso.lognormvariate(4.3, 1)) << 20, cpu=round(caso.expovariate(3), 1)))
per_nome = {p["nome"]: p for p in processi}
per_nome["firefox"].update(cpu=6.4, ram=780 << 20, rete=[2400000, 90000])
per_nome["code"].update(cpu=4.1, disco=[0, 220000])
per_nome["mariadbd"].update(cpu=2.2, disco=[40000, 610000])
per_nome["spotify"].update(cpu=1.6, rete=[160000, 3000])


def lettura(i, cpu=24, ram=9.1, totale=16, temp=52, disco=61, con=True):
    onda = lambda a, b, f: a + b * math.sin(i / f) + caso.uniform(-b, b) / 2
    p = max(1, onda(cpu, 6, 7))
    r = onda(ram, .15, 11)
    t = ORA - 300 + i * 2
    porta = lambda n, prog, proto="tcp", esposta=True: dict(porta=n, prog=prog, proto=proto, esposta=esposta, servizio="")
    est = lambda prog, ip, porta=443, n=1: dict(prog=prog, ip=ip, porta=porta, n=n, entra=False)
    return {"ora": t, "avvio": ORA - 3.2 * 86400, "carico": round(p / 14, 2), "ogni": 2,
            "cpu": {"perc": round(p, 1), "nuclei": [round(min(100, max(0, caso.gauss(p, 9))), 1) for _ in range(8 if con else 4)],
                    "mhz": 2400 + caso.randint(-300, 300)},
            "ram": {"usata": r * G, "totale": totale * G, "perc": round(r / totale * 100, 1), "swap": .3 * G, "swapTotale": 4 * G},
            "rete": {"giu": max(0, onda(2.5e6, 1.1e6, 5)), "su": max(0, onda(2.2e5, 9e4, 4)), "connessioni": 38},
            "disco": {"letti": max(0, onda(3e5, 2e5, 3)), "scritti": max(0, onda(9e5, 4e5, 6))},
            "dischi": [dict(punto="/", usato=disco * 4.7 * G, totale=470 * G, libero=(100 - disco) * 4.7 * G, perc=disco)] +
                      ([dict(punto="/home", usato=402 * G, totale=930 * G, libero=528 * G, perc=43)] if con else []),
            "temp": {"gradi": round(onda(temp, 2, 9)), "critica": 100}, "gpu": {"mhz": 650},
            "batteria": {"perc": 86, "salute": 94, "cicli": 120, "carica": True} if con else None, "processi": processi, "nProcessi": len(processi),
            "guasti": [], "solaLettura": False, "pressione": {"cpu": 2.1, "memory": 0, "io": .6},
            "salute": {"dischi": [dict(nome="nvme0n1", sano=True, usura=4, errori=0, ore=2310)], "errori": 0, "smart": True},
            "sicurezza": {"porte": [porta(22, "sshd"), porta(631, "cupsd", esposta=False), porta(3306, "mariadbd", esposta=False),
                                    porta(8080, "php"), porta(5353, "avahi-daemon", "udp")],
                          "sessioni": [dict(utente="utente", da="", dove=":0")],
                          "esterne": [est("firefox", "198.51.100.24", n=6), est("firefox", "203.0.113.80", n=3), est("spotify", "198.51.100.7", 4070),
                                      est("thunderbird", "203.0.113.25", 993, 2), est("telegram-desktop", "198.51.100.91")]},
            "aggiornamenti": {"totale": 3, "sicurezza": 0, "riavvio": False, "elenco": ORA - 3600},
            "container": [dict(nome=n, stato="Up 3 days", attivo=True, male=False) for n in ("database", "sito", "cache")]}


c.Cruscotto._ciclo = c.Cruscotto._allinea = lambda self: None
c.socket.gethostname = lambda: "pc-di-esempio"


def gira(s):
    fine = time.time() + s
    while time.time() < fine:
        c.GLib.MainContext.default().iteration(False)
        time.sleep(.004)


f = c.Gtk.OffscreenWindow() if c.grafica.GTK == 3 else c.Gtk.Window()
f.set_default_size(1600, 1000)
p = c.Cruscotto()
c.grafica.mostra(f, p.vista)
if p.storico.db:
    with p.storico.db:
        p.storico.db.executemany("INSERT OR REPLACE INTO minuti VALUES(?,?,?,?,?,?,?)", [
            ("locale", int((ORA - k * 60) // 60 * 60), 18 + 14 * max(0, math.sin(k / 230)) + caso.uniform(0, 6), 50 + 8 * math.sin(k / 400),
             (8 + math.sin(k / 400)) * G, 9e5 + 8e5 * max(0, math.sin(k / 170)), 1.2e5 + 4e4 * math.sin(k / 90)) for k in range(1440)])
gira(3)
nas, pi = [q["id"] for q in p.config["pc"]]
for i in range(150):
    p.invia("dati", {"id": "locale", "d": lettura(i)})
    p.invia("dati", {"id": nas, "d": lettura(i, 11, 5.4, 8, 44, 72)})
    p.invia("dati", {"id": pi, "d": lettura(i, 7, 1.1, 4, 48, 38, False)})
for k in (nas, pi):
    p.invia("statoPc", {"id": k, "stato": "ok", "testo": ""})
gira(3)
for nome, js in (("cruscotto", "apri('locale')"), ("tutti", "apri('tutti')"),  # poi ritagliata: restano solo i riquadri
                 ("chiaro", "document.documentElement.dataset.tema='chiaro';colori();apri('locale');"
                            "[...document.querySelectorAll('button')].find(b=>b.textContent==='24 ore').click()")):
    c.grafica.esegui(p.vista, js)
    gira(3)
    c.grafica.fotografa(p.vista, os.path.join(QUI, "img", nome + ".png"), lambda: None)
    gira(1.5)
p.chiudi()
import cairo
a = cairo.ImageSurface.create_from_png(os.path.join(QUI, "img", "tutti.png"))
b = cairo.ImageSurface(cairo.FORMAT_RGB24, 1205, 250)
x = cairo.Context(b)
x.set_source_surface(a, 0, -64)
x.paint()
b.write_to_png(os.path.join(QUI, "img", "tutti.png"))
os._exit(0)
