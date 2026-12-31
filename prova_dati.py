#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Prove senza finestra: lettura di ss (nuovo e vecchio), salute dei dischi, storico, letture vere."""
import importlib
import os
import tempfile
import time

import raccolta as r
from storico import Storico

s = importlib.import_module("salute-dischi")
esiti = []


def ok(nome, vero, nota=""):
    esiti.append(bool(vero))
    print("ok " if vero else "NO ", nome, nota)


NUOVO = '''Netid Recv-Q Send-Q Local Address:Port Peer Address:Port Process
tcp   0      0      192.168.1.20:52546 149.154.167.99:443 users:(("chrome",pid=6042,fd=109))
\t cubic wscale:10,7 bytes_sent:4139 bytes_acked:4140 bytes_received:13469 segs_out:20
tcp   0      0      [::ffff:192.168.1.20]:22 [::ffff:8.8.8.8]:5000
\t cubic bytes_acked:50 bytes_received:60
udp   0      0      192.168.1.20%wlo1:68 192.168.1.1:67
'''
VECCHIO = '''Recv-Q Send-Q Local Address:Port               Peer Address:Port
0      0       192.168.1.30:59274              192.200.0.104:80
\t cubic wscale:10,6 bytes_acked:17355 bytes_received:361987 segs_out:9764
'''
n, v = r.leggi_collegamenti(NUOVO), r.leggi_collegamenti(VECCHIO)
ok("collegamenti", [(c["prog"], c["pid"], c["ip"], c["porta"], c["su"], c["giu"]) for c in n] ==
   [("chrome", 6042, "149.154.167.99", 443, 4139, 13469), ("", None, "8.8.8.8", 5000, 50, 60), ("", None, "192.168.1.1", 67, 0, 0)], n)
ok("collegamenti, ss di Raspbian 9", [(c["ip"], c["su"], c["giu"]) for c in v] == [("192.200.0.104", 17355, 361987)], v)
ok("solo gli indirizzi di Internet", [r._di_internet(x) for x in ("8.8.8.8", "192.168.1.1", "100.64.0.10", "::1", "2a00:1450::1", "x")] ==
   [True, False, False, False, True, False])
p = r.leggi_porte('''Netid State  Recv-Q Send-Q Local Address:Port Peer Address:PortProcess
udp   UNCONN 0 0 0.0.0.0:45046 0.0.0.0:* users:(("nyctalus",pid=3136,fd=14))
tcp   LISTEN 0 128 127.0.0.1:3306 *:*
tcp   LISTEN 0 128 *:22 *:*
tcp   LISTEN 0 128 [::1]:631 [::]:*
tcp   LISTEN 0 128 127.0.0.53%lo:53 0.0.0.0:*
''')
ok("porte esposte", {(q["proto"], q["porta"]) for q in p if q["esposta"]} == {("udp", 45046), ("tcp", 22)}, p)
ok("nome del servizio", [q.get("servizio") for q in p if q["porta"] == 22] == ["ssh"])

ok("NVMe sano", s.riassumi({"smart_status": {"passed": True}, "power_on_time": {"hours": 9}, "nvme_smart_health_information_log":
   {"critical_warning": 0, "percentage_used": 3, "media_errors": 0}}) == {"sano": True, "usura": 3, "errori": 0, "ore": 9})
ok("NVMe in allarme", s.riassumi({"smart_status": {"passed": True}, "nvme_smart_health_information_log": {"critical_warning": 4}})["sano"] is False)
ok("SATA con settori guasti", s.riassumi({"smart_status": {"passed": True}, "ata_smart_attributes": {"table": [
   {"id": 5, "raw": {"value": 7}}, {"id": 197, "raw": {"value": 1}}, {"id": 9, "raw": {"value": 999}}]}})["errori"] == 8)
ok("disco senza dati", s.riassumi({}) == {})

with tempfile.TemporaryDirectory() as t:
    q = Storico(os.path.join(t, "s.sqlite"))
    ora, vero = [time.time() // 60 * 60 - 7200], time.time
    d = {"cpu": {"perc": 10}, "ram": {"perc": 50, "usata": 5}, "rete": {"giu": 1, "su": 2}}
    time.time = lambda: ora[0]
    for i in range(20):  # 10 minuti: CPU 10 e 30 alternate
        d["cpu"]["perc"] = 30 if i % 2 else 10
        q.aggiungi("a", d)
        ora[0] += 30
    time.time = vero
    x = q.leggi("a", 24)
    ok("storico: medie giuste", x["punti"] and all(abs(k["cpu"] - 20) < .01 and k["ram"] == 50 for k in x["punti"]), x["punti"])
    ok("storico: ogni PC il suo", q.leggi("b", 24)["punti"] == [])
    q.aggiungi("a", {"rotto": 1})
    q.db.execute("INSERT INTO minuti VALUES('a',?,1,1,1,1,1)", (time.time() - 8 * 86400,))
    q._sfoltisci()
    ok("storico: oltre 7 giorni si cancella", q.db.execute("SELECT MIN(t) FROM minuti").fetchone()[0] > time.time() - 7 * 86400)
    q.chiudi()
    ok("storico: file riservato all'utente", os.stat(os.path.join(t, "s.sqlite")).st_mode & 0o077 == 0)

for con in (True, False):
    c = r.Raccolta(con)
    for _ in range(3):
        time.sleep(.8)
        d = c.leggi()
    x = d["sicurezza"]
    ok("letture vere, processi " + ("attivi" if con else "spenti"), x["porte"] is not None and (x["sessioni"] is not None) == con and
       (x["esterne"] is not None) == con and (con or not any(k["prog"] for k in x["porte"])) and d["salute"]["dischi"])
ok("aggiornamenti non subito", d["aggiornamenti"] == {"attesa": True})
a = r.Raccolta._aggiornamenti()
ok("aggiornamenti letti", a is None or a["totale"] >= a["sicurezza"] >= 0, a)
print("%d/%d" % (sum(esiti), len(esiti)))
raise SystemExit(0 if all(esiti) else 1)
