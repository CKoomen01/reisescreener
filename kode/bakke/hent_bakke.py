"""Henter buss- og togforbindelser mellom byene og de andre avreiseflyplassene, og skriver data/bakke.json.

Kilde for rutetider: Entur sin åpne reiseplanlegger (gratis, ingen nøkkel). Lisens NLOD, som krever
kreditering: «Inneholder data under Norsk lisens for offentlige data (NLOD) tilgjengeliggjort av Entur AS».
Entur har ikke priser i dette API-et. Prisene er håndført i kode/bakke/priser.json med kilde og dato.

Reisen starter i byen (byterminal/sentralstasjon) og ender på selve flyplassen, og omvendt hjem.
Vi henter én vanlig uke (ingen helligdager) og lagrer den som ukemønster.

For hver lenke tillates bare hovedlinjene og lokal transport. Uten det skjuler Entur de tregere
operatørene bak de raskeste. Avganger som slås av en senere avgang med samme eller tidligere ankomst fjernes.

Feiler en lenke, beholdes den gamle (eller den utelates hvis den aldri er hentet). Feiler over halvparten,
røres ikke fila og koden blir 1.

Kjør fra repo-roten:
  python kode/bakke/hent_bakke.py            # hopper over hvis data er yngre enn 6 dager
  python kode/bakke/hent_bakke.py --tving
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

HER = Path(__file__).resolve().parent
sys.path.insert(0, str(HER.parent))

from felles import lagring  # noqa: E402

API = "https://api.entur.io/journey-planner/v3/graphql"
KLIENT = "privat-reisescreener"
FIL = "bakke.json"
MAKS_ALDER_DAGER = 6
MAKS_SEKUNDER = 300
KALL_TIDSGRENSE = 40
PAUSE = 1.0
MAKS_GANGE_MIN = 15      # lengste gange først/sist (utelukker f.eks. Torp stasjon til fots)
MAKS_MONSTRE = 60
OSLO = ZoneInfo("Europe/Oslo")

FLYPLASS = {
    "OSL": ("NSR:StopPlace:58211", "Oslo lufthavn Gardermoen"),
    "TRF": ("NSR:StopPlace:59247", "Sandefjord lufthavn Torp"),
    "BGO": ("NSR:StopPlace:58536", "Bergen lufthavn Flesland"),
    "SVG": ("NSR:StopPlace:59284", "Stavanger lufthavn Sola"),
    "TRD": ("NSR:StopPlace:59261", "Trondheim lufthavn Værnes"),
}
BY = {
    ("SVG", "buss"): ("NSR:StopPlace:59853", "Stavanger byterminal"),
    ("SVG", "tog"): ("NSR:StopPlace:59853", "Stavanger stasjon"),   # stasjonen ligger vegg i vegg
    ("BGO", "buss"): ("NSR:StopPlace:62356", "Bergen busstasjon"),
    ("BGO", "tog"): ("NSR:StopPlace:59983", "Bergen stasjon"),
    ("HAU", "buss"): ("NSR:StopPlace:61355", "Haugesund bussterminal"),
    ("OSL", "buss"): ("NSR:StopPlace:58293", "Oslo bussterminal"),
    ("OSL", "tog"): ("NSR:StopPlace:59872", "Oslo S"),
    ("TRD", "tog"): ("NSR:StopPlace:59977", "Trondheim S"),
}

# Hovedlinjer (linjekode -> Entur-ID). ID-ene slås opp på nytt hver gang, disse er bare reserve.
KYSTBUSSEN = {"NW400": "NWY:Line:07073a54-bce6-5e9d-bd2c-07fcbebf433c"}
VY190 = {"VY190": "VYX:Line:5"}
FLIX = {"FX650": "FLI:Line:0a73c829-ebbd-40e3-923e-393c512bf1e9",
        "FX651": "FLI:Line:c9fe23e3-b373-426e-bed3-5d34f281e94f",
        "FX652": "FLI:Line:7dd17ff6-3457-4c43-b088-934b118f5a8a"}
SORLANDSBANEN = {"F5": "GOA:Line:50"}
BERGENSBANEN = {"F4": "VYG:Line:F4"}
DOVREBANEN = {"F6": "SJN:Line:21"}
TORPEKSPRESSEN = {"FB25": "UNI:Line:UE2"}
VESTFOLDBANEN = {"RE11": "VYG:Line:RE11", "RX11": "VYG:Line:RX11"}

# Lokal transport ved flyplassen
VY_TOG = ["VYG:Authority:VY"]
FLYTOGET = ["FLT:Authority:FLT"]
LOKAL = {
    "BGO": ["SOF:Authority:1", "SKY:Authority:SKY", "SOF:Authority:17"],
    "SVG": ["KOL:Authority:KOL", "KOL:Authority:8"],
    "TRF": ["VKT:Authority:VKT_ID"],
    "TRD": ["SJN:Authority:SJN", "ATB:Authority:2"],
    "OSL": VY_TOG,
}
SKYTTEL_TORP = {"S174": "VYX:Line:164"}

VY_SOK = "https://www.vy.no/"


def _lenke(fra, til, id_, type_, navn, hoved, url, lokal=None, ekstra=None):
    return {"fra": fra, "til": til, "id": id_, "type": type_, "navn": navn, "hoved": hoved, "url": url,
            "lokal": LOKAL[til] if lokal is None else lokal, "ekstra": ekstra or {}}


LENKER = [
    _lenke("SVG", "BGO", "kystbussen", "buss", "Kystbussen", KYSTBUSSEN, "https://www.nor-way.no/ruter/kystbussen/"),
    _lenke("SVG", "BGO", "flixbus", "buss", "FlixBus", FLIX, "https://www.flixbus.no/bussruter/stavanger-bergen"),
    _lenke("SVG", "BGO", "vybuss", "buss", "Vy express", VY190, "https://www.vy.no/en/bus/stavanger-bergen"),
    _lenke("BGO", "SVG", "kystbussen", "buss", "Kystbussen", KYSTBUSSEN, "https://www.nor-way.no/ruter/kystbussen/"),
    _lenke("BGO", "SVG", "flixbus", "buss", "FlixBus", FLIX, "https://www.flixbus.no/bussruter/bergen-stavanger"),
    _lenke("BGO", "SVG", "vybuss", "buss", "Vy express", VY190, "https://www.vy.no/en/bus/stavanger-bergen"),
    # Haugesund bare som bosted: flybussen til Haugesund lufthavn ble nedlagt i 2024.
    _lenke("HAU", "BGO", "kystbussen", "buss", "Kystbussen", KYSTBUSSEN, "https://www.nor-way.no/ruter/kystbussen/"),
    _lenke("HAU", "BGO", "flixbus", "buss", "FlixBus", FLIX, "https://www.flixbus.no/bussruter/haugesund-bergen"),
    _lenke("HAU", "BGO", "vybuss", "buss", "Vy express", VY190, VY_SOK),
    _lenke("HAU", "SVG", "kystbussen", "buss", "Kystbussen", KYSTBUSSEN, "https://www.nor-way.no/ruter/kystbussen/"),
    _lenke("HAU", "SVG", "flixbus", "buss", "FlixBus", FLIX, "https://www.flixbus.no/bussruter/haugesund-stavanger"),
    _lenke("HAU", "SVG", "vybuss", "buss", "Vy express", VY190, VY_SOK),
    _lenke("SVG", "OSL", "tog", "tog", "Sørlandsbanen", SORLANDSBANEN, "https://go-aheadnordic.no/"),
    _lenke("SVG", "OSL", "vybuss", "blandet", "Vy express", VY190, VY_SOK),
    _lenke("SVG", "OSL", "flixbus", "blandet", "FlixBus", FLIX, "https://www.flixbus.no/bussruter/stavanger-oslo",
           lokal=VY_TOG + FLYTOGET),
    _lenke("OSL", "SVG", "tog", "blandet", "Sørlandsbanen", SORLANDSBANEN, "https://go-aheadnordic.no/"),
    _lenke("OSL", "SVG", "vybuss", "buss", "Vy express", VY190, VY_SOK),
    _lenke("OSL", "SVG", "flixbus", "buss", "FlixBus", FLIX, "https://www.flixbus.no/bussruter/oslo-stavanger"),
    _lenke("BGO", "OSL", "tog", "tog", "Bergensbanen", BERGENSBANEN, VY_SOK),
    _lenke("OSL", "BGO", "tog", "tog", "Bergensbanen", BERGENSBANEN, VY_SOK),
    _lenke("TRD", "OSL", "tog", "tog", "Dovrebanen", DOVREBANEN, "https://www.sj.no/"),
    _lenke("OSL", "TRD", "tog", "tog", "Dovrebanen", DOVREBANEN, "https://www.sj.no/"),
    _lenke("OSL", "TRF", "torpekspressen", "buss", "Torpekspressen", TORPEKSPRESSEN, "https://www.torpekspressen.no/",
           lokal=[]),
    _lenke("OSL", "TRF", "vybuss", "buss", "Vy express", VY190, VY_SOK),
    _lenke("OSL", "TRF", "tog", "blandet", "Vestfoldbanen", VESTFOLDBANEN, VY_SOK, ekstra=SKYTTEL_TORP),
    _lenke("SVG", "TRF", "vybuss", "buss", "Vy express", VY190, VY_SOK),
    _lenke("BGO", "TRF", "tog", "blandet", "Bergensbanen", BERGENSBANEN, VY_SOK,
           lokal=LOKAL["TRF"] + VY_TOG, ekstra=SKYTTEL_TORP),
]
MAKS_REISE_MIN = 630     # avganger som bruker lenger (nattventing o.l.) tas ikke med


class Avbrutt(Exception):
    """Tidsbudsjettet er brukt opp."""


# ---------- uke ----------

def paaskedag(aar: int) -> date:
    a, b, c = aar % 19, aar // 100, aar % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mnd, dag = divmod(h + m - 7 * n + 114, 31)
    return date(aar, mnd, dag + 1)


def er_fridag(d: date) -> bool:
    if (d.month == 12 and d.day >= 20) or (d.month == 1 and d.day <= 3):
        return True
    if (d.month, d.day) in {(5, 1), (5, 17)}:
        return True
    p = (d - paaskedag(d.year)).days
    return -9 <= p <= 1 or p in (39, 49, 50)


def velg_uke(idag: date) -> date:
    """Første mandag minst 14 dager fram der uka er uten helligdager og feriedager."""
    man = idag + timedelta(days=14)
    man += timedelta(days=-man.weekday() % 7)
    while any(er_fridag(man + timedelta(days=i)) for i in range(7)):
        man += timedelta(days=7)
    return man


# ---------- Entur ----------

def _sporring(fra_id: str, til_id: str, mandag: date, velg: str) -> str:
    """Én GraphQL-spørring med sju søk (ett per ukedag)."""
    deler = []
    for i in range(7):
        start = datetime.combine(mandag + timedelta(days=i), datetime.min.time(), OSLO).isoformat()
        deler.append(
            f'd{i + 1}: trip(from:{{place:"{fra_id}"}}, to:{{place:"{til_id}"}}, dateTime:"{start}", '
            f'searchWindow:1440, numTripPatterns:{MAKS_MONSTRE}, maximumTransfers:3, '
            f'modes:{{accessMode:foot, egressMode:foot}}, filters:[{{select:[{velg}]}}]) {{'
            'tripPatterns { legs { mode duration aimedStartTime aimedEndTime '
            'line { id publicCode authority { name } } } } }')
    return "{" + "\n".join(deler) + "}"


def hent(spr: str, frist: float) -> dict:
    siste = None
    for forsok in range(2):
        igjen = frist - time.monotonic()
        if igjen < 5:
            raise Avbrutt("tidsbudsjettet er brukt opp")
        try:
            r = requests.post(API, json={"query": spr}, headers={"ET-Client-Name": KLIENT},
                              timeout=min(KALL_TIDSGRENSE, igjen))
            r.raise_for_status()
            svar = r.json()
            if svar.get("errors") or not svar.get("data"):
                raise ValueError(str(svar.get("errors"))[:200])
            return svar["data"]
        except (requests.RequestException, ValueError) as e:
            siste = e
            if forsok == 0:
                time.sleep(min(5, max(0, frist - time.monotonic())))
    raise RuntimeError(f"Entur svarte ikke: {siste}")


def oppdater_linjer(frist: float) -> None:
    """Slår opp linje-ID fra linjekode, siden operatørene kan bytte ID ved ruteskifte."""
    grupper = [g for l in LENKER for g in (l["hoved"], l["ekstra"])]
    koder = {k: i for g in grupper for k, i in g.items()}
    try:
        data = hent("{" + " ".join(f'{k}: lines(publicCode:"{k}") {{ id }}' for k in koder) + "}", frist)
    except RuntimeError as e:
        print(f"  linjeoppslag feilet, bruker lagrede ID-er ({e})")
        return
    for kode, lagret in koder.items():
        # Samme kode kan finnes hos flere: krev samme kodeområde (f.eks. NWY)
        treff = [x["id"] for x in data.get(kode) or [] if x["id"].split(":")[0] == lagret.split(":")[0]]
        if treff and lagret not in treff:
            print(f"  {kode} har fått ny ID: {treff[0]}")
            for g in grupper:
                if kode in g:
                    g[kode] = treff[0]


def _tid(s: str) -> datetime:
    return datetime.fromisoformat(s).astimezone(OSLO)


def tolk(monstre: list, dag: date, hoved_ider: set) -> list[dict]:
    """Gjør reiseforslag om til avganger for én dag, uten dem som slås av en bedre avgang."""
    ut = []
    for m in monstre:
        ben = m["legs"]
        kjorer = [b for b in ben if b["line"]]
        if not any(b["line"]["id"] in hoved_ider for b in kjorer):
            continue
        ender = [b for b in (ben[0], ben[-1]) if not b["line"]]
        if any(b["duration"] > MAKS_GANGE_MIN * 60 for b in ender):
            continue
        av, an = _tid(kjorer[0]["aimedStartTime"]), _tid(kjorer[-1]["aimedEndTime"])
        minutter = round((an - av).total_seconds() / 60)
        if av.date() != dag or minutter > MAKS_REISE_MIN:
            continue
        operatorer = list(dict.fromkeys(b["line"]["authority"]["name"] for b in kjorer))
        ut.append({"av": av, "an": an, "min": minutter, "bytter": len(kjorer) - 1, "op": " + ".join(operatorer)})
    ut.sort(key=lambda a: (-a["av"].timestamp(), a["an"], a["bytter"]))
    beholdt, beste = [], None
    for a in ut:                      # seneste avgang først
        if beste is None or a["an"] < beste:
            beholdt.append(a)
            beste = a["an"]
    return beholdt[::-1]


def rad(a: dict) -> list:
    r = [a["av"].strftime("%H:%M"), a["an"].strftime("%H:%M"), a["op"]]
    dager = (a["an"].date() - a["av"].date()).days
    return r + [dager] if dager else r


def hent_lenke(l: dict, mandag: date, frist: float, priser: dict) -> dict:
    # Togstasjonen brukes når hovedlinja er tog, ellers bussterminalen
    slag = "tog" if l["id"] == "tog" else "buss"
    by_id, by_navn = BY[(l["fra"], slag)]
    fly_id, fly_navn = FLYPLASS[l["til"]]
    linjer = list(l["hoved"].values()) + list(l["ekstra"].values())
    velg = "{lines:" + json.dumps(linjer) + "}"
    if l["lokal"]:
        velg += ", {authorities:" + json.dumps(l["lokal"]) + "}"
    hoved = set(l["hoved"].values())
    retninger, alle = {}, []
    for navn, a, b in (("ut", by_id, fly_id), ("hjem", fly_id, by_id)):
        data = hent(_sporring(a, b, mandag, velg), frist)
        dager = {}
        for i in range(7):
            monstre = data[f"d{i + 1}"]["tripPatterns"]
            if len(monstre) >= MAKS_MONSTRE:
                print(f"  advarsel: {l['fra']}-{l['til']} {l['id']} {navn} dag {i + 1} kan være avkortet")
            avganger = tolk(monstre, mandag + timedelta(days=i), hoved)
            alle += avganger
            dager[str(i + 1)] = [rad(x) for x in avganger]
        if not any(dager.values()):
            raise RuntimeError(f"ingen avganger ({navn})")
        retninger[navn] = dager
        time.sleep(PAUSE)
    p = priser.get(f"{l['fra']}|{l['til']}|{l['id']}") or {}
    return {
        "fra": l["fra"], "til": l["til"], "type": l["type"], "navn": l["navn"],
        "fraSted": by_navn, "tilSted": fly_navn,
        "min": round(statistics.median(a["min"] for a in alle)),
        "bytter": round(statistics.median(a["bytter"] for a in alle)),
        "pris": {"voksen": p.get("voksen"), "student": p.get("student"), "fra": bool(p.get("fra")),
                 "notat": p.get("notat", "Prisen er ikke bekreftet."), "kilde": p.get("kilde"),
                 "sjekket": p.get("sjekket")},
        "url": l["url"], **retninger,
    }


def alder_dager(gammel: dict | None) -> float:
    try:
        t = datetime.fromisoformat(gammel["updated"].replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - t).total_seconds() / 86400
    except (TypeError, KeyError, ValueError, AttributeError):
        return float("inf")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tving", action="store_true", help="hent selv om data er ferske")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        gammel = lagring.les_json(FIL)
    except ValueError:
        gammel = None            # ødelagt fil skal ikke stoppe en ny henting
    if not args.tving and alder_dager(gammel) < MAKS_ALDER_DAGER:
        print(f"{FIL} er yngre enn {MAKS_ALDER_DAGER} dager, hopper over.")
        return 0

    frist = time.monotonic() + MAKS_SEKUNDER
    with open(HER / "priser.json", encoding="utf-8") as f:
        priser = json.load(f)["priser"]
    forrige = {(x["fra"], x["til"], x["navn"]): x for x in (gammel or {}).get("links", [])}
    mandag = velg_uke(date.today())
    print(f"Henter uka fra {mandag}")

    lenker, nye, mangler, slutt = [], 0, [], False
    try:
        oppdater_linjer(frist)
    except Avbrutt:
        slutt = True
    for l in LENKER:
        navn = f"{l['fra']}-{l['til']} {l['navn']}"
        try:
            if slutt:
                raise Avbrutt("ikke forsøkt")
            ny = hent_lenke(l, mandag, frist, priser)
            lenker.append(ny)
            nye += 1
            print(f"  {navn}: {ny['min']} min, ut {sum(map(len, ny['ut'].values()))}/uke, "
                  f"hjem {sum(map(len, ny['hjem'].values()))}/uke")
        except (Avbrutt, RuntimeError, KeyError, TypeError) as e:
            slutt = slutt or isinstance(e, Avbrutt)
            gml = forrige.get((l["fra"], l["til"], l["navn"]))
            print(f"  {navn}: feilet ({e}){', beholder forrige' if gml else ''}")
            if gml:
                lenker.append(gml)
            else:
                mangler.append(navn)

    if nye * 2 < len(LENKER):
        print(f"Bare {nye} av {len(LENKER)} lenker ble hentet, beholder den gamle fila.")
        return 1
    if mangler:
        print(f"Advarsel, utelatt: {', '.join(mangler)}")
    sti = lagring.skriv_json(FIL, {"updated": lagring.naa_iso(), "source": "Entur",
                                   "week": mandag.isoformat(), "links": lenker}, kompakt=True)
    print(f"Skrev {len(lenker)} lenker ({nye} nye), {sti.stat().st_size // 1024} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
