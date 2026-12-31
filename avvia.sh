#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! /usr/bin/python3 -c 'import grafica' 2>/dev/null; then
  echo "Mancano dei componenti. Servono Python 3, PyGObject e WebKitGTK, con GTK 4 oppure GTK 3:"
  echo "  Mint/Ubuntu/Debian: sudo apt install python3-gi gir1.2-webkit-6.0      (sistemi vecchi: gir1.2-webkit2-4.0)"
  echo "  Fedora:             sudo dnf install python3-gobject webkitgtk6.0      (oppure webkit2gtk4.1)"
  echo "  Arch:               sudo pacman -S python-gobject webkitgtk-6.0        (oppure webkit2gtk-4.1)"
  exit 1
fi
exec /usr/bin/python3 -W ignore cruscotto.py
