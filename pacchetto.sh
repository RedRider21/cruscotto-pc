#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
# Crea il .deb e lo zip in pacchetti/. Solo i file del programma: niente impostazioni personali.
set -e
cd "$(dirname "$0")"
V=$(cat VERSIONE); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
umask 022; mkdir -p pacchetti
P="cruscotto.py grafica.py raccolta.py storico.py salute-dischi.py avvia.sh README.md LICENSE VERSIONE icona.svg"
D=$T/deb; A=$D/usr/share/cruscotto-pc
mkdir -p "$A" "$D/DEBIAN" "$D/lib/systemd/system" "$D/usr/bin" "$D/usr/share/applications" "$D/usr/share/icons/hicolor/scalable/apps"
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
# Salute dei dischi: servono i permessi di amministratore, quindi la legge un servizio a parte, isolato e in sola lettura.
cat > "$D/lib/systemd/system/cruscotto-pc-dischi.service" <<F
[Unit]
Description=Cruscotto PC: lettura della salute dei dischi
ConditionPathExists=/usr/sbin/smartctl
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I /usr/share/cruscotto-pc/salute-dischi.py
RuntimeDirectory=cruscotto-pc
RuntimeDirectoryPreserve=yes
Nice=19
ProtectSystem=strict
ProtectHome=yes
PrivateNetwork=yes
PrivateTmp=yes
NoNewPrivileges=yes
ProtectKernelModules=yes
ProtectKernelTunables=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX
CapabilityBoundingSet=CAP_SYS_ADMIN CAP_SYS_RAWIO CAP_DAC_READ_SEARCH
F
cat > "$D/lib/systemd/system/cruscotto-pc-dischi.timer" <<F
[Unit]
Description=Cruscotto PC: salute dei dischi ogni 30 minuti
[Timer]
OnActiveSec=5
OnBootSec=2min
OnUnitActiveSec=30min
[Install]
WantedBy=timers.target
F
cat > "$D/DEBIAN/postinst" <<'F'
#!/bin/sh
set -e
if [ "$1" = configure ] && [ -d /run/systemd/system ]; then
  systemctl daemon-reload || true
  systemctl enable cruscotto-pc-dischi.timer >/dev/null 2>&1 || true
  systemctl restart cruscotto-pc-dischi.timer || true
fi
F
cat > "$D/DEBIAN/prerm" <<'F'
#!/bin/sh
set -e
if [ "$1" = remove ] && [ -d /run/systemd/system ]; then systemctl disable --now cruscotto-pc-dischi.timer >/dev/null 2>&1 || true; fi
F
cat > "$D/DEBIAN/postrm" <<'F'
#!/bin/sh
set -e
rm -rf /run/cruscotto-pc
if [ -d /run/systemd/system ]; then systemctl daemon-reload || true; fi
F
cat > "$D/DEBIAN/control" <<F
Package: cruscotto-pc
Version: $V
Architecture: all
Maintainer: Cruscotto PC <cruscotto-pc@localhost>
Depends: python3 (>= 3.8), python3-gi, gir1.2-webkit-6.0 | gir1.2-webkit2-4.1 | gir1.2-webkit2-4.0
Recommends: openssh-client, zenity, smartmontools, iproute2, gir1.2-webkit-6.0, gir1.2-webkit2-4.1
Section: utils
Priority: optional
Description: Cruscotto dello stato del PC, anche di altri PC via SSH
 Mappa dei processi, CPU, memoria, dischi, rete, temperatura e avvisi sulle anomalie.
F
find "$D" -type d -exec chmod 755 {} +; find "$D" -type f -exec chmod 644 {} +
chmod 755 "$D/usr/bin/cruscotto-pc" "$A/avvia.sh" "$D/DEBIAN/postinst" "$D/DEBIAN/prerm" "$D/DEBIAN/postrm"
dpkg-deb --root-owner-group --build "$D" "pacchetti/cruscotto-pc_${V}_all.deb" >/dev/null
Z=$T/cruscotto-pc-$V; mkdir "$Z"; cp $P "$Z"; cp -r ui "$Z"; chmod 755 "$Z/avvia.sh"
rm -f "pacchetti/cruscotto-pc-$V.zip"; (cd "$T" && zip -qr - "cruscotto-pc-$V") > "pacchetti/cruscotto-pc-$V.zip"
ls -l pacchetti
