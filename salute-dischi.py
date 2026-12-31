#!/usr/bin/python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
"""Legge la salute dei dischi (SMART) con smartctl e la scrive dove il cruscotto può leggerla.
Gira da amministratore ogni 30 minuti (cruscotto-pc-dischi.timer): legge e basta, non modifica i dischi."""
import json
import os
import re
import subprocess
import time

USCITA = "/run/cruscotto-pc/dischi.json"


def riassumi(d):
    """Dal JSON di smartctl solo ciò che serve. Vuoto se il disco non offre dati."""
    esito = {}
    if isinstance(d.get("smart_status", {}).get("passed"), bool):
        esito["sano"] = d["smart_status"]["passed"]
    nvme = d.get("nvme_smart_health_information_log")
    if nvme:
        esito["usura"], esito["errori"] = nvme.get("percentage_used"), nvme.get("media_errors")
        if nvme.get("critical_warning"):
            esito["sano"] = False
    tabella = {a["id"]: a["raw"]["value"] for a in d.get("ata_smart_attributes", {}).get("table", [])}
    if tabella:  # settori riallocati, in attesa e illeggibili
        esito["errori"] = sum(tabella.get(i, 0) for i in (5, 197, 198))
    ore = d.get("power_on_time", {}).get("hours")
    if ore is not None:
        esito["ore"] = ore
    return {k: v for k, v in esito.items() if v is not None}


def main():
    dischi = {}
    for nome in sorted(os.listdir("/sys/block")):
        if not re.match(r"(sd[a-z]+|hd[a-z]|nvme\d+n\d+)$", nome):
            continue
        try:  # -n standby: non sveglia i dischi a riposo
            p = subprocess.run(["smartctl", "-j", "-n", "standby", "-i", "-H", "-A", "/dev/" + nome], timeout=60,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            dischi[nome] = riassumi(json.loads(p.stdout.decode(errors="replace")))
        except FileNotFoundError:
            return  # senza smartmontools il cruscotto scrive «n.d.»
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            continue
    with open(USCITA + ".tmp", "w") as f:
        json.dump({"ora": time.time(), "dischi": dischi}, f)
    os.chmod(USCITA + ".tmp", 0o644)
    os.replace(USCITA + ".tmp", USCITA)


if __name__ == "__main__":
    main()
