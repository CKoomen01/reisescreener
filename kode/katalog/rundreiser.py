"""Bygger data/rundreiser.json: åpen kjeve (fly inn ett sted, hjem fra et annet).

Kjøres fra repo-roten når lista endres (ikke daglig):
    python kode/katalog/rundreiser.py

Transporttid og pris er hentet for hånd fra transportselskapenes egne sider,
bestillingssystemer eller offisielle ruteopplysninger (se `kilde` og `grunnlag`
per par). Ingen tall er gjettet: finnes ikke en pris hos selskapet, er `pris`
null og `merknad` sier hvorfor. Priser i utenlandsk valuta regnes om til NOK
med dagens kurs fra Norges Bank (felles/valuta.py) og rundes til nærmeste 10 kr.
`sesong` er den laveste av de to stedenes sesongverdi hver måned, `typer` er
unionen av stedenes typer.
"""
from __future__ import annotations

import sys
from pathlib import Path

HER = Path(__file__).resolve().parent
sys.path.insert(0, str(HER))
sys.path.insert(0, str(HER.parent))

from reisemaal import REISEMAAL  # noqa: E402

from felles.lagring import i_dag, skriv_json  # noqa: E402
from felles.valuta import kurs  # noqa: E402

TRENITALIA = ("https://www.lefrecce.it", "Trenitalia sitt bestillingssystem (lefrecce.it), søk 10.02.2027 og "
              "12.03.2027, laveste pris blant tog innenfor 20 % av raskeste reisetid, direkte tog")
FLIXBUS = ("https://www.flixbus.no", "FlixBus sitt bestillingssystem, søk 10.02., 12.03. og 12.05.2027, "
           "laveste pris blant direkte avganger; tid er typisk (median) reisetid")
RENFE = "Renfe «Horarios y precios» (horarios.renfe.com) for 13.01.2027, laveste Turista-pris for raskeste togtype"

# (fra, til, inn, ut, type, tid, pris, valuta, selskap, kilde, grunnlag, merknad, forslag, netter)
PAR = [
    ("roma", "amalfi", "FCO", "NAP", "tog", "1 t 10 min", 18.90, "EUR", "Trenitalia (Frecciarossa)", *TRENITALIA,
     "Toget går Roma Termini–Napoli Centrale. Videre til Positano/Amalfi med ferje eller SITA-buss er ikke med i prisen.",
     "3 netter Roma, 4 netter Amalfikysten", [3, 4]),
    ("firenze", "roma", "FLR", "FCO", "tog", "1 t 33 min", 19.90, "EUR", "Trenitalia (Frecciarossa)", *TRENITALIA,
     None, "3 netter Firenze, 3 netter Roma", [3, 3]),
    ("milano", "venezia", "MXP", "VCE", "tog", "2 t 28 min", 19.90, "EUR", "Trenitalia (Frecciarossa)", *TRENITALIA,
     None, "2 netter Milano, 3 netter Venezia", [2, 3]),
    ("firenze", "venezia", "FLR", "VCE", "tog", "2 t 14 min", 22.90, "EUR", "Trenitalia (Frecciarossa)", *TRENITALIA,
     None, "3 netter Firenze, 3 netter Venezia", [3, 3]),
    ("bologna", "firenze", "BLQ", "FLR", "tog", "37 min", 11.90, "EUR", "Trenitalia (Frecciarossa)", *TRENITALIA,
     None, "2 netter Bologna, 3 netter Firenze", [2, 3]),
    ("palermo", "sicilia", "PMO", "CTA", "tog", "2 t 57 min", 17.20, "EUR", "Trenitalia (Regionale veloce)", *TRENITALIA,
     "Toget går Palermo Centrale–Catania Centrale.", "3 netter Palermo, 4 netter Catania/Taormina", [3, 4]),
    ("split", "dubrovnik", "SPU", "DBV", "buss", "ca. 4 t", 10.99, "EUR", "FlixBus", *FLIXBUS,
     "Raskeste avgang 3 t 45 min. Bussen krysser kort Bosnia-Hercegovina ved Neum (ta med pass).",
     "4 netter Split, 3 netter Dubrovnik", [4, 3]),
    ("dubrovnik", "kotor", "DBV", "TIV", "buss", "ca. 2 t 20 min", 36.00, "EUR", "FlixBus (partnerselskap)", *FLIXBUS,
     "Bussen krysser grensen mellom Kroatia og Montenegro.", "3 netter Dubrovnik, 3 netter Kotor", [3, 3]),
    ("tallinn", "riga", "TLL", "RIX", "buss", "ca. 4 t 35 min", 6.99, "EUR", "FlixBus", *FLIXBUS,
     "Lux Express kjører også strekningen, men prisen der er ikke sjekket.", "2 netter Tallinn, 3 netter Riga", [2, 3]),
    ("riga", "vilnius", "RIX", "VNO", "buss", "ca. 4 t 10 min", 7.49, "EUR", "FlixBus", *FLIXBUS,
     None, "3 netter Riga, 2 netter Vilnius", [3, 2]),
    ("helsinki", "tallinn", "HEL", "TLL", "ferje", "ca. 2 t 30 min", 14.00, "EUR", "Viking Line",
     "https://www.sales.vikingline.com/find-trip/regular-trips/helsinki-tallinn/one-way/",
     "Viking Line sin eksempelpris for enveisbillett, reise 21.12.2026–28.02.2027, bestilt innen 10.01.2027",
     "Prisen varierer med avgang og belegg. Tallink og Eckerö Line kjører også (rundt 2 t).",
     "2 netter Helsinki, 3 netter Tallinn", [2, 3]),
    ("edinburgh", "london", "EDI", "LHR", "tog", "4 t 11 min–4 t 30 min", 34.40, "GBP", "LNER",
     "https://www.lner.co.uk/routes/edinburgh-to-london-kings-cross-trains/",
     "LNER sine sider: «Advance»-billett Edinburgh–London King's Cross fra £34.40 (11.01.2027)",
     "Advance-billetter er bundet til avgang og selges i begrenset antall.",
     "3 netter Edinburgh, 3 netter London", [3, 3]),
    ("london", "paris", "LHR", "CDG", "tog", "2 t 16 min", None, "GBP", "Eurostar",
     "https://www.eurostar.com/uk-en/train/london-to-paris",
     "Eurostar sine sider: reisetid 2 t 16 min",
     "Ingen enveispris: Eurostar oppgir «fra £39» bare når billetten kjøpes som tur-retur.",
     "3 netter London, 3 netter Paris", [3, 3]),
    ("praha", "wien", "PRG", "VIE", "tog", "4 t 13 min", 18.50, "EUR", "ČD/ÖBB (railjet)",
     "https://www.cd.cz/en/typy-jizdenek/mezinarodni-jizdenky/-28875/",
     "Pris: ČD «First Minute Europe» Praha–Wien 2. klasse fra EUR 18.50 (kvote, bundet til tog). "
     "Tid: ÖBB rutesøk 13.01.2027 (fahrplan.oebb.at), direkte railjet",
     None, "3 netter Praha, 3 netter Wien", [3, 3]),
    ("wien", "budapest", "VIE", "BUD", "tog", "2 t 49 min", None, "EUR", "ÖBB/MÁV (railjet og EuroCity)",
     "https://fahrplan.oebb.at/",
     "Tid: ÖBB rutesøk Wien Hbf–Budapest-Keleti 13.01.2027, raskeste direkte tog",
     "Ingen pris: ÖBB viser Sparschiene-priser bare i billettbestillingen, og sidene oppgir ingen fra-pris.",
     "3 netter Wien, 3 netter Budapest", [3, 3]),
    ("krakow", "warszawa", "KRK", "WAW", "tog", "2 t 15 min", None, "PLN", "PKP Intercity (EIP)",
     "https://www.intercity.pl/warszawa-krakow-z-pociagami-pkp-intercity!",
     "Tid: ÖBB rutesøk Kraków Główny–Warszawa Centralna 13.01.2027 (EIP), PKP oppgir 2 t 21 min",
     "Ingen pris: PKP Intercity har dynamiske priser i bestillingen, og prislisten gir ikke en entydig pris for strekningen.",
     "3 netter Kraków, 2 netter Warszawa", [3, 2]),
    ("lisboa", "porto", "LIS", "OPO", "tog", "ca. 3 t", 35.70, "EUR", "CP (Alfa Pendular)",
     "https://www.cp.pt/info/documents/d/cp/precos-alfa-pendular-lisboa-porto-braga",
     "CP sin prisliste Alfa Pendular, Lisboa–Porto Campanhã, Turística, gyldig fra 01.01.2026. "
     "Tid fra CP sine rutetabeller (ca. 3 t Santa Apolónia–Campanhã)",
     "CP selger kampanjebilletter med opptil 65–80 % rabatt i perioder.",
     "3 netter Lisboa, 3 netter Porto", [3, 3]),
    ("lisboa", "algarve", "LIS", "FAO", "tog", "ca. 3 t", 24.00, "EUR", "CP (Intercidades)",
     "https://www.cp.pt/info/documents/d/cp/precos-intercidades-lisboa-faro",
     "CP sin prisliste Intercidades Lisboa Oriente–Faro, 2. klasse. Tid: CP sin rutetabell fra 13.12.2026 "
     "(Lisboa Oriente 08:23–Faro 11:27)",
     None, "3 netter Lisboa, 4 netter Algarve", [3, 4]),
    ("madrid", "barcelona", "MAD", "BCN", "tog", "3 t 2 min", 124.50, "EUR", "Renfe (AVE)",
     "https://horarios.renfe.com/HIRRenfeWeb/", RENFE,
     "iryo og Ouigo kjører også strekningen, ofte billigere, men er ikke sjekket.",
     "3 netter Madrid, 4 netter Barcelona", [3, 4]),
    ("madrid", "sevilla", "MAD", "SVQ", "tog", "2 t 38 min", 84.40, "EUR", "Renfe (AVE)",
     "https://horarios.renfe.com/HIRRenfeWeb/", RENFE,
     None, "3 netter Madrid, 3 netter Sevilla", [3, 3]),
    ("barcelona", "valencia", "BCN", "VLC", "tog", "2 t 47 min", 57.20, "EUR", "Renfe (Euromed)",
     "https://horarios.renfe.com/HIRRenfeWeb/", RENFE,
     None, "4 netter Barcelona, 3 netter Valencia", [4, 3]),
    ("sevilla", "malaga", "SVQ", "AGP", "tog", "2 t", 46.70, "EUR", "Renfe (Avant)",
     "https://horarios.renfe.com/HIRRenfeWeb/", RENFE,
     None, "3 netter Sevilla, 4 netter Málaga", [3, 4]),
    ("kobenhavn", "stockholm", "CPH", "ARN", "tog", "ca. 5 t 10 min", None, "SEK", "SJ",
     "https://www.sj.se/inspiration-och-kampanjer/strackor/stockholm-kopenhamn",
     "SJ sine sider: direkte tog København H–Stockholm C, ca. 5 t 10 min, fra 20.01.2027",
     "Ingen pris: SJ oppgir ingen fra-pris for strekningen, bare i bestillingen.",
     "2 netter København, 3 netter Stockholm", [2, 3]),
    ("nice", "provence", "NCE", "MRS", "tog", "ca. 2 t 30 min", 42.50, "EUR", "SNCF (TER Sud)",
     "https://www.ter.sncf.com/sud-provence-alpes-cote-d-azur/trajet-nice-marseille",
     "TER Sud sine sider: fullpris enveis Nice–Marseille 42,50 €, snitt reisetid ca. 2 t 30 min",
     "TGV INOUI og OUIGO kjører også strekningen, ofte billigere ved tidlig bestilling.",
     "3 netter Nice, 4 netter Provence", [3, 4]),
]


def main() -> None:
    steder = {s["id"]: s for s in REISEMAAL}
    ut = []
    for (fra, til, inn, utfly, typ, tid, pris, valuta, selskap, kilde, grunnlag, merknad, forslag, netter) in PAR:
        a, b = steder[fra], steder[til]
        assert inn in a["fly"] and utfly in b["fly"], (fra, til)
        nok = int(round(pris * kurs(valuta) / 10.0)) * 10 if pris is not None else None
        d = {
            "id": f"{fra}-{til}",
            "fra": fra,
            "til": til,
            "inn": inn,
            "ut": utfly,
            "transport": {
                "type": typ,
                "tid": tid,
                "pris": {"fra": nok, "valuta": "NOK", "per": "person",
                         "original": {"belop": pris, "valuta": valuta} if pris is not None else None},
                "selskap": selskap,
                "kilde": kilde,
                "grunnlag": grunnlag,
            },
            "forslag": forslag,
            "netter": netter,
            "typer": sorted(set(a["typer"]) | set(b["typer"])),
            "sesong": [min(x, y) for x, y in zip(a["sesong"], b["sesong"])],
        }
        if merknad:
            d["transport"]["merknad"] = merknad
        ut.append(d)
    skriv_json("rundreiser.json", {"oppdatert": i_dag(), "rundreiser": ut})
    print(f"{len(ut)} rundreiser skrevet")


if __name__ == "__main__":
    main()
