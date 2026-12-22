"""Hovedbilde per reisemål fra Wikimedia Commons.

Kandidater er bildene som brukes i den engelske Wikipedia-artikkelen oppgitt i
reisemaal.py (`bilde`). Vi filtrerer på fri lisens, liggende format og størrelse,
luker ut kart, flagg, våpen, logoer, malerier og gamle/svart-hvitt-bilder, og
foretrekker «Featured», «Quality» og «Valued» images. Et manuelt valg i VALG
overstyrer det automatiske. URL-ene kommer fra API-et (iiurlwidth) og sjekkes med HEAD.

Wikimedia sin bildeserver gir bare faste bredder; ber vi om 640 px får vi 960 px.
"""
from __future__ import annotations

import html
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests

WIKI_API = "https://en.wikipedia.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
HODE = {"User-Agent": "Reisescreener/1.0 (https://github.com/CKoomen01/reisescreener; hobbyprosjekt)"}
CACHE = Path(__file__).resolve().parent / "cache" / "wiki"
PAUSE = 1.5
SJEKK_URL = False  # HEAD-sjekk av hver URL. Av: upload.wikimedia.org gir 429 (robot policy) på skript uten kontaktinfo i User-Agent

# Manuelle valg etter visuell kontroll: id -> "File:...". Brukes når det automatiske
# valget ikke er et pent, representativt foto av stedet.
VALG: dict[str, str] = {
    "kotor": "File:20090719 Crkva Gospa od Zdravlja Kotor Bay Montenegro.jpg",
    "paris": "File:01 vue Paris depuis Notre-Dame.jpg",
    "malta": "File:Grand Harbour seen from Triq Girolamo Cassar n02.jpg",
    "split": "File:Riva promenade in Split, Croatia (48693340418).jpg",
    "edinburgh": "File:Calton Hill Edinburgh Dn ideann Scotland Alba UK (27347191938).jpg",
    # nye steder 2026-12-20 (runde 2), valgt etter visuell kontroll
    "innsbruck": "File:Innsbruck Panorama Nordkette 3.jpg",  # automatisk valg var en husfasade
    "salen": "File:Sälen 2019.jpg",  # automatisk valg var solnedgang uten bakker
    "ruka": "File:Kuusamo, Finland - panoramio (32).jpg",
    "bodrum": "File:Bodrum Castle - panoramio.jpg",  # automatisk valg var en annen borg (Silifke)
    "sarande": "File:Ksamil Albania - panoramio (8).jpg",  # automatisk valg var lukkede parasoller
    # artiklene under ga ingen brukbare bilder automatisk; valgt fra søk på Commons
    "korsika": "File:Corsica Lucciana Bonifacio citadelle port de plaisance.jpg",
    "gdansk": "File:Calle Dlugie Pobrzeze, Gdansk, Polonia, 2013-05-20, DD 06.jpg",
    "ibiza": "File:Platges de Comte-Ibiza Spain-Andres Larin.jpg",
    "menorca": "File:Cala Macarella 2.jpg",
    "fuerteventura": "File:Blick auf Morro Jable.jpg",
    "sardinia": "File:Costa Smeralda 1.jpg",
}

# Ekstra bilder (2–3 per sted) etter hovedbildet: id -> [("File:...", "norsk alt-tekst")].
# Valgt for hånd etter visuell kontroll 2026-12-21, se bilder_ekstra.py.
from bilder_ekstra import EKSTRA  # noqa: E402

# Filer som aldri skal velges (funnet ved kontroll).
UTELAT: set[str] = {"File:São Miguel, Azores ESA399763.jpg"}  # satellittbilde

FORBUDT_ORD = re.compile(
    r"\b(map|karte|carte|mapa|flag|coat of arms|wappen|logo|plan|diagram|locator|location|"
    r"seal|emblem|stamp|banknote|coin|poster|sign|painting|drawing|engraving|postcard|"
    r"lithograph|illustration|satellite|nasa|iss0|museum|interior|inside|statue|bust|"
    r"portrait|plaque|menu|ticket|airport|aircraft|airbus|boeing|train|bus|tram)\b",
    re.I,
)
FORBUDT_KAT = re.compile(
    r"(maps|flags|coats of arms|logos|black and white|monochrome|paintings|drawings|"
    r"postcards|engravings|museum objects|interiors|signs|portraits|historical images|"
    r"aerial photographs of airports|sculptures|statues)",
    re.I,
)
GAMMELT_AAR = re.compile(r"\b1[0-8]\d\d\b|\b19[0-8]\d\b")
FRI_LISENS = re.compile(r"^(cc0|public domain|pd\b|pd-|cc[ -]by(?:[ -]sa)?\b|attribution)", re.I)
UFRI = re.compile(r"\b(nc|nd)\b|noncommercial|noderiv", re.I)


def _get(url: str, params: dict) -> dict:
    params = {**params, "format": "json", "formatversion": "2"}
    for forsok in range(6):
        r = requests.get(url, params=params, headers=HODE, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            vent = int(r.headers.get("retry-after", 0) or 0) or 20 * (forsok + 1)
            time.sleep(min(vent, 120))
            continue
        r.raise_for_status()
        d = r.json()
        if "error" in d and "busy" in d["error"].get("code", ""):
            time.sleep(20 * (forsok + 1))
            continue
        time.sleep(PAUSE)
        return d
    raise RuntimeError(f"Wikimedia svarte ikke: {params}")


def _tekst(verdi: str | None) -> str:
    if not verdi:
        return ""
    t = re.sub(r"<[^>]+>", " ", verdi)
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def _uten_sporing(url: str) -> str:
    """Fjerner utm-parametere og bruker upload.wikimedia.org (thumb.wikimedia.org er en alias)."""
    d = urlsplit(url)
    return urlunsplit(("https", "upload.wikimedia.org", d.path, "", ""))


II_PROPS = {
    "prop": "imageinfo",
    "iiprop": "url|size|mime|extmetadata",
    "iiextmetadatafilter": "LicenseShortName|Artist|Credit|Categories",
}


def _artikkelbilder(artikkel: str) -> dict:
    """Bilder i artikkelen + artikkelens hovedbilde (pageimage). Caches."""
    CACHE.mkdir(parents=True, exist_ok=True)
    sti = CACHE / (re.sub(r"[^A-Za-z0-9]+", "_", artikkel) + ".json")
    if sti.exists():
        return json.loads(sti.read_text(encoding="utf-8"))
    sider = []
    fortsett = {}
    while True:
        d = _get(WIKI_API, {"action": "query", "titles": artikkel, "redirects": 1,
                            "generator": "images", "gimlimit": "max",
                            "iiurlwidth": 1280, **II_PROPS, **fortsett})
        sider += d.get("query", {}).get("pages", [])
        if "continue" not in d:
            break
        fortsett = d["continue"]
    p = _get(WIKI_API, {"action": "query", "titles": artikkel, "redirects": 1,
                        "prop": "pageimages", "piprop": "name"})
    pi = [s.get("pageimage") for s in p.get("query", {}).get("pages", []) if s.get("pageimage")]
    data = {"pages": sider, "pageimage": ("File:" + pi[0].replace("_", " ")) if pi else None}
    sti.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def _vurder(side: dict, hovedbilde: str | None) -> float | None:
    """Poeng for en kandidat, eller None om den ikke kan brukes."""
    tittel = side.get("title", "")
    if tittel in UTELAT or "imageinfo" not in side:
        return None
    ii = side["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    lisens = meta.get("LicenseShortName", {}).get("value", "")
    kat = meta.get("Categories", {}).get("value", "")
    b, h = ii.get("width", 0), ii.get("height", 1)
    if ii.get("mime") != "image/jpeg" or b < 1500 or not (1.2 <= b / h <= 2.3):
        return None
    if not FRI_LISENS.match(lisens) or UFRI.search(lisens):
        return None
    if FORBUDT_ORD.search(tittel.replace("_", " ")) or GAMMELT_AAR.search(tittel) or FORBUDT_KAT.search(kat):
        return None
    poeng = 0.0
    if "Featured pictures" in kat:
        poeng += 6
    if "Quality images" in kat:
        poeng += 4
    if "Valued images" in kat:
        poeng += 2
    if hovedbilde and tittel == hovedbilde:
        poeng += 3
    if b >= 3000:
        poeng += 1
    if 1.3 <= b / h <= 1.8:
        poeng += 1
    return poeng + min(b, 6000) / 60000  # størrelse som tiebreak


def _bildeinfo(filer: list[str], bredde: int) -> dict:
    """imageinfo fra Commons for opptil 50 filer per kall."""
    ut = {}
    for i in range(0, len(filer), 50):
        d = _get(COMMONS_API, {"action": "query", "titles": "|".join(filer[i:i + 50]),
                               "iiurlwidth": bredde, **II_PROPS})
        normal = {n["to"]: n["from"] for n in d.get("query", {}).get("normalized", [])}
        for s in d.get("query", {}).get("pages", []):
            if "imageinfo" in s:
                ut[normal.get(s["title"], s["title"])] = s
                ut[s["title"]] = s
    return ut


def _sjekk(url: str) -> bool:
    for forsok in range(4):
        r = requests.head(url, headers=HODE, timeout=30, allow_redirects=True)
        if r.status_code == 429:
            time.sleep(int(r.headers.get("retry-after", 0) or 0) or 15 * (forsok + 1))
            continue
        time.sleep(0.5)
        return r.status_code == 200
    return True  # fortsatt 429: rate-limit, ikke en død lenke


def velg_bilder(steder: list[dict], logg=print) -> tuple[dict, dict]:
    """Returnerer ({id: [bilde]}, statistikk)."""
    valgt: dict[str, tuple[str, str]] = {}
    for s in steder:
        artikkel, alt = s["bilde"]
        if s["id"] in VALG:
            valgt[s["id"]] = (VALG[s["id"]], alt)
            continue
        try:
            data = _artikkelbilder(artikkel)
        except Exception as e:  # noqa: BLE001
            logg(f"  bilder feilet for {s['id']}: {e}")
            continue
        kandidater = [(p, side["title"]) for side in data["pages"]
                      if (p := _vurder(side, data["pageimage"])) is not None]
        if not kandidater:
            logg(f"  ingen brukbare bilder i «{artikkel}» ({s['id']})")
            continue
        kandidater.sort(reverse=True)
        valgt[s["id"]] = (kandidater[0][1], alt)

    ekstra = {s["id"]: EKSTRA.get(s["id"], []) for s in steder}
    filer = sorted({f for f, _ in valgt.values()} | {f for liste in ekstra.values() for f, _ in liste})
    stor = _bildeinfo(filer, 1280)
    liten = _bildeinfo(filer, 640)

    def bilde(fil: str, alt: str) -> dict | None:
        a, b = stor.get(fil), liten.get(fil)
        if not a or not b:
            return None
        ii, ii_l = a["imageinfo"][0], b["imageinfo"][0]
        meta = ii.get("extmetadata", {})
        url = _uten_sporing(ii.get("thumburl") or ii["url"])
        thumb = _uten_sporing(ii_l.get("thumburl") or ii_l["url"])
        if SJEKK_URL and not (_sjekk(url) and _sjekk(thumb)):
            return None
        fotograf = _tekst(meta.get("Artist", {}).get("value")) or _tekst(meta.get("Credit", {}).get("value"))
        return {
            "url": url,
            "thumb": thumb,
            "credit": (fotograf or "Ukjent fotograf")[:120],
            "license": meta.get("LicenseShortName", {}).get("value", ""),
            "source": ii["descriptionurl"],
            "alt": alt,
            "file": fil,
        }

    resultat, feil, ekstra_feil = {}, 0, 0
    for sid, (fil, alt) in valgt.items():
        hoved = bilde(fil, alt)
        if not hoved:
            logg(f"  fant ikke {fil} på Commons ({sid})")
            feil += 1
            continue
        resultat[sid] = [hoved]
        for efil, ealt in ekstra[sid]:
            b = bilde(efil, ealt)
            if b and FRI_LISENS.match(b["license"]) and not UFRI.search(b["license"]):
                resultat[sid].append(b)
            else:
                logg(f"  ekstrabilde mangler eller har ufri lisens: {efil} ({sid})")
                ekstra_feil += 1
    return resultat, {"valgt": len(resultat), "feil": feil, "ekstraFeil": ekstra_feil,
                      "bilder": sum(len(v) for v in resultat.values()),
                      "uten_bilde": len(steder) - len(resultat)}
