#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
# Scarica in android/strumenti/ un server SSH (circa 1 MB, senza installarlo) per prova_android.py.
# Ascolta solo su 127.0.0.1:22022. Finite le prove, la cartella strumenti/ si può cancellare.
set -e
cd "$(dirname "$0")"; mkdir -p strumenti/deb strumenti/sshd strumenti/prova; D=$PWD/strumenti
(cd "$D/deb" && apt-get download openssh-server libwrap0)
for d in "$D"/deb/*.deb; do dpkg -x "$d" "$D/sshd"; done
cd "$D/prova"
for k in h_ed h_altro; do [ -f $k ] || ssh-keygen -q -t ed25519 -N '' -f $k; done
touch chiavi; chmod 600 chiavi
for c in conf:h_ed conf_altro:h_altro; do cat > "${c%:*}" <<F
ListenAddress 127.0.0.1
HostKey "$D/prova/${c#*:}"
PidFile none
AuthorizedKeysFile "$D/prova/chiavi"
PasswordAuthentication no
KbdInteractiveAuthentication no
UsePAM no
StrictModes no
AllowUsers $(id -un)
F
done
cat > sshd.sh <<F
#!/bin/sh
export LD_LIBRARY_PATH="$D/sshd/lib/x86_64-linux-gnu:$D/sshd/usr/lib/x86_64-linux-gnu"
exec "$D/sshd/usr/sbin/sshd" -D -e -p 22022 -f "$D/prova/\${1:-conf}"
F
chmod +x sshd.sh
