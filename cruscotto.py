#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Cruscotto PC: finestra locale (GTK + WebKit). Nessun server, nessuna porta aperta."""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading

import grafica  # per primo: decide la versione di GTK
from gi.repository import Gio, GLib
from grafica import CONFIG, Gdk, Gtk, WebKit
from raccolta import Raccolta, dettaglio
from storico import Storico

QUI = os.path.dirname(os.path.abspath(__file__))
AVVIO = os.path.join(GLib.get_user_config_dir(), "autostart", "cruscotto-pc.desktop")
BASE = {"tema": "scuro", "intervallo": 2, "fluidita": 12, "nucleo": False, "notifiche": True,
        "suono": False, "gtk": 0,
        "cpu": 90, "ram": 90, "temp": 85, "disco": 90, "swap": 80, "processo": 90, "minuti": 5, "invio": 10}
STORICO = os.path.join(os.path.dirname(CONFIG) if os.environ.get("CRUSCOTTO_CONFIG") else
                       os.path.join(GLib.get_user_data_dir(), "cruscotto-pc"), "storico.sqlite")
MAX_RIGA = 8 * 1024 * 1024
LIMITI = {"intervallo": (1, 30), "fluidita": (0, 60), "cpu": (10, 100), "ram": (10, 100),
          "temp": (30, 110), "disco": (10, 100), "swap": (10, 100), "processo": (10, 1600),
          "minuti": (1, 120), "invio": (1, 1000)}


def pulisci(dati):
    """Accetta solo impostazioni note e nei limiti."""
    esito = {**BASE, "pc": []}
    if not isinstance(dati, dict):
        return esito
    if dati.get("tema") in ("scuro", "chiaro"):
        esito["tema"] = dati["tema"]
    for k in ("nucleo", "notifiche", "suono"):
        if isinstance(dati.get(k), bool):
            esito[k] = dati[k]
    if dati.get("gtk") in (3, 4):
        esito["gtk"] = int(dati["gtk"])
    for k, (minimo, massimo) in LIMITI.items():
        v = dati.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            esito[k] = max(minimo, min(massimo, int(v)))
    for v in dati.get("pc") if isinstance(dati.get("pc"), list) else []:
        p = pulisci_pc(v)
        if p and p["id"] not in [x["id"] for x in esito["pc"]]:
            esito["pc"].append(p)
    return esito


def pulisci_pc(v):
    """L'indirizzo finisce tra gli argomenti di ssh: si accettano solo caratteri sicuri."""
    if not isinstance(v, dict):
        return None
    indirizzo, porta = str(v.get("indirizzo", "")).strip(), v.get("porta")
    nome = str(v.get("nome") or "").strip()
    if indirizzo and nome.startswith(indirizzo + "@"):  # campi scambiati: utente@indirizzo scritto nel nome
        indirizzo = nome
    if not re.fullmatch(r"([A-Za-z0-9_][A-Za-z0-9._-]*@)?[A-Za-z0-9][A-Za-z0-9.:_-]*", indirizzo):
        return None
    if not isinstance(porta, int) or isinstance(porta, bool) or not 1 <= porta <= 65535:
        porta = None  # vale quella di ~/.ssh/config, o la 22
    return {"id": f"{indirizzo}#{porta or ''}", "nome": (nome or indirizzo)[:40],
            "indirizzo": indirizzo, "porta": porta, "processi": v.get("processi") is True}


def leggi_config():
    try:
        with open(CONFIG) as f:
            return pulisci(json.load(f))
    except (OSError, ValueError):
        return pulisci({})


def scrivi_config(c):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG + ".tmp", "w") as f:
        json.dump(c, f, indent=2)
    os.replace(CONFIG + ".tmp", CONFIG)


def avvio_automatico(attivo):
    if attivo:
        os.makedirs(os.path.dirname(AVVIO), exist_ok=True)
        with open(AVVIO, "w") as f:
            f.write("[Desktop Entry]\nType=Application\nName=Cruscotto PC\nIcon=cruscotto-pc\n"
                    f"Exec=/usr/bin/python3 \"{os.path.join(QUI, 'cruscotto.py')}\"\n")
    elif os.path.exists(AVVIO):
        os.remove(AVVIO)


def spiega(errore, pc):
    """Trasforma l'errore di ssh in un'indicazione utile."""
    prova = "ssh " + (f"-p {pc['porta']} " if pc["porta"] else "") + pc["indirizzo"]
    casi = [("REMOTE HOST IDENTIFICATION HAS CHANGED", "ATTENZIONE: l'identità del PC è cambiata. Non collegarti finché non sai perché"),
            ("Host key verification failed", f"PC mai visto prima: apri un terminale, esegui «{prova}» e conferma l'impronta"),
            ("Permission denied", f"Chiave SSH non accettata: esegui «{prova.replace('ssh ', 'ssh-copy-id ', 1)}»"),
            ("Could not resolve", "Nome del PC non trovato in rete" if "@" in pc["indirizzo"] or "." in pc["indirizzo"] else
             f"«{pc['indirizzo']}» non è un indirizzo: in Gestisci PC scrivi utente@indirizzo"),
            ("refused", "Il PC risponde, ma SSH non è attivo"),
            ("SyntaxError", "Il Python di quel PC è troppo vecchio: serve almeno 3.5"),
            ("python3", "Sul PC manca Python 3")]
    for traccia, testo in casi:
        if traccia in errore:
            return testo
    if re.search(r"timed out|timeout|No route|unreachable", errore, re.I):
        return "Non raggiungibile: spento o fuori rete"
    return errore.strip().splitlines()[-1][:160] if errore.strip() else "Collegamento interrotto"


class Remoto:
    """Un PC controllato via SSH. Non installa nulla: invia raccolta.py e lo esegue in memoria."""

    def __init__(self, pc, padrone):
        self.pc, self.padrone = pc, padrone
        self.fine, self.processo = threading.Event(), None
        self.blocco = threading.Lock()
        threading.Thread(target=self._ciclo, daemon=True).start()

    def comando(self, dati):
        p = self.processo
        try:
            with self.blocco:
                p.stdin.write(json.dumps(dati).encode() + b"\n")
                p.stdin.flush()
        except (AttributeError, OSError, ValueError):
            pass  # non collegato: al prossimo collegamento riceve lo stato aggiornato

    def ferma(self):
        self.fine.set()
        if self.processo:
            self.processo.terminate()

    def _stato(self, stato, testo=""):
        if not self.fine.is_set():
            GLib.idle_add(self.padrone.invia, "statoPc", {"id": self.pc["id"], "stato": stato, "testo": testo})

    def _collega(self):
        """Resta qui finché il collegamento regge. Restituisce (ha ricevuto dati, errore)."""
        with open(os.path.join(QUI, "raccolta.py"), "rb") as f:
            codice = f.read() + b"\nagente()\n"
        avvio = f"import sys;exec(compile(sys.stdin.buffer.read({len(codice)}),\"raccolta\",\"exec\"))"
        ordine = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=10",
                  "-o", "ServerAliveCountMax=2", "-o", "ForwardAgent=no", "-o", "ForwardX11=no",
                  "-o", "ClearAllForwardings=yes"]
        if self.pc["porta"]:
            ordine += ["-p", str(self.pc["porta"])]
        ordine += ["--", self.pc["indirizzo"], f"python3 -c '{avvio}'"]
        ricevuti = False
        with tempfile.TemporaryFile() as errori:
            p = subprocess.Popen(ordine, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errori,
                                 env={**os.environ, "LC_ALL": "C"})
            try:
                p.stdin.write(codice)
                p.stdin.write(json.dumps({"intervallo": self.padrone.config["intervallo"], "pausa": self.padrone.pausa,
                                          "processi": self.pc["processi"]}).encode() + b"\n")
                p.stdin.flush()
                self.processo = p
                while not self.fine.is_set():
                    riga = p.stdout.readline(MAX_RIGA)
                    if not riga:
                        break
                    m = json.loads(riga)
                    if isinstance(m.get("dati"), dict):
                        ricevuti = True
                        GLib.idle_add(self.padrone.ricevi, self.pc["id"], m["dati"])
                    elif isinstance(m.get("dettaglio"), dict):
                        GLib.idle_add(self.padrone.invia, "dettaglio", {**m["dettaglio"], "id": self.pc["id"]})
            except (OSError, ValueError, AttributeError):
                pass  # il motivo, se c'è, è nell'uscita di ssh
            finally:
                self.processo = None
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
                for canale in (p.stdin, p.stdout):
                    try:
                        canale.close()
                    except OSError:
                        pass
            errori.seek(0)
            return ricevuti, errori.read(20000).decode(errors="replace")

    def _ciclo(self):
        attesa = 5
        while not self.fine.is_set():
            self._stato("collegamento")
            try:
                ricevuti, errore = self._collega()
            except OSError as e:
                ricevuti, errore = False, str(e)
            attesa = 5 if ricevuti else min(60, attesa * 2)
            self._stato("errore", spiega(errore, self.pc))
            self.fine.wait(attesa)


class Cruscotto:
    def __init__(self, avvisa=None, riavvia=None, esci=None):
        self.config = leggi_config()
        self.avvisa, self.riavvia, self.esci = avvisa, riavvia, esci
        self.sveglia, self.chiuso, self.pausa = threading.Event(), False, False
        self.remoti, self.avviato = {}, False
        self.storico = Storico(STORICO)
        gestore = WebKit.UserContentManager()
        gestore.register_script_message_handler("cruscotto")
        gestore.connect("script-message-received::cruscotto", self._messaggio)
        self.vista = WebKit.WebView(user_content_manager=gestore)
        self.vista.connect("decide-policy", self._naviga)
        self.vista.connect("context-menu", lambda *_: True)
        self.vista.load_uri(GLib.filename_to_uri(os.path.join(QUI, "ui", "index.html")))

    def _naviga(self, _v, decisione, tipo):
        if tipo != WebKit.PolicyDecisionType.RESPONSE:
            uri = decisione.get_navigation_action().get_request().get_uri()
            if not uri.startswith("file://"):
                decisione.ignore()
                return True
        return False

    def invia(self, funzione, dati):
        if not self.chiuso:
            grafica.esegui(self.vista, f"{funzione}({json.dumps(dati)})")
        return False

    def ricevi(self, chi, dati):
        if not self.chiuso:
            self.storico.aggiungi(chi, dati)
            self.invia("dati", {"id": chi, "d": dati})
        return False

    def nascondi(self, si):
        """Finestra ridotta a icona o coperta: si continua a controllare, ma senza disegnare."""
        self.invia("nascondi", si)

    def _allinea(self):
        """Avvia, ferma o riavvia i collegamenti secondo l'elenco dei PC."""
        voluti = {p["id"]: p for p in self.config["pc"]}
        for k in list(self.remoti):
            r = self.remoti[k]
            if k not in voluti or r.pc["processi"] != voluti[k]["processi"]:
                r.ferma()
                del self.remoti[k]
        for k, p in voluti.items():
            if k not in self.remoti:
                self.remoti[k] = Remoto(p, self)

    def _manda_config(self):
        self.invia("impostazioni", {**self.config, "avvio": os.path.exists(AVVIO), "nomePc": socket.gethostname(),
                                      "storico": True, "gtkInUso": grafica.GTK, "gtkPossibili": grafica.POSSIBILI})

    def _messaggio(self, _g, messaggio):
        try:
            m = json.loads(grafica.testo_messaggio(messaggio))
            azione = m.get("azione")
        except (ValueError, AttributeError):
            return
        if azione == "pronto":
            self._manda_config()
            if not self.avviato:
                self.avviato = True
                threading.Thread(target=self._ciclo, daemon=True).start()
                self._allinea()
        elif azione == "salva":
            self.config = pulisci(m.get("dati"))
            self._allinea()
            for r in self.remoti.values():
                r.comando({"intervallo": self.config["intervallo"]})
            try:
                scrivi_config(self.config)
                voluto = bool(m["dati"].get("avvio"))
                if voluto != os.path.exists(AVVIO):
                    avvio_automatico(voluto)
                self._manda_config()
                if self.riavvia and grafica.scegli(self.config["gtk"]) != grafica.GTK:
                    self.riavvia()
            except OSError as e:
                self.invia("nonSalvato", str(e))
            self.sveglia.set()
        elif azione == "chiudi":
            if self.esci:
                GLib.idle_add(self.esci)  # non da qui: la pagina sta ancora aspettando la risposta
        elif azione == "pausa":
            self.pausa = bool(m.get("dati"))
            for r in self.remoti.values():
                r.comando({"pausa": self.pausa})
            self.sveglia.set()
        elif azione == "dettaglio" and isinstance(m.get("dati"), dict) and isinstance(m["dati"].get("pid"), int):
            chi, pid = m["dati"].get("id"), m["dati"]["pid"]
            if chi == "locale":
                self.invia("dettaglio", {**dettaglio(pid), "id": chi})
            elif chi in self.remoti:
                self.remoti[chi].comando({"dettaglio": pid})
        elif azione == "storico" and isinstance(m.get("dati"), dict):
            self.invia("storico", self.storico.leggi(str(m["dati"].get("id")), m["dati"].get("ore")))
        elif azione == "avviso":
            if self.avvisa and self.config["notifiche"]:
                self.avvisa(str(m.get("dati"))[:300])
            if self.config["suono"]:
                Gdk.Display.get_default().beep()

    def _ciclo(self):
        raccolta = Raccolta()
        self.sveglia.wait(0.6)
        while not self.chiuso:
            self.sveglia.clear()
            if not self.pausa:
                try:
                    GLib.idle_add(self.ricevi, "locale", raccolta.leggi())
                except Exception as e:  # una lettura fallita non deve fermare il cruscotto
                    GLib.idle_add(self.invia, "statoPc", {"id": "locale", "stato": "errore", "testo": f"{type(e).__name__}: {e}"})
            self.sveglia.wait(self.config["intervallo"])

    def chiudi(self):
        self.chiuso = True
        for r in self.remoti.values():
            r.ferma()
        self.storico.chiudi()
        self.sveglia.set()


class Programma(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="it.locale.CruscottoPC")
        self.finestra, self.cruscotto, self.da_riavviare = None, None, False

    def do_activate(self):
        if self.finestra:
            self.finestra.present()
            return
        self.finestra = Gtk.ApplicationWindow(application=self, title="Cruscotto PC")
        self.finestra.set_icon_name("cruscotto-pc")
        self.finestra.set_default_size(1500, 1040)
        c = self.cruscotto = Cruscotto(self._notifica, self._riavvia, self.finestra.destroy)
        grafica.tasto_f11(self.finestra)
        grafica.mostra(self.finestra, c.vista)
        grafica.quando_nascosta(self.finestra, c.nascondi)

    def do_shutdown(self):
        """Qui e non alla chiusura della finestra, che GTK 4 non segnala sempre: ferma i collegamenti e salva lo storico."""
        if self.cruscotto:
            self.cruscotto.chiudi()
        Gtk.Application.do_shutdown(self)

    def _riavvia(self):
        """Chiude la finestra; il programma riparte da capo con l'altra versione di GTK."""
        self.da_riavviare = True
        self.finestra.destroy()

    def _notifica(self, testo):
        n = Gio.Notification.new("Cruscotto PC")
        n.set_body(testo)
        n.set_priority(Gio.NotificationPriority.HIGH)
        self.send_notification(None, n)


if __name__ == "__main__":
    programma = Programma()
    esito = programma.run(sys.argv)
    if programma.da_riavviare:
        os.execv(sys.executable, [sys.executable, "-W", "ignore", os.path.abspath(__file__)])
    sys.exit(esito)
