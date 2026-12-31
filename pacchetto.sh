#!/bin/sh
# Crea il .deb e lo zip in pacchetti/. Solo i file del programma: niente impostazioni personali.
set -e
cd "$(dirname "$0")"
V=$(cat VERSIONE); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
umask 022; mkdir -p pacchetti
P="cruscotto.py grafica.py raccolta.py avvia.sh README.md VERSIONE icona.svg"
D=$T/deb; A=$D/usr/share/cruscotto-pc
mkdir -p "$A" "$D/DEBIAN" "$D/usr/bin" "$D/usr/share/applications" "$D/usr/share/icons/hicolor/scalable/apps"
cp $P "$A"; cp -r ui "$A"; cp icona.svg "$D/usr/share/icons/hicolor/scalable/apps/cruscotto-pc.svg"
printf '#!/bin/sh\nexec /usr/share/cruscotto-pc/avvia.sh\n' > "$D/usr/bin/cruscotto-pc"
cat > "$D/usr/share/applications/it.locale.CruscottoPC.desktop" <<F
[Desktop Entry]
Type=Application
Name=Cruscotto PC
Comment=Stato di questo e di altri PC, con avvisi
Exec=cruscotto-pc
Icon=cruscotto-pc
Categories=System;Monitor;
F
cat > "$D/DEBIAN/control" <<F
Package: cruscotto-pc
Version: $V
Architecture: all
Maintainer: Cruscotto PC <cruscotto-pc@localhost>
Depends: python3 (>= 3.8), python3-gi, gir1.2-webkit-6.0 | gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0
Recommends: openssh-client, zenity, gir1.2-webkit-6.0, gir1.2-webkit2-4.1
Section: utils
Priority: optional
Description: Cruscotto dello stato del PC, anche di altri PC via SSH
 Mappa dei processi, CPU, memoria, dischi, rete, temperatura e avvisi sulle anomalie.
F
find "$D" -type d -exec chmod 755 {} +; find "$D" -type f -exec chmod 644 {} +
chmod 755 "$D/usr/bin/cruscotto-pc" "$A/avvia.sh"
dpkg-deb --root-owner-group --build "$D" "pacchetti/cruscotto-pc_${V}_all.deb" >/dev/null
Z=$T/cruscotto-pc-$V; mkdir "$Z"; cp $P "$Z"; cp -r ui "$Z"; chmod 755 "$Z/avvia.sh"
rm -f "pacchetti/cruscotto-pc-$V.zip"; (cd "$T" && zip -qr - "cruscotto-pc-$V") > "pacchetti/cruscotto-pc-$V.zip"
ls -l pacchetti
