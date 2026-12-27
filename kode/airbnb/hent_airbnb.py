"""Prisnivå på Airbnb per reisemål, regnet ut fra åpne data fra Inside Airbnb.

Kjøres for hånd omtrent hvert kvartal, IKKE i den daglige jobben:

    python kode/airbnb/hent_airbnb.py                 alle steder
    python kode/airbnb/hent_airbnb.py --bare paris,roma
    python kode/airbnb/hent_airbnb.py --slett         sletter råfilene etterpå

Lisens: CC BY 4.0. Kilden skal krediteres med lenke, sted og dato. Kilden ber
også om (https://insideairbnb.com/data-policies/) at man bare tar det man
trenger, laster ned hver fil én gang, ikke skraper siden og ikke publiserer
dataene videre. Derfor:
  * lista DATASETT vedlikeholdes for hånd; skriptet leser ikke nettsiden deres.
    Før ny kjøring: åpne https://insideairbnb.com/get-the-data/ i nettleseren og
    oppdater datoene. Ikke gjett adresser til arkiverte filer.
  * råfilene mellomlagres utenfor repoet og hentes ikke på nytt
  * bare kvartiler per sted skrives til data/airbnb.json, aldri enkeltannonser
    eller noe om vertene

Hva prisen er: Inside Airbnb har hentet et pristilbud for konkrete datoer (som
regel det første ledige oppholdet) og delt på antall netter. Valutaen står i
price_quote_raw (som kode eller symbol); «$» i price-kolonnen betyr ingenting.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from kode.felles.lagring import les_json, naa_iso, skriv_json  # noqa: E402
from kode.felles.valuta import til_nok  # noqa: E402

BASE = "https://data.insideairbnb.com/"
KILDE = "https://insideairbnb.com/get-the-data/"
LISENS = "CC BY 4.0"

# «Trentino» er ikke med: det har ingen annonser i Val Gardena, som ligger i Sør-Tirol.
# Venezia har kort radius for å holde Mestre på fastlandet utenfor.
# Datasett -> (sti hos kilden, dato, {reisemål: radius i km, None = hele datasettet})
# Radius brukes der datasettet dekker et større område enn stedet vi viser.
DATASETT: dict[str, tuple[str, str, dict[str, float | None]]] = {
    "Stockholm": ("sweden/stockholms-län/stockholm", "2026-09-25", {"stockholm": None}),
    "Copenhagen": ("denmark/hovedstaden/copenhagen", "2026-09-25", {"kobenhavn": None}),
    "London": ("united-kingdom/england/london", "2026-09-17", {"london": 15}),
    "Edinburgh": ("united-kingdom/scotland/edinburgh", "2026-09-19", {"edinburgh": None}),
    "Dublin": ("ireland/leinster/dublin", "2026-09-17", {"dublin": 15}),
    "Paris": ("france/ile-de-france/paris", "2026-09-16", {"paris": None}),
    "Bordeaux": ("france/nouvelle-aquitaine/bordeaux", "2026-09-17", {"bordeaux": 15}),
    "Lyon": ("france/auvergne-rhone-alpes/lyon", "2026-09-17", {"lyon": None}),
    "Amsterdam": ("the-netherlands/north-holland/amsterdam", "2026-09-16", {"amsterdam": None}),
    "Brussels": ("belgium/bru/brussels", "2026-09-20", {"brussel": None}),
    "Berlin": ("germany/be/berlin", "2026-09-19", {"berlin": 15}),
    "Munich": ("germany/bv/munich", "2026-09-23", {"munchen": None}),
    "Vienna": ("austria/vienna/vienna", "2026-09-17", {"wien": None}),
    "Prague": ("czech-republic/prague/prague", "2026-09-20", {"praha": None}),
    "Budapest": ("hungary/közép-magyarország/budapest", "2026-09-21", {"budapest": None}),
    "Riga": ("latvia/riga/riga", "2026-09-25", {"riga": None}),
    "Lisbon": ("portugal/lisbon/lisbon", "2026-09-19", {"lisboa": 10}),
    "Porto": ("portugal/norte/porto", "2026-09-19", {"porto": 10}),
    "Barcelona": ("spain/catalonia/barcelona", "2026-09-17", {"barcelona": None}),
    "Madrid": ("spain/comunidad-de-madrid/madrid", "2026-09-17", {"madrid": 15}),
    "Sevilla": ("spain/andalucía/sevilla", "2026-09-25", {"sevilla": None}),
    "Malaga": ("spain/andalucía/malaga", "2026-09-28", {"malaga": 15}),
    "Valencia": ("spain/vc/valencia", "2026-09-20", {"valencia": 15}),
    "Mallorca": ("spain/islas-baleares/mallorca", "2026-09-19", {"mallorca": None}),
    "Menorca": ("spain/islas-baleares/menorca", "2026-09-28", {"menorca": None}),
    "Rome": ("italy/lazio/rome", "2026-09-17", {"roma": 15}),
    "Florence": ("italy/toscana/florence", "2026-09-19", {"firenze": None}),
    "Venice": ("italy/veneto/venice", "2026-09-16", {"venezia": 6}),
    "Milan": ("italy/lombardy/milan", "2026-09-19", {"milano": None}),
    "Bologna": ("italy/emilia-romagna/bologna", "2026-09-19", {"bologna": None}),
    "Sicily": ("italy/sicilia/sicily", "2026-09-25", {"sicilia": 45, "palermo": 15}),
    "Puglia": ("italy/puglia/puglia", "2026-09-25", {"puglia": 60}),
    "Malta": ("malta", "2026-09-21", {"malta": None}),
    "Athens": ("greece/attica/athens", "2026-09-22", {"athen": None}),
    "Crete": ("greece/crete/crete", "2026-09-25", {"kreta": 45}),
    "South Aegean": ("greece/south-aegean/south-aegean", "2026-09-20", {"santorini": 15, "rhodos": 60}),
    "Istanbul": ("turkey/marmara/istanbul", "2026-09-25", {"istanbul": 15}),
}

# Innsjekk i disse periodene (fra og med, til og med) gir priser som ikke er typiske.
UTELAT = {"Munich": ("2026-09-18", "2026-10-04")}  # Oktoberfest

MAKS_MB = 120            # per fil, pakket
MAKS_SEK = 600           # per fil
PAUSE = 5                # sekunder mellom filer
MAKS_ALDER = 550         # dager, ca. 18 måneder
MIN_ANTALL = 30          # færre annonser enn dette gir ikke noe tall
MAKS_NETTER = 7
NOK_GRENSER = (150, 20000)  # per natt; utenfor dette er det feil eller plassholderpriser
# Bare entydige symboler: «$» og «kr» alene brukes av flere valutaer og gir ingen kode
SYMBOLER = {"€": "EUR", "£": "GBP", "Ft": "HUF", "Kč": "CZK", "zł": "PLN", "₺": "TRY",
            "SEK": "SEK", "DKK": "DKK", "CHF": "CHF"}
GRUPPER = {"2": (2, 3), "4": (4, 5), "6": (6, 7)}

csv.field_size_limit(10_000_000)


def last_ned(sti: str, dato: str, mappe: Path) -> Path:
    """Henter én listings.csv.gz, eller bruker den som ligger i mappa fra før."""
    fil = mappe / f"{sti.split('/')[-1]}_{dato}.csv.gz"
    if fil.exists():
        return fil
    tmp = fil.with_suffix(".del")
    start, antall = time.monotonic(), 0
    try:
        with requests.get(f"{BASE}{sti}/{dato}/data/listings.csv.gz", stream=True, timeout=(20, 60)) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for bit in r.iter_content(1 << 18):
                    antall += len(bit)
                    if antall > MAKS_MB * 1e6:
                        raise RuntimeError(f"over {MAKS_MB} MB")
                    if time.monotonic() - start > MAKS_SEK:
                        raise RuntimeError(f"brukte over {MAKS_SEK} s")
                    f.write(bit)
        tmp.replace(fil)
    finally:
        tmp.unlink(missing_ok=True)
        time.sleep(PAUSE)
    return fil


def avstand_km(a: float, b: float, c: float, d: float) -> float:
    a, b, c, d = map(math.radians, (a, b, c, d))
    h = math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def finn_valuta(tilbud: dict) -> str | None:
    """Valutakoden i tilbudet, eller lest av symbolet i pristeksten («Ft 35,109.00»)."""
    if tilbud.get("currency"):
        return tilbud["currency"]
    for linje in tilbud.get("raw_price_line_items") or []:
        for symbol, kode in SYMBOLER.items():
            if symbol in linje.get("price_string", ""):
                return kode
    return None


def les_annonser(fil: Path, dato: str, utelat: tuple[str, str] | None = None) -> tuple[list[tuple], dict[str, int]]:
    """Gir (gjester, romtype, lat, lon, NOK per natt) for annonser i vanlig bruk."""
    aar_siden = (date.fromisoformat(dato) - timedelta(days=365)).isoformat()
    ut, valutaer = [], {}
    with gzip.open(fil, "rt", encoding="utf-8", newline="") as f:
        for rad in csv.DictReader(f):
            try:
                if not rad["price"] or (rad["last_review"] or "") < aar_siden:
                    continue
                if rad["has_availability"] == "f" or int(rad["minimum_nights"]) > MAKS_NETTER:
                    continue
                gjester, rom = int(rad["accommodates"]), rad["room_type"]
                if not 2 <= gjester <= 7 or rom not in ("Entire home/apt", "Private room"):
                    continue
                netter = (date.fromisoformat(rad["price_quote_checkout_date"])
                          - date.fromisoformat(rad["price_quote_checkin_date"])).days
                if not 1 <= netter <= MAKS_NETTER:
                    continue
                if utelat and utelat[0] <= rad["price_quote_checkin_date"] <= utelat[1]:
                    continue
                # Uten oppgitt valuta vet vi ikke hva tallet betyr: da hoppes raden over
                valuta = finn_valuta(json.loads(rad["price_quote_raw"])["quote"])
                if not valuta:
                    continue
                nok = til_nok(float(rad["price"].replace("$", "").replace(",", "")), valuta)
                sted = float(rad["latitude"]), float(rad["longitude"])
            except (KeyError, TypeError, ValueError):
                continue
            valutaer[valuta] = valutaer.get(valuta, 0) + 1
            if NOK_GRENSER[0] <= nok <= NOK_GRENSER[1]:
                ut.append((gjester, rom, *sted, nok))
    return ut, valutaer


def kvartiler(priser: list[float]) -> dict | None:
    """Kvartiler etter at ytterste prosent i hver ende er kuttet."""
    if len(priser) < MIN_ANTALL:
        return None
    priser = sorted(priser)
    kutt = len(priser) // 100
    priser = priser[kutt:len(priser) - kutt]
    lav, middels, hoy = statistics.quantiles(priser, n=4, method="inclusive")
    return {"lav": round(lav), "middels": round(middels), "hoy": round(hoy), "n": len(priser)}


def regn_ut(annonser: list[tuple], sted: dict, radius: float | None) -> dict | None:
    if radius is not None:
        annonser = [a for a in annonser if avstand_km(sted["lat"], sted["lon"], a[2], a[3]) <= radius]

    def velg(rom: str, fra: int, til: int) -> dict | None:
        return kvartiler([a[4] for a in annonser if a[1] == rom and fra <= a[0] <= til])

    hele = {g: velg("Entire home/apt", *grense) for g, grense in GRUPPER.items()}
    rom = {"2": velg("Private room", *GRUPPER["2"])}
    antall = sum(v["n"] for v in (*hele.values(), *rom.values()) if v)
    return {"n": antall, "hele": hele, "rom": rom} if any(hele.values()) else None


def main() -> int:
    p = argparse.ArgumentParser(description="Prisnivå på Airbnb fra Inside Airbnb")
    p.add_argument("--bare", help="kommaliste med reisemål-id-er")
    p.add_argument("--mappe", type=Path, default=Path(tempfile.gettempdir()) / "reisescreener-airbnb",
                   help="der råfilene mellomlagres (utenfor repoet)")
    p.add_argument("--slett", action="store_true", help="slett råfilene når de er brukt")
    arg = p.parse_args()
    bare = set(arg.bare.split(",")) if arg.bare else None
    arg.mappe.mkdir(parents=True, exist_ok=True)

    steder = {s["id"]: s for s in les_json("destinasjoner.json")["destinations"]}
    grense = (date.today() - timedelta(days=MAKS_ALDER)).isoformat()
    # Steder som feiler nå, beholder forrige tall så lenge de ikke er for gamle
    ut = {k: v for k, v in ((les_json("airbnb.json") or {}).get("places") or {}).items()
          if k in steder and v["snapshot"] >= grense}
    feil = 0
    for navn, (sti, dato, maal) in DATASETT.items():
        maal = {k: r for k, r in maal.items() if k in steder and (bare is None or k in bare)}
        if not maal or dato < grense:
            continue
        try:
            fil = last_ned(sti, dato, arg.mappe)
            annonser, valutaer = les_annonser(fil, dato, UTELAT.get(navn))
        except (requests.RequestException, RuntimeError, OSError, EOFError, csv.Error) as e:
            print(f"{navn}: feilet ({e})", flush=True)
            feil += 1
            continue
        for sted, radius in maal.items():
            tall = regn_ut(annonser, steder[sted], radius)
            if not tall:
                print(f"{sted}: for få annonser med pris", flush=True)
                continue
            ut[sted] = {"snapshot": dato, "dataset": navn, **tall}
            print(sted, valutaer, json.dumps(tall), flush=True)
        if arg.slett:
            fil.unlink(missing_ok=True)

    if not ut:
        print("Ingen steder, skriver ikke fil")
        return 1
    skriv_json("airbnb.json", {
        "updated": naa_iso(), "source": "Inside Airbnb", "license": LISENS, "sourceUrl": KILDE,
        "places": {k: ut[k] for k in steder if k in ut},
    })
    print(f"{len(ut)} av {len(steder)} steder, {feil} datasett feilet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
