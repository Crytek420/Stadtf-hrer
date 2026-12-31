#!/usr/bin/env python3
"""Trägt foregroundServiceType="location" ins fertige Manifest ein. Das Bauwerkzeug aus Ubuntu kennt die Angabe nicht, Android 14 verlangt sie aber.
Im Manifest steht dafür der Platzhalter maxRecents="8". Hier wird nur dessen Nummer getauscht. Aufruf: typ.py <app.apk>"""
import struct, sys, zipfile
ALT, NEU = 0x01010446, 0x01010599  # maxRecents, foregroundServiceType aus public-final.xml von Android


def tausche(d):
    pos = 8 + struct.unpack_from("<I", d, 12)[0]                      # hinter dem Textspeicher
    art, kopf, gross = struct.unpack_from("<HHI", d, pos); assert art == 0x0180, "Nummerntabelle fehlt"
    nummern = list(struct.unpack_from(f"<{(gross - kopf) // 4}I", d, pos + kopf)); assert nummern.count(ALT) == 1, [hex(n) for n in nummern]
    nummern[nummern.index(ALT)] = NEU
    return d[:pos + kopf] + struct.pack(f"<{len(nummern)}I", *nummern) + d[pos + gross:]


with zipfile.ZipFile(sys.argv[1]) as z: teile = [(i, z.read(i)) for i in z.infolist()]
with zipfile.ZipFile(sys.argv[1], "w") as z:
    for i, d in teile: z.writestr(zipfile.ZipInfo(i.filename, (2020, 1, 1, 0, 0, 0)), tausche(d) if i.filename == "AndroidManifest.xml" else d, i.compress_type)
