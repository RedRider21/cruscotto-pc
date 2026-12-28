#!/bin/sh
cd "$(dirname "$0")" || exit 1
if ! /usr/bin/python3 -c 'import gi
gi.require_version("Gtk", "3.0")
try: gi.require_version("WebKit2", "4.1")
except ValueError: gi.require_version("WebKit2", "4.0")' 2>/dev/null; then
  echo "Mancano dei componenti. Installa Python 3, PyGObject, GTK 3 e WebKit2GTK:"
  echo "  Mint/Ubuntu/Debian: sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1   (o 4.0)"
  echo "  Fedora:             sudo dnf install python3-gobject gtk3 webkit2gtk4.1"
  echo "  Arch:               sudo pacman -S python-gobject gtk3 webkit2gtk-4.1"
  exit 1
fi
exec /usr/bin/python3 -W ignore cruscotto.py
