#!/bin/sh
# Costruisce l'APK firmato in pacchetti/. La prima volta crea la firma in android/firma/ (fuori dal git):
# va conservata, perché senza la stessa firma il telefono non accetta gli aggiornamenti.
set -e
cd "$(dirname "$0")"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
G=$(command -v gradle || ls -d "$HOME"/.gradle/wrapper/dists/gradle-8.13-bin/*/gradle-8.13/bin/gradle 2>/dev/null | head -1)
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
