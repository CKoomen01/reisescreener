"""Bygger data/destinasjoner.json fra reisemaal.py + klima + bilder.

Kjøres fra repo-roten når katalogen endres (ikke daglig):
    python kode/katalog/bygg_katalog.py            henter det som mangler, gjenbruker cache
    python kode/katalog/bygg_katalog.py --bare-cache   ingen nettkall for klima
"""
from __future__ import annotations

import sys
from pathlib import Path

HER = Path(__file__).resolve().parent
sys.path.insert(0, str(HER))
sys.path.insert(0, str(HER.parent))

import bilder  # noqa: E402
import flyplasser  # noqa: E402
import klima  # noqa: E402
from reisemaal import GRUNN_NOKTERN, GRUNN_VANLIG, PRISNIVAA, REISEMAAL  # noqa: E402

from felles.lagring import i_dag, oppdater_status, skriv_json  # noqa: E402

FORBUDT = ["perle", "skjult skatt", "noe for enhver smak", "pulserende", "sjarmerende", "magisk", "idyllisk", "!"]


def _rund10(x: float) -> int:
    return int(round(x / 10.0)) * 10


def dognforbruk(s: dict) -> dict:
    faktor = PRISNIVAA[s["cc"]] / 100 * s.get("pris", 1.0)
    return {"low": _rund10(GRUNN_NOKTERN * faktor), "mid": _rund10(GRUNN_VANLIG * faktor)}


def kontroller(s: dict) -> list[str]:
    feil = []
    if len(s["tagline"]) > 80:
        feil.append(f"tagline er {len(s['tagline'])} tegn")
    tekst = " ".join([s["tagline"], s["om"], *s["hoydepunkt"]]).lower()
    feil += [f"forbudt ord «{o}»" for o in FORBUDT if o in tekst]
    if len(s["sesong"]) != 12:
        feil.append("sesong må ha 12 måneder")
    return feil


def main() -> None:
    bare_cache = "--bare-cache" in sys.argv
    for s in REISEMAAL:
        for f in kontroller(s):
            print(f"ADVARSEL {s['id']}: {f}")

    klimainfo = {"hentet": 0, "feil": 0, "stoppet": False}
    if not bare_cache:
        print("Klima (Open-Meteo) ...")
        klimainfo = klima.hent_radata(REISEMAAL)

    print("Bilder (Wikimedia Commons) ...")
    bildesett, bildeinfo = bilder.velg_bilder(REISEMAAL)

    ut, uten_klima, aar_brukt = [], [], set()
    for s in REISEMAAL:
        klimadata, aar = klima.normaler(s["id"])
        if klimadata is None:
            uten_klima.append(s["id"])
        aar_brukt.update(aar)
        fly, flyinfo = flyplasser.for_sted(s["fly"], s["lat"], s["lon"])
        d = {
            "id": s["id"],
            "name": s["navn"],
            "country": s["land"],
            "countryCode": s["cc"],
            "region": s["region"],
            "lat": s["lat"],
            "lon": s["lon"],
            "airports": fly,
            "types": s["typer"],
            "tripLengths": s["turer"],
            "tagline": s["tagline"],
            "about": s["om"],
            "highlights": s["hoydepunkt"],
            "season": {str(i + 1): v for i, v in enumerate(s["sesong"])},
            "climate": klimadata,
            "dailySpend": dognforbruk(s),
            "images": [{k: v for k, v in b.items() if k != "file"} for b in bildesett.get(s["id"], [])],
        }
        if flyinfo:
            d["airportInfo"] = flyinfo  # navn og km i luftlinje, bare for steder med flere flyplasser
        if "heiskort" in s:
            d["liftPass"] = s["heiskort"]  # NOK per person per dag, ikke med i dailySpend
        ut.append(d)

    skriv_json("destinasjoner.json", {"generated": i_dag(), "destinations": ut})
    info = {
        "ok": not uten_klima and bildeinfo["uten_bilde"] == 0,
        "destinations": len(ut),
        "withImages": sum(1 for d in ut if d["images"]),
        "withClimate": len(ut) - len(uten_klima),
        "climateYears": sorted(aar_brukt),
        "climateFetched": klimainfo["hentet"],
        "errors": klimainfo["feil"] + bildeinfo["feil"],
    }
    oppdater_status("katalog", info)
    print(info)
    if uten_klima:
        print("Mangler klima:", ", ".join(uten_klima))


if __name__ == "__main__":
    main()
