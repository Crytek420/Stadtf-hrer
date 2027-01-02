#!/bin/bash
# Baut und signiert Stadtfuehrer.apk aus www/ und app/.
# Debian/Ubuntu: apt install aapt dalvik-exchange libandroid-23-java default-jdk-headless zipalign apksigner
# Signatur: SF_KEYSTORE (Pfad) und SF_PASS (Passwort) setzen. Der Schlüssel gehört NIE ins Repo.
set -euo pipefail
cd "$(dirname "$0")"
: "${SF_KEYSTORE:?Pfad zum Signaturschlüssel fehlt}" "${SF_PASS:?Passwort fehlt}"; export SF_PASS
J="${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}"; B="$(mktemp -d)"; trap 'rm -rf "$B"' EXIT
# SF_TEST=1 baut eine eigene Test-App, die neben der normalen installiert wird
Z=Stadtfuehrer.apk; M=(); cp AndroidManifest.xml "$B/AndroidManifest.xml"
if [ -n "${SF_TEST:-}" ]; then Z=Stadtfuehrer-Test.apk; M=(--rename-manifest-package de.stadtfuehrer.app.test); sed -i 's/android:label="Stadtführer"/android:label="Stadtführer Test"/' "$B/AndroidManifest.xml"; fi
mkdir -p "$B"/{stub,cls,gen,assets}; cp -r ../www "$B/assets/www"
aapt package -f -m -J "$B/gen" "${M[@]}" -M "$B/AndroidManifest.xml" -S res -A "$B/assets" -I "$J" -0 arsc -F "$B/u.apk"
javac -nowarn -Xlint:-options -encoding UTF-8 -source 8 -target 8 -bootclasspath "$J" -d "$B/stub" $(find stub -name '*.java')
javac -Xlint:-options -encoding UTF-8 -source 8 -target 8 -bootclasspath "$B/stub:$J" -d "$B/cls" $(find src "$B/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=24 --output="$B/classes.dex" "$B/cls"
(cd "$B" && aapt add -f u.apk classes.dex >/dev/null)
python3 typ.py "$B/u.apk"
zipalign -f -p 4 "$B/u.apk" "$B/a.apk"
apksigner sign --ks "$SF_KEYSTORE" --ks-pass env:SF_PASS --min-sdk-version 24 --out "../$Z" "$B/a.apk"
rm -f "../$Z.idsig"; apksigner verify --min-sdk-version 24 "../$Z"
echo "Fertig: $Z"
