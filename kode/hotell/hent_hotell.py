"""Henter hotellpriser og skriver data/hotell.json.

Kilde: Xotelo (gratis, ingen nøkkel; TripAdvisor-lister og priser fra Booking.com, Expedia, Agoda m.fl.).
Stedsnøkkel per by: satt manuelt i MANUELLE_STEDER, ellers TripAdvisor-ID fra Wikidata (P3134).
Bare hoteller med bekreftet 4 eller 5 stjerner brukes (kode/hotell/stjerner.json, laget av hent_stjerner.py).

Hotellutvalg og prisnivå (se også kode/SPESIFIKASJON.md):
  * Egnet hotell: bekreftet minst 4 stjerner, TripAdvisor-vurdering ≥ 4,0, minst 30 anmeldelser (10 der færre enn 6 hoteller
    klarer 30), ikke hostel/gjestehus/B&B/leilighet/camping, innen 25 km fra stedets koordinat.
  * Pool per by: opptil 12 egnede hoteller fra Xotelo /list (sortering «best_value»).
  * Prisnivå regnes fra egne observerte priser, aldri gjettet: for hver måned deles hvert hotells
    pris på medianen blant pool-hotellene med pris samme måned. Hotellets prisindeks er medianen av
    disse forholdstallene. Hotellene sorteres på indeks og deles i tertiler:
    nederste tredjedel = «budsjett», midterste = «middels», øverste = «hoy» (vises som «Høy»).
    Med færre enn 3 hoteller med pris kan nivåene ikke skilles; da er alle «middels».

Plan for hver kjøring:
  1. Klargjør byer som mangler stedsnøkkel eller har eldre hotell-liste enn 30 dager.
     Bare Xotelo /list (2 kall per by). Høyst 25 % av tidsbudsjettet.
  2. Prissjekk, de neste 12 månedene, to prøver per by og måned:
       helg:    fredag–søndag midt i måneden (første fredag fra og med den 13.)
       hverdag: tirsdag–torsdag samme uke (fredagen + 4 dager)
     Helg: per by-måned sjekkes 2 hoteller per prisnivå, pluss opptil 4 hoteller som ikke har fått
     pris ennå (slik får nye hoteller et nivå). Hverdag: 2 hoteller per prisnivå (nivåene kommer fra
     helgeprisene; byer uten nivå ennå venter). Alle by-måneder (begge prøvetyper) tas i rekkefølge
     «aldri sjekket» -> «eldst sjekket»; gamle verdier beholdes med dato
     (kode/hotell/observasjoner.json og observasjoner_hverdag.json).
  3. Skriver data/hotell.json, historikk (hotels: by|YYYY-MM|nivå og by|YYYY-MM|nivå|hverdag) og status.

Alle kall har kort tidsgrense, kilden gir opp etter få feil på rad, og ingen kall startes etter
--maks-minutter (også under klargjøringen).

Kjør fra repo-roten:
  python kode/hotell/hent_hotell.py                 # vanlig jobb (standardgrenser)
  python kode/hotell/hent_hotell.py --test          # 8 testbyer
  python kode/hotell/hent_hotell.py --maks-kall 300 --byer lisboa,roma
  python kode/hotell/hent_hotell.py --byer kotor --utdata /tmp/hotelltest   # lokal test, rører ikke data/
"""
from __future__ import annotations

import argparse
import json
import shutil
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FuturesTimeout
from datetime import date, timedelta
from pathlib import Path

HER = Path(__file__).resolve().parent
sys.path.insert(0, str(HER.parent))
sys.path.insert(0, str(HER))

from felles import lagring, valuta  # noqa: E402
import kilder  # noqa: E402
import koble  # noqa: E402
import moms  # noqa: E402

CACHE = HER / "cache.json"
STJERNER = HER / "stjerner.json"      # by -> {hotellnøkkel: stjerner}, bare bekreftet ≥ MIN_STJERNER
OBS = HER / "observasjoner.json"            # helgeprøver (fre–søn)
OBS_HV = HER / "observasjoner_hverdag.json"  # hverdagsprøver (tir–tor), samme format

FORMAT = 3                  # cache-format; byer med eldre format (uten stjernekrav) klargjøres på nytt
MIN_STJERNER = 4
NIVAAER = ("budsjett", "middels", "hoy")
MIN_VURDERING = 4.0
MIN_ANMELDELSER = 30
MIN_ANMELDELSER_SMAA = 10   # brukes der færre enn MIN_EGNET hoteller har 30 anmeldelser
MIN_EGNET = 6
POOL = 12                   # hoteller per by
MAKS_AVSTAND_KM = 25
NYE_PER_MND = 4             # hoteller uten pris som prøves per by-måned
DOD_ETTER = 3               # hotell uten pris i noen måned og «uten tilbud» i så mange måneder prøves ikke mer
LISTE_MAKS_ALDER = 30       # dager før hotell-lista per by hentes på nytt
OBS_MAKS_ALDER = 60         # dager en enkeltpris beholdes uten ny sjekk
MAKS_NATTPRIS = 30000       # NOK per rom per natt; høyere regnes som feil/avvik
AVVIK_FAKTOR = 4            # pris over 4 × medianen av de andre samme måned regnes som avvik
UTELAT_TYPER = ("hostel", "condominium", "campground", "vacation", "apartment", "guest house", "bed and breakfast",
                "b&b", "farmhouse", "cottage")
UTELAT_NAVN = ("hostel", "hostal", "guesthouse", "guest house", "bed & breakfast", "bed and breakfast")

MANUELLE_STEDER: dict[str, str] = {
    # sjekket mot Xotelo 2026-12-20 (hotellene ligger nær katalogens koordinat)
    "stockholm": "g189852", "kobenhavn": "g189541", "reykjavik": "g189970", "london": "g186338",
    "edinburgh": "g186525", "dublin": "g186605", "paris": "g187147", "amsterdam": "g188590", "nice": "g187234",
    "chamonix": "g187261", "berlin": "g187323", "wien": "g190454", "praha": "g274707", "krakow": "g274772",
    "budapest": "g274887", "tallinn": "g274958", "lisboa": "g189158", "porto": "g189180", "algarve": "g189112",
    "barcelona": "g187497", "sevilla": "g187443", "malaga": "g187438", "mallorca": "g187463", "madeira": "g189167",
    "azorene": "g189135", "roma": "g187791", "firenze": "g187895", "toscana": "g187902", "venezia": "g187870",
    "amalfi": "g187779", "sicilia": "g187892", "malta": "g190328", "athen": "g189400", "kreta": "g189415",
    "santorini": "g189433", "rhodos": "g189449", "pafos": "g190384", "dubrovnik": "g295371", "split": "g295370",
    "istanbul": "g293974", "antalya": "g297962", "tenerife": "g187479", "las-palmas": "g187472",
    # Steder uten TripAdvisor-ID i Wikidata, funnet via TripAdvisor-URL-er og sjekket mot Xotelo /list
    # 2026-12-20 (hotellene ligger i byen; median avstand til katalogens koordinat i parentes).
    # For regioner er det valgt én konkret base der folk faktisk bor:
    "provence": "g187212",      # Avignon (1,0 km) – katalogens koordinat er Avignon; ~220 overnattingssteder
    "dolomittene": "g194841",   # Ortisei / St. Ulrich, Val Gardena (0,8 km) – hovedbyen i dalen; ~210 steder
    "cinque-terre": "g187820",  # Monterosso al Mare (5 km) – største landsby, flest hoteller og eneste sandstrand
    "lofoten": "g227941",       # Svolvær (0,7 km) – største by og flyplass/hurtigrute-knutepunkt; ~33 steder
    "gran-canaria": "g562819",  # Maspalomas / Playa del Inglés (0,7 km) – der badeturistene bor (Las Palmas er 45 km unna)
    "interlaken": "g188081",    # Interlaken (0,9 km)
    "zermatt": "g188098",       # Zermatt (sentrum)
    "st-anton": "g608676",      # St. Anton am Arlberg (1,1 km)
    "val-thorens": "g196716",   # Val Thorens (0,4 km)
    "are": "g670155",           # Åre inkl. Duved (4 km)
    "kotor": "g295381",         # Kotor by (0,6 km); «Kotor Municipality» g2558165 er hele kommunen
    # Nye steder 2026-12-20 (runde 2). Nøkkel fra TripAdvisor-URL-er (LocalMaps/Hotels-g…) eller Wikidata P3134,
    # sjekket mot Xotelo /list: antall i lista, median avstand fra katalogens koordinat, og hotellnavn.
    "helsinki": "g189934",      # Helsinki (1,0 km), 240 steder
    "rovaniemi": "g189922",     # Rovaniemi (1,2 km), 188 steder
    "levi": "g677549",          # Levi (1,2 km), 76 steder – Break Sokos Levi, Levi Hotel Spa
    "saariselka": "g667560",    # Saariselkä (0,7 km), 54 steder – Star Arctic Hotel
    "goteborg": "g189894",      # Göteborg (1,8 km), 167 steder (Wikidata-ID-ene g615423/g237675 er tomme)
    "inverness": "g186543",     # Inverness (0,9 km), 412 steder
    "brussel": "g188644",       # Brussel (0,9 km), 849 steder
    "bordeaux": "g187079",      # Bordeaux (2,9 km), 561 steder
    "lyon": "g187265",          # Lyon (1,6 km), 362 steder
    "korsika": "g187140",       # Ajaccio (2,0 km), 78 steder
    "munchen": "g187309",       # München (1,7 km), 771 steder
    "hamburg": "g187331",       # Hamburg (1,6 km), 787 steder
    "salzburg": "g190441",      # Salzburg (1,3 km), 344 steder
    "innsbruck": "g190445",     # Innsbruck (1,4 km), 184 steder (g190438 er et annet sted)
    "ljubljana": "g274873",     # Ljubljana (0,9 km), 571 steder
    "riga": "g274967",          # Riga (0,8 km), 604 steder
    "vilnius": "g274951",       # Vilnius (1,5 km), 502 steder
    "warszawa": "g274856",      # Warszawa (1,7 km), 1578 steder
    "gdansk": "g274725",        # Gdańsk (0,7 km), 1219 steder
    "bratislava": "g274924",    # Bratislava (1,1 km), 339 steder
    "madrid": "g187514",        # Madrid (1,1 km), 2525 steder
    "valencia": "g187529",      # Valencia (1,7 km), 1067 steder
    "ibiza": "g187460",         # Ibiza-øya (12,8 km; hele øya, 25 km-grensen tar bort det fjerneste), 827 steder
    "menorca": "g642211",       # Maó (0,7 km), 29 steder
    "lanzarote": "g187477",     # Lanzarote-øya (12,4 km fra Puerto del Carmen), 889 steder
    "fuerteventura": "g580322", # Corralejo (1,0 km), 216 steder
    "milano": "g187849",        # Milano (2,5 km), 2043 steder
    "bologna": "g187801",       # Bologna (1,4 km), 1142 steder
    "sardinia": "g187883",      # Olbia (0,8 km), 465 steder
    "palermo": "g187890",       # Palermo (0,6 km), 2052 steder
    "como": "g187835",          # Como by (0,7 km), 308 steder
    "puglia": "g635875",        # Polignano a Mare (0,6 km), 360 steder
    "korfu": "g189458",         # Korfu-øya (9,8 km fra Kerkyra), 2822 steder
    "zakynthos": "g189462",     # Zakynthos-øya (5,4 km), 1617 steder
    "bodrum": "g298658",        # Bodrum by (1,1 km), 605 steder
    "tirana": "g294446",        # Tirana (1,0 km), 992 steder
    "sarande": "g303165",       # Sarandë (1,9 km), 2220 steder
    "bansko": "g318870",        # Bansko (1,5 km), 494 steder
}

TESTBYER = [
    {"id": "lisboa", "name": "Lisboa", "country": "Portugal", "lat": 38.72, "lon": -9.14},
    {"id": "barcelona", "name": "Barcelona", "country": "Spania", "lat": 41.39, "lon": 2.17},
    {"id": "roma", "name": "Roma", "country": "Italia", "lat": 41.90, "lon": 12.50},
    {"id": "paris", "name": "Paris", "country": "Frankrike", "lat": 48.857, "lon": 2.352},
    {"id": "praha", "name": "Praha", "country": "Tsjekkia", "lat": 50.088, "lon": 14.42},
    {"id": "las-palmas", "name": "Las Palmas", "country": "Spania", "lat": 28.12, "lon": -15.43},
    {"id": "chamonix", "name": "Chamonix", "country": "Frankrike", "lat": 45.924, "lon": 6.87},
    {"id": "dubrovnik", "name": "Dubrovnik", "country": "Kroatia", "lat": 42.65, "lon": 18.09},
]

# Engelske/lokale navn hjelper når katalogen bruker norske navn (Roma -> Rome).
EKSTRA_NAVN = {"lisboa": ["Lisbon"], "roma": ["Rome"], "praha": ["Prague"], "las-palmas": ["Las Palmas de Gran Canaria"],
               # regioner: navnet på basen (brukes når stedet slås opp i Wikidata)
               "provence": ["Avignon"], "dolomittene": ["Ortisei", "St. Ulrich", "Val Gardena", "Gröden"],
               "cinque-terre": ["Monterosso al Mare", "Monterosso"], "lofoten": ["Svolvær", "Svolvaer"],
               "gran-canaria": ["Maspalomas", "Playa del Inglés"], "are": ["Åre", "Are"], "st-anton": ["St. Anton"]}


def logg(*a) -> None:
    print(*a, flush=True)


def les(sti: Path, standard):
    if sti.exists():
        with open(sti, encoding="utf-8") as f:
            return json.load(f)
    return standard


def skriv_linjevis(sti: Path, d: dict) -> None:
    """Én by per linje: lesbare git-differ uten stor fil."""
    tmp = sti.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("{\n")
        nokler = list(d)
        for i, k in enumerate(nokler):
            komma = "," if i < len(nokler) - 1 else ""
            f.write(f" {json.dumps(k, ensure_ascii=False)}: "
                    f"{json.dumps(d[k], ensure_ascii=False, separators=(',', ':'))}{komma}\n")
        f.write("}\n")
    tmp.replace(sti)


def dager_siden(iso: str | None, idag: date) -> int:
    if not iso:
        return 10 ** 6
    return (idag - date.fromisoformat(iso[:10])).days


# ------------------------------------------------------------------ datoer

def prove_helg(aar: int, mnd: int) -> date:
    """Første fredag fra og med den 13. i måneden (alltid 13.–19.)."""
    d = date(aar, mnd, 13)
    return d + timedelta(days=(4 - d.weekday()) % 7)


def prove_datoer(fre: date, typ: str) -> tuple[date, date]:
    """Inn- og utsjekk for prøven: helg = fre–søn, hverdag = tir–tor samme uke (17.–23., alltid samme måned)."""
    inn = fre if typ == "helg" else fre + timedelta(days=4)
    return inn, inn + timedelta(days=2)


def maaneder(idag: date, antall: int = 12) -> list[tuple[str, date]]:
    ut = []
    aar, mnd = idag.year, idag.month
    while len(ut) < antall:
        fre = prove_helg(aar, mnd)
        if fre >= idag + timedelta(days=2):
            ut.append((f"{aar}-{mnd:02d}", fre))
        mnd += 1
        if mnd > 12:
            aar, mnd = aar + 1, 1
    return ut


# ------------------------------------------------------------------ klargjøring av byer

def finn_stedsnokkel(by: dict, wd: kilder.Klient, xo: kilder.Klient) -> tuple[str | None, str | None, list]:
    """(location_key, wikidata-id, første side av hotell-lista) eller (None, None, [])."""
    navn = [by["name"]] + EKSTRA_NAVN.get(by["id"], [])
    valg = [(MANUELLE_STEDER[by["id"]], None)] if by["id"] in MANUELLE_STEDER else []
    if not valg:
        kand = kilder.wikidata_steder(wd, by["lat"], by["lon"], 25)
        for n in navn:
            k = koble.velg_sted(n, kand)
            if k and ("g" + k["ta"], k["wikidata"]) not in valg:
                valg.append(("g" + k["ta"], k["wikidata"]))
    for nokkel, qid in valg[:3]:
        res = kilder.xotelo_liste(xo, nokkel, 0, 100)
        liste = (res or {}).get("list") or []
        avst = sorted(koble.avstand_m(by["lat"], by["lon"], h["geo"]["latitude"], h["geo"]["longitude"]) / 1000
                      for h in liste if h.get("geo"))
        if avst and avst[len(avst) // 2] < 40:
            return nokkel, qid, liste
        logg(f"  {by['id']}: {nokkel} forkastet (median avstand {avst[len(avst) // 2] if avst else '?'} km)")
    return None, None, []


def manuell_endret(by_id: str, post: dict) -> bool:
    """True når MANUELLE_STEDER har en nøkkel for byen som cachen ikke bruker ennå."""
    m = MANUELLE_STEDER.get(by_id)
    return bool(m) and post.get("locationKey") != m


def egnet(h: dict, by: dict, min_anm: int) -> bool:
    rs = h.get("review_summary") or {}
    typ = (h.get("accommodation_type") or "").lower()
    geo = h.get("geo") or {}
    if geo.get("latitude") is None or geo.get("longitude") is None or not h.get("key"):
        return False
    naer = koble.avstand_m(by["lat"], by["lon"], geo["latitude"], geo["longitude"]) <= MAKS_AVSTAND_KM * 1000
    return ((rs.get("rating") or 0) >= MIN_VURDERING and (rs.get("count") or 0) >= min_anm
            and not any(t in typ for t in UTELAT_TYPER)
            and not any(t in (h.get("name") or "").lower() for t in UTELAT_NAVN) and naer)


def bygg_pool(by: dict, liste: list[dict], har_obs: set[str]) -> tuple[list[dict], int, int]:
    """Opptil POOL egnede hoteller. Hoteller med priser fra før går først (gjenbruk), så Xotelos rekkefølge."""
    stjerner = les(STJERNER, {}).get(by["id"], {})
    liste = [h for h in liste if stjerner.get(h.get("key"), 0) >= MIN_STJERNER]
    min_anm = MIN_ANMELDELSER
    kand = [dict(h, rank=i) for i, h in enumerate(liste) if egnet(h, by, min_anm)]
    if len(kand) < MIN_EGNET:
        min_anm = MIN_ANMELDELSER_SMAA
        kand = [dict(h, rank=i) for i, h in enumerate(liste) if egnet(h, by, min_anm)]
    kand.sort(key=lambda h: (h["key"] not in har_obs, h["rank"]))
    # samme hotell kan ligge i lista under to nøkler
    unike = {}
    for h in kand:
        unike.setdefault(h["name"], h)
    kand = list(unike.values())
    pool = [{
        "key": h["key"], "name": h["name"], "stars": stjerner[h["key"]],
        "rating": h["review_summary"]["rating"], "reviews": h["review_summary"]["count"],
        "url": h["url"], "type": h.get("accommodation_type"), "rank": h["rank"],
    } for h in kand[:POOL]]
    return pool, len(kand), min_anm


def klargjor_by(by: dict, post: dict, wd, xo, har_obs: set[str], idag: date) -> None:
    iso = idag.isoformat()
    liste: list = []
    if manuell_endret(by["id"], post) or post.get("format") != FORMAT:
        # ny/endret manuell stedsnøkkel eller gammelt format: klargjøres på nytt
        for k in ("wikidata", "hotellerHentet", "stjernerHentet", "hoteller", "dekning", "klasse0", "merknad"):
            post.pop(k, None)
        if manuell_endret(by["id"], post):
            post.pop("locationKey", None)
    if not post.get("locationKey"):
        nokkel, qid, liste = finn_stedsnokkel(by, wd, xo)
        post["stedSjekket"] = iso
        if not nokkel:
            post["merknad"] = "fant ikke TripAdvisor-sted"
            logg(f"  {by['id']}: fant ikke TripAdvisor-sted")
            return
        post.update(locationKey=nokkel, wikidata=qid)
    if not liste:
        res = kilder.xotelo_liste(xo, post["locationKey"], 0, 100)
        if res is None:
            logg(f"  {by['id']}: Xotelo svarte ikke; prøver igjen neste kjøring")
            return
        liste = res.get("list") or []
    for fra in (100, 200):
        if len(liste) < fra:
            break
        res2 = kilder.xotelo_liste(xo, post["locationKey"], fra, 100)
        if res2 is None:
            logg(f"  {by['id']}: Xotelo svarte ikke; prøver igjen neste kjøring")
            return
        liste = liste + (res2.get("list") or [])
    pool, n_egnet, min_anm = bygg_pool(by, liste, har_obs)
    post.update(format=FORMAT, hotellerHentet=iso, hoteller=pool,
                dekning={"iLista": len(liste), "egnet": n_egnet, "minAnmeldelser": min_anm})
    if not pool:
        post["merknad"] = "ingen hoteller funnet"
        logg(f"  {by['id']}: ingen hoteller funnet (minst {MIN_STJERNER} stjerner, vurdering ≥ {MIN_VURDERING}, ≥ {min_anm} anmeldelser)")
    else:
        post.pop("merknad", None)
        logg(f"  {by['id']}: {post['locationKey']}, {len(liste)} i lista, {n_egnet} egnet, pool {len(pool)}")


# ------------------------------------------------------------------ prisnivå

def priser_per_hotell(pool: dict, mob: dict) -> dict[str, dict[str, int]]:
    """Pris per hotell per måned. Avvik tas ut: over MAKS_NATTPRIS, eller over AVVIK_FAKTOR × medianen
    av de andre hotellenes pris samme måned (krever minst 2 andre). Typisk et tilbud som bare gjelder
    suite eller minimumsopphold, ikke en vanlig helg."""
    ut: dict[str, dict[str, int]] = {}
    for m, mo in mob.items():
        rad = {k: pris for k, (pris, _d) in mo.get("p", {}).items()
               if pris is not None and k in pool and pris <= MAKS_NATTPRIS}
        for k, pris in rad.items():
            andre = [p for k2, p in rad.items() if k2 != k]
            if len(andre) >= 2 and pris > AVVIK_FAKTOR * statistics.median(andre):
                continue
            ut.setdefault(k, {})[m] = pris
    return ut


def beregn_nivaaer(priser: dict[str, dict[str, int]]) -> tuple[dict[str, str], dict[str, float]]:
    """Prisnivå per hotell fra observerte priser: tertiler av relativ prisindeks (se modulteksten)."""
    if not priser:
        return {}, {}
    per_mnd: dict[str, list[int]] = {}
    for pr in priser.values():
        for m, p in pr.items():
            per_mnd.setdefault(m, []).append(p)
    med_mnd = {m: statistics.median(v) for m, v in per_mnd.items() if len(v) >= 2}
    alle = [p for v in per_mnd.values() for p in v]
    med_alle = statistics.median(alle)
    indeks = {}
    for k, pr in priser.items():
        forhold = [p / med_mnd[m] for m, p in pr.items() if m in med_mnd]
        indeks[k] = statistics.median(forhold) if forhold else statistics.mean(pr.values()) / med_alle
    rekke = sorted(indeks, key=lambda k: (indeks[k], k))
    n = len(rekke)
    if n < 3:
        return {k: "middels" for k in rekke}, indeks
    return {k: NIVAAER[min(2, i * 3 // n)] for i, k in enumerate(rekke)}, indeks


# ------------------------------------------------------------------ prissjekk

def velg_hoteller(pool: list[dict], nivaa: dict[str, str], mob: dict, m: str, per_nivaa: int,
                  forsok_nye: dict[str, int]) -> list[dict]:
    """Hoteller som sjekkes for én by-måned: per_nivaa per prisnivå + noen uten pris ennå."""
    p = mob.get(m, {}).get("p", {})
    valgt = []
    for nv in NIVAAER:
        i_nivaa = [h for h in pool if nivaa.get(h["key"]) == nv]
        i_nivaa.sort(key=lambda h: (p.get(h["key"], [None, ""])[1], h["rank"]))
        valgt += i_nivaa[:per_nivaa]
    # hoteller uten noen pris ennå: de som er prøvd færrest ganger først; «døde» hoppes over
    uten_tilbud = {}
    for mo in mob.values():
        for k, (pris, _d) in mo.get("p", {}).items():
            if pris is None:
                uten_tilbud[k] = uten_tilbud.get(k, 0) + 1
    nye = [h for h in pool if h["key"] not in nivaa and h["key"] not in p
           and uten_tilbud.get(h["key"], 0) < DOD_ETTER]
    nye.sort(key=lambda h: (forsok_nye.get(h["key"], 0) + uten_tilbud.get(h["key"], 0), h["rank"]))
    for h in nye[:NYE_PER_MND]:
        forsok_nye[h["key"]] = forsok_nye.get(h["key"], 0) + 1
        valgt.append(h)
    return valgt


def velg_hverdag(pool: list[dict], nivaa: dict[str, str], mob_hv: dict, mob_helg: dict, m: str,
                 per_nivaa: int) -> list[dict]:
    """Hoteller for hverdagsprøven én by-måned: per_nivaa per prisnivå. Nivåene kommer fra helgeprisene.
    Hoteller med helgepris samme måned går først (da kan siden blande helg og hverdag for samme hotell),
    så de som er eldst sjekket på hverdag. Byer uten nivå ennå får ingen hverdagsprøve."""
    p_hv = mob_hv.get(m, {}).get("p", {})
    p_helg = mob_helg.get(m, {}).get("p", {})
    valgt = []
    for nv in NIVAAER:
        i_nivaa = [h for h in pool if nivaa.get(h["key"]) == nv]
        i_nivaa.sort(key=lambda h: ((p_helg.get(h["key"]) or [None])[0] is None,
                                    p_hv.get(h["key"], [None, ""])[1], h["rank"]))
        valgt += i_nivaa[:per_nivaa]
    return valgt


def historikk_med_moms(landkoder: dict[str, str]) -> None:
    """Engangsjobb: prisloggen før 2026-12-25 var uten moms. Regnes om så kurven ikke får et falskt hopp."""
    hist = lagring.les_json("historikk.json")
    if not hist or hist.get("hotelsInclTax"):
        return
    for nokkel, rekke in (hist.get("hotels") or {}).items():
        by_id = nokkel.split("|")[0]
        if by_id in landkoder:
            f = 1 + moms.sats(by_id, landkoder[by_id]) / 100
            for punkt in rekke:
                punkt[1] = round(punkt[1] * f)
    hist["hotelsInclTax"] = True
    lagring.skriv_json("historikk.json", hist, kompakt=True)
    logg("Prisloggen for hotell er regnet om til pris med moms")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maks-kall", type=int, default=2000, help="maks pris-kall mot Xotelo per kjøring")
    ap.add_argument("--maks-minutter", type=float, default=35, help="tidsbudsjett for hele kjøringen")
    ap.add_argument("--maks-nye-byer", type=int, default=60, help="maks byer som klargjøres per kjøring")
    ap.add_argument("--per-nivaa", type=int, default=2, help="hoteller per prisnivå per by-måned (helg)")
    ap.add_argument("--per-nivaa-hverdag", type=int, default=2,
                    help="hoteller per prisnivå per by-måned for hverdagsprøven (0 = ingen hverdagsprøver)")
    ap.add_argument("--parallell", type=int, default=3, help="samtidige kall mot Xotelo")
    ap.add_argument("--pause", type=float, default=0.4, help="sekunder mellom hvert kall som startes")
    ap.add_argument("--test", action="store_true", help="bruk 8 innebygde testbyer")
    ap.add_argument("--byer", default="", help="kommaseparerte by-id-er (begrenser utvalget)")
    ap.add_argument("--utdata", default="", help="lokal test: skriv hotell.json, historikk, status og "
                                                 "observasjoner til denne mappa i stedet for data/ og kode/hotell/")
    a = ap.parse_args()

    if a.utdata:
        # Kopierer inn dagens filer så testen bygger videre på dem, men data/ og kode/hotell/ røres ikke.
        global OBS, OBS_HV, CACHE
        ut = Path(a.utdata).resolve()
        ut.mkdir(parents=True, exist_ok=True)
        for navn in ("destinasjoner.json", "hotell.json", "historikk.json", "status.json"):
            if (lagring.DATA / navn).exists() and not (ut / navn).exists():
                shutil.copyfile(lagring.DATA / navn, ut / navn)
        for sti in (OBS, OBS_HV, CACHE):
            if sti.exists() and not (ut / sti.name).exists():
                shutil.copyfile(sti, ut / sti.name)
        lagring.DATA = ut
        OBS = ut / OBS.name
        OBS_HV = ut / OBS_HV.name
        CACHE = ut / CACHE.name
        logg(f"Testmodus: skriver til {ut}")

    start = time.monotonic()
    frist = start + a.maks_minutter * 60
    idag = date.today()
    iso = idag.isoformat()

    if a.test:
        byer = TESTBYER
    else:
        katalog = lagring.les_json("destinasjoner.json") or {}
        byer = [d for d in katalog.get("destinations", []) if d.get("lat") is not None]
        if not byer:
            logg("Fant ikke data/destinasjoner.json; bruker testbyene.")
            byer = TESTBYER
    if a.byer:
        valgte = set(a.byer.split(","))
        byer = [b for b in byer if b["id"] in valgte]
    logg(f"Hotell: {len(byer)} byer, budsjett {a.maks_kall} kall / {a.maks_minutter:.0f} min")

    cache = les(CACHE, {})
    obs = les(OBS, {})
    obs_hv = les(OBS_HV, {})
    obs_typ = {"helg": obs, "hverdag": obs_hv}

    prep_frist = start + a.maks_minutter * 60 * 0.25
    xo = kilder.Klient("xotelo", pause=a.pause, maks_feil_paa_rad=8, tidsavbrudd=20, frist=prep_frist)
    wd = kilder.Klient("wikidata", pause=1.5, maks_feil_paa_rad=3, tidsavbrudd=20, frist=prep_frist)

    # 1) Klargjøring: aldri klargjort først, så eldste liste. Høyst 25 % av tiden.
    def trenger(b):
        p = cache.get(b["id"], {})
        if manuell_endret(b["id"], p) or (p.get("locationKey") and p.get("format") != FORMAT):
            return True
        if not p.get("locationKey"):
            return dager_siden(p.get("stedSjekket"), idag) >= 7
        return dager_siden(p.get("hotellerHentet"), idag) >= LISTE_MAKS_ALDER

    ko = sorted([b for b in byer if trenger(b)],
                key=lambda b: (bool(cache.get(b["id"], {}).get("hoteller")), cache.get(b["id"], {}).get("hotellerHentet", "")))
    klargjort = 0
    for b in ko[: a.maks_nye_byer]:
        if time.monotonic() > prep_frist or xo.stoppet:
            break
        post = cache.setdefault(b["id"], {})
        post["name"] = b["name"]
        har_obs = {k for mo in obs.get(b["id"], {}).values() for k, v in mo.get("p", {}).items() if v[0] is not None}
        try:
            klargjor_by(b, post, wd, xo, har_obs, idag)
        except kilder.TidenUte:
            logg("  tiden for klargjøring er brukt opp")
            break
        except kilder.KildeStoppet as e:
            logg(f"  kilden {e} stoppet under klargjøring")
            if xo.stoppet:
                break
        klargjort += 1
        skriv_linjevis(CACHE, cache)
    logg(f"Klargjort {klargjort} av {len(ko)} byer på {(time.monotonic() - start) / 60:.1f} min "
         f"(Xotelo {xo.kall} kall, Wikidata {wd.kall})")

    # 2) Prissjekk: helg (fre–søn) og hverdag (tir–tor) per by-måned
    xo.frist = frist
    mnd_liste = maaneder(idag)
    gyldige = {m for m, _ in mnd_liste}
    for ob in obs_typ.values():
        for by_id in list(ob):
            for m in list(ob[by_id]):
                if m not in gyldige:
                    del ob[by_id][m]

    typer = ("helg", "hverdag") if a.per_nivaa_hverdag > 0 else ("helg",)
    jobber = []
    for i, b in enumerate(byer):
        pool = cache.get(b["id"], {}).get("hoteller") or []
        if not pool or cache.get(b["id"], {}).get("format") != FORMAT:
            continue
        for mi, (m, fre) in enumerate(mnd_liste):
            for ti, typ in enumerate(typer):
                sist = obs_typ[typ].get(b["id"], {}).get(m, {}).get("checked", "")
                # aldri sjekket først, så eldst sjekket, så nærmeste måned (helg før hverdag); byene roteres per dag
                jobber.append(((sist, mi, ti, (i + idag.toordinal()) % len(byer)), b, m, fre, typ, pool))
    jobber.sort(key=lambda j: j[0])

    nivaa_per_by: dict[str, dict[str, str]] = {}
    forsok_nye: dict[str, dict[str, int]] = {}
    oppgaver = []
    for _, b, m, fre, typ, pool in jobber:
        if b["id"] not in nivaa_per_by:
            pmap = {h["key"]: h for h in pool}
            nivaa_per_by[b["id"]] = beregn_nivaaer(priser_per_hotell(pmap, obs.get(b["id"], {})))[0]
        if typ == "helg":
            valgte = velg_hoteller(pool, nivaa_per_by[b["id"]], obs.get(b["id"], {}), m, a.per_nivaa,
                                   forsok_nye.setdefault(b["id"], {}))
        else:
            valgte = velg_hverdag(pool, nivaa_per_by[b["id"]], obs_hv.get(b["id"], {}), obs.get(b["id"], {}), m,
                                  a.per_nivaa_hverdag)
        for h in valgte:
            oppgaver.append((b["id"], m, fre, typ, h))
        if len(oppgaver) >= a.maks_kall:
            break
    oppgaver = oppgaver[: a.maks_kall]
    eur = valuta.kurs("EUR")
    n_hv = sum(1 for o in oppgaver if o[3] == "hverdag")
    logg(f"Prissjekk: {len(oppgaver)} kall planlagt ({len(oppgaver) - n_hv} helg, {n_hv} hverdag; "
         f"{len(jobber)} by-måneder × prøvetyper totalt), EUR = {eur:.3f} NOK")

    resultat = []
    pris_start = time.monotonic()

    def kjor(o):
        by_id, m, fre, typ, h = o
        if time.monotonic() > frist or xo.stoppet:
            return None
        inn, ut = prove_datoer(fre, typ)
        try:
            r = kilder.xotelo_pris(xo, h["key"], inn.isoformat(), ut.isoformat())
        except kilder.KildeStoppet:
            return None
        return (o, r)

    # Hovedtråden venter aldri forbi fristen (+ litt slakk for kall som er i gang):
    # henger et kall, gis det opp og resten av kjøringen fullføres med det som er hentet.
    ex = ThreadPoolExecutor(max_workers=a.parallell)
    framtider = [ex.submit(kjor, o) for o in oppgaver]
    ferdig = 0
    try:
        for f in as_completed(framtider, timeout=max(1.0, frist - time.monotonic()) + 45):
            ferdig += 1
            svar = f.result()
            if svar:
                resultat.append(svar)
            if ferdig % 100 == 0:
                logg(f"  {ferdig}/{len(oppgaver)} ({(time.monotonic() - pris_start) / 60:.1f} min)")
    except FuturesTimeout:
        logg(f"  ga opp {len(oppgaver) - ferdig} kall som ikke ble ferdige innen fristen")
    ex.shutdown(wait=False, cancel_futures=True)
    tiden_ute = time.monotonic() > frist

    ok = tomme = feil = 0
    ok_typ = {"helg": 0, "hverdag": 0}
    endret: set[tuple[str, str, str]] = set()
    for (by_id, m, fre, typ, h), r in resultat:
        if r is False:
            feil += 1
            continue
        inn, ut = prove_datoer(fre, typ)
        mo = obs_typ[typ].setdefault(by_id, {}).setdefault(m, {"p": {}})
        mo.update(checked=iso, inn=inn.isoformat(), ut=ut.isoformat())
        pris = r[0]
        if pris is None:
            tomme += 1
            mo["p"][h["key"]] = [None, iso]
        else:
            ok += 1
            ok_typ[typ] += 1
            mo["p"][h["key"]] = [round(pris * eur), iso]
            endret.add((typ, by_id, m))
    # gamle enkeltpriser som ikke er sjekket på lenge, fjernes
    for ob in obs_typ.values():
        for by_id in ob:
            for m, mo in ob[by_id].items():
                mo["p"] = {k: v for k, v in mo["p"].items() if dager_siden(v[1], idag) <= OBS_MAKS_ALDER}
    skriv_linjevis(OBS, obs)
    skriv_linjevis(OBS_HV, obs_hv)
    pris_tid = time.monotonic() - pris_start
    logg(f"Priser: {ok} med pris ({ok_typ['helg']} helg, {ok_typ['hverdag']} hverdag), {tomme} uten tilbud, "
         f"{feil} feil på {pris_tid / 60:.1f} min{' (tidsbudsjettet brukt opp)' if tiden_ute else ''}")

    # 3) Utdata
    alle_ider = [b["id"] for b in (lagring.les_json("destinasjoner.json") or {}).get("destinations", [])] or [b["id"] for b in byer]
    for b in byer:
        if b["id"] not in alle_ider:
            alle_ider.append(b["id"])
    byer_ut = {}
    historikk = {}
    landkoder = {b["id"]: b.get("countryCode") for b in (lagring.les_json("destinasjoner.json") or {}).get("destinations", [])}
    historikk_med_moms(landkoder)

    def med_moms(priser: dict, sats: float) -> dict:
        # observasjonsfilene har prisene slik Xotelo gir dem (uten moms); alt som vises er med moms
        return {k: {m: round(p * (1 + sats / 100)) for m, p in pr.items()} for k, pr in priser.items()}

    for by_id in alle_ider:
        post = cache.get(by_id, {})
        if post.get("format") != FORMAT:
            continue
        pool = {h["key"]: h for h in post.get("hoteller") or []}
        mob = obs.get(by_id, {})
        if by_id not in landkoder:
            continue
        sats = moms.sats(by_id, landkoder[by_id])
        priser = med_moms(priser_per_hotell(pool, mob), sats)
        if not priser:
            continue
        nivaa, indeks = beregn_nivaaer(priser)
        # hverdagspriser bare for hoteller som har nivå (dvs. helgepris)
        mob_hv = obs_hv.get(by_id, {})
        priser_hv = {k: pr for k, pr in med_moms(priser_per_hotell(pool, mob_hv), sats).items() if k in nivaa}

        def per_maaned(pr_dict: dict, mo_dict: dict, typ: str):
            months, checked = {}, {}
            alle = {nv: [] for nv in NIVAAER}
            for m in sorted(mo_dict):
                per = {nv: [] for nv in NIVAAER}
                for k, pr in pr_dict.items():
                    if m in pr:
                        per[nivaa[k]].append(pr[m])
                        alle[nivaa[k]].append(pr[m])
                rad = {nv: round(statistics.median(v)) for nv, v in per.items() if v}
                if rad:
                    months[m] = rad
                    checked[m] = mo_dict[m]["checked"]
                    if mo_dict[m]["checked"] == iso and (typ, by_id, m) in endret:
                        for nv, v in rad.items():
                            historikk[f"{by_id}|{m}|{nv}" + ("|hverdag" if typ == "hverdag" else "")] = v
            return months, checked, alle

        months, checked, alle = per_maaned(priser, mob, "helg")
        months_hv, checked_hv, _ = per_maaned(priser_hv, mob_hv, "hverdag")
        by_level = {nv: {"median": round(statistics.median(v)), "min": min(v),
                         "n": sum(1 for k in priser if nivaa[k] == nv)}
                    for nv, v in alle.items() if v}
        # hverdag/helg for samme hotell og måned; medianen brukes der et hotell mangler hverdagspris
        forhold = [p / priser[k][m] for k, pr in priser_hv.items() for m, p in pr.items() if m in priser[k]]
        hotels = []
        for k, pr in priser.items():
            h = {"name": pool[k]["name"], "level": nivaa[k], "index": round(indeks[k], 2),
                 "stars": pool[k]["stars"],
                 "rating": pool[k]["rating"], "reviews": pool[k]["reviews"], "url": pool[k]["url"],
                 "prices": dict(sorted(pr.items()))}
            if k in priser_hv:
                h["pricesWeekday"] = dict(sorted(priser_hv[k].items()))
            hotels.append(h)
        hotels.sort(key=lambda h: (NIVAAER.index(h["level"]), h["index"]))
        byer_ut[by_id] = {"taxPct": sats, "byLevel": by_level, "months": months, "checked": checked,
                          "monthsWeekday": months_hv, "checkedWeekday": checked_hv,
                          # minst 5 par, og faktoren holdes mellom 0,6 og 1,4 så én dyr helg ikke drar alt
                          "weekdayFactor": (round(min(1.4, max(0.6, statistics.median(forhold))), 2)
                                            if len(forhold) >= 5 else None),
                          "weekdayPairs": len(forhold),
                          "hotels": hotels}

    gammel = lagring.les_json("hotell.json") or {}
    if not byer_ut and gammel.get("cities"):
        logg("Ingen nye data; beholder forrige data/hotell.json")
    else:
        lagring.skriv_json("hotell.json", {
            "updated": lagring.naa_iso(),
            "currency": "NOK",
            "taxIncluded": True,   # moms lagt til per land (kode/hotell/moms.py); faste byskatter er ikke med
            "source": "Xotelo (TripAdvisor)",
            "levels": {"budsjett": "nederste tredjedel", "middels": "midterste tredjedel", "hoy": "øverste tredjedel"},
            "levelMethod": "Tertiler av hotellets prisindeks i byen: hotellets pris delt på medianen blant byens "
                           "utvalgte hoteller samme måned, median over månedene. Utvalg: bekreftet minst 4 stjerner og TripAdvisor-vurdering ≥ 4,0.",
            "sample": "Fredag–søndag midt i måneden, 2 voksne, 1 rom, laveste pris blant bookingsidene",
            "sampleWeekday": "Tirsdag–torsdag samme uke, 2 voksne, 1 rom, laveste pris blant bookingsidene",
            "cities": byer_ut,
        })
    if historikk:
        lagring.logg_historikk("hotels", historikk)

    mangler = {}
    for b in byer:
        if b["id"] in byer_ut:
            continue
        post = cache.get(b["id"], {})
        if post.get("merknad"):
            mangler[b["id"]] = post["merknad"]
        elif post.get("format") != FORMAT or not post.get("locationKey"):
            mangler[b["id"]] = "ikke klargjort ennå"
        else:
            mangler[b["id"]] = "ingen pris funnet ennå"
    full_runde = sum(min(len(cache.get(b["id"], {}).get("hoteller") or []), a.per_nivaa * 3)
                     + min(len(cache.get(b["id"], {}).get("hoteller") or []), a.per_nivaa_hverdag * 3)
                     for b in byer) * len(mnd_liste)
    dekning_hv = sum(len(c["monthsWeekday"]) for c in byer_ut.values())
    lagring.oppdater_status("hotell", {
        "ok": (ok > 0 or not oppgaver) and not xo.stoppet,
        "cities": len(byer_ut),
        "checked": ok,
        "checkedWeekend": ok_typ["helg"],
        "checkedWeekday": ok_typ["hverdag"],
        "cityMonthsWeekday": dekning_hv,
        "noOffer": tomme,
        "errors": feil + xo.feil,
        "calls": xo.kall,
        "minutes": round((time.monotonic() - start) / 60, 1),
        "fullRoundCalls": full_runde,
        "missingCities": sorted(mangler),
        "missingReasons": mangler,
        "stopped": xo.stoppet,
        "timeUp": tiden_ute,
    })
    for by_id, grunn in sorted(mangler.items()):
        logg(f"  mangler {by_id}: {grunn}")
    logg(f"Ferdig på {(time.monotonic() - start) / 60:.1f} min: {len(byer_ut)} byer i hotell.json "
         f"({dekning_hv} by-måneder med hverdagspris), {len(historikk)} historikkpunkter. "
         f"Full runde ≈ {full_runde} kall.")
    return 0 if (ok > 0 or not oppgaver) else 1


if __name__ == "__main__":
    raise SystemExit(main())
