# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Andamento degli ultimi 7 giorni: una media al minuto per ogni PC, in un file SQLite dell'utente.
Si registra solo mentre il cruscotto è aperto, anche ridotto a icona: per il resto nel grafico resta un vuoto."""
import os
import sqlite3
import time

GIORNI = 7
CAMPI = ("cpu", "ram", "usata", "giu", "su")


class Storico:
    def __init__(self, percorso):
        self.db, self.minuti = None, {}
        try:
            os.makedirs(os.path.dirname(percorso), exist_ok=True)
            self.db = sqlite3.connect(percorso, timeout=2)
            os.chmod(percorso, 0o600)
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")
            self.db.execute("CREATE TABLE IF NOT EXISTS minuti(pc TEXT, t INTEGER, cpu REAL, ram REAL, usata REAL, "
                            "giu REAL, su REAL, PRIMARY KEY(pc, t)) WITHOUT ROWID")
            self._sfoltisci()
        except (OSError, sqlite3.Error):
            self.db = None  # senza storico il cruscotto funziona lo stesso

    def _sfoltisci(self):
        with self.db:
            self.db.execute("DELETE FROM minuti WHERE t<?", (time.time() - GIORNI * 86400,))

    def aggiungi(self, pc, d):
        """Somma le letture del minuto in corso; quando il minuto cambia scrive la media."""
        if not self.db:
            return
        minuto = int(time.time() // 60 * 60)
        try:
            valori = (d["cpu"]["perc"], d["ram"]["perc"], d["ram"]["usata"], d["rete"]["giu"], d["rete"]["su"])
            valori = [float(v) for v in valori]
        except (KeyError, TypeError, ValueError):
            return
        prima = self.minuti.get(pc)
        if prima and prima[0] != minuto:
            self._scrivi(pc, prima)
            prima = None
        if prima:
            prima[1] += 1
            prima[2] = [a + b for a, b in zip(prima[2], valori)]
        else:
            self.minuti[pc] = [minuto, 1, valori]

    def _scrivi(self, pc, m):
        try:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO minuti VALUES(?,?,?,?,?,?,?)", [pc, m[0]] + [v / m[1] for v in m[2]])
            if m[0] % 86400 < 60:
                self._sfoltisci()
        except sqlite3.Error:
            pass  # disco pieno o file occupato: si perde un minuto

    def leggi(self, pc, ore):
        """Un punto ogni 5 minuti per un giorno, ogni 30 minuti per una settimana."""
        ore = 168 if ore == 168 else 24
        passo, a = 300 if ore == 24 else 1800, time.time()
        righe = []
        if self.db:
            try:
                righe = self.db.execute("SELECT t/?*?+?, " + ", ".join("AVG(%s)" % c for c in CAMPI) +
                                        " FROM minuti WHERE pc=? AND t>? GROUP BY 1 ORDER BY 1",
                                        (passo, passo, passo // 2, pc, a - ore * 3600)).fetchall()
            except sqlite3.Error:
                pass
        return {"id": pc, "ore": ore, "passo": passo, "da": a - ore * 3600, "a": a,
                "punti": [dict(zip(("t",) + CAMPI, r)) for r in righe]}

    def chiudi(self):
        if self.db:
            for pc, m in self.minuti.items():
                self._scrivi(pc, m)
            self.minuti = {}
            self.db.close()
            self.db = None
