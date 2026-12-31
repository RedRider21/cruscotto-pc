"""Raccolta dei dati di un PC Linux: sola lettura, nessun privilegio, solo libreria standard.

Lo stesso file viene inviato via SSH ai PC remoti e lì eseguito in memoria (vedi agente()):
per questo non deve dipendere da altri file né da pacchetti da installare, e deve
funzionare anche con Python 3.5 (Raspbian 9): niente f-string."""
import glob
import json
import os
import pwd
import re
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


class Raccolta:
    def __init__(self, processi=True):
        self.con_processi = processi
        self.guasti, self.ora_guasti = None, 0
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
            elenco.append({"pid": int(pid), "padre": padre, "nome": nome, "gruppo": gr,
                           "nato": nato, "ram": int(v[21]) * PAGINA,
                           "cpu": round((usati - prima) / TIC / dt / self.nuclei * 100, 1)})
        self.tic, self.ora_proc = tic, ora
        self.noti = {k: n for k, n in self.noti.items() if k in tic}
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
        batteria = None
        for b in glob.glob("/sys/class/power_supply/BAT*"):
            if _leggi_numero(b + "/capacity") is not None:
                batteria = {"perc": _leggi_numero(b + "/capacity")}
                break
        elenco = self._processi() if self.con_processi else None
        return {
            "ora": time.time(), "avvio": _accensione(), "carico": os.getloadavg()[0],
            "cpu": {"perc": round(sum(nuclei) / len(nuclei), 1), "nuclei": nuclei, "mhz": self._mhz()},
            "ram": self._memoria(),
            "rete": {"giu": giu, "su": su, "connessioni": self._connessioni()},
            "disco": {"letti": letti, "scritti": scritti}, "dischi": self._dischi(),
            "temp": self._temperatura(), "gpu": gpu, "batteria": batteria, "processi": elenco,
            "guasti": self._servizi_guasti(), "solaLettura": self._sola_lettura(),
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
    while True:
        sveglia.clear()
        if not stato.get("pausa"):
            scrivi({"dati": r.leggi()})
        sveglia.wait(max(1, stato["intervallo"]))
