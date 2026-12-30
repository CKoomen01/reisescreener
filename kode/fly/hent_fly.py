"""Henter flypriser (tur–retur, per person, NOK) og skriver data/fly.json.

Kilde: Kiwi.com sin offentlige MCP-server (se kiwi.py for begrunnelse).

Én «enhet» = avreise × måned × turlengde. En enhet dekker alle reisemål med
ceil(antall mål / 15) kall, fordi ett kall gir billigste tur per by for opptil 15 mål
over en hel måned (maks 1 stopp per vei). Mål uten treff får deretter ett nytt søk med maks
2 stopp per vei (ceil(mål uten treff / 15) kall); treffet lagres med `stops` = 2 (eller 1).

Alle flyplassene i `airports` søkes (London: LHR, LGW, STN, LTN) og lagres som egne ruter (OSL-STN).
Siden velger den billigste, med et påslag for lang vei til byen. Torp (TRF) er egen avreise.

Turlengder (LENGDER): fire fra før (helg, helg-tor, helg-man, uke) og to med ukedager (fra 2026-12-27):
  hverdag      3–4 netter, ut søn/man/tir, hjem ons/tor/fre
  uke-hverdag  7 netter, ut man–fre, hjem man–fre
Reiser med feil ukedag eller feil antall datoer mellom ut og hjem forkastes (Kiwi teller netter fra ankomst,
så et fly som lander etter midnatt kan gi én dag for mye). De nye lengdene søkes bare med maks 1 stopp.

Klokkeslett: `dep` = lokal avgang ut fra avreiseflyplassen, `arr` = lokal landing hjemme (HH:MM), `arrDay` = 1
bare når hjemreisen lander dagen etter `back`. Brukes til å se om bussen til/fra flyplassen rekker.

Kabinkoffert: hvert søk gjøres både med (Kiwis koffertpris) og uten. Uten koffert legges selskapets eget gebyr til
(data/kabinkoffert.json, midt i prisspennet) når alle selskapene er kjent, og den billigste av de to lagres. Slike
oppføringer har `bare` (billetten alene) og `koffert` (gebyret tur-retur), og vises som «ca.» i siden.

Uke for uke: med --grundig-minutter søkes de 15 billigste stedene fra GRUNDIG_OPPHAV også én uke om gangen
(`grundig`: 1), fordi månedssøket overser noen billige turer.

Kjøretid (målt 2026-12-26/27 i Actions: ≈ 2,6 s per kall inkl. 1,5 s pause; én enhet tar ≈ 50 s fra OSL,
≈ 30 s fra BGO/SVG/TRD/TOS og ≈ 20 s fra TRF; OSL er dyrest fordi Torp-treff krever egne søk):
  6 avreiser × 12 mnd × 6 lengder = 432 enheter + innenlands 4 × 12 × 6 = 288 enheter ≈ 300–330 min for alt
  (anslag, de nye lengdene er bare målt på fire enheter).
  Hver kjøring stopper etter --maks-minutter (90 i daglig.py); jobben går 2× i døgnet (180 min kapasitet), så
  en full runde tar knapt to døgn. Simulert med prioriter(): nye enheter fylt på 1–2 døgn, ingen enhet eldre enn 2 dager.

Innenlands til Oslo («Via Oslo på egne billetter» i siden): for SVG/BGO/TRD/TOS hentes også
direkte tur–retur til OSL, og billigste pris lagres per eksakt datopar (`domestic` i fly.json).
Bare datopar som en OSL-rute i fly.json faktisk bruker den måneden og lengden søkes, mest brukte
først, maks INNLAND_TAK per enhet. Ett kall per datopar; for lengder med få mulige datopar først
ett månedskall, som gjerne dekker 1–3 av dem (Kiwi gir maks 15 reiseruter per kall). Er OSL ikke
sjekket for enheten ennå, venter den til neste kjøring. Datopar ingen OSL-rute bruker lenger,
ryddes bort etter INNLAND_UBRUKT dager. Enhetene går i samme rotasjon (nøkkel
`innland:SVG|YYYY-MM|lengde` i lastChecked) med litt lavere prioritet enn rutene.

Rotasjon: enheter som er sjekket før, sorteres etter alder (≥ FORFALT_DAGER dager går først, eldst
foran), så hvor nær måneden er og om avreisen er OSL/TRF/BGO. Enheter som aldri er sjekket (ny måned eller
ny turlengde) flettes inn annenhver gang, så de fylles raskt uten å stanse resten. Med --maks-sok /
--maks-minutter kjøres bare de viktigste; resten beholder forrige verdi (med `checked`-dato).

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
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # kode/
from felles import lagring  # noqa: E402
from kiwi import MAKS_PER_KALL, Kiwi, KiwiFeil  # noqa: E402

ALLE_OPPHAV = ["OSL", "TRF", "BGO", "HAU", "SVG", "TRD", "TOS"]
PRIORITERT = {"OSL", "TRF", "BGO"}
UTEN_2STOPP = {"TRF", "HAU"}   # små flyplasser: 2 stopp derfra er ikke verdt kallene
INNLAND_OPPHAV = ["SVG", "BGO", "HAU", "TRD", "TOS"]   # innenlands til/fra OSL for «via Oslo»
GRUNDIG_OPPHAV = ["BGO", "HAU", "SVG"]           # søkes også uke for uke, de billigste målene
GRUNDIG_MND = 6      # så mange måneder fram
GRUNDIG_GYLDIG = 3   # dager et billigere uke for uke-treff står seg mot et dyrere månedssøk
GRUNDIG = "grundig:"                            # prefiks i lastChecked
INNLAND = "innland:"                            # prefiks i lastChecked
LENGDER = {
    # fly_days: 0 = søndag … 6 = lørdag (Kiwi sitt format)
    "helg": {"netter": (2, 2), "ut": "5", "hjem": "0"},        # fredag → søndag
    "helg-tor": {"netter": (3, 3), "ut": "4", "hjem": "0"},    # torsdag → søndag
    "helg-man": {"netter": (3, 3), "ut": "5", "hjem": "1"},    # fredag → mandag
    "uke": {"netter": (7, 7), "ut": "6,0", "hjem": "6,0"},     # lør/søn → lør/søn
    "hverdag": {"netter": (3, 4), "ut": "0,1,2", "hjem": "3,4,5"},              # søn/man/tir → ons/tor/fre
    "uke-hverdag": {"netter": (7, 7), "ut": "1,2,3,4,5", "hjem": "1,2,3,4,5"},  # man–fre → man–fre
}
UKEDAGSLENGDER = {"hverdag", "uke-hverdag"}   # uten 2 stopp-søk, og utenfor level/typicalRange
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
FORFALT_DAGER = 3    # så gammelt eller eldre = «forfalt», kjøres først
INNLAND_TAK = 8      # maks datopar per innenlandsenhet
INNLAND_UBRUKT = 10  # innenlands datopar som ingen OSL-rute bruker, slettes etter så mange dager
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


def alle_selskaper(itin: dict) -> list[str]:
    navn = []
    for leg in (itin.get("outbound") or {}, itin.get("inbound") or {}):
        for seg in leg.get("segments") or []:
            n = FLYSELSKAP.get(seg.get("carrierName"), seg.get("carrierName") or seg.get("carrier"))
            if n and n not in navn:
                navn.append(n)
    return navn


def flyselskap(itin: dict) -> str:
    navn = alle_selskaper(itin)
    return " + ".join(navn[:2]) if navn else None


KABIN = (lagring.les_json("kabinkoffert.json") or {}).get("selskaper", {})


def kabingebyr(navn: list[str], stopp: int) -> int | None:
    """Kabinkoffert tur-retur kjøpt hos selskapene selv: midt i prisspennet deres. None når et av dem er ukjent.

    Samme regel som kabinGebyr i assets/js/pakke.js. Ett selskap flyr begge veier, to selskaper én vei hver
    (eller deler på begge, som gir samme sum). Tas gebyret per flyvning, regnes det for hver mellomlanding også.
    """
    if not 1 <= len(navn) <= 2 or (len(navn) == 2 and stopp) or any(n not in KABIN for n in navn):
        return None
    sum_ = 0
    for n in navn:
        k = KABIN[n]
        sum_ += (k["fra"] + k["til"]) / 2 * (2 // len(navn)) * (stopp + 1 if k["perFlyvning"] else 1)
    return round(sum_)


def med_eget_gebyr(itin: dict, i_dag: str) -> dict | None:
    """Oppføring for en reise søkt uten kabinkoffert: price = billetten + selskapets eget koffertgebyr."""
    o = til_oppforing(itin, i_dag)
    gebyr = kabingebyr(alle_selskaper(itin), o["stops"])
    return None if gebyr is None else {**o, "price": o["price"] + gebyr, "bare": o["price"], "koffert": gebyr}


def ukedager(kiwi_dager: str) -> set[int]:
    """Kiwi: 0 = søndag … 6 = lørdag. Python: 0 = mandag … 6 = søndag."""
    return {(int(x) - 1) % 7 for x in kiwi_dager.split(",")}


def riktige_datoer(ut: str | None, hjem: str | None, lengde: str) -> bool:
    """Stemmer ukedagene og antall netter (datoer mellom avreise ut og avreise hjem) med LENGDER?"""
    try:
        d1, d2 = date.fromisoformat((ut or "")[:10]), date.fromisoformat((hjem or "")[:10])
    except ValueError:
        return False
    le = LENGDER[lengde]
    lo, hi = le["netter"]
    return lo <= (d2 - d1).days <= hi and d1.weekday() in ukedager(le["ut"]) and d2.weekday() in ukedager(le["hjem"])


def itin_datoer_ok(itin: dict, lengde: str) -> bool:
    return riktige_datoer((itin.get("outbound") or {}).get("departureTime"),
                          (itin.get("inbound") or {}).get("departureTime"), lengde)


def klokkeslett(itin: dict) -> dict:
    """dep/arr (lokal HH:MM) og arrDay når hjemreisen lander en senere dato enn den går."""
    avgang = (itin.get("outbound") or {}).get("departureTime") or ""
    hjem = itin.get("inbound") or {}
    fra, til = hjem.get("departureTime") or "", hjem.get("arrivalTime") or ""
    ut = {}
    if len(avgang) >= 16:
        ut["dep"] = avgang[11:16]
    if len(til) >= 16:
        ut["arr"] = til[11:16]
        if len(fra) >= 10:
            dager = (date.fromisoformat(til[:10]) - date.fromisoformat(fra[:10])).days
            if dager > 0:
                ut["arrDay"] = dager
    return ut


def til_oppforing(itin: dict, i_dag: str) -> dict:
    ut, hjem = itin["outbound"], itin.get("inbound") or {}
    return {
        "price": round(float(itin["price"])),
        "out": ut["departureTime"][:10],
        "back": (hjem.get("departureTime") or "")[:10] or None,
        "stops": max(ut.get("stops", 0), hjem.get("stops", 0)),
        "airline": flyselskap(itin),
        "durationMin": round((ut.get("durationSeconds") or 0) / 60) or None,
        **klokkeslett(itin),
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
    """Rekkefølgen enhetene kjøres i: kjente etter alder, med aldri sjekkede flettet inn annenhver gang."""
    def ny_poeng(e):
        opphav, _mnd, _lengde, idx, *type_ = e
        # rutene før innenlands (som trenger OSL-rutene), nære måneder og prioriterte avreiser først
        return (bool(type_) and type_[0] == "innland", idx + (0 if opphav in PRIORITERT else 1.5))

    def poeng(e):
        opphav, mnd, lengde, idx, *type_ = e
        innland = bool(type_) and type_[0] == "innland"
        alder = (i_dag - date.fromisoformat(sist_sjekket[enhet_nokkel(e)])).days
        if alder == 0:
            return (3, 0, 0)                   # allerede sjekket i dag
        verdi = -idx * 0.1 - (0 if opphav in PRIORITERT else 0.4) - (0 if lengde == "helg" else 0.05)
        if innland:
            verdi -= 0.5                       # innenlandspriser endres sjeldnere enn utenlandsrutene
        if alder >= FORFALT_DAGER:
            return (0, -alder, -verdi)
        return (1, -(alder + verdi), 0)

    nye = sorted((e for e in enheter if enhet_nokkel(e) not in sist_sjekket), key=ny_poeng)
    kjente = sorted((e for e in enheter if enhet_nokkel(e) in sist_sjekket), key=poeng)
    ut = []
    for i in range(max(len(nye), len(kjente))):
        ut += kjente[i:i + 1] + nye[i:i + 1]
    return ut


# --- kjøring ----------------------------------------------------------------

def _sok_mal(kiwi: Kiwi, grunn: dict, opphav: str, mal: list[str], steder: list[list[str]], dag: str, stat: dict,
             lengde: str, merke: str = "", les=None) -> dict:
    """Søker billigste tur for en liste flyplasser (15 per kall). Returnerer {flyplass: oppføring}."""
    les = les or til_oppforing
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
            if riktig_opphav(it, opphav) and itin_datoer_ok(it, lengde):
                o = les(it, dag)
                if o and (dest not in funnet or o["price"] < funnet[dest]["price"]):
                    funnet[dest] = o
            else:
                feil_opphav.append(dest)

    # Mål der billigste tur gikk fra feil flyplass (f.eks. Torp) eller hadde feil datoer: eget søk uten one_for_city
    for dest in dict.fromkeys(feil_opphav):
        if dest in funnet or les is not til_oppforing:   # ekstrasøk bare for hovedsøket
            continue
        stat["ekstra"] += 1
        for it in kall(flyTo=dest) or []:  # sortert på pris
            if (riktig_opphav(it, opphav) and itin_datoer_ok(it, lengde)
                    and it["outbound"]["route"][-1] == dest and it["inbound"]["route"][0] == dest):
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
    funnet = _sok_mal(kiwi, grunn, opphav, flyplassliste(steder), steder, dag, stat, lengde)
    behold_billigst(funnet, _sok_mal(kiwi, {**grunn, "adults_hand_bags": [0]}, opphav, flyplassliste(steder), steder,
                                     dag, stat, lengde, " (eget gebyr)", med_eget_gebyr))
    if to_stopp and opphav not in UTEN_2STOPP and lengde not in UKEDAGSLENGDER:
        mangler = list(dict.fromkeys(a[0] for a in steder if not any(fp in funnet for fp in a)))
        if mangler:
            n_for = len(funnet)
            funnet.update(_sok_mal(kiwi, {**grunn, "max_sector_stopovers": 2}, opphav, mangler, steder, dag, stat, lengde, " (2 stopp)"))
            stat["to_stopp_kall"] += math.ceil(len(mangler) / MAKS_PER_KALL)
            stat["to_stopp_funnet"] += len(funnet) - n_for
    return funnet


def behold_billigst(funnet: dict, nye: dict) -> None:
    for dest, o in nye.items():
        if dest not in funnet or o["price"] < funnet[dest]["price"]:
            funnet[dest] = o


def aktuelle_mal(ruter: dict, opphav: str, mnd: str, lengde: str, steder: list[list[str]]) -> list[str]:
    """De billigste flyplassene fra avreisen denne måneden og lengden, én per sted, maks ett kall."""
    pris = {}
    for navn, data in ruter.items():
        o = data["months"].get(mnd, {}).get(lengde) if navn.startswith(opphav + "-") else None
        if o and (o.get("stops") or 0) < 2:
            pris[navn[4:]] = o["price"]
    ut: list[str] = []
    brukt: set[str] = set()
    for dest in sorted(pris, key=pris.get):
        naboer = {fp for a in steder if dest in a for fp in a}
        if naboer and not naboer & brukt:
            ut.append(dest)
            brukt |= naboer
        if len(ut) == MAKS_PER_KALL:
            break
    return ut


def kjor_grundig(kiwi: Kiwi, opphav: str, mnd: str, lengde: str, mal: list[str], steder: list[list[str]],
                 i_dag: date, stat: dict) -> dict:
    """Samme søk uke for uke i måneden, med og uten kabinkoffert. Månedssøket til Kiwi overser noen turer:
    målt 2026-12-29 ble 10 av 30 ruter billigere uke for uke (som regel 2–17 %)."""
    grunn = lag_soketekst(opphav, mnd, lengde, i_dag)
    avreiser = sorted({date.fromisoformat(u) for u, _ in datopar(mnd, lengde, i_dag)})
    if grunn is None or not avreiser or not mal:
        return {}
    lo, hi = LENGDER[lengde]["netter"]
    funnet: dict = {}
    fra = avreiser[0]
    while fra <= avreiser[-1]:
        til = min(fra + timedelta(days=6), avreiser[-1])
        vindu = {**grunn, "departureDate": kiwidato(fra), "departureDateTo": kiwidato(til),
                 "returnDate": kiwidato(fra + timedelta(days=lo)), "returnDateTo": kiwidato(til + timedelta(days=hi))}
        for kofferter, les in ((1, til_oppforing), (0, med_eget_gebyr)):
            behold_billigst(funnet, _sok_mal(kiwi, {**vindu, "adults_hand_bags": [kofferter]}, opphav, mal, steder,
                                             i_dag.isoformat(), stat, lengde, " (uke for uke)", les))
        fra = til + timedelta(days=1)
    return funnet


def datopar(mnd: str, lengde: str, i_dag: date) -> list[tuple[str, str]]:
    """Alle (ut, hjem) i måneden med samme ukedager og netter som LENGDER (ut fra i morgen)."""
    aar, m = map(int, mnd.split("-"))
    lo, hi = LENGDER[lengde]["netter"]
    ut = []
    d = max(date(aar, m, 1), i_dag + timedelta(days=1))
    while d.month == m and d.year == aar:
        for netter in range(lo, hi + 1):
            hjem = (d + timedelta(days=netter)).isoformat()
            if riktige_datoer(d.isoformat(), hjem, lengde):
                ut.append((d.isoformat(), hjem))
        d += timedelta(days=1)
    return ut


def brukte_datopar(ruter: dict, mnd: str, lengde: str) -> Counter:
    """Hvor mange OSL-ruter i fly.json som bruker hvert datopar («ut|hjem») i måneden og lengden."""
    teller: Counter = Counter()
    for navn, data in ruter.items():
        o = data["months"].get(mnd, {}).get(lengde) if navn.startswith("OSL-") else None
        if o and o.get("back"):
            teller[f"{o['out']}|{o['back']}"] += 1
    return teller


def _innland_ok(it: dict, opphav: str) -> bool:
    ut, hjem = it.get("outbound") or {}, it.get("inbound") or {}
    return (ut.get("route") == [opphav, "OSL"] and hjem.get("route") == ["OSL", opphav]
            and not ut.get("stops") and not hjem.get("stops"))


def kjor_innland(kiwi: Kiwi, opphav: str, mnd: str, lengde: str, i_dag: date, stat: dict, brukt: Counter) -> dict:
    """Billigste direkte tur–retur opphav ↔ OSL per eksakt datopar OSL-rutene bruker (`brukt`, se brukte_datopar).

    Returnerer {"ut|hjem": {"price", "airline", "dep", "arr", "checked"}} og None for datopar uten treff
    (så gamle verdier kan fjernes). Mest brukte datopar først, maks INNLAND_TAK.
    """
    mulige = datopar(mnd, lengde, i_dag)
    par = sorted((p for p in mulige if brukt["|".join(p)]), key=lambda p: (-brukt["|".join(p)], p))[:INNLAND_TAK]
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
                funnet[nokkel] = {"price": pris, "airline": flyselskap(it), **klokkeslett(it), "checked": dag}

    grunn = lag_soketekst(opphav, mnd, lengde, i_dag)
    if grunn is None:
        return {}
    grunn.update(flyTo="OSL", max_sector_stopovers=0)
    feilet = set()
    # Månedskallet lønner seg bare når det meste av det det kan treffe, er datopar vi trenger
    if len(par) >= 3 and len(mulige) <= 2 * len(par):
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
    """Setter direct, typicalRange og level for en rute ut fra egne observasjoner.

    Ukedagslengdene er ikke med i typicalRange og level: de kom til 2026-12-27, så nivået ville sett
    lavere eller høyere ut bare fordi utvalget endret seg.
    """
    data["direct"] = any(o.get("stops") == 0 for m in data["months"].values() for o in m.values())
    oppf = [o for m in data["months"].values() for l, o in m.items() if l not in UKEDAGSLENGDER]

    # Egen historikk: per dag, median av alle måneder/lengder for ruten
    per_dag: dict[str, list[int]] = {}
    for nokkel, rekke in historikk.items():
        navn, _mnd, lengde = nokkel.split("|")
        if navn != rute or lengde in UKEDAGSLENGDER:
            continue
        for dag, pris in rekke:
            if dag < lagring.NY_REGNEMAATE:
                continue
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
    ap.add_argument("--lengder", default=",".join(LENGDER))
    ap.add_argument("--maaneder", type=int, default=12)
    ap.add_argument("--maks-sok", type=int, default=0, help="maks antall søkekall (0 = ingen grense)")
    ap.add_argument("--maks-minutter", type=float, default=80, help="stopp pent etter så mange minutter")
    ap.add_argument("--grundig-minutter", type=float, default=0, help="så mange minutter søkes uke for uke fra GRUNDIG_OPPHAV etterpå")
    ap.add_argument("--pause", type=float, default=1.5, help="sekunder mellom kall")
    ap.add_argument("--test", action="store_true", help="bruk innebygd testliste med 15 mål")
    ap.add_argument("--uten-2stopp", action="store_true", help="dropp ekstrasøket med maks 2 stopp for mål uten treff (ukedagslengdene har det aldri)")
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
        if a.maks_sok and kiwi.kall + (INNLAND_TAK if er_innland else kall_per_enhet) > a.maks_sok:
            avbrutt = "maks-sok nådd"
            break
        if (time.monotonic() - start) / 60 > a.maks_minutter:
            avbrutt = "tidsgrense nådd"
            break
        t0 = time.monotonic()
        if er_innland:
            brukt = brukte_datopar(ruter, mnd, lengde)
            if not brukt and f"OSL|{mnd}|{lengde}" not in sist_sjekket:
                continue                       # OSL er ikke sjekket ennå, så vi vet ikke hvilke datoer som trengs
            try:
                par = kjor_innland(kiwi, opph, mnd, lengde, i_dag, stat, brukt)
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
            gml = rute["months"].setdefault(mnd, {}).get(lengde)
            if gml and gml.get("grundig") and gml["price"] < o["price"] and gml["out"] > dag \
                    and gml["checked"] >= (i_dag - timedelta(days=GRUNDIG_GYLDIG)).isoformat():
                continue                       # nylig funnet billigere uke for uke
            rute["months"][mnd][lengde] = o
            historikk_nye[f"{opph}-{dest}|{mnd}|{lengde}"] = o["price"]
        # gamle verdier med feil ukedag/netter som ikke ble erstattet nå, skal ikke bli liggende
        for navn, data in ruter.items():
            gml = data["months"].get(mnd, {}).get(lengde) if navn.startswith(opph + "-") else None
            if gml and not riktige_datoer(gml.get("out"), gml.get("back"), lengde):
                del data["months"][mnd][lengde]
        billigst = min(funnet.items(), key=lambda kv: kv[1]["price"]) if funnet else None
        print(f"{opph} {mnd} {lengde:4s}: {len(funnet):3d} mål, {time.monotonic() - t0:4.1f} s"
              + (f", billigst {billigst[0]} {billigst[1]['price']} kr" if billigst else ""), flush=True)

    # Grundig søk uke for uke fra de viktigste avreisene, eldst sjekket først
    grundige = 0
    if a.grundig_minutter and not a.bare_innland and not (avbrutt or "").startswith("for mange feil"):
        stopp = time.monotonic() + a.grundig_minutter * 60
        ko = [(sist_sjekket.get(f"{GRUNDIG}{o}|{m}|{l}", ""), idx, o, m, l) for o in GRUNDIG_OPPHAV if o in opphav
              for idx, m in enumerate(mnder[:GRUNDIG_MND]) for l in lengder]
        bedre = 0
        for sist, _idx, opph, mnd, lengde in sorted(ko):
            if time.monotonic() > stopp:
                break
            if sist == dag:
                continue
            try:
                funnet = kjor_grundig(kiwi, opph, mnd, lengde, aktuelle_mal(ruter, opph, mnd, lengde, mal), mal, i_dag, stat)
            except KiwiFeil:
                avbrutt = "for mange feil på rad – beholder forrige data"
                break
            grundige += 1
            sist_sjekket[f"{GRUNDIG}{opph}|{mnd}|{lengde}"] = dag
            for dest, o in funnet.items():
                plass = ruter[f"{opph}-{dest}"]["months"][mnd]
                gml = plass.get(lengde)
                if gml and gml["price"] < o["price"] and gml.get("checked") == dag:
                    continue                   # månedssøket fant like bra eller bedre i dag
                bedre += bool(gml and o["price"] < gml["price"])
                plass[lengde] = {**o, "grundig": 1}
                historikk_nye[f"{opph}-{dest}|{mnd}|{lengde}"] = o["price"]
        print(f"Uke for uke: {grundige} enheter, {bedre} priser ble lavere", flush=True)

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
    i_bruk = {f"{o['out']}|{o['back']}" for navn, data in ruter.items() if navn.startswith("OSL-")
              for m in data["months"].values() for o in m.values()}
    grense_ubrukt = (i_dag - timedelta(days=INNLAND_UBRUKT)).isoformat()
    for o in list(innland):
        innland[o] = {k: v for k, v in sorted(innland[o].items())
                      if k.split("|")[0] >= i_morgen and v.get("checked", "") >= (grense if k in i_bruk else grense_ubrukt)}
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
        "thoroughUnits": grundige,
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
