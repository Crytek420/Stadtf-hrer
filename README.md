# Stadtführer

Ein Stadtführer im Ohr. Die App plant einen Spaziergang, läuft per GPS mit und erzählt unterwegs, was links und rechts steht.

**[Stadtfuehrer.apk](Stadtfuehrer.apk)** laden, öffnen, Installation aus dieser Quelle erlauben. Läuft ab Android 7.

## Einrichten

1. Beim ersten Start den **genauen** Standort erlauben.
2. Unter Einstellungen den eigenen Anthropic-API-Schlüssel eintragen. Er wird verschlüsselt auf dem Handy abgelegt.
3. Start, Dauer, Zwischenstopps und Wünsche angeben, „Tour planen“. Oder „Ohne Route loslaufen“.

Für Pausen, Fragen und Überspringen gibt es Knöpfe, die Tour läuft auch mit ausgeschaltetem Bildschirm weiter.

## So funktioniert es

| Schritt | Womit |
|---|---|
| Orte finden | OpenStreetMap (Overpass), Ersatz: Umkreissuche von Wikipedia |
| Auswählen | Claude bekommt die echten Orte samt Wünschen und Uhrzeit und wählt aus |
| Reihenfolge und Zeit | `www/kern.js` rechnet und streicht, bis es in die Dauer passt |
| Fußweg | OSRM bei routing.openstreetmap.de |
| Wann wird geredet? | Bei Ankunft, wenn ein bekannter Ort nah ist, sonst im eingestellten Takt. Im Stehen kaum, in der Pause gar nicht |
| Was wird erzählt? | Claude bekommt Umgebung, Wikipedia-Texte, Gehrichtung und das schon Erzählte. Es darf im Internet nachsehen und auch schweigen |
| Links oder rechts? | Rechnet die App aus der Gehrichtung, die KI darf es nur übernehmen |

## Aufbau

- `www/`: die ganze Oberfläche und Logik als HTML und JavaScript, ohne Build-Schritt. `kern.js` rechnet, `netz.js` spricht mit Diensten, KI und Stimme, `app.js` steuert.
- `app/`: der Android-Teil. Standort, Internet und Stimme laufen dort, weil ein Browser im Hintergrund einschläft.
- `tests/`: `node --test tests/kern.test.js` und `python3 tests/ablauf.py` (braucht `pip install playwright` und Chrome).

Im Browser testen: `python3 -m http.server -d www 8000`, dann http://localhost:8000. Dort muss die Seite offen und der Bildschirm an bleiben.

APK bauen: `SF_KEYSTORE=… SF_PASS=… app/bauen.sh`. Vorher `versionCode` in `app/AndroidManifest.xml` erhöhen. **Der Signaturschlüssel gehört nicht ins Repo.** Ohne denselben Schlüssel lässt sich eine installierte App nicht aktualisieren.

## Daten und Kosten

Standort und Umgebung gehen an Anthropic, OpenStreetMap-Dienste und Wikipedia. Einen eigenen Server gibt es nicht. Die KI kostet pro Anfrage, die App zeigt die geschätzte Summe. Eine vergessene Tour beendet sich selbst.

Die Karten- und Routendienste sind kostenlos und für kleine, private Nutzung gedacht. Vor einer Veröffentlichung im Play Store braucht es andere Anbieter.

Kartendaten © OpenStreetMap-Mitwirkende (ODbL). Leaflet (BSD-2), Schrift Overpass (OFL).
