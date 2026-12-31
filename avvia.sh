#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
cd "$(dirname "$(readlink -f "$0")")" || exit 1
# Carica davvero le librerie, con la grafica scelta nelle Impostazioni: controllare solo che ci siano non basta.
ERRORE=$(/usr/bin/python3 -W ignore -c 'import grafica' 2>&1) || {
  TESTO="Cruscotto PC non può partire: manca un componente.
Servono Python 3, PyGObject e WebKitGTK, con GTK 4 oppure GTK 3.

Mint, Ubuntu, Debian:
sudo apt install python3-gi gir1.2-webkit-6.0
(sistemi vecchi: gir1.2-webkit2-4.1 oppure gir1.2-webkit2-4.0)

Fedora: sudo dnf install python3-gobject webkitgtk6.0
(oppure webkit2gtk4.1)

Arch: sudo pacman -S python-gobject webkitgtk-6.0
(oppure webkit2gtk-4.1)

Motivo: $(printf '%s\n' "$ERRORE" | tail -n 1)"
  printf '%s\n' "$TESTO" >&2
  # Dal menu il terminale non si vede: il messaggio va mostrato in una finestra.
  if [ ! -t 2 ] && [ -n "$DISPLAY$WAYLAND_DISPLAY" ]; then
    if command -v zenity >/dev/null; then zenity --error --no-markup --width=520 --title="Cruscotto PC" --text="$TESTO"
    elif command -v notify-send >/dev/null; then notify-send "Cruscotto PC" "$TESTO"; fi
  fi
  exit 1
}
exec /usr/bin/python3 -W ignore cruscotto.py
