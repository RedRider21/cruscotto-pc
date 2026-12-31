# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Sceglie GTK 4 o GTK 3 e nasconde al resto del programma le differenze fra i due.
Un programma non può usarli insieme: per cambiare bisogna riavviarlo."""
import json
import os

import gi
from gi.repository import GLib

CONFIG = os.environ.get("CRUSCOTTO_CONFIG") or os.path.join(GLib.get_user_config_dir(), "cruscotto-pc.json")
MODULI = {4: [{"Gtk": "4.0", "Gdk": "4.0", "WebKit": "6.0"}],
          3: [{"Gtk": "3.0", "Gdk": "3.0", "WebKit2": v} for v in ("4.1", "4.0")]}


def _trova(gtk):
    """I moduli da caricare per quella versione, o None se manca qualcosa."""
    elenco = gi.Repository.get_default().enumerate_versions
    return next((m for m in MODULI[gtk] if all(v in elenco(n) for n, v in m.items())), None)


POSSIBILI = [g for g in (4, 3) if _trova(g)]


def scegli(voluta):
    """0 = automatica. Se quella voluta non è installata si usa l'altra."""
    return voluta if voluta in POSSIBILI else POSSIBILI[0]


def _voluta():
    if os.environ.get("CRUSCOTTO_GTK") in ("3", "4"):  # per le prove, o se una delle due non si apre
        return int(os.environ["CRUSCOTTO_GTK"])
    try:
        with open(CONFIG) as f:
            return json.load(f).get("gtk", 0)
    except (OSError, ValueError, AttributeError):
        return 0


if not POSSIBILI:
    raise SystemExit("Mancano GTK e WebKitGTK: avvia.sh indica che cosa installare")
GTK = scegli(_voluta())
for _nome, _versione in _trova(GTK).items():
    gi.require_version(_nome, _versione)  # anche Gdk: senza, Python caricherebbe la più recente
from gi.repository import Gdk, Gtk  # noqa: E402
if GTK == 4:
    from gi.repository import WebKit
else:
    from gi.repository import WebKit2 as WebKit


def esegui(vista, codice, fatto=None):
    """Esegue JavaScript nella pagina; fatto riceve il risultato come testo."""
    if GTK == 4:
        vista.evaluate_javascript(codice, -1, None, None, None,
                                  fatto and (lambda v, r: fatto(v.evaluate_javascript_finish(r).to_string())))
    else:
        vista.run_javascript(codice, None, fatto and (lambda v, r: fatto(v.run_javascript_finish(r).get_js_value().to_string())))


def testo_messaggio(m):
    return (m if GTK == 4 else m.get_js_value()).to_string()


def mostra(finestra, vista):
    if GTK == 4:
        finestra.set_child(vista)
        finestra.present()
    else:
        finestra.add(vista)
        finestra.show_all()


def _schermo_intero(f):
    pieno = f.is_fullscreen() if GTK == 4 else f.get_window().get_state() & Gdk.WindowState.FULLSCREEN
    f.unfullscreen() if pieno else f.fullscreen()


def tasto_f11(finestra):
    def premuto(tasto):
        if tasto == Gdk.KEY_F11:
            _schermo_intero(finestra)
            return True
        return False
    if GTK == 4:
        tasti = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        tasti.connect("key-pressed", lambda _c, tasto, *_: premuto(tasto))
        finestra.add_controller(tasti)
    else:
        finestra.connect("key-press-event", lambda _f, e: premuto(e.keyval))


def quando_nascosta(finestra, avvisa):
    """avvisa(True) quando la finestra è ridotta a icona o, dove il sistema lo dice, del tutto coperta."""
    if GTK == 4:
        nascosta = Gdk.ToplevelState.MINIMIZED | getattr(Gdk.ToplevelState, "SUSPENDED", 0)
        finestra.get_surface().connect("notify::state", lambda s, _p: avvisa(bool(s.get_state() & nascosta)))
    else:
        nascosta = Gdk.WindowState.ICONIFIED | Gdk.WindowState.WITHDRAWN
        finestra.connect("window-state-event", lambda _f, e: avvisa(bool(e.new_window_state & nascosta)))


def fotografa(vista, percorso, fatto):
    def finito(v, r):
        q = v.get_snapshot_finish(r)
        q.save_to_png(percorso) if GTK == 4 else q.write_to_png(percorso)
        fatto()
    vista.get_snapshot(WebKit.SnapshotRegion.VISIBLE, WebKit.SnapshotOptions.NONE, None, finito)
