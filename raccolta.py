# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Raccolta dei dati di un PC Linux: sola lettura, nessun privilegio, solo libreria standard.

Lo stesso file viene inviato via SSH ai PC remoti e lì eseguito in memoria (vedi agente()):
per questo non deve dipendere da altri file né da pacchetti da installare, e deve
funzionare anche con Python 3.5 (Raspbian 9): niente f-string."""
import glob
import ipaddress
import json
import os
import pwd
import re
import socket
import subprocess
import sys
import threading
import time

# L'ordine conta: vince il primo gruppo che corrisponde.
GRUPPI = [
    ("browser", r"chrome|chromium|firefox|brave|opera|webkit|vivaldi|msedge"),
    ("ufficio", r"soffice|libreoffice|oosplash|evince|atril|thunderbird|xreader|okular|pluma|xed|gedit"),
    ("sviluppo", r"^(code|codium|claude|git|php|python|node|java|gcc|cargo|rustc|bash|zsh|sh|fish|vim|nano|ollama|qemu|virtualbox|vbox|docker|containerd|mysqld|mariadbd|sqlite|apache2|nginx)"),
    ("desktop", r"mate|marco|caja|xorg|xwayland|lightdm|gnome|gvfs|dconf|at-spi|pulseaudio|pipewire|wireplumber|dbus|ibus|cinnamon|compiz|picom|applet|indicator|notif|polkit|tracker"),
    ("rete", r"networkmanager|wpa_supplicant|tailscale|avahi|resolved|sshd|cups|bluetooth|modemmanager|dhclient|openvpn|dnsmasq|smbd|nmbd"),
    ("sistema", r"^(systemd|init|snapd|udisks|upowerd|cron|atd|rsyslog|accounts-daemon|irqbalance|thermald|acpid|colord|rtkit|udev|fwupd|packagekit|unattended|\(sd-pam\))"),
]
GRUPPI = [(nome, re.compile(modello, re.I)) for nome, modello in GRUPPI]
FS_REALI = {"ext2", "ext3", "ext4", "btrfs", "xfs", "f2fs", "zfs", "ntfs", "ntfs3", "fuseblk", "exfat", "vfat"}

SALUTE = "/run/cruscotto-pc/dischi.json"  # lo scrive salute-dischi.py, che gira con i permessi di amministratore

PAGINA, TIC = os.sysconf("SC_PAGE_SIZE"), os.sysconf("SC_CLK_TCK")


def gruppo(nome, nucleo):
    if nucleo:
        return "nucleo"
    for chiave, modello in GRUPPI:
        if modello.search(nome):
            return chiave
    return "altro"


def _leggi(percorso):
    try:
        with open(percorso, errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


def _leggi_numero(percorso):
    try:
        return int(_leggi(percorso))
    except (TypeError, ValueError):
        return None


def _esegui(*comando, **opz):
    """Testo scritto dal comando, o None se manca, fallisce o non finisce in tempo."""
    try:
        p = subprocess.run(comando, timeout=opz.get("attesa", 10), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, env=dict(os.environ, LC_ALL="C"))
        return p.stdout.decode(errors="replace") if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _indirizzo(testo):
    """L'indirizzo scritto da ss, senza parentesi, scheda di rete e prefisso IPv4 dentro IPv6."""
    testo = testo.strip("[]").split("%")[0].strip("[]")
    return testo[7:] if testo.startswith("::ffff:") else testo


def _di_internet(ip):
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


def _programma(testo):
    """(nome, pid) da users:(("nome",pid=1,fd=2)); vuoto per i processi di altri utenti."""
    m = re.search(r'\(\("(.*?)",pid=(\d+)', testo)
    return (m.group(1), int(m.group(2))) if m else ("", None)


def leggi_porte(testo):
    """Porte in ascolto da «ss -lntup». Esposta = raggiungibile da altri computer, firewall permettendo."""
    porte = {}
    for riga in testo.splitlines():
        m = re.match(r"(tcp|udp)\s+\S+\s+\d+\s+\d+\s+(\S+):(\d+)\s+\S+\s*(.*)", riga)
        if not m:
            continue
        ip, porta = _indirizzo(m.group(2)), int(m.group(3))
        p = porte.setdefault((m.group(1), porta), {"proto": m.group(1), "porta": porta, "prog": "", "esposta": False})
        p["prog"] = p["prog"] or _programma(m.group(4))[0]
        p["esposta"] = p["esposta"] or not (ip.startswith("127.") or ip == "::1")
    for p in porte.values():
        if not p["prog"]:
            try:
                p["servizio"] = socket.getservbyport(p["porta"], p["proto"])
            except OSError:
                pass
    return sorted(porte.values(), key=lambda p: (not p["esposta"], p["proto"], p["porta"]))


def leggi_collegamenti(testo):
    """Collegamenti aperti da «ss -tuinp state established»: programma, indirizzi e byte passati finora."""
    esito = []
    for riga in testo.splitlines():
        m = re.match(r"(?:(?:tcp|udp)\s+)?(?:ESTAB\s+)?\d+\s+\d+\s+(\S+):(\d+)\s+(\S+):(\d+)\s*(.*)", riga)
        if m:
            nome, pid = _programma(m.group(5))
            esito.append({"chiave": m.group(1, 2, 3, 4), "ip": _indirizzo(m.group(3)), "porta": int(m.group(4)),
                          "qui": int(m.group(2)), "prog": nome, "pid": pid, "su": 0, "giu": 0})
        elif esito and riga[:1].isspace():
            v = dict(re.findall(r"(bytes_sent|bytes_acked|bytes_received):(\d+)", riga))
            esito[-1]["su"] = int(v.get("bytes_sent", v.get("bytes_acked", 0)))
            esito[-1]["giu"] = int(v.get("bytes_received", 0))
    return esito


class Raccolta:
    def __init__(self, processi=True):
        self.con_processi = processi
        self.guasti, self.ora_guasti = None, 0
        self.nato, self.lavori, self.esiti, self.ricordi = time.monotonic(), {}, {}, {}
        self.byte_prima, self.ora_rete, self.rete_pid = {}, 0, {}
        self.io_prima, self.senza_io = {}, set()
        self.prima, self.tempi = None, self._tempi_cpu()
        self.nuclei = len(self.tempi) or 1
        self.tic, self.noti, self.ora_proc = {}, {}, 0
        if processi:
            self._processi()

    @staticmethod
    def _tempi_cpu():
        """Per ogni CPU logica: (tempo totale, tempo a riposo)."""
        esito = []
        for riga in (_leggi("/proc/stat") or "").splitlines():
            if re.match(r"cpu\d", riga):
                v = [int(x) for x in riga.split()[1:9]]
                esito.append((sum(v), v[3] + v[4]))
        return esito

    def _cpu(self):
        prima, self.tempi = self.tempi, self._tempi_cpu()
        esito = []
        for (t1, r1), (t0, r0) in zip(self.tempi, prima):
            dt = t1 - t0
            esito.append(round(max(0, min(100, 100 * (1 - (r1 - r0) / dt))), 1) if dt > 0 else 0)
        return esito or [0]

    @staticmethod
    def _mhz():
        v = [_leggi_numero(f) for f in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")]
        v = [x for x in v if x]
        return sum(v) / len(v) / 1000 if v else None

    @staticmethod
    def _memoria():
        m = {}
        for riga in (_leggi("/proc/meminfo") or "").splitlines():
            k, v = riga.split(":")
            m[k] = int(v.split()[0]) * 1024
        tot = m.get("MemTotal", 1)
        usata = tot - m.get("MemAvailable", m.get("MemFree", 0))
        return {"perc": round(usata / tot * 100, 1), "usata": usata, "totale": tot,
                "swap": m.get("SwapTotal", 0) - m.get("SwapFree", 0), "swapTotale": m.get("SwapTotal", 0)}

    @staticmethod
    def _rete():
        """Solo schede fisiche: contando anche le VPN il traffico risulterebbe doppio."""
        giu = su = 0
        for d in glob.glob("/sys/class/net/*/device"):
            base = os.path.dirname(d) + "/statistics/"
            giu += _leggi_numero(base + "rx_bytes") or 0
            su += _leggi_numero(base + "tx_bytes") or 0
        return giu, su

    @staticmethod
    def _disco_io():
        letti = scritti = 0
        for riga in (_leggi("/proc/diskstats") or "").splitlines():
            v = riga.split()
            if os.path.exists("/sys/block/" + v[2]) and not re.match(r"loop|ram|zram|dm-|md|sr", v[2]):
                letti += int(v[5]) * 512
                scritti += int(v[9]) * 512
        return letti, scritti

    def _velocita(self):
        ora = (time.monotonic(),) + self._rete() + self._disco_io()
        prima, self.prima = self.prima, ora
        if not prima:
            return [0, 0, 0, 0]
        dt = max(ora[0] - prima[0], 0.001)
        return [max(0, (a - b) / dt) for a, b in zip(ora[1:], prima[1:])]

    @staticmethod
    def _temperatura():
        """Preferisce il sensore del processore, poi il primo disponibile."""
        voci = []
        for f in sorted(glob.glob("/sys/class/hwmon/hwmon*/temp*_input")):
            g = _leggi_numero(f)
            if g is None:
                continue
            chip = _leggi(os.path.dirname(f) + "/name") or ""
            critica = _leggi_numero(f.replace("_input", "_crit"))
            voci.append({"chip": chip, "nome": _leggi(f.replace("_input", "_label")) or chip,
                         "gradi": g / 1000, "critica": critica / 1000 if critica else None})
        if not voci:
            g = _leggi_numero("/sys/class/thermal/thermal_zone0/temp")
            return {"chip": "", "nome": "sistema", "gradi": g / 1000, "critica": None} if g else None
        for v in voci:
            if v["nome"].startswith(("Package", "Tctl", "Tdie")):
                return v
        return next((v for v in voci if v["chip"] in ("coretemp", "k10temp", "cpu_thermal")), voci[0])

    @staticmethod
    def _dischi():
        dischi, visti = [], set()
        for riga in (_leggi("/proc/mounts") or "").splitlines():
            origine, punto, tipo = riga.split()[:3]
            if tipo not in FS_REALI or origine in visti or origine.startswith("/dev/loop"):
                continue
            visti.add(origine)
            punto = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), punto)
            try:
                s = os.statvfs(punto)
            except OSError:
                continue
            usato, libero = (s.f_blocks - s.f_bfree) * s.f_frsize, s.f_bavail * s.f_frsize
            if s.f_blocks:
                dischi.append({"punto": punto, "tipo": tipo, "totale": s.f_blocks * s.f_frsize, "usato": usato,
                               "libero": libero, "perc": round(usato / max(1, usato + libero) * 100, 1)})
        return dischi

    def _ogni(self, nome, secondi, funzione):
        """Ciò che cambia lentamente si rilegge solo ogni tanto."""
        ora = time.monotonic()
        if nome not in self.ricordi or ora - self.ricordi[nome][0] >= secondi:
            self.ricordi[nome] = (ora, funzione())
        return self.ricordi[nome][1]

    def _sottofondo(self, nome, secondi, funzione, dopo=0):
        """Come _ogni, ma senza far aspettare la lettura: intanto vale l'ultimo esito. dopo = secondi dall'avvio."""
        ora = time.monotonic()
        if ora - self.nato >= dopo and (nome not in self.lavori or ora - self.lavori[nome] >= secondi):
            self.lavori[nome] = float("inf")  # in corso

            def lavora():
                try:
                    self.esiti[nome] = funzione()
                except Exception:  # un dato in meno, non un cruscotto fermo
                    self.esiti[nome] = None
                self.lavori[nome] = time.monotonic()
            threading.Thread(target=lavora, daemon=True).start()
        return self.esiti.get(nome, {"attesa": True})

    @staticmethod
    def _pressione():
        """Percentuale di tempo, negli ultimi 10 secondi, in cui qualcosa aspettava. None se il kernel non lo misura."""
        esito = {}
        for nome in ("cpu", "memory", "io"):
            m = re.search(r"some avg10=([\d.]+)", _leggi("/proc/pressure/" + nome) or "")
            if m:
                esito[nome] = float(m.group(1))
        return esito or None

    @staticmethod
    def _salute():
        """Salute dei dischi. I dati SMART ci sono solo dove è installato il pacchetto cruscotto-pc."""
        try:
            with open(SALUTE) as f:
                smart = json.load(f)
            if time.time() - smart["ora"] > 3 * 3600:
                smart = None
        except (OSError, ValueError, KeyError, TypeError):
            smart = None
        dischi = []
        for d in sorted(os.listdir("/sys/block") if os.path.isdir("/sys/block") else []):
            if not re.match(r"(sd[a-z]+|hd[a-z]|vd[a-z]+|nvme\d+n\d+|mmcblk\d+)$", d):
                continue
            base = "/sys/block/" + d + "/device/"
            voce = {"nome": d, "modello": _leggi(base + "model") or _leggi(base + "name") or "",
                    "scheda": _leggi(base + "type") == "SD"}
            voce.update((smart or {}).get("dischi", {}).get(d, {}))
            dischi.append(voce)
        errori = [_leggi_numero(f) for f in glob.glob("/sys/fs/ext4/*/errors_count")]
        errori = [e for e in errori if e is not None]
        return {"dischi": dischi, "errori": sum(errori) if errori else None, "smart": smart is not None}

    @staticmethod
    def _aggiornamenti():
        """Simula l'aggiornamento: non scarica e non installa nulla. None dove non c'è apt."""
        testo = _esegui("nice", "-n", "19", "apt-get", "-s", "-o", "Debug::NoLocking=true", "upgrade", attesa=120)
        if testo is None:
            return None
        righe = [r for r in testo.splitlines() if r.startswith("Inst ")]
        date = []
        for f in glob.glob("/var/lib/apt/lists/*_*Release") + ["/var/lib/apt/periodic/update-success-stamp"]:
            try:
                date.append(os.stat(f).st_mtime)
            except OSError:
                pass
        return {"totale": len(righe), "sicurezza": sum(bool(re.search("security", r, re.I)) for r in righe),
                "elenco": max(date) if date else None}

    @staticmethod
    def _container():
        """Container Docker e Podman visibili a questo utente. None se non ce ne sono o non si possono leggere."""
        elenco, letto = [], False
        for prog in ("docker", "podman"):
            if prog == "podman" and not os.path.isdir(os.path.expanduser("~/.local/share/containers")):
                continue  # mai usato: interrogarlo creerebbe le sue cartelle
            testo = _esegui(prog, "ps", "-a", "--format", "{{.Names}}|{{.Status}}", attesa=20)
            if testo is None:
                continue
            letto = True
            for riga in testo.splitlines():
                nome, _, stato = riga.partition("|")
                elenco.append({"nome": nome[:60], "stato": stato[:80], "attivo": stato.startswith("Up"),
                               "male": "unhealthy" in stato or "Restarting" in stato or
                               # finito male da poco: quelli fermi da giorni sono lì di proposito
                               bool(re.match(r"Exited \((?!0\)|130\)|137\)|143\)).*(second|minute|hour)", stato))})
        return elenco if letto else None

    @staticmethod
    def _batteria():
        for b in glob.glob("/sys/class/power_supply/BAT*"):
            carica = _leggi_numero(b + "/capacity")
            if carica is not None:
                piena, nuova = [next((n for n in (_leggi_numero(b + "/" + t + s) for t in ("energy", "charge")) if n), None)
                                for s in ("_full", "_full_design")]
                return {"perc": carica, "salute": round(min(100, piena / nuova * 100)) if piena and nuova else None,
                        "cicli": _leggi_numero(b + "/cycle_count") or None}
        return None

    def _sicurezza(self):
        """Porte aperte, chi è collegato, collegamenti verso Internet. Nomi e persone solo se i processi sono attivi."""
        con = self.con_processi
        porte = _esegui("ss", "-lntup" if con else "-lntu")
        esito = {"porte": leggi_porte(porte) if porte is not None else None, "sessioni": None, "esterne": None}
        if not con:
            return esito
        esito["sessioni"] = []
        for riga in (_esegui("who") or "").splitlines():
            m = re.match(r"(\S+)\s+(\S+)\s+(.*?)(?:\s+\((.*)\))?$", riga)
            if m:
                esito["sessioni"].append({"utente": m.group(1), "dove": m.group(2), "da": m.group(4) or ""})
        testo = _esegui("ss", "-tuinp", "state", "established")
        if testo is None:
            return esito
        aperti, ora, gruppi, per_pid, byte = leggi_collegamenti(testo), time.monotonic(), {}, {}, {}
        ascolto = {p["porta"] for p in esito["porte"] or [] if p["proto"] == "tcp"}
        dt = ora - self.ora_rete if self.ora_rete else 0
        for c in aperti:
            byte[c["chiave"]] = (c["giu"], c["su"])
            if c["pid"] and dt:
                g0, s0 = self.byte_prima.get(c["chiave"], (0, 0))  # se è nuovo conta per intero
                v = per_pid.setdefault(c["pid"], [0, 0])
                v[0] += max(0, c["giu"] - g0) / dt
                v[1] += max(0, c["su"] - s0) / dt
            if _di_internet(c["ip"]):
                entra = c["qui"] in ascolto
                k = (c["prog"], c["ip"], c["qui"] if entra else c["porta"], entra)
                gruppi[k] = gruppi.get(k, 0) + 1
        self.byte_prima, self.ora_rete, self.rete_pid = byte, ora, per_pid
        esito["esterne"] = [{"prog": k[0], "ip": k[1], "porta": k[2], "entra": k[3], "n": n}
                            for k, n in sorted(gruppi.items(), key=lambda x: (not x[0][3], -x[1], x[0]))][:60]
        return esito

    def _io(self, pid, chiave, dt):
        """Byte al secondo letti e scritti sul disco. Il kernel li mostra solo per i propri processi."""
        if chiave in self.senza_io:
            return None
        try:
            with open("/proc/%s/io" % pid) as f:
                v = dict(r.split(": ") for r in f.read().splitlines())
            ora = (int(v["read_bytes"]), int(v["write_bytes"]))
        except (OSError, ValueError, KeyError):
            self.senza_io.add(chiave)
            return None
        prima = self.io_prima.get(chiave, ora)
        self.io_prima[chiave] = ora
        return [max(0, a - b) / dt for a, b in zip(ora, prima)]

    def _processi(self):
        """Legge /proc/<pid>/stat direttamente: costa molto meno di psutil su centinaia di processi."""
        elenco, tic, ora = [], {}, time.monotonic()
        dt = max(ora - self.ora_proc, 0.001)
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open("/proc/%s/stat" % pid, errors="replace") as f:
                    testo = f.read()
            except OSError:
                continue  # finito nel frattempo
            fine = testo.rindex(")")
            v = testo[fine + 2:].split()
            padre, usati, nato = int(v[1]), int(v[11]) + int(v[12]), int(v[19])
            chiave = (pid, nato, testo[testo.index("(") + 1:fine])
            tic[chiave] = usati
            nucleo = pid == "2" or padre == 2
            if chiave not in self.noti:
                nome = chiave[2] if nucleo else self._nome(pid, chiave[2])
                self.noti[chiave] = (nome, gruppo(nome, nucleo))
            nome, gr = self.noti[chiave]
            prima = self.tic.get(chiave, usati)
            voce = {"pid": int(pid), "padre": padre, "nome": nome, "gruppo": gr, "nato": nato, "ram": int(v[21]) * PAGINA,
                    "cpu": round((usati - prima) / TIC / dt / self.nuclei * 100, 1)}
            io = None if nucleo else self._io(pid, chiave, dt)
            if io and sum(io) >= 1:
                voce["disco"] = [round(x) for x in io]
            rete = self.rete_pid.get(voce["pid"])
            if rete and sum(rete) >= 1:
                voce["rete"] = [round(x) for x in rete]
            elenco.append(voce)
        self.tic, self.ora_proc = tic, ora
        self.noti = {k: n for k, n in self.noti.items() if k in tic}
        self.io_prima = {k: n for k, n in self.io_prima.items() if k in tic}
        self.senza_io &= set(tic)
        return elenco

    @staticmethod
    def _nome(pid, corto):
        """Il kernel tronca i nomi a 15 caratteri: si completano dalla riga di comando."""
        if len(corto) >= 15:
            try:
                with open("/proc/%s/cmdline" % pid, errors="replace") as f:
                    lungo = os.path.basename(f.read().split("\0")[0])
                if lungo.startswith(corto):
                    return lungo
            except OSError:
                pass
        return corto

    @staticmethod
    def _connessioni():
        """Connessioni TCP stabilite (stato 01): serve solo il numero."""
        n = 0
        for f in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                with open(f) as righe:
                    next(righe)
                    n += sum(r.split(None, 4)[3] == "01" for r in righe)
            except (OSError, StopIteration):
                pass
        return n

    def _servizi_guasti(self):
        """Servizi di sistema in errore, ricontrollati una volta al minuto. None se non c'è systemd."""
        if not self.ora_guasti or time.monotonic() - self.ora_guasti > 60:
            self.ora_guasti = time.monotonic()
            try:
                testo = subprocess.run(["systemctl", "--failed", "--plain", "--no-legend", "--no-pager"], timeout=5,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
                self.guasti = [r.split()[0] for r in testo.decode(errors="replace").splitlines() if r.strip()]
            except (OSError, subprocess.SubprocessError):
                self.guasti = None
        return self.guasti

    @staticmethod
    def _sola_lettura():
        """Il kernel rimette il disco di sistema in sola lettura quando trova errori gravi."""
        for riga in (_leggi("/proc/mounts") or "").splitlines():
            v = riga.split()
            if v[1] == "/" and v[2] in FS_REALI:
                return "ro" in v[3].split(",")
        return False

    def leggi(self):
        giu, su, letti, scritti = self._velocita()
        nuclei = self._cpu()
        gpu = None
        for f in sorted(glob.glob("/sys/class/drm/card*/gt_act_freq_mhz")):
            gpu = {"mhz": _leggi_numero(f)}
            break
        # Gli aggiornamenti partono dopo 20 secondi: i controlli brevi dell'app Android non li fanno mai.
        aggiornamenti = self._sottofondo("aggiornamenti", 6 * 3600, self._aggiornamenti, 20)
        if aggiornamenti and "totale" in aggiornamenti:
            aggiornamenti = dict(aggiornamenti, riavvio=os.path.exists("/var/run/reboot-required"))
        sicurezza = self._sottofondo("sicurezza", 5, self._sicurezza)
        elenco = self._processi() if self.con_processi else None
        return {
            "ora": time.time(), "avvio": _accensione(), "carico": os.getloadavg()[0],
            "cpu": {"perc": round(sum(nuclei) / len(nuclei), 1), "nuclei": nuclei, "mhz": self._mhz()},
            "ram": self._memoria(),
            "rete": {"giu": giu, "su": su, "connessioni": self._connessioni()},
            "disco": {"letti": letti, "scritti": scritti}, "dischi": self._ogni("dischi", 10, self._dischi),
            "temp": self._temperatura(), "gpu": gpu, "batteria": self._ogni("batteria", 30, self._batteria), "processi": elenco,
            "guasti": self._servizi_guasti(), "solaLettura": self._ogni("solaLettura", 10, self._sola_lettura),
            "pressione": self._pressione(), "salute": self._ogni("salute", 60, self._salute), "sicurezza": sicurezza,
            "aggiornamenti": aggiornamenti, "container": self._sottofondo("container", 30, self._container),
            "nProcessi": len(elenco) if elenco is not None else sum(map(str.isdigit, os.listdir("/proc"))),
        }


def _accensione():
    m = re.search(r"^btime (\d+)", _leggi("/proc/stat") or "", re.M)
    return int(m.group(1)) if m else time.time()


def dettaglio(pid):
    """Dati di un solo processo, letti quando lo si seleziona."""
    try:
        with open("/proc/%d/stat" % pid, errors="replace") as f:
            v = f.read().rpartition(")")[2].split()
        uid = os.stat("/proc/%d" % pid).st_uid
        comando = (_leggi("/proc/%d/cmdline" % pid) or "").replace("\0", " ").strip()
    except OSError:
        return {"pid": pid, "finito": True}
    try:
        utente = pwd.getpwuid(uid).pw_name
    except KeyError:
        utente = str(uid)
    return {"pid": pid, "utente": utente, "thread": int(v[17]),
            "nato": _accensione() + int(v[19]) / TIC, "comando": comando[:400]}


def agente():
    """Eseguito sul PC remoto. Riceve comandi JSON, una riga ciascuno, e scrive letture JSON.
    Quando il collegamento cade lo standard input si chiude e il programma finisce da solo."""
    stato = json.loads(sys.stdin.buffer.readline().decode())
    sveglia, blocco = threading.Event(), threading.Lock()

    def scrivi(dati):
        with blocco:
            sys.stdout.write(json.dumps(dati) + "\n")
            sys.stdout.flush()

    def ascolta():
        for riga in iter(sys.stdin.buffer.readline, b""):
            c = json.loads(riga.decode())
            if "dettaglio" in c:
                if stato["processi"]:
                    scrivi({"dettaglio": dettaglio(int(c["dettaglio"]))})
            else:
                stato.update({k: c[k] for k in ("intervallo", "pausa") if k in c})
                sveglia.set()
        os._exit(0)

    threading.Thread(target=ascolta, daemon=True).start()
    r = Raccolta(stato["processi"])
    time.sleep(0.6)  # non interrompibile: serve un intervallo vero per misurare la CPU
    costo = 0
    while True:
        sveglia.clear()
        attesa = max(1, stato["intervallo"])
        if not stato.get("pausa"):
            inizio = time.process_time()
            d = r.leggi()
            # Sui PC lenti si rallenta da soli: la lettura non deve occupare più di un decimo di una CPU.
            attesa = d["ogni"] = min(30, max(attesa, round(costo * 10)))
            scrivi({"dati": d})
            costo = time.process_time() - inizio
        sveglia.wait(attesa)
