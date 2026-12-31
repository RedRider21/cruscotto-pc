#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 RedRider21
# Costruisce l'APK firmato in pacchetti/. La prima volta crea la firma in android/firma/ (fuori dal git):
# va conservata, perché senza la stessa firma il telefono non accetta gli aggiornamenti.
set -e
cd "$(dirname "$0")"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
[ -n "$JAVA_HOME" ] || { [ -x "$HOME/Android/jdk-17/bin/javac" ] && export JAVA_HOME="$HOME/Android/jdk-17"; }
[ -z "$JAVA_HOME" ] || PATH="$JAVA_HOME/bin:$PATH"
G=$(ls "$HOME/Android/gradle-8.13/bin/gradle" 2>/dev/null || command -v gradle || ls -d "$HOME"/.gradle/wrapper/dists/gradle-8.13-bin/*/gradle-8.13/bin/gradle 2>/dev/null | head -1)
[ -n "$G" ] || { echo "Serve Gradle 8.13"; exit 1; }
if [ ! -f firma/firma.p12 ]; then
  umask 077; mkdir -p firma; P=$(head -c 24 /dev/urandom | base64 | tr -d '/+=')
  FIRMA=$P keytool -genkeypair -storetype PKCS12 -keystore firma/firma.p12 -storepass:env FIRMA -alias cruscotto \
    -keyalg RSA -keysize 3072 -validity 10950 -dname "CN=Cruscotto PC"
  echo "parola=$P" > firma/firma.properties
fi
umask 022
"$G" -q "${1:-assembleRelease}"
[ -n "$1" ] && exit
mkdir -p ../pacchetti
cp app/build/outputs/apk/release/app-release.apk "../pacchetti/cruscotto-pc-$(cat ../VERSIONE).apk"
ls -l ../pacchetti/*.apk
