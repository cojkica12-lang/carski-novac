#!/usr/bin/env python3
# bista2.py - traži više kandidata za careve koji još nemaju bistu. Radi uz bista.py (isti folder).
#   python bista2.py                 -> skida do 5 kandidata po caru u folder kand/
#   python bista2.py spoji dodaj.json -> ubacuje izabrane slike u bista.js (dodaj.json dobijaš od mene)

import json
import os
import re
import sys
import urllib.parse

import bista as B

KAND = "kand"
VISE = 5

# dodatna imena za pretragu (latinski i uobičajeni nazivi)
ALT = {
    "Nero": ["Nero"], "Galba": ["Galba"], "Nerva": ["Nerva"],
    "Marcus Aurelius": ["Marcus Aurelius"],
    "Septimius Severus": ["Septimius Severus"],
    "Philip I": ["Philip the Arab", "Philippus Arabs"],
    "Trajan Decius": ["Trajan Decius", "Traianus Decius"],
    "Herennius Etruscus": ["Herennius Etruscus"],
    "Hostilian": ["Hostilian", "Hostilianus"],
    "Volusian": ["Volusian", "Volusianus"],
    "Valerian I": ["Valerian", "Valerianus"],
    "Valerian II": ["Valerian II"],
    "Saloninus": ["Saloninus"],
    "Postumus": ["Postumus"],
    "Quintillus": ["Quintillus"],
    "Aurelian": ["Aurelian", "Aurelianus"],
    "Tacitus": ["Marcus Claudius Tacitus", "Tacitus emperor"],
    "Florian": ["Florianus"],
    "Carus": ["Carus", "Marcus Aurelius Carus"],
    "Numerian": ["Numerian", "Numerianus"],
    "Victorinus": ["Victorinus emperor"],
    "Tetricus I": ["Tetricus"],
    "Tetricus II": ["Tetricus II"],
    "Carausius": ["Carausius"],
    "Allectus": ["Allectus"],
    "Constantine II": ["Constantine II", "Constantinus II"],
    "Julian II": ["Julian the Apostate", "Julianus"],
    "Valentinian I": ["Valentinian I", "Valentinianus"],
    "Theodosius I": ["Theodosius I", "Theodosius the Great"],
}

EXTRA_LOSE = ["intrados", "mausoleum", "basket", "fountain", "church", "cathedral", "villa"]
BONUS = ["marble", "museo", "museum", "musei", "louvre", "vatican", "capitolin",
         "glyptothek", "uffizi", "prado", "british", "pio-clementino", "pio clementino"]


def ocena2(page, imena):
    ii = (page.get("imageinfo") or [None])[0]
    if not ii or ii.get("mime") != "image/jpeg":
        return None
    if (ii.get("width") or 0) < 450:
        return None
    naslov = page.get("title", "").lower()
    meta = ii.get("extmetadata") or {}
    lic = B.tekst(meta, "LicenseShortName")
    if not B.licenca_ok(lic):
        return None
    reci = set()
    for im in imena:
        for w in re.split(r"\W+", im.lower()):
            if len(w) >= 4 and w not in ("the", "emperor", "roman"):
                reci.add(w)
    if reci and not any(w in naslov for w in reci):
        return None
    if any(b in naslov for b in B.LOSE + EXTRA_LOSE):
        return None
    o = 1
    if any(d in naslov for d in B.DOBRO):
        o += 3
    if any(b in naslov for b in BONUS):
        o += 1
    if (ii.get("height") or 0) >= (ii.get("width") or 0):
        o += 1
    info = {
        "url": ii.get("thumburl") or ii.get("url"),
        "a": B.tekst(meta, "Artist")[:120] or "Unknown",
        "l": lic,
        "u": ii.get("descriptionurl", ""),
        "t": page.get("title", ""),
    }
    return o, info


def kandidati(imena):
    nadjeno = {}
    for a in imena:
        for q in (a + " bust", a + " marble bust", a + " head portrait museum"):
            for pg in B.trazi(q):
                r = ocena2(pg, imena)
                if r and r[1]["t"] not in nadjeno:
                    nadjeno[r[1]["t"]] = r
            B.pauza(B.PAUZA)
    lista = sorted(nadjeno.values(), key=lambda r: -r[0])
    return [r[1] for r in lista[:VISE]]


def spoji(putanja):
    with open(putanja, encoding="utf-8") as f:
        novo = json.load(f)
    db = B.ucitaj()
    for k, v in novo.items():
        db[k] = v
    B.snimi(db)
    print("Dodato:", len(novo), "| ukupno u bista.js:", len(db))
    print("GOTOVO")


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "spoji":
        spoji(sys.argv[2])
        return
    os.makedirs(KAND, exist_ok=True)
    db = B.ucitaj()
    meta = {}
    if os.path.exists(os.path.join(KAND, "kand.json")):
        with open(os.path.join(KAND, "kand.json"), encoding="utf-8") as f:
            meta = json.load(f)
    fali = [k for k in B.CARI if k not in db]
    fali += [k for k in ("Nero", "Valerian II", "Saloninus", "Tetricus II") if k not in B.CARI and k not in db]
    n = 0
    for key in fali:
        n += 1
        pre = key.replace(" ", "_")
        if os.path.exists(os.path.join(KAND, pre + "_1.jpg")):
            print("[%d/%d] %s: vec skinuto" % (n, len(fali), key), flush=True)
            continue
        print("[%d/%d] %s ..." % (n, len(fali), key), flush=True)
        imena = ALT.get(key) or [B.CARI.get(key, key)]
        lista = kandidati(imena)
        if not lista:
            print("   nema kandidata", flush=True)
            continue
        k = 0
        for info in lista:
            raw = B.get(info["url"])
            B.pauza(B.PAUZA)
            if not raw or len(raw) < 2000:
                continue
            k += 1
            fajl = "%s_%d.jpg" % (pre, k)
            with open(os.path.join(KAND, fajl), "wb") as f:
                f.write(raw)
            meta[fajl] = {"car": key, "a": info["a"], "l": info["l"], "u": info["u"], "t": info["t"]}
        with open(os.path.join(KAND, "kand.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=1)
        print("   kandidata:", k, flush=True)
    print("GOTOVO")


if __name__ == "__main__":
    main()
