"""Henter hotellpriser og skriver data/hotell.json.

Kilde: Xotelo (gratis, ingen nøkkel; TripAdvisor-data og priser fra Booking.com, Expedia, Agoda m.fl.).
Stjerner: OpenStreetMap-taggen `stars`, koblet på navn og posisjon (Xotelo har ikke stjerner).
Stedsnøkkel per by: TripAdvisor-ID fra Wikidata (P3134), fordi Xotelos søk krever RapidAPI-konto.

Plan for hver kjøring:
  1. Klargjør byer som mangler stedsnøkkel eller har gammel hotell-liste (lagres i kode/hotell/cache.json).
  2. Prissjekk: én prøvehelg (fredag–søndag midt i måneden) per by og måned, de neste 12 månedene.
     Per by-måned sjekkes 2 hoteller i hver stjerneklasse 2–5. Jobbene tas i rekkefølge
     «aldri sjekket» -> «eldst sjekket», så en full runde går over noen dager og gamle verdier
     beholdes med dato til de blir sjekket på nytt (kode/hotell/observasjoner.json).
  3. Skriver data/hotell.json, historikk (hotels: by|YYYY-MM|stjerner) og status.

Kjør fra repo-roten:
  python kode/hotell/hent_hotell.py                 # daglig jobb (standardgrenser)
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
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

HER = Path(__file__).resolve().parent
sys.path.insert(0, str(HER.parent))
sys.path.insert(0, str(HER))

from felles import lagring, valuta  # noqa: E402
import kilder  # noqa: E402
import koble  # noqa: E402

CACHE = HER / "cache.json"
OBS = HER / "observasjoner.json"

KLASSER = (0, 2, 3, 4, 5)   # 0 = «uten stjerner»: brukes bare der få hoteller har stjerner i OSM (f.eks. Norge)
MIN_MED_STJERNER = 3          # færre hoteller med 2–5 stjerner enn dette → ta med klasse 0
MIN_VURDERING = 4.0
MIN_ANMELDELSER = 30
PER_KLASSE_I_POOL = 6
LISTE_MAKS_ALDER = 30       # dager før hotell-lista per by hentes på nytt
STJERNER_MAKS_ALDER = 90    # dager før OSM-stjerner hentes på nytt
OBS_MAKS_ALDER = 60         # dager en enkeltpris beholdes uten ny sjekk
UTELAT_TYPER = ("hostel", "condominium", "campground", "vacation", "apartment")

# Byer der Wikidata ikke gir riktig TripAdvisor-sted kan settes manuelt her: {"id": "g123456"}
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
               # regioner: navnet på basen (brukes når hotellnavn kobles mot OpenStreetMap)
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
    for nokkel, qid in valg:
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


def egnet(h: dict) -> bool:
    rs = h.get("review_summary") or {}
    typ = (h.get("accommodation_type") or "").lower()
    return ((rs.get("rating") or 0) >= MIN_VURDERING and (rs.get("count") or 0) >= MIN_ANMELDELSER
            and not any(t in typ for t in UTELAT_TYPER) and bool(h.get("geo")) and bool(h.get("key")))


def bygg_pool(by: dict, liste: list[dict], osm: list[dict]) -> tuple[list[dict], int]:
    navn = [by["name"]] + EKSTRA_NAVN.get(by["id"], [])
    kand = [dict(h, rank=i) for i, h in enumerate(liste) if egnet(h)]
    koble.sett_stjerner(kand, osm, navn)
    pool = []
    med_stjerner = sum(1 for h in kand if h["stars"] in (2, 3, 4, 5))
    for s in KLASSER:
        if s == 0:
            if med_stjerner >= MIN_MED_STJERNER:
                continue
            i_klasse = [h for h in kand if h["stars"] is None][:PER_KLASSE_I_POOL]
        else:
            i_klasse = [h for h in kand if h["stars"] == s][:PER_KLASSE_I_POOL]
        for h in i_klasse:
            pool.append({
                "key": h["key"], "name": h["name"], "stars": s,
                "rating": h["review_summary"]["rating"], "reviews": h["review_summary"]["count"],
                "url": h["url"], "type": h.get("accommodation_type"), "rank": h["rank"], "osm": h["osm"],
            })
    return pool, med_stjerner


def klargjor_by(by: dict, post: dict, wd, xo, osmk, idag: date) -> None:
    iso = idag.isoformat()
    liste: list = []
    if manuell_endret(by["id"], post):
        # ny/endret manuell stedsnøkkel: byen klargjøres på nytt fra bunnen av
        for k in ("locationKey", "wikidata", "hotellerHentet", "stjernerHentet", "hoteller", "dekning"):
            post.pop(k, None)
    if not post.get("locationKey"):
        nokkel, qid, liste = finn_stedsnokkel(by, wd, xo)
        post["stedSjekket"] = iso
        if not nokkel:
            logg(f"  {by['id']}: fant ikke TripAdvisor-sted")
            return
        post.update(locationKey=nokkel, wikidata=qid)
    if not liste:
        res = kilder.xotelo_liste(xo, post["locationKey"], 0, 100)
        liste = (res or {}).get("list") or []
    if not liste:
        logg(f"  {by['id']}: tom hotell-liste")
        return
    res2 = kilder.xotelo_liste(xo, post["locationKey"], 100, 100)
    liste = liste + ((res2 or {}).get("list") or [])
    # OSM-område: rundt egnede hoteller innen 25 km fra sentrum
    naer = [h for h in liste if egnet(h) and koble.avstand_m(by["lat"], by["lon"], h["geo"]["latitude"],
                                                             h["geo"]["longitude"]) < 25000]
    if not naer:
        logg(f"  {by['id']}: ingen hoteller med vurdering ≥ {MIN_VURDERING}")
        post.update(hotellerHentet=iso, hoteller=[])
        return
    lats = [h["geo"]["latitude"] for h in naer]
    lons = [h["geo"]["longitude"] for h in naer]
    osm = kilder.osm_overnatting(osmk, min(lats) - 0.003, min(lons) - 0.003, max(lats) + 0.003, max(lons) + 0.003)
    if osm is None:
        logg(f"  {by['id']}: OpenStreetMap svarte ikke; prøver igjen neste kjøring")
        return
    pool, med = bygg_pool(by, liste, osm)
    # dekning: hvor mange av de egnede hotellene som fikk stjerner (2–5) fra OSM
    post.update(hotellerHentet=iso, stjernerHentet=iso, hoteller=pool, klasse0=any(h["stars"] == 0 for h in pool),
                dekning={"egnet": sum(1 for h in liste if egnet(h)), "medStjerner": med})
    per = {s: sum(1 for h in pool if h["stars"] == s) for s in KLASSER}
    logg(f"  {by['id']}: {post['locationKey']}, {len(liste)} i lista, {len(naer)} egnet, pool {per}")


# ------------------------------------------------------------------ prissjekk

def velg_hoteller(pool: list[dict], obs_mnd: dict, per_klasse: int) -> list[dict]:
    p = obs_mnd.get("p", {})
    valgt = []
    for s in KLASSER:
        i_klasse = [h for h in pool if h["stars"] == s]
        i_klasse.sort(key=lambda h: (p.get(h["key"], [None, ""])[1], h["rank"]))
        valgt += i_klasse[:per_klasse]
    return valgt


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--maks-kall", type=int, default=2000, help="maks pris-kall mot Xotelo per kjøring")
    ap.add_argument("--maks-minutter", type=float, default=40, help="tidsbudsjett for hele kjøringen")
    ap.add_argument("--maks-nye-byer", type=int, default=20, help="maks byer som klargjøres per kjøring")
    ap.add_argument("--per-klasse", type=int, default=2, help="hoteller per stjerneklasse per by-måned")
    ap.add_argument("--parallell", type=int, default=3, help="samtidige kall mot Xotelo")
    ap.add_argument("--pause", type=float, default=0.4, help="sekunder mellom hvert kall som startes")
    ap.add_argument("--test", action="store_true", help="bruk 8 innebygde testbyer")
    ap.add_argument("--byer", default="", help="kommaseparerte by-id-er (begrenser utvalget)")
    ap.add_argument("--utdata", default="", help="lokal test: skriv hotell.json, historikk, status og "
                                                 "observasjoner til denne mappa i stedet for data/ og kode/hotell/")
    a = ap.parse_args()

    if a.utdata:
        # Kopierer inn dagens filer så testen bygger videre på dem, men data/ og observasjoner.json røres ikke.
        global OBS
        ut = Path(a.utdata).resolve()
        ut.mkdir(parents=True, exist_ok=True)
        for navn in ("destinasjoner.json", "hotell.json", "historikk.json", "status.json"):
            if (lagring.DATA / navn).exists() and not (ut / navn).exists():
                shutil.copyfile(lagring.DATA / navn, ut / navn)
        if OBS.exists() and not (ut / OBS.name).exists():
            shutil.copyfile(OBS, ut / OBS.name)
        lagring.DATA = ut
        OBS = ut / OBS.name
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

    xo = kilder.Klient("xotelo", pause=a.pause)
    wd = kilder.Klient("wikidata", pause=1.5, maks_feil_paa_rad=4)
    osmk = kilder.Klient("overpass", pause=5, maks_feil_paa_rad=3, tidsavbrudd=150)

    # 1) Klargjøring: aldri klargjort først, så eldste liste. Bruker høyst ~40 % av tiden.
    def trenger(b):
        p = cache.get(b["id"], {})
        if manuell_endret(b["id"], p):
            return True
        if not p.get("locationKey"):
            return dager_siden(p.get("stedSjekket"), idag) >= 7
        if p.get("hotellerHentet") and not p.get("hoteller") and p.get("klasse0") is None:
            return True  # tom pool fra før klasse 0 fantes: prøv igjen nå
        return (dager_siden(p.get("hotellerHentet"), idag) >= LISTE_MAKS_ALDER
                or dager_siden(p.get("stjernerHentet"), idag) >= STJERNER_MAKS_ALDER)

    ko = sorted([b for b in byer if trenger(b)],
                key=lambda b: (bool(cache.get(b["id"], {}).get("hoteller")), cache.get(b["id"], {}).get("hotellerHentet", "")))
    klargjort = 0
    prep_frist = start + a.maks_minutter * 60 * 0.4
    for b in ko[: a.maks_nye_byer]:
        if time.monotonic() > prep_frist or xo.stoppet:
            break
        post = cache.setdefault(b["id"], {})
        post["name"] = b["name"]
        try:
            klargjor_by(b, post, wd, xo, osmk, idag)
        except kilder.KildeStoppet as e:
            logg(f"  kilden {e} stoppet under klargjøring")
        klargjort += 1
        skriv_linjevis(CACHE, cache)
    logg(f"Klargjort {klargjort} byer på {(time.monotonic() - start) / 60:.1f} min "
         f"(Xotelo {xo.kall} kall, Overpass {osmk.kall}, Wikidata {wd.kall})")

    # 2) Prissjekk
    mnd_liste = maaneder(idag)
    gyldige = {m for m, _ in mnd_liste}
    for by_id in list(obs):
        for m in list(obs[by_id]):
            if m not in gyldige:
                del obs[by_id][m]

    jobber = []
    for i, b in enumerate(byer):
        pool = cache.get(b["id"], {}).get("hoteller") or []
        if not pool:
            continue
        for mi, (m, fre) in enumerate(mnd_liste):
            sist = obs.get(b["id"], {}).get(m, {}).get("checked", "")
            # aldri sjekket først, så eldst sjekket, så nærmeste måned; byene roteres per dag
            jobber.append(((sist, mi, (i + idag.toordinal()) % len(byer)), b, m, fre, pool))
    jobber.sort(key=lambda j: j[0])

    oppgaver = []
    for _, b, m, fre, pool in jobber:
        mo = obs.get(b["id"], {}).get(m, {})
        for h in velg_hoteller(pool, mo, a.per_klasse):
            oppgaver.append((b["id"], m, fre, h))
        if len(oppgaver) >= a.maks_kall:
            break
    oppgaver = oppgaver[: a.maks_kall]
    eur = valuta.kurs("EUR")
    logg(f"Prissjekk: {len(oppgaver)} kall planlagt ({len(jobber)} by-måneder totalt), EUR = {eur:.3f} NOK")

    resultat = []
    pris_start = time.monotonic()

    def kjor(o):
        by_id, m, fre, h = o
        if time.monotonic() > frist or xo.stoppet:
            return None
        try:
            r = kilder.xotelo_pris(xo, h["key"], fre.isoformat(), (fre + timedelta(days=2)).isoformat())
        except kilder.KildeStoppet:
            return None
        return (o, r)

    with ThreadPoolExecutor(max_workers=a.parallell) as ex:
        for i, svar in enumerate(ex.map(kjor, oppgaver), 1):
            if svar:
                resultat.append(svar)
            if i % 100 == 0:
                logg(f"  {i}/{len(oppgaver)} ({(time.monotonic() - pris_start) / 60:.1f} min)")

    ok = tomme = feil = 0
    endret: set[tuple[str, str]] = set()
    for (by_id, m, fre, h), r in resultat:
        if r is False:
            feil += 1
            continue
        mo = obs.setdefault(by_id, {}).setdefault(m, {"p": {}})
        mo.update(checked=iso, inn=fre.isoformat(), ut=(fre + timedelta(days=2)).isoformat())
        pris = r[0]
        if pris is None:
            tomme += 1
            mo["p"][h["key"]] = [None, iso]
        else:
            ok += 1
            mo["p"][h["key"]] = [round(pris * eur), iso]
            endret.add((by_id, m))
    # gamle enkeltpriser som ikke er sjekket på lenge, fjernes
    for by_id in obs:
        for m, mo in obs[by_id].items():
            mo["p"] = {k: v for k, v in mo["p"].items() if dager_siden(v[1], idag) <= OBS_MAKS_ALDER}
    skriv_linjevis(OBS, obs)
    pris_tid = time.monotonic() - pris_start
    logg(f"Priser: {ok} med pris, {tomme} uten tilbud, {feil} feil på {pris_tid / 60:.1f} min")

    # 3) Utdata
    alle_ider = [b["id"] for b in (lagring.les_json("destinasjoner.json") or {}).get("destinations", [])] or [b["id"] for b in byer]
    for b in byer:
        if b["id"] not in alle_ider:
            alle_ider.append(b["id"])
    byer_ut = {}
    historikk = {}
    for by_id in alle_ider:
        post = cache.get(by_id, {})
        pool = {h["key"]: h for h in post.get("hoteller") or []}
        mob = obs.get(by_id, {})
        if not pool or not mob:
            continue
        months, checked, alle = {}, {}, {s: {} for s in KLASSER}
        hotellpriser: dict[str, dict[str, int]] = {}
        for m in sorted(mob):
            mo = mob[m]
            per = {s: [] for s in KLASSER}
            for k, (pris, _d) in mo["p"].items():
                if pris is None or k not in pool:
                    continue
                s = pool[k]["stars"]
                per[s].append(pris)
                alle[s].setdefault(k, []).append(pris)
                hotellpriser.setdefault(k, {})[m] = pris
            rad = {str(s): round(statistics.median(v)) for s, v in per.items() if v}
            if rad:
                months[m] = rad
                checked[m] = mo["checked"]
                if mo["checked"] == iso and (by_id, m) in endret:
                    for s, v in rad.items():
                        historikk[f"{by_id}|{m}|{s}"] = v
        by_stars = {}
        for s, hot in alle.items():
            verdier = [p for liste in hot.values() for p in liste]
            if verdier:
                by_stars[str(s)] = {"median": round(statistics.median(verdier)), "min": min(verdier), "n": len(hot)}
        # opptil 15 konkrete hoteller, fordelt på klassene, best vurdert først
        kandidater = {s: sorted([pool[k] for k in hotellpriser if pool[k]["stars"] == s],
                                key=lambda h: (-h["rating"], -h["reviews"])) for s in KLASSER}
        hotels = []
        while len(hotels) < 15 and any(kandidater.values()):
            for s in KLASSER:
                if kandidater[s] and len(hotels) < 15:
                    h = kandidater[s].pop(0)
                    pr = hotellpriser[h["key"]]
                    bm = min(pr, key=pr.get)
                    hotels.append({"name": h["name"], "stars": h["stars"], "rating": h["rating"],
                                   "reviews": h["reviews"], "price": pr[bm], "month": bm,
                                   "prices": dict(sorted(pr.items())), "url": h["url"]})
        hotels.sort(key=lambda h: (h["stars"], h["price"]))
        if months:
            byer_ut[by_id] = {"byStars": by_stars, "months": months, "checked": checked, "hotels": hotels}

    gammel = lagring.les_json("hotell.json") or {}
    if not byer_ut and gammel.get("cities"):
        logg("Ingen nye data; beholder forrige data/hotell.json")
    else:
        lagring.skriv_json("hotell.json", {
            "updated": lagring.naa_iso(),
            "currency": "NOK",
            "source": "Xotelo (TripAdvisor)",
            "starsSource": "OpenStreetMap (stars), koblet på hotellnavn og posisjon",
            "sample": "Fredag–søndag midt i måneden, 2 voksne, 1 rom, laveste pris blant bookingsidene",
            "cities": byer_ut,
        })
    if historikk:
        lagring.logg_historikk("hotels", historikk)

    full_runde = sum(min(a.per_klasse, sum(1 for h in cache.get(b["id"], {}).get("hoteller") or [] if h["stars"] == s))
                     for b in byer for s in KLASSER) * len(mnd_liste)
    lagring.oppdater_status("hotell", {
        "ok": (ok > 0 or not oppgaver) and not xo.stoppet,
        "cities": len(byer_ut),
        "checked": ok,
        "noOffer": tomme,
        "errors": feil + xo.feil,
        "calls": xo.kall,
        "minutes": round((time.monotonic() - start) / 60, 1),
        "fullRoundCalls": full_runde,
        "missingCities": sorted(b["id"] for b in byer if not cache.get(b["id"], {}).get("hoteller")),
        "stopped": xo.stoppet,
    })
    logg(f"Ferdig på {(time.monotonic() - start) / 60:.1f} min: {len(byer_ut)} byer i hotell.json, "
         f"{len(historikk)} historikkpunkter. Full runde ≈ {full_runde} kall.")
    return 0 if (ok > 0 or not oppgaver) else 1


if __name__ == "__main__":
    raise SystemExit(main())
