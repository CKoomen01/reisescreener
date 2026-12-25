"""Henter flypriser (tur–retur, per person, NOK) og skriver data/fly.json.

Kilde: Kiwi.com sin offentlige MCP-server (se kiwi.py for begrunnelse).

Én «enhet» = avreise × måned × turlengde. En enhet dekker alle reisemål med
ceil(antall mål / 15) kall, fordi ett kall gir billigste tur per by for opptil 15 mål
over en hel måned (maks 1 stopp per vei). Mål uten treff får deretter ett nytt søk med maks
2 stopp per vei (ceil(mål uten treff / 15) kall); treffet lagres med `stops` = 2 (eller 1).

Alle flyplassene i `airports` søkes (London: LHR, LGW, STN, LTN) og lagres som egne ruter (OSL-STN).
Siden velger den billigste, med et påslag for lang vei til byen. Torp (TRF) er egen avreise.

Kjøretid (målt 2026-12-20: 1052 kall på 43 min = 2,45 s per kall inkl. 1,5 s pause):
  6 × 12 × 4 = 288 enheter × ≈ 11 kall ≈ 3200 kall + innenlands ≈ 850 = ≈ 165 min for alt.
  Hver kjøring stopper etter --maks-minutter (90 i daglig.py); jobben går 2× i døgnet (180 min kapasitet).

Innenlands til Oslo («Via Oslo på egne billetter» i siden): for SVG/BGO/TRD/TOS hentes også
direkte tur–retur til OSL per måned × turlengde, og billigste pris lagres per eksakt datopar
(`domestic` i fly.json). Kiwi gir maks 15 reiseruter per kall, og ett datopar har gjerne 10–40
kombinasjoner av avgangstider, så ett månedskall dekker bare 1–3 datopar. Derfor: ett kall for
hele måneden, så ett kall med eksakte datoer per datopar som mangler (en helg-variant har 4–5
datopar i måneden, `uke` 8–9 fordi både lørdag og søndag er med). Målt 2026-12-22: 387 kall for
87 enheter = 4,4 kall per enhet, altså ≈ 850 kall (≈ 35 min) for en full runde (4 avreiser ×
12 mnd × 4 lengder = 192 enheter). Enhetene går i
samme rotasjon (nøkkel `innland:SVG|YYYY-MM|lengde` i lastChecked) med litt lavere prioritet
enn rutene, så samme --maks-minutter gjelder for alt.

Rotasjon: enhetene sorteres etter hvor lenge siden de ble sjekket, hvor nær måneden er,
og om avreisen er OSL/BGO. Med --maks-sok / --maks-minutter kjøres bare de viktigste;
resten beholder forrige verdi (med `checked`-dato). Alt som ikke er sjekket på ≥ 6 dager
går først, så hver enhet sjekkes minst ukentlig så lenge budsjettet rekker til ~1/6 av alt.

Bruk (fra repo-roten):
    python kode/fly/hent_fly.py                       # full daglig kjøring
    python kode/fly/hent_fly.py --test --opphav OSL,BGO
    python kode/fly/hent_fly.py --maks-sok 300 --maks-minutter 60
    python kode/fly/hent_fly.py --uten-2stopp         # bare maks 1 stopp
    python kode/fly/hent_fly.py --bare-innland        # bare innenlands til Oslo (domestic)
    python kode/fly/hent_fly.py --uten-innland        # bare rutene
"""
from __future__ import annotations

import argparse
import calendar
import math
import statistics
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # kode/
from felles import lagring  # noqa: E402
from kiwi import MAKS_PER_KALL, Kiwi, KiwiFeil  # noqa: E402

ALLE_OPPHAV = ["OSL", "TRF", "BGO", "SVG", "TRD", "TOS"]
PRIORITERT = {"OSL", "TRF", "BGO"}
UTEN_2STOPP = {"TRF"}   # Torp velges for direkteflyene; 2 stopp derfra er ikke verdt kallene
INNLAND_OPPHAV = ["SVG", "BGO", "TRD", "TOS"]   # innenlands til/fra OSL for «via Oslo»
INNLAND = "innland:"                            # prefiks i lastChecked
LENGDER = {
    # fly_days: 0 = søndag … 6 = lørdag (Kiwi sitt format)
    "helg": {"netter": (2, 2), "ut": "5", "hjem": "0"},        # fredag → søndag
    "helg-tor": {"netter": (3, 3), "ut": "4", "hjem": "0"},    # torsdag → søndag
    "helg-man": {"netter": (3, 3), "ut": "5", "hjem": "1"},    # fredag → mandag
    "uke": {"netter": (7, 7), "ut": "6,0", "hjem": "6,0"},     # lør/søn → lør/søn
}
# Testliste brukt med --test eller hvis data/destinasjoner.json mangler
TESTMAL = [["LIS"], ["BCN"], ["FCO", "CIA"], ["CDG", "ORY"], ["LPA"], ["AGP"], ["ATH"], ["PRG"],
           ["KRK"], ["GVA"], ["INN"], ["PMI"], ["NCE"], ["FLR"], ["DBV"]]
FLYSELSKAP = {
    "Norwegian Air Shuttle": "Norwegian", "Norwegian Air Sweden": "Norwegian",
    "Norwegian Air International": "Norwegian", "Norwegian Air UK": "Norwegian",
    "Scandinavian Airlines": "SAS", "SAS Connect": "SAS", "KLM Royal Dutch Airlines": "KLM",
    "TAP Portugal": "TAP", "TAP Air Portugal": "TAP", "Deutsche Lufthansa": "Lufthansa",
    "Swiss International Air Lines": "Swiss", "Aegean Airlines": "Aegean",
    "Turkish Airlines": "Turkish", "Finnair": "Finnair",
}
UKE_DAGER = 6        # eldre enn dette = «forfalt», kjøres først
MAKS_ALDER = 30      # verdier som ikke er bekreftet på så mange dager slettes


# --- hjelpere ---------------------------------------------------------------

def maaneder(antall: int, fra: date) -> list[str]:
    ut, aar, mnd = [], fra.year, fra.month
    for _ in range(antall):
        ut.append(f"{aar:04d}-{mnd:02d}")
        mnd += 1
        if mnd > 12:
            aar, mnd = aar + 1, 1
    return ut


def kiwidato(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def lag_soketekst(opphav: str, mnd: str, lengde: str, i_dag: date) -> dict | None:
    """Datovindu for ett søk: avreise i måneden, retur innen turlengden."""
    aar, m = map(int, mnd.split("-"))
    forste = max(date(aar, m, 1), i_dag + timedelta(days=1))
    siste = date(aar, m, calendar.monthrange(aar, m)[1])
    if forste > siste:
        return None
    lo, hi = LENGDER[lengde]["netter"]
    return {
        "flyFrom": opphav,
        "departureDate": kiwidato(forste), "departureDateTo": kiwidato(siste),
        "returnDate": kiwidato(forste + timedelta(days=lo)),
        "returnDateTo": kiwidato(siste + timedelta(days=hi)),
        "nights_in_dst_from": lo, "nights_in_dst_to": hi,
        "fly_days": LENGDER[lengde]["ut"], "ret_fly_days": LENGDER[lengde]["hjem"],
        "currency": "NOK", "locale": "en", "adults": 1, "adults_hand_bags": [1],
        "cabinClass": "M", "allow_self_transfer": False, "max_sector_stopovers": 1, "stopover_to": 6,
        "sort": "price",
    }


def flyselskap(itin: dict) -> str:
    navn = []
    for leg in (itin.get("outbound") or {}, itin.get("inbound") or {}):
        for seg in leg.get("segments") or []:
            n = FLYSELSKAP.get(seg.get("carrierName"), seg.get("carrierName") or seg.get("carrier"))
            if n and n not in navn:
                navn.append(n)
    return " + ".join(navn[:2]) if navn else None


def til_oppforing(itin: dict, i_dag: str) -> dict:
    ut, hjem = itin["outbound"], itin.get("inbound") or {}
    return {
        "price": round(float(itin["price"])),
        "out": ut["departureTime"][:10],
        "back": (hjem.get("departureTime") or "")[:10] or None,
        "stops": max(ut.get("stops", 0), hjem.get("stops", 0)),
        "airline": flyselskap(itin),
        "durationMin": round((ut.get("durationSeconds") or 0) / 60) or None,
        "checked": i_dag,
    }


def riktig_opphav(itin: dict, opphav: str) -> bool:
    """Kiwi tolker f.eks. OSL som «Oslo by» (inkl. Torp/Rygge). Vi vil bare ha OSL."""
    ut, hjem = itin.get("outbound") or {}, itin.get("inbound") or {}
    return (ut.get("route") or [None])[0] == opphav and (hjem.get("route") or [None])[-1] == opphav


def les_mal(bruk_test: bool, filter_mal: list[str] | None) -> tuple[list[list[str]], str]:
    kat = None if bruk_test else lagring.les_json("destinasjoner.json")
    if kat and kat.get("destinations"):
        mal = [d["airports"] for d in kat["destinations"] if d.get("airports")]
        kilde = "destinasjoner.json"
    else:
        mal, kilde = TESTMAL, "testliste"
    if filter_mal:
        mal = [a for a in mal if a[0] in filter_mal]
    return mal, kilde


def flyplassliste(steder: list[list[str]]) -> list[str]:
    """Alle flyplassene det søkes mot, uten duplikater. Hovedflyplassene først."""
    return list(dict.fromkeys([a[0] for a in steder] + [fp for a in steder for fp in a[1:]]))


def grupper(flyplasser: list[str], steder: list[list[str]]) -> list[list[str]]:
    """Deler i grupper på maks MAKS_PER_KALL der to flyplasser for samme sted aldri er i samme kall.

    `one_for_city` gir bare én reise per by, så LHR og STN i samme kall ville gitt pris for bare én av dem.
    """
    nabo: dict[str, set] = {}
    for a in steder:
        for fp in a:
            nabo.setdefault(fp, set()).update(a)
    ut: list[list[str]] = [[] for _ in range(math.ceil(len(flyplasser) / MAKS_PER_KALL))]
    for fp in flyplasser:
        g = next((g for g in ut if len(g) < MAKS_PER_KALL and not nabo.get(fp, set()) & set(g)), None)
        if g is None:
            ut.append(g := [])
        g.append(fp)
    return [g for g in ut if g]


# --- planlegging ------------------------------------------------------------

def enhet_nokkel(e) -> str:
    """lastChecked-nøkkel: `SVG|2027-02|helg` for ruter, `innland:SVG|2027-02|helg` for innenlands."""
    opphav, mnd, lengde, _idx, *type_ = e
    return f"{INNLAND if type_ and type_[0] == 'innland' else ''}{opphav}|{mnd}|{lengde}"


def prioriter(enheter, sist_sjekket: dict, i_dag: date) -> list:
    def poeng(e):
        opphav, mnd, lengde, idx, *type_ = e
        innland = bool(type_) and type_[0] == "innland"
        sist = sist_sjekket.get(enhet_nokkel(e))
        alder = (i_dag - date.fromisoformat(sist)).days if sist else 99
        if alder == 0:
            return (3, 0)                      # allerede sjekket i dag
        forfalt = 0 if alder >= UKE_DAGER else 1
        verdi = alder * 1.0 - idx * 0.35 - (0 if opphav in PRIORITERT else 1.0) - (0 if lengde == "helg" else 0.1)
        if innland:
            verdi -= 1.5                       # innenlandspriser endres sjeldnere enn utenlandsrutene
        return (forfalt, -verdi)
    return sorted(enheter, key=poeng)


# --- kjøring ----------------------------------------------------------------

def _sok_mal(kiwi: Kiwi, grunn: dict, opphav: str, mal: list[str], steder: list[list[str]], dag: str, stat: dict,
             merke: str = "") -> dict:
    """Søker billigste tur for en liste flyplasser (15 per kall). Returnerer {flyplass: oppføring}."""
    gyldige = set(mal)
    funnet: dict[str, dict] = {}
    feil_opphav: list[str] = []

    def kall(**ekstra):
        try:
            itins = kiwi.sok(**grunn, **ekstra)
        except KiwiFeil as e:
            stat["feil"] += 1
            stat["feil_pa_rad"] += 1
            print(f"  ! {opphav}{merke} {ekstra.get('flyTo', '')[:40]}: {e}", flush=True)
            if stat["feil_pa_rad"] >= 5:
                raise
            return None
        stat["ok"] += 1
        stat["feil_pa_rad"] = 0
        return itins

    for gruppe in grupper(mal, steder):
        itins = kall(flyTo=",".join(gruppe), one_for_city=True)
        for it in itins or []:
            ut = it.get("outbound") or {}
            dest = (ut.get("route") or [None])[-1]
            # hjemreisen må gå fra samme flyplass (ellers er det en annen tur enn den siden viser)
            if dest not in gyldige or ((it.get("inbound") or {}).get("route") or [None])[0] != dest:
                continue
            if riktig_opphav(it, opphav):
                if dest not in funnet or it["price"] < funnet[dest]["price"]:
                    funnet[dest] = til_oppforing(it, dag)
            else:
                feil_opphav.append(dest)

    # Mål der billigste tur gikk fra feil flyplass (f.eks. Torp): eget søk uten one_for_city
    for dest in dict.fromkeys(feil_opphav):
        if dest in funnet:
            continue
        stat["ekstra"] += 1
        for it in kall(flyTo=dest) or []:  # sortert på pris
            if riktig_opphav(it, opphav) and it["outbound"]["route"][-1] == dest and it["inbound"]["route"][0] == dest:
                funnet[dest] = til_oppforing(it, dag)
                break
    return funnet


def kjor_enhet(kiwi: Kiwi, opphav, mnd, lengde, steder, i_dag: date, stat: dict, to_stopp: bool = True) -> dict:
    """Returnerer {flyplass: oppføring} for én enhet.

    Først vanlig søk mot alle flyplassene (maks 1 stopp per vei). Deretter, for steder uten treff på
    noen av flyplassene sine, et nytt søk mot hovedflyplassen med maks 2 stopp per vei (`stops` blir da 1 eller 2; siden skjuler 2 som standard).
    """
    grunn = lag_soketekst(opphav, mnd, lengde, i_dag)
    if grunn is None:
        return {}
    # steder der avreiseflyplassen selv er en av flyplassene (Åre fra Trondheim) trenger ikke fly
    steder = [a for a in steder if opphav not in a]
    dag = i_dag.isoformat()
    funnet = _sok_mal(kiwi, grunn, opphav, flyplassliste(steder), steder, dag, stat)
    if to_stopp and opphav not in UTEN_2STOPP:
        mangler = list(dict.fromkeys(a[0] for a in steder if not any(fp in funnet for fp in a)))
        if mangler:
            n_for = len(funnet)
            funnet.update(_sok_mal(kiwi, {**grunn, "max_sector_stopovers": 2}, opphav, mangler, steder, dag, stat, " (2 stopp)"))
            stat["to_stopp_kall"] += math.ceil(len(mangler) / MAKS_PER_KALL)
            stat["to_stopp_funnet"] += len(funnet) - n_for
    return funnet


def datopar(mnd: str, lengde: str, i_dag: date) -> list[tuple[str, str]]:
    """Alle (ut, hjem) i måneden med samme ukedager og netter som LENGDER (ut fra i morgen)."""
    aar, m = map(int, mnd.split("-"))
    netter = LENGDER[lengde]["netter"][0]
    # Kiwi: 0 = søndag … 6 = lørdag; Python: 0 = mandag … 6 = søndag
    dager = {(int(x) - 1) % 7 for x in LENGDER[lengde]["ut"].split(",")}
    ut = []
    d = max(date(aar, m, 1), i_dag + timedelta(days=1))
    while d.month == m and d.year == aar:
        if d.weekday() in dager:
            ut.append((d.isoformat(), (d + timedelta(days=netter)).isoformat()))
        d += timedelta(days=1)
    return ut


def _innland_ok(it: dict, opphav: str) -> bool:
    ut, hjem = it.get("outbound") or {}, it.get("inbound") or {}
    return (ut.get("route") == [opphav, "OSL"] and hjem.get("route") == ["OSL", opphav]
            and not ut.get("stops") and not hjem.get("stops"))


def kjor_innland(kiwi: Kiwi, opphav: str, mnd: str, lengde: str, i_dag: date, stat: dict) -> dict:
    """Billigste direkte tur–retur opphav ↔ OSL per eksakt datopar i enheten.

    Returnerer {"ut|hjem": {"price", "airline", "checked"}} og None for datopar uten treff
    (så gamle verdier kan fjernes). Ett månedskall, så ett eksakt kall per datopar som mangler.
    """
    par = datopar(mnd, lengde, i_dag)
    if not par:
        return {}
    dag = i_dag.isoformat()
    onsket = {f"{u}|{h}" for u, h in par}
    funnet: dict[str, dict | None] = {}

    def kall(args) -> list | None:
        try:
            itins = kiwi.sok(**args)
        except KiwiFeil as e:
            stat["feil"] += 1
            stat["feil_pa_rad"] += 1
            print(f"  ! innland {opphav}–OSL {mnd} {lengde}: {e}", flush=True)
            if stat["feil_pa_rad"] >= 5:
                raise
            return None
        stat["ok"] += 1
        stat["feil_pa_rad"] = 0
        stat["innland_kall"] += 1
        return itins

    def les(itins) -> None:
        for it in itins or []:
            if not _innland_ok(it, opphav):
                continue
            nokkel = f"{it['outbound']['departureTime'][:10]}|{it['inbound']['departureTime'][:10]}"
            pris = round(float(it["price"]))
            if nokkel in onsket and (not funnet.get(nokkel) or pris < funnet[nokkel]["price"]):
                funnet[nokkel] = {"price": pris, "airline": flyselskap(it), "checked": dag}

    grunn = lag_soketekst(opphav, mnd, lengde, i_dag)
    if grunn is None:
        return {}
    grunn.update(flyTo="OSL", max_sector_stopovers=0)
    feilet = set()
    les(kall(grunn))
    for ut, hjem in par:
        if f"{ut}|{hjem}" in funnet:
            continue
        svar = kall({**grunn, "departureDate": kiwidato(date.fromisoformat(ut)), "departureDateTo": kiwidato(date.fromisoformat(ut)),
                     "returnDate": kiwidato(date.fromisoformat(hjem)), "returnDateTo": kiwidato(date.fromisoformat(hjem))})
        if svar is None:
            feilet.add(f"{ut}|{hjem}")
        les(svar)
    for ut, hjem in par:
        n = f"{ut}|{hjem}"
        if n not in funnet and n not in feilet:
            funnet[n] = None                   # sjekket, ingen direkte tur–retur
    return funnet


def persentil(verdier: list[float], p: float) -> float:
    v = sorted(verdier)
    k = (len(v) - 1) * p
    f, c = math.floor(k), math.ceil(k)
    return v[f] + (v[c] - v[f]) * (k - f)


def rund50(x: float) -> int:
    return int(round(x / 50.0) * 50)


def oppsummer_rute(rute: str, data: dict, historikk: dict, i_dag: str) -> None:
    """Setter direct, typicalRange og level for en rute ut fra egne observasjoner."""
    oppf = [o for m in data["months"].values() for o in m.values()]
    data["direct"] = any(o.get("stops") == 0 for o in oppf)

    # Egen historikk: per dag, median av alle måneder/lengder for ruten
    per_dag: dict[str, list[int]] = {}
    for nokkel, rekke in historikk.items():
        if nokkel.split("|")[0] != rute:
            continue
        for dag, pris in rekke:
            per_dag.setdefault(dag, []).append(pris)
    alle = [p for ps in per_dag.values() for p in ps] or [o["price"] for o in oppf]
    if len(alle) >= 4:
        data["typicalRange"] = [rund50(persentil(alle, 0.25)), rund50(persentil(alle, 0.75))]
    else:
        data["typicalRange"] = None

    tidligere = [statistics.median(ps) for dag, ps in per_dag.items() if dag < i_dag]
    i_dag_pris = [o["price"] for o in oppf if o.get("checked") == i_dag]
    if len(tidligere) >= 14 and i_dag_pris:
        forhold = statistics.median(i_dag_pris) / statistics.median(tidligere)
        data["level"] = "lav" if forhold < 0.92 else "høy" if forhold > 1.08 else "normal"
    else:
        data["level"] = None


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Henter flypriser fra Kiwi.com til data/fly.json")
    ap.add_argument("--opphav", default=",".join(ALLE_OPPHAV), help="f.eks. OSL,BGO")
    ap.add_argument("--maal", default="", help="begrens til disse primærflyplassene, f.eks. LIS,BCN")
    ap.add_argument("--lengder", default="helg,helg-tor,helg-man,uke")
    ap.add_argument("--maaneder", type=int, default=12)
    ap.add_argument("--maks-sok", type=int, default=0, help="maks antall søkekall (0 = ingen grense)")
    ap.add_argument("--maks-minutter", type=float, default=80, help="stopp pent etter så mange minutter")
    ap.add_argument("--pause", type=float, default=1.5, help="sekunder mellom kall")
    ap.add_argument("--test", action="store_true", help="bruk innebygd testliste med 15 mål")
    ap.add_argument("--uten-2stopp", action="store_true", help="dropp ekstrasøket med maks 2 stopp for mål uten treff")
    ap.add_argument("--bare-innland", action="store_true", help="hent bare innenlands tur–retur til OSL (domestic)")
    ap.add_argument("--uten-innland", action="store_true", help="dropp innenlands tur–retur til OSL")
    a = ap.parse_args()

    start = time.monotonic()
    i_dag = date.today()
    dag = i_dag.isoformat()
    opphav = [o.strip().upper() for o in a.opphav.split(",") if o.strip()]
    lengder = [l for l in a.lengder.split(",") if l in LENGDER]
    mal, kilde = les_mal(a.test, [m.strip().upper() for m in a.maal.split(",") if m.strip()] or None)
    mnder = maaneder(a.maaneder, i_dag)
    print(f"Fly: {len(opphav)} avreiser × {len(flyplassliste(mal))} flyplasser ({kilde}) × {len(mnder)} mnd × {len(lengder)} lengder", flush=True)

    gammel = lagring.les_json("fly.json") or {}
    ruter: dict = gammel.get("routes") or {}
    sist_sjekket: dict = gammel.get("lastChecked") or {}
    innland: dict = gammel.get("domestic") or {}
    # Nye mål i katalogen: enhetene må sjekkes på nytt selv om de ble sjekket i dag (gjelder ikke innenlands)
    maal_naa = sorted(flyplassliste(mal))
    if not a.bare_innland and not set(maal_naa) <= set(gammel.get("targets") or []):
        print("Nye mål siden sist – sjekker alle enheter på nytt", flush=True)
        sist_sjekket = {k: v for k, v in sist_sjekket.items() if k.startswith(INNLAND)}

    enheter = [] if a.bare_innland else [(o, m, l, idx) for o in opphav for idx, m in enumerate(mnder) for l in lengder]
    if not a.uten_innland:
        enheter += [(o, m, l, idx, "innland") for o in opphav if o in INNLAND_OPPHAV
                    for idx, m in enumerate(mnder) for l in lengder]
    enheter = prioriter(enheter, sist_sjekket, i_dag)
    kall_per_enhet = len(grupper(flyplassliste(mal), mal))

    kiwi = Kiwi(pause=a.pause)
    stat = {"ok": 0, "feil": 0, "feil_pa_rad": 0, "ekstra": 0, "enheter": 0, "to_stopp_kall": 0, "to_stopp_funnet": 0,
            "innland_kall": 0, "innland_enheter": 0, "innland_par": 0}
    historikk_nye: dict[str, int] = {}
    avbrutt = None
    for e in enheter:
        opph, mnd, lengde = e[0], e[1], e[2]
        er_innland = len(e) > 4 and e[4] == "innland"
        if sist_sjekket.get(enhet_nokkel(e)) == dag and not a.test:
            continue
        if a.maks_sok and kiwi.kall + (2 if er_innland else kall_per_enhet) > a.maks_sok:
            avbrutt = "maks-sok nådd"
            break
        if (time.monotonic() - start) / 60 > a.maks_minutter:
            avbrutt = "tidsgrense nådd"
            break
        t0 = time.monotonic()
        if er_innland:
            try:
                par = kjor_innland(kiwi, opph, mnd, lengde, i_dag, stat)
            except KiwiFeil:
                avbrutt = "for mange feil på rad – beholder forrige data"
                break
            stat["innland_enheter"] += 1
            sist_sjekket[enhet_nokkel(e)] = dag
            mine = innland.setdefault(opph, {})
            for nokkel, o in par.items():
                if o is None:
                    mine.pop(nokkel, None)
                else:
                    mine[nokkel] = o
                    stat["innland_par"] += 1
            priser = [o["price"] for o in par.values() if o]
            print(f"{opph}–OSL {mnd} {lengde:8s}: {len(priser)}/{len(par)} datopar, {time.monotonic() - t0:4.1f} s"
                  + (f", billigst {min(priser)} kr" if priser else ""), flush=True)
            continue
        try:
            funnet = kjor_enhet(kiwi, opph, mnd, lengde, mal, i_dag, stat, to_stopp=not a.uten_2stopp)
        except KiwiFeil:
            avbrutt = "for mange feil på rad – beholder forrige data"
            break
        stat["enheter"] += 1
        sist_sjekket[enhet_nokkel(e)] = dag
        for dest, o in funnet.items():
            rute = ruter.setdefault(f"{opph}-{dest}", {"direct": False, "level": None, "typicalRange": None, "months": {}})
            rute["months"].setdefault(mnd, {})[lengde] = o
            historikk_nye[f"{opph}-{dest}|{mnd}|{lengde}"] = o["price"]
        billigst = min(funnet.items(), key=lambda kv: kv[1]["price"]) if funnet else None
        print(f"{opph} {mnd} {lengde:4s}: {len(funnet):3d} mål, {time.monotonic() - t0:4.1f} s"
              + (f", billigst {billigst[0]} {billigst[1]['price']} kr" if billigst else ""), flush=True)

    # Rydd: fjern passerte måneder og verdier som ikke er bekreftet på lenge
    forste_mnd = mnder[0]
    grense = (i_dag - timedelta(days=MAKS_ALDER)).isoformat()
    for rute in list(ruter):
        mnd_data = ruter[rute]["months"]
        for mnd in list(mnd_data):
            if mnd < forste_mnd:
                del mnd_data[mnd]
                continue
            for l in list(mnd_data[mnd]):
                if mnd_data[mnd][l].get("checked", "") < grense:
                    del mnd_data[mnd][l]
            if not mnd_data[mnd]:
                del mnd_data[mnd]
        if not mnd_data:
            del ruter[rute]
    sist_sjekket = {k: v for k, v in sist_sjekket.items() if k.split("|")[1] >= forste_mnd}
    i_morgen = (i_dag + timedelta(days=1)).isoformat()
    for o in list(innland):
        innland[o] = {k: v for k, v in sorted(innland[o].items())
                      if k.split("|")[0] >= i_morgen and v.get("checked", "") >= grense}
        if not innland[o]:
            del innland[o]

    if historikk_nye:
        lagring.logg_historikk("flights", historikk_nye)
    historikk = (lagring.les_json("historikk.json") or {}).get("flights", {})
    if not a.bare_innland:   # med --bare-innland står rutene urørt (nivå/typisk spenn regnes ved neste vanlige kjøring)
        for navn, data in ruter.items():
            data["months"] = dict(sorted(data["months"].items()))
            oppsummer_rute(navn, data, historikk, dag)

    alle_opphav = sorted({r.split("-")[0] for r in ruter} | set(gammel.get("origins") or []) | set(opphav),
                         key=lambda o: ALLE_OPPHAV.index(o) if o in ALLE_OPPHAV else 99)
    ut = {
        "updated": gammel.get("updated") if a.bare_innland and gammel.get("updated") else lagring.naa_iso(),
        "currency": "NOK",
        "source": "Kiwi.com",
        "origins": alle_opphav,
        "routes": dict(sorted(ruter.items())),
        # innenlands direkte tur–retur til OSL, billigste per eksakt datopar «ut|hjem» (for «via Oslo»)
        "domestic": {o: innland[o] for o in INNLAND_OPPHAV if o in innland},
        "lastChecked": dict(sorted(sist_sjekket.items())),
        # tidsgrense er normalt (rotasjonen tar resten); bare ved feilstopp beholdes forrige målliste
        "targets": sorted(set(gammel.get("targets") or [])) if a.bare_innland or (avbrutt and avbrutt.startswith("for mange feil")) else maal_naa,
    }
    lagring.skriv_json("fly.json", ut, kompakt=True)

    minutter = (time.monotonic() - start) / 60
    sjekket = sum(1 for r in ruter.values() for m in r["months"].values() for o in m.values() if o.get("checked") == dag)
    snitt = kiwi.sekunder / max(1, kiwi.kall)
    if a.bare_innland:
        print(f"Innenlands: {stat['innland_enheter']} enheter, {stat['innland_kall']} kall, {stat['feil']} feil, "
              f"{sum(len(v) for v in innland.values())} datopar lagret, {minutter:.1f} min"
              + (f" – {avbrutt}" if avbrutt else ""), flush=True)
        return 0
    lagring.oppdater_status("fly", {
        "ok": stat["feil"] <= max(3, stat["ok"] // 10) and avbrutt != "for mange feil på rad – beholder forrige data",
        "routes": len(ruter), "checked": sjekket, "errors": stat["feil"],
        "calls": kiwi.kall, "units": stat["enheter"],
        "twoStopCalls": stat["to_stopp_kall"], "twoStopFound": stat["to_stopp_funnet"], "minutes": round(minutter, 1),
        "domesticCalls": stat["innland_kall"], "domesticUnits": stat["innland_enheter"],
        "domesticPairs": sum(len(v) for v in innland.values()),
        "source": "Kiwi.com", "note": avbrutt,
    })
    print(f"Ferdig: {kiwi.kall} kall ({stat['ekstra']} ekstra for feil avreiseflyplass), {stat['feil']} feil, "
          f"{stat['enheter']} enheter, {stat['to_stopp_kall']} kall med 2 stopp ({stat['to_stopp_funnet']} treff), "
          f"innenlands {stat['innland_enheter']} enheter / {stat['innland_kall']} kall / {stat['innland_par']} datopar, "
          f"{sjekket} priser oppdatert, {len(ruter)} ruter, "
          f"{minutter:.1f} min, snitt {snitt:.2f} s svartid per kall" + (f" – {avbrutt}" if avbrutt else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
