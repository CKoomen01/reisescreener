"""Henter flypriser (tur–retur, per person, NOK) og skriver data/fly.json.

Kilde: Kiwi.com sin offentlige MCP-server (se kiwi.py for begrunnelse).

Én «enhet» = avreise × måned × turlengde. En enhet dekker alle reisemål med
ceil(antall mål / 15) kall, fordi ett kall gir billigste tur per by for opptil 15 mål
over en hel måned (maks 1 stopp per vei). Mål uten treff får deretter ett nytt søk med maks
2 stopp per vei (ceil(mål uten treff / 15) kall); treffet lagres med `stops` = 2 (eller 1).

Kjøretid (målt 2026-12-20: 1052 kall på 43 min = 2,45 s per kall inkl. 1,5 s pause):
  5 × 12 × 4 = 240 enheter. Med ~90 mål: 6 vanlige kall + ~0,7 ekstra (feil avreiseflyplass)
  + ~3 kall med 2 stopp (≈ 45 % av målene mangler treff per enhet) ≈ 10 kall per enhet
  ≈ 2400 kall ≈ 100 min for alt. Hver kjøring stopper etter --maks-minutter (75 i daglig.py);
  jobben går 2× i døgnet, så alt rekker å bli sjekket hver dag (2 × 75 = 150 min kapasitet).

Rotasjon: enhetene sorteres etter hvor lenge siden de ble sjekket, hvor nær måneden er,
og om avreisen er OSL/BGO. Med --maks-sok / --maks-minutter kjøres bare de viktigste;
resten beholder forrige verdi (med `checked`-dato). Alt som ikke er sjekket på ≥ 6 dager
går først, så hver enhet sjekkes minst ukentlig så lenge budsjettet rekker til ~1/6 av alt.

Bruk (fra repo-roten):
    python kode/fly/hent_fly.py                       # full daglig kjøring
    python kode/fly/hent_fly.py --test --opphav OSL,BGO
    python kode/fly/hent_fly.py --maks-sok 300 --maks-minutter 60
    python kode/fly/hent_fly.py --uten-2stopp         # bare maks 1 stopp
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

ALLE_OPPHAV = ["OSL", "BGO", "SVG", "TRD", "TOS"]
PRIORITERT = {"OSL", "BGO"}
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
    # fjern duplikater på primær flyplass
    sett, unike = set(), []
    for a in mal:
        if a[0] not in sett:
            sett.add(a[0])
            unike.append(a)
    return unike, kilde


# --- planlegging ------------------------------------------------------------

def prioriter(enheter, sist_sjekket: dict, i_dag: date) -> list:
    def poeng(e):
        opphav, mnd, lengde, idx = e
        sist = sist_sjekket.get(f"{opphav}|{mnd}|{lengde}")
        alder = (i_dag - date.fromisoformat(sist)).days if sist else 99
        if alder == 0:
            return (3, 0)                      # allerede sjekket i dag
        forfalt = 0 if alder >= UKE_DAGER else 1
        verdi = alder * 1.0 - idx * 0.35 - (0 if opphav in PRIORITERT else 1.0) - (0 if lengde == "helg" else 0.1)
        return (forfalt, -verdi)
    return sorted(enheter, key=poeng)


# --- kjøring ----------------------------------------------------------------

def _sok_mal(kiwi: Kiwi, grunn: dict, opphav: str, mal: list[list[str]], dag: str, stat: dict,
             merke: str = "") -> dict:
    """Søker billigste tur for en liste mål (15 per kall). Returnerer {primær_flyplass: oppføring}."""
    tilbake = {fp: a[0] for a in mal for fp in a}   # alle flyplasser -> primær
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

    for i in range(0, len(mal), MAKS_PER_KALL):
        gruppe = mal[i:i + MAKS_PER_KALL]
        itins = kall(flyTo=",".join(a[0] for a in gruppe), one_for_city=True)
        for it in itins or []:
            ut = it.get("outbound") or {}
            dest = tilbake.get((ut.get("route") or [None])[-1]) or tilbake.get(((it.get("inbound") or {}).get("route") or [None])[0])
            if not dest:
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
            if riktig_opphav(it, opphav):
                funnet[dest] = til_oppforing(it, dag)
                break
    return funnet


def kjor_enhet(kiwi: Kiwi, opphav, mnd, lengde, mal, i_dag: date, stat: dict, to_stopp: bool = True) -> dict:
    """Returnerer {primær_flyplass: oppføring} for én enhet.

    Først vanlig søk (maks 1 stopp per vei). Deretter, for mål uten treff, et nytt søk med
    maks 2 stopp per vei (`stops` blir da 1 eller 2; siden skjuler 2 som standard).
    """
    grunn = lag_soketekst(opphav, mnd, lengde, i_dag)
    if grunn is None:
        return {}
    mal = [a for a in mal if opphav not in a]
    dag = i_dag.isoformat()
    funnet = _sok_mal(kiwi, grunn, opphav, mal, dag, stat)
    if to_stopp:
        mangler = [a for a in mal if a[0] not in funnet]
        if mangler:
            n_for = len(funnet)
            funnet.update(_sok_mal(kiwi, {**grunn, "max_sector_stopovers": 2}, opphav, mangler, dag, stat, " (2 stopp)"))
            stat["to_stopp_kall"] += math.ceil(len(mangler) / MAKS_PER_KALL)
            stat["to_stopp_funnet"] += len(funnet) - n_for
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
    a = ap.parse_args()

    start = time.monotonic()
    i_dag = date.today()
    dag = i_dag.isoformat()
    opphav = [o.strip().upper() for o in a.opphav.split(",") if o.strip()]
    lengder = [l for l in a.lengder.split(",") if l in LENGDER]
    mal, kilde = les_mal(a.test, [m.strip().upper() for m in a.maal.split(",") if m.strip()] or None)
    mnder = maaneder(a.maaneder, i_dag)
    print(f"Fly: {len(opphav)} avreiser × {len(mal)} mål ({kilde}) × {len(mnder)} mnd × {len(lengder)} lengder", flush=True)

    gammel = lagring.les_json("fly.json") or {}
    ruter: dict = gammel.get("routes") or {}
    sist_sjekket: dict = gammel.get("lastChecked") or {}
    # Nye mål i katalogen: enhetene må sjekkes på nytt selv om de ble sjekket i dag
    maal_naa = sorted({m[0] for m in mal})
    if not set(maal_naa) <= set(gammel.get("targets") or []):
        print("Nye mål siden sist – sjekker alle enheter på nytt", flush=True)
        sist_sjekket = {}

    enheter = [(o, m, l, idx) for o in opphav for idx, m in enumerate(mnder) for l in lengder]
    enheter = prioriter(enheter, sist_sjekket, i_dag)
    kall_per_enhet = math.ceil(len(mal) / MAKS_PER_KALL)

    kiwi = Kiwi(pause=a.pause)
    stat = {"ok": 0, "feil": 0, "feil_pa_rad": 0, "ekstra": 0, "enheter": 0, "to_stopp_kall": 0, "to_stopp_funnet": 0}
    historikk_nye: dict[str, int] = {}
    avbrutt = None
    for opph, mnd, lengde, _ in enheter:
        if sist_sjekket.get(f"{opph}|{mnd}|{lengde}") == dag and not a.test:
            continue
        if a.maks_sok and kiwi.kall + kall_per_enhet > a.maks_sok:
            avbrutt = "maks-sok nådd"
            break
        if (time.monotonic() - start) / 60 > a.maks_minutter:
            avbrutt = "tidsgrense nådd"
            break
        t0 = time.monotonic()
        try:
            funnet = kjor_enhet(kiwi, opph, mnd, lengde, mal, i_dag, stat, to_stopp=not a.uten_2stopp)
        except KiwiFeil:
            avbrutt = "for mange feil på rad – beholder forrige data"
            break
        stat["enheter"] += 1
        sist_sjekket[f"{opph}|{mnd}|{lengde}"] = dag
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

    if historikk_nye:
        lagring.logg_historikk("flights", historikk_nye)
    historikk = (lagring.les_json("historikk.json") or {}).get("flights", {})
    for navn, data in ruter.items():
        data["months"] = dict(sorted(data["months"].items()))
        oppsummer_rute(navn, data, historikk, dag)

    alle_opphav = sorted({r.split("-")[0] for r in ruter} | set(gammel.get("origins") or []) | set(opphav),
                         key=lambda o: ALLE_OPPHAV.index(o) if o in ALLE_OPPHAV else 99)
    ut = {
        "updated": lagring.naa_iso(),
        "currency": "NOK",
        "source": "Kiwi.com",
        "origins": alle_opphav,
        "routes": dict(sorted(ruter.items())),
        "lastChecked": dict(sorted(sist_sjekket.items())),
        # tidsgrense er normalt (rotasjonen tar resten); bare ved feilstopp beholdes forrige målliste
        "targets": sorted(set(gammel.get("targets") or [])) if avbrutt and avbrutt.startswith("for mange feil") else maal_naa,
    }
    lagring.skriv_json("fly.json", ut, kompakt=True)

    minutter = (time.monotonic() - start) / 60
    sjekket = sum(1 for r in ruter.values() for m in r["months"].values() for o in m.values() if o.get("checked") == dag)
    snitt = kiwi.sekunder / max(1, kiwi.kall)
    lagring.oppdater_status("fly", {
        "ok": stat["feil"] <= max(3, stat["ok"] // 10) and avbrutt != "for mange feil på rad – beholder forrige data",
        "routes": len(ruter), "checked": sjekket, "errors": stat["feil"],
        "calls": kiwi.kall, "units": stat["enheter"],
        "twoStopCalls": stat["to_stopp_kall"], "twoStopFound": stat["to_stopp_funnet"], "minutes": round(minutter, 1),
        "source": "Kiwi.com", "note": avbrutt,
    })
    print(f"Ferdig: {kiwi.kall} kall ({stat['ekstra']} ekstra for feil avreiseflyplass), {stat['feil']} feil, "
          f"{stat['enheter']} enheter, {stat['to_stopp_kall']} kall med 2 stopp ({stat['to_stopp_funnet']} treff), "
          f"{sjekket} priser oppdatert, {len(ruter)} ruter, "
          f"{minutter:.1f} min, snitt {snitt:.2f} s svartid per kall" + (f" – {avbrutt}" if avbrutt else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
