#!/usr/bin/env python3
# bista.py - skida po jednu fotografiju biste za svakog cara sa Wikimedia Commons.
# Samo slobodne licence (CC0, javno dobro, CC BY, CC BY-SA). Mozes ponovo pokretati: preskace gotove.
# Rezultat: folder bista/ , bista.js , izvori_bista.csv , pregled.html , nema.txt
#   python bista.py                -> skida sve sto fali
#   python bista.py ukloni Titus   -> brise lose pogodjenu sliku za tog cara (pa ponovo pokreni)

import csv
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "RomanCoinIdentifier/1.0 (https://github.com/cojkica12-lang/carski-novac; Termux) python-urllib"
PAUZA = 3
DIR = "bista"

# kljuc (kao u aplikaciji) -> ime za pretragu
CARI = {
    "Augustus": "Augustus", "Tiberius": "Tiberius", "Caligula": "Caligula",
    "Claudius": "Claudius", "Nero": "Nero", "Galba": "Galba", "Otho": "Otho",
    "Vitellius": "Vitellius", "Vespasian": "Vespasian", "Titus": "Titus",
    "Domitian": "Domitian", "Nerva": "Nerva", "Trajan": "Trajan",
    "Hadrian": "Hadrian", "Antoninus Pius": "Antoninus Pius",
    "Marcus Aurelius": "Marcus Aurelius", "Lucius Verus": "Lucius Verus",
    "Commodus": "Commodus", "Pertinax": "Pertinax",
    "Didius Julianus": "Didius Julianus", "Septimius Severus": "Septimius Severus",
    "Caracalla": "Caracalla", "Geta": "Geta", "Macrinus": "Macrinus",
    "Diadumenian": "Diadumenian", "Elagabalus": "Elagabalus",
    "Severus Alexander": "Severus Alexander", "Maximinus Thrax": "Maximinus Thrax",
    "Gordian III": "Gordian III", "Philip I": "Philip the Arab",
    "Trajan Decius": "Trajan Decius", "Herennius Etruscus": "Herennius Etruscus",
    "Hostilian": "Hostilian", "Volusian": "Volusian", "Valerian I": "Valerian",
    "Gallienus": "Gallienus", "Valerian II": "Valerian II", "Saloninus": "Saloninus",
    "Postumus": "Postumus", "Claudius II": "Claudius Gothicus",
    "Quintillus": "Quintillus", "Aurelian": "Aurelian", "Tacitus": "Marcus Claudius Tacitus",
    "Florian": "Florianus", "Probus": "Probus", "Carus": "Carus",
    "Carinus": "Carinus", "Numerian": "Numerian", "Victorinus": "Victorinus",
    "Tetricus I": "Tetricus", "Tetricus II": "Tetricus II",
    "Diocletian": "Diocletian", "Maximian": "Maximian", "Carausius": "Carausius",
    "Allectus": "Allectus", "Constantius I": "Constantius Chlorus",
    "Galerius": "Galerius", "Constantine I": "Constantine the Great",
    "Licinius I": "Licinius", "Constantine II": "Constantine II",
    "Constantius II": "Constantius II", "Constans": "Constans",
    "Julian II": "Julian the Apostate", "Valentinian I": "Valentinian I",
    "Valens": "Valens", "Gratian": "Gratian", "Theodosius I": "Theodosius I",
}

DOBRO = ["bust", "head", "büste", "buste", "busto", "portrait", "statue",
         "kopf", "testa", "tête", "cabeza", "büsten", "bustus"]
LOSE = ["coin", "denar", "antoninian", "aureus", "sesterti", "follis", "solidus",
        "medal", "map", "relief", "sarcophag", "inscription", "stamp", "mosaic",
        "tree", "stemma", "coat", "flag", "painting", "engraving", "drawing",
        "column", "triumph", "gem", "cameo", "cup", "tetrarch", "family",
        "genealogy", "timeline", "stadium", "temple", "arch of", "plan", "poster"]


def pauza(n):
    time.sleep(n)


def get(url, tries=4):
    """Vraca bajtove ili None. Kod 429/503 ceka 15, 30, 45 s."""
    for k in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and k < tries:
                w = 15 * k
                print("   greska %d, cekam %d s..." % (e.code, w), flush=True)
                time.sleep(w)
                continue
            print("   HTTP greska", e.code, flush=True)
            return None
        except Exception as e:
            if k < tries:
                time.sleep(5 * k)
                continue
            print("   greska:", e, flush=True)
            return None
    return None


def trazi(q):
    p = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": q + " filetype:bitmap", "gsrnamespace": "6", "gsrlimit": "25",
        "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata", "iiurlwidth": "700",
    }
    raw = get(API + "?" + urllib.parse.urlencode(p))
    if not raw:
        return []
    try:
        pages = json.loads(raw.decode("utf-8")).get("query", {}).get("pages", {})
    except Exception:
        return []
    return list(pages.values())


def tekst(meta, k):
    v = (meta.get(k) or {}).get("value", "")
    v = re.sub(r"<[^>]+>", "", v)
    return html.unescape(v).strip()


def licenca_ok(l):
    l = l.lower().strip()
    if not l or "nc" in l.split() or "-nc" in l or "-nd" in l:
        return False
    return l.startswith("cc0") or l.startswith("public domain") or l.startswith("pd") \
        or l.startswith("cc by")


def ocena(page, ime):
    """Vraca (ocena, info) ili None."""
    ii = (page.get("imageinfo") or [None])[0]
    if not ii or ii.get("mime") != "image/jpeg":
        return None
    naslov = page.get("title", "").lower()
    meta = ii.get("extmetadata") or {}
    lic = tekst(meta, "LicenseShortName")
    if not licenca_ok(lic):
        return None
    reci = [w for w in re.split(r"\W+", ime.lower()) if len(w) >= 4 and w not in ("the", "emperor", "roman")]
    if reci and not any(w in naslov for w in reci):
        return None
    if any(b in naslov for b in LOSE):
        return None
    if not any(d in naslov for d in DOBRO):
        return None
    o = 3
    if (ii.get("width") or 0) >= 500:
        o += 1
    if (ii.get("height") or 0) >= (ii.get("width") or 0):
        o += 1
    if "bust" in naslov or "büste" in naslov or "busto" in naslov or "buste" in naslov:
        o += 1
    info = {
        "url": ii.get("thumburl") or ii.get("url"),
        "a": tekst(meta, "Artist")[:120] or "Unknown",
        "l": lic,
        "u": ii.get("descriptionurl", ""),
        "t": page.get("title", ""),
    }
    return o, info


def izaberi(ime):
    najbolji = None
    for q in (ime + " Roman emperor bust", ime + " bust"):
        for pg in trazi(q):
            r = ocena(pg, ime)
            if r and (najbolji is None or r[0] > najbolji[0]):
                najbolji = r
        pauza(PAUZA)
        if najbolji and najbolji[0] >= 5:
            break
    return najbolji[1] if najbolji else None


def ucitaj():
    try:
        with open("bista.json", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def snimi(db):
    with open("bista.json", "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    with open("bista.js", "w", encoding="utf-8") as f:
        f.write("const BISTA=" + json.dumps(db, ensure_ascii=False) + ";\n")
    with open("izvori_bista.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["car", "fajl", "autor", "licenca", "izvor"])
        for k, v in db.items():
            w.writerow([k, v["f"], v["a"], v["l"], v["u"]])
    with open("pregled.html", "w", encoding="utf-8") as f:
        f.write('<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                '<body style="font-family:sans-serif;margin:8px"><div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">')
        for k, v in db.items():
            f.write('<figure style="margin:0"><img src="%s/%s" style="width:100%%;aspect-ratio:1;object-fit:cover">'
                    '<figcaption>%s</figcaption></figure>' % (DIR, v["f"], html.escape(k)))
        f.write("</div></body>")


def main():
    os.makedirs(DIR, exist_ok=True)
    db = ucitaj()
    if len(sys.argv) >= 3 and sys.argv[1] == "ukloni":
        ime = " ".join(sys.argv[2:]).lower()
        for k in list(db):
            if k.lower() == ime:
                try:
                    os.remove(os.path.join(DIR, db[k]["f"]))
                except OSError:
                    pass
                del db[k]
                print("Uklonjeno:", k)
        snimi(db)
        print("GOTOVO")
        return
    nema = []
    n = 0
    for key, ime in CARI.items():
        n += 1
        fajl = key.replace(" ", "_") + ".jpg"
        putanja = os.path.join(DIR, fajl)
        if key in db and os.path.exists(putanja) and os.path.getsize(putanja) > 2000:
            print("[%d/%d] %s: vec postoji" % (n, len(CARI), key), flush=True)
            continue
        print("[%d/%d] %s ..." % (n, len(CARI), key), flush=True)
        info = izaberi(ime)
        if not info or not info["url"]:
            print("   NEMA odgovarajuce biste", flush=True)
            nema.append(key)
            continue
        raw = get(info["url"])
        pauza(PAUZA)
        if not raw or len(raw) < 2000:
            print("   preuzimanje nije uspelo", flush=True)
            nema.append(key)
            continue
        with open(putanja, "wb") as f:
            f.write(raw)
        db[key] = {"f": fajl, "a": info["a"], "l": info["l"], "u": info["u"]}
        snimi(db)
        print("   OK:", info["t"], "|", info["l"], flush=True)
    snimi(db)
    with open("nema.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(nema))
    print("Skinuto: %d, bez biste: %d" % (len(db), len(nema)))
    if nema:
        print("Bez biste (u aplikaciji ostaje novcic):", ", ".join(nema))
    print("GOTOVO")


if __name__ == "__main__":
    main()
