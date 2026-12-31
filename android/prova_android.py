#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Prova dell'app su un emulatore acceso (o un telefono in debug), con un vero server SSH su 127.0.0.1:22022.
Serve la versione di prova (./costruisci.sh assembleDebug) e il server preparato da ./prepara_prova.sh.
Emulatore appena acceso: aspettare che il carico scenda sotto 3, altrimenti tocchi e tasti si perdono.
ATTENZIONE: azzera i dati dell'app e imposta il PIN 1234 sull'emulatore: non usarla sul telefono vero.
Uso: prova_android.py [cartella per le immagini]"""
import asyncio
import getpass
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.request

UTENTE = getpass.getuser()
QUI = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(QUI, "strumenti", "prova")
ADB = os.path.expanduser("~/Android/Sdk/platform-tools/adb")
APP, FOTO, esiti = "it.locale.cruscotto", sys.argv[1] if len(sys.argv) > 1 else None, []


def sh(c, **k):
    return subprocess.run([ADB, "shell", c], capture_output=True, text=True, timeout=30, **k).stdout.strip()


def ok(nome, vero, nota="", essenziale=False):
    esiti.append(bool(vero))
    print("ok " if vero else "NO ", nome, "" if vero else str(nota)[:400], flush=True)
    if essenziale and not vero:
        raise SystemExit("passo essenziale fallito: mi fermo")


def foto(nome):
    if FOTO:
        with open(os.path.join(FOTO, nome + ".png"), "wb") as f:
            f.write(subprocess.run([ADB, "exec-out", "screencap", "-p"], capture_output=True).stdout)


class Ws:
    """Il minimo di WebSocket che serve per parlare con la pagina."""

    def __init__(self, url):
        host, strada = url[5:].split("/", 1)
        self.s = socket.create_connection(("127.0.0.1", 9333), 20)
        self.s.sendall(f"GET /{strada} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       "Sec-WebSocket-Key: AAAAAAAAAAAAAAAAAAAAAA==\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.f = self.s.makefile("rb")
        while self.f.readline().strip():
            pass

    def manda(self, testo):
        b = testo.encode()
        self.s.sendall(struct.pack("!BBQ", 0x81, 0xFF, len(b)) + bytes(4) + b)

    def ricevi(self):
        tutto = b""
        while True:
            a, n = self.f.read(2)
            n &= 127
            if n > 125:
                n = int.from_bytes(self.f.read(2 if n == 126 else 8), "big")
            tutto += self.f.read(n)
            if a & 0x80:
                return tutto


class Pagina:
    async def collega(self):
        for _ in range(60):
            pid = sh(f"pidof {APP}")
            if pid:
                subprocess.run([ADB, "forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}"], capture_output=True)
                try:
                    v = json.load(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=2))
                    self.ws = Ws(v[0]["webSocketDebuggerUrl"])
                    self.n = 0
                    return
                except (OSError, IndexError, ValueError):
                    pass
            await asyncio.sleep(.25)
        sys.exit("l'app non risponde")

    async def js(self, codice):
        self.n += 1
        self.ws.manda(json.dumps({"id": self.n, "method": "Runtime.evaluate", "params": {"expression": codice, "returnByValue": True}}))
        while True:
            m = json.loads(self.ws.ricevi())
            if m.get("id") == self.n:
                r = m["result"]
                if "exceptionDetails" in r:
                    return "ECCEZIONE " + r["exceptionDetails"].get("exception", {}).get("description", "?")
                return r["result"].get("value")

    async def fino(self, codice, sec=25):
        fine = time.time() + sec
        while time.time() < fine:
            v = await self.js(codice)
            if v and not str(v).startswith("ECCEZIONE"):
                return v
            await asyncio.sleep(.3)
        return None


SERVER = None  # il server di prova: si contano e si chiudono solo le sue sessioni, mai quelle vere di questo PC


def discendenti():
    """(pid, comando) dei processi nati dal server di prova."""
    if not SERVER:
        return []
    righe = [r.split(None, 2) for r in subprocess.run(["ps", "-eo", "pid,ppid,args"], capture_output=True, text=True).stdout.splitlines()[1:]]
    miei, esito, cresce = {str(SERVER.pid)}, [], True
    while cresce:
        cresce = False
        for pid, padre, args in righe:
            if padre in miei and pid not in miei:
                miei.add(pid)
                esito.append((int(pid), args))
                cresce = True
    return esito


def server(conf="conf"):
    global SERVER
    SERVER = subprocess.Popen([os.path.join(P, "sshd.sh"), conf], stderr=subprocess.DEVNULL, start_new_session=True)
    time.sleep(.5)
    return SERVER


def agenti():
    return str(sum('python3 -c import sys;exec(' in a and "sh -c" not in a for _, a in discendenti()))


def ferma(p):
    global SERVER
    sessioni = discendenti()  # sopravvivono al padre: si chiudono una per una
    p.terminate()
    for pid, _ in sessioni:
        try:
            os.kill(pid, 15)
        except ProcessLookupError:
            pass
    p.wait()
    SERVER = None


def apri_app():
    sh(f"am start -n {APP}/.Principale")


async def main():
    open(os.path.join(P, "chiavi"), "w").close()
    sh("locksettings clear --old 1234")
    sh(f"am force-stop {APP}; pm clear {APP}; input keyevent 224; wm dismiss-keyguard")
    s = server()
    p = Pagina()
    try:
        apri_app()
        await p.collega()
        await p.js("window.errori=[];addEventListener('error',e=>errori.push(e.message));1")
        ok("schermata iniziale", await p.js("!$('copertina').hidden"))
        await p.fino("nato<Infinity", 10)
        await asyncio.sleep(.4)
        foto("1-iniziale")
        ok("poi il benvenuto", await p.fino("$('copertina').hidden && !!document.querySelector('.benvenuto')"), essenziale=True)
        foto("2-benvenuto")
        barre = sh("dumpsys window | grep -E 'type=(statusBars|navigationBars).*visible=' | head -20")
        attuale = re.findall(r"type=(statusBars|navigationBars)\b[^\n]*?visible=(\w+)", barre)
        ok("schermo intero: barre nascoste", attuale and all(v == "false" for _, v in attuale), barre)
        ok("la pagina riempie lo schermo", await p.js("Math.abs(innerHeight*devicePixelRatio-screen.height*devicePixelRatio)<4"), await p.js("innerHeight+' '+screen.height"))

        await p.js("$('bChiave').click()")
        cmd = await p.fino("testoComando")
        ok("comando con la chiave", cmd and "restrict ecdsa-sha2-nistp256 " in cmd, cmd)
        ok("avverte se manca il blocco schermo", await p.js("dk.querySelector('.attenzione').textContent.includes('PIN')"))
        foto("3-chiave")
        await p.js("dk.close()")

        await p.js("$('bPc').onclick();$('bAggiungi').onclick();document.querySelector('[data-k=indirizzo]').value='10.0.2.2';$('dpc').querySelector('.pieno').click()")
        ok("indirizzo senza utente rifiutato", await p.js("$('dpc').open && errorePc.textContent.includes('utente@')"))
        foto("4-aggiungi")
        await p.js(f"document.querySelector('[data-k=nome]').value='PC di prova';document.querySelector('[data-k=indirizzo]').value='{UTENTE}@10.0.2.2';document.querySelector('[data-k=porta]').value=22022;document.querySelector('[data-k=processi]').checked=true;$('dpc').querySelector('.pieno').click()")
        ok("chiede di confermare l'identità", await p.fino("di.open"), essenziale=True)
        vera = subprocess.run(["ssh-keygen", "-lf", os.path.join(P, "h_ed.pub")], capture_output=True, text=True).stdout.split()[1]
        ok("impronta uguale a quella vera", await p.js("diCodice.textContent") == vera)
        foto("5-impronta")
        ok("nessun agente prima della conferma", agenti() == "0", agenti())
        await p.js("di.querySelector('.pieno').click()")
        ok("chiave non autorizzata: lo spiega", await p.fino("[...pc.values()][0].testo.includes('Chiave non accettata')"), await p.js("[...pc.values()][0].testo"))
        riga = re.search(r"'(restrict [^']+)'", cmd).group(1)
        with open(os.path.join(P, "chiavi"), "w") as f:
            f.write(riga + "\n")
        ok("autorizzata: arrivano i dati veri", await p.fino("[...pc.values()][0].stato==='ok'", 45), await p.js("[...pc.values()][0].testo"), essenziale=True)
        await asyncio.sleep(4)
        ok("le barre delle schede si vedono", await p.js("document.querySelector('.pc .barra').offsetWidth>100"))
        foto("6-elenco")
        await p.js("document.querySelector('.pc').click()")
        ok("RAM uguale a quella del PC", await p.js("D.ram.totale") == int(open("/proc/meminfo").readline().split()[1]) * 1024)
        await p.js(f"scegli({os.getpid()})")
        ok("dettaglio del processo", "prova_android" in str(await p.fino("info && info.comando")))
        ok("niente sbordi in larghezza", await p.js("document.documentElement.scrollWidth<=innerWidth"), await p.js("document.documentElement.scrollWidth+' '+innerWidth"))
        await p.js("riquadroMappa.scrollIntoView();1")
        ok("mappa dei processi disegnata", await p.fino("mappaVisibile && nodi.size>50 && [...$('mappa').getContext('2d').getImageData(0,0,$('mappa').width,$('mappa').height).data].filter((v,i)=>i%4===0&&v>150).length>500", 10), await p.js("mappaVisibile+' '+nodi.size"))
        await asyncio.sleep(1)
        foto("15-mappa")
        x, y, r = json.loads(await p.js("(()=>{const q=$('mappa').getBoundingClientRect(),n=[...nodi.values()].sort((a,b)=>b.r-a.r)[0];window.atteso=n.p.pid;return JSON.stringify([(q.left+n.x)*devicePixelRatio,(q.top+n.y)*devicePixelRatio,devicePixelRatio])})()"))
        sh(f"input tap {x:.0f} {y:.0f}")
        ok("tocco sulla mappa: sceglie il processo", await p.fino("scelto===atteso", 6), await p.js("scelto+' '+atteso"))
        await p.js("bGrande.click()")
        await asyncio.sleep(1.5)
        ok("mappa ingrandita a tutto schermo", await p.js("riquadroMappa.getBoundingClientRect().height>=innerHeight-1"))
        foto("16-mappa-grande")
        sh("input keyevent 4")
        ok("Indietro la riduce", await p.fino("!riquadroMappa.classList.contains('grande') && vista!=='tutti'", 5))
        await p.js("scrollTo(0,99999)")
        ok("fuori dallo schermo non si anima", await p.fino("!mappaVisibile", 5))
        await p.js("scegli(null);scrollTo(0,0)")
        await asyncio.sleep(1)
        foto("7-pc-alto")
        sh("settings put system accelerometer_rotation 0; settings put system user_rotation 1")
        await asyncio.sleep(2)
        ok("in orizzontale: niente sbordi", await p.js("innerWidth>innerHeight && document.documentElement.scrollWidth<=innerWidth"))
        foto("14-orizzontale")
        sh("settings put system user_rotation 0")
        await asyncio.sleep(1.5)
        await p.js("scrollTo(0,900)")
        await asyncio.sleep(1)
        foto("8-pc-basso")
        sh("input keyevent 4")
        ok("Indietro torna all'elenco", await p.fino("vista==='tutti'", 5))

        sh("input keyevent 3")
        t = time.time()
        while agenti() != "0" and time.time() - t < 15:
            await asyncio.sleep(.3)
        ok("app non visibile: collegamento chiuso", agenti() == "0", agenti())
        print(f"    chiuso dopo {time.time() - t:.1f} s")
        apri_app()
        ok("rientro: si ricollega", await p.fino(f"[...pc.values()][0].D.ora>{time.time()}") and agenti() != "0")
        ferma(s)
        ok("server spento: lo segnala con un avviso", await p.fino("[...pc.values()][0].stato==='errore' && avvisi.length>0", 45), await p.js("[...pc.values()][0].testo"))
        foto("9-errore")
        s = server("conf_altro")
        ok("identità cambiata: si ferma e avverte", await p.fino("[...pc.values()][0].testo.includes('cambiata')", 70), await p.js("[...pc.values()][0].testo"))
        ok("e non chiede di accettarla", await p.js("impronte.size===0 && !di.open"))

        await p.js("$('bImp').onclick();F.elements.cpu.value=5;F.querySelector('.pieno').click()")
        ok("soglia fuori limite spiegata", await p.js("$('imp').open && erroreImp.textContent.includes('da 10 a 100')"), await p.js("erroreImp.textContent"))
        foto("10-impostazioni")
        await p.js("F.elements.cpu.value=77;F.querySelector('.pieno').click();$('bTema').click()")
        await asyncio.sleep(.6)
        foto("11-chiaro")
        ok("nessun errore JavaScript", await p.js("errori.length===0"), await p.js("errori.join()"))

        sh("locksettings set-pin 1234")
        sh(f"am force-stop {APP}")
        apri_app()
        await p.collega()
        await asyncio.sleep(4)
        ok("con il PIN: app bloccata", await p.js("!sbloccato && !$('copertina').hidden"))
        ok("bloccata: nessun collegamento", agenti() == "0" and await p.js("[...pc.values()].every(s=>!s.testo)"))
        foto("12-richiesta-pin")
        await p.js("Android.manda(JSON.stringify({azione:'salva',dati:{blocco:false}}))")
        sh("input keyevent 4; sleep 1; input keyevent 4")  # il primo chiude solo la tastiera
        ok("sblocco annullato: resta chiusa", await p.fino("!$('copSblocca').hidden && !sbloccato", 8))
        await asyncio.sleep(.6)
        foto("13-bloccata")
        await p.js("$('copSblocca').click()")
        await asyncio.sleep(2)
        sh("input text 1234; input keyevent 66")
        ok("PIN giusto: si apre", await p.fino("sbloccato && $('copertina').hidden", 10))
        ok("impostazioni conservate", await p.js("imp.cpu===77 && imp.tema==='chiaro' && imp.blocco && pc.size===1"), await p.js("JSON.stringify(imp)"))
        errori = sh(f"logcat -d -s AndroidRuntime:E | grep -A3 {APP}")
        ok("nessun arresto dell'app", not errori, errori)
    finally:
        ferma(s)
        sh("locksettings clear --old 1234")
        open(os.path.join(P, "chiavi"), "w").close()
    print(f"{sum(esiti)}/{len(esiti)}")
    sys.exit(0 if all(esiti) else 1)


if __name__ == "__main__":
    asyncio.run(main())
