#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Prova degli avvisi ad app chiusa, su un emulatore con accesso root (adb root). Valgono le note di prova_android.py.
Uso: prova_guardia.py [cartella per le immagini]"""
import asyncio
import html
import json
import os
import re
import sys
import time

from prova_android import ADB, APP, P, UTENTE, Pagina, agenti, apri_app, esiti, ferma, foto, ok, server, sh
import subprocess

SVEGLIA = f"am broadcast -n '{APP}/.Guardia$Sveglia'"
ID = f"{UTENTE}@10.0.2.2#22022"


def memoria(nome, base):
    m = re.search(rf'name="{nome}"[^>]*?(?:value="([^"]*)"|>([^<]*)<)', sh(f"cat /data/data/{APP}/shared_prefs/cruscotto.xml"))
    return html.unescape(m.group(1) or m.group(2)) if m else base


def registro():
    return json.loads(memoria("registro", "[]"))


def notifiche():
    """Titoli e testi delle notifiche dell'app visibili adesso."""
    t = sh("dumpsys notification --noredact")
    t = t[:t.find("mArchive")] if "mArchive" in t else t
    return [r for b in t.split("NotificationRecord(")[1:] if f"pkg={APP} " in b for r in re.findall(r"android\.(?:title|text)=String \((.*)\)", b)]


async def controlla(sec=70):
    """Fa scattare la sveglia e aspetta la fine del controllo."""
    prima = memoria("ultimo", "0")
    sh(SVEGLIA)
    fine = time.time() + sec
    while time.time() < fine and memoria("ultimo", "0") == prima:
        await asyncio.sleep(.5)
    return memoria("ultimo", "0") != prima


def servizio():
    return any("isForeground=true" in b for b in sh(f"dumpsys activity services {APP}").split("* ServiceRecord")[1:] if f"{APP}/.Guardia}}" in b[:200])


def sveglie():
    """Sveglie in attesa, senza contare la cronologia di quelle annullate."""
    return len(re.findall(r"ELAPSED_WAKEUP #\d+: Alarm\{[^\n]* " + re.escape(APP), sh("dumpsys alarm")))


def rete():
    return "Active default network: none" not in sh("dumpsys connectivity | grep 'Active default'")


async def aspetta(f, sec=30):
    fine = time.time() + sec
    while time.time() < fine and not f():
        await asyncio.sleep(.5)
    return f()


async def main():
    subprocess.run([ADB, "root"], capture_output=True)
    for _ in range(30):  # adb si riavvia e fa cadere i canali aperti: si comincia quando ha finito
        time.sleep(1)
        if sh("id -u") == "0":
            break
    open(os.path.join(P, "chiavi"), "w").close()
    sh("locksettings clear --old 1234")
    sh(f"am force-stop {APP}; pm clear {APP}; dumpsys deviceidle whitelist -{APP}; input keyevent 224; wm dismiss-keyguard; logcat -c")
    s, p = server(), Pagina()

    async def imposta(**k):
        apri_app()
        await p.fino("sbloccato", 15)
        await p.js(f"(()=>{{const n={{...imp,...{json.dumps(k)}}};impostazioni(n);manda('salva',n)}})()")
        await asyncio.sleep(1)

    def casa():
        for _ in range(8):
            sh("input keyevent 3")
            time.sleep(1.5)
            if APP not in sh("dumpsys activity activities | grep topResumedActivity"):
                return
        sys.exit("il tasto Home non risponde: emulatore sovraccarico")

    pc = {"nome": "PC di prova", "indirizzo": f"{UTENTE}@10.0.2.2", "porta": 22022, "processi": False, "acceso": True}
    try:
        apri_app()
        await p.collega()
        await p.js("window.errori=[];addEventListener('error',e=>errori.push(e.message));1")
        await p.fino("sbloccato && $('copertina').hidden")
        ok("senza PC la proposta non compare", await p.js("guardia.hidden"))
        await p.js("manda('chiave')")
        riga = re.search(r"'(restrict [^']+)'", await p.fino("testoComando")).group(1)
        with open(os.path.join(P, "chiavi"), "w") as f:
            f.write(riga + "\n")
        await p.js("dk.close()")
        await imposta(pc=[pc], cpu=100, temp=110, ram=100, swap=100, disco=100)
        await p.fino("di.open")
        await p.js("di.querySelector('.pieno').click()")
        ok("PC collegato", await p.fino("[...pc.values()][0].stato==='ok'"), essenziale=True)
        ok("spenti finché non si attivano", not servizio() and await p.js("guardiaTesto.textContent.includes('spenti')"))
        foto("20-proposta")
        await p.js("guardiaBottone.click()")
        await asyncio.sleep(2)
        ok("Attiva: Android chiede il permesso", "permission" in sh("dumpsys activity activities | grep -i topResumedActivity").lower(), sh("dumpsys activity activities | grep -i topResumed"))
        foto("21-permesso")
        sh(f"pm grant {APP} android.permission.POST_NOTIFICATIONS; dumpsys deviceidle whitelist +{APP}; input keyevent 4")
        casa()
        apri_app()
        ok("servizio attivo ogni 15 minuti", servizio() and await p.fino("imp.guardia===15 && imp.batteriaLibera && imp.notifichePermesse && guardiaBottone.hidden"), await p.js("JSON.stringify(imp)"))
        foto("22-attivo")
        ok("sveglia programmata", sveglie() == 1)
        prima = memoria("ultimo", "0")
        sh(SVEGLIA)
        await asyncio.sleep(3)
        ok("app aperta: il servizio non fa doppioni", memoria("ultimo", "0") == prima)

        casa()
        t = time.time()
        ok("primo controllo ad app chiusa", await controlla(), notifiche(), essenziale=True)
        print(f"    durata {time.time() - t:.1f} s")
        ok("tutto bene: nessun avviso", not registro() and any("PC nella norma" in n for n in notifiche()), (registro(), notifiche()))
        await asyncio.sleep(2)
        ok("poi il collegamento è chiuso", agenti() == "0", agenti())

        await imposta(ram=10)
        casa()
        await controlla()
        ok("RAM oltre soglia: avvisa", len(registro()) == 1 and any(n.startswith("RAM a") for n in notifiche()), (registro(), notifiche()))
        sh("cmd statusbar expand-notifications")
        await asyncio.sleep(1.5)
        foto("23-notifica")
        sh("cmd statusbar collapse")
        await controlla()
        ok("stesso problema: nessun secondo avviso", len(registro()) == 1, registro())
        sh(f"am start -n {APP}/.Principale --ez avvisi true")
        ok("dalla notifica si apre l'elenco", await p.fino("$('davv').open && $('elencoAvvisi').textContent.includes('RAM a')"))
        foto("24-elenco")
        await p.js("$('davv').close()")
        await imposta(ram=100)
        casa()
        await controlla()
        ok("problema rientrato", registro()[0]["fine"] and any("rientrato" in n for n in notifiche()), (registro(), notifiche()))

        sh("dumpsys battery unplug; input keyevent 223; dumpsys deviceidle force-idle")
        ok("funziona col telefono in riposo profondo", "IDLE" in sh("dumpsys deviceidle get deep") and await controlla() and len(registro()) == 1, (sh("dumpsys deviceidle get deep"), registro()))
        sh("dumpsys deviceidle unforce; dumpsys battery reset; dumpsys battery set ac 1; input keyevent 224; wm dismiss-keyguard")

        n = len(registro())
        sh("cmd connectivity airplane-mode enable")
        await aspetta(lambda: not rete())
        sh(SVEGLIA)
        ok("telefono senza rete: nessun falso allarme", await aspetta(lambda: any("senza rete" in x for x in notifiche()), 10) and len(registro()) == n, (registro(), notifiche()))
        sh("cmd connectivity airplane-mode disable")
        await aspetta(rete)
        await asyncio.sleep(3)
        sh(SVEGLIA)
        await asyncio.sleep(1.5)
        sh("cmd connectivity airplane-mode enable")  # la rete cade a controllo in corso
        ok("rete caduta a metà: nessun falso allarme", await aspetta(lambda: any("senza rete" in x for x in notifiche()), 60) and len(registro()) == n, (registro(), notifiche()))
        sh("cmd connectivity airplane-mode disable")
        await aspetta(rete)
        await asyncio.sleep(3)

        pid = sh(f"pidof {APP}")
        sh(f"kill -9 {pid}")
        await aspetta(lambda: sh(f"pidof {APP}") not in ("", pid) and servizio(), 40)
        ok("processo ucciso: il servizio riparte", servizio() and sh(f"pidof {APP}") not in ("", pid))
        ok("e la sveglia c'è ancora", sveglie() == 1)

        ferma(s)
        s = None
        await controlla()
        ok("PC spento: avvisa", any(r["k"] == "rete" for r in registro()), registro())
        s = server("conf_altro")
        await controlla()
        ok("identità cambiata: avvisa", any("identità del PC è cambiata" in r["testo"] for r in registro()), registro())
        ferma(s)
        s = None
        apri_app()
        await p.collega()
        await imposta(pc=[{**pc, "nome": "Portatile", "acceso": False}])
        n = len(registro())
        casa()
        await controlla()
        ok("PC non sempre acceso: nessun avviso", not [r for r in registro()[n:] if r["k"] == "rete"], registro())
        await imposta(guardia=0)
        ok("spento: servizio fermo e sveglia tolta", not servizio() and sveglie() == 0, sveglie())
        errori = sh(f"logcat -d -s AndroidRuntime:E Guardia:E | grep -v -e '---'")
        ok("nessun errore nel registro di Android", not errori, errori)
    finally:
        if s:
            ferma(s)
        sh("cmd connectivity airplane-mode disable; dumpsys deviceidle unforce; dumpsys battery reset")
        open(os.path.join(P, "chiavi"), "w").close()
    print(f"{sum(esiti)}/{len(esiti)}")
    sys.exit(0 if all(esiti) else 1)


asyncio.run(main())
