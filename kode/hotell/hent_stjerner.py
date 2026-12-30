"""Lager kode/hotell/stjerner.json: hotellene med bekreftet 4 eller 5 stjerner. Kjøres for hånd ved behov.

Stjernene gjettes aldri. Et hotell kommer med bare når
  * OpenStreetMap har et hotell med samme navn på nesten samme sted med `stars` ≥ 4 (se koble.finn_osm), eller
  * det står i OPPSLAG under: sjekket for hånd der OpenStreetMap har for få.
Hosteller, gjestehus, B&B, leiligheter o.l. tas aldri med, uansett stjerner.

    python kode/hotell/hent_stjerner.py        # ca. 2–3 min
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HER = Path(__file__).resolve().parent
sys.path.insert(0, str(HER.parent))
sys.path.insert(0, str(HER))

import hent_hotell as hh  # noqa: E402
import kilder  # noqa: E402
import koble  # noqa: E402
from felles import lagring  # noqa: E402

QLEVER = "https://qlever.dev/api/osm-planet"
SPORRING = """PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
SELECT ?o ?n ?en ?s ?t ?w WHERE {
 ?o osmkey:stars ?s . ?o osmkey:tourism ?t . ?o osmkey:name ?n . ?o geo:hasGeometry/geo:asWKT ?w .
 OPTIONAL { ?o osmkey:name:en ?en } }"""

# Slått opp 2026-12-29 hos bestillingssider (Expedia, Hotels.com, Booking, Priceline, TripAdvisor). Navn som i Xotelo-lista.
# Motstridende eller ukjente stjerner er utelatt. Ruka og Sälen hadde ingen og er fjernet.
OPPSLAG = {
    "lofoten": {"Thon Hotel Lofoten": 4},
    "are": {"Copperhill Mountain Lodge": 4, "Hotel Aregarden": 4},
    "levi": {"Break Sokos Hotel Levi": 4, "Levi Hotel Spa": 4, "Hotel K5 Levi": 4},
    "saariselka": {"Star Arctic Hotel": 4},
    "korsika": {"Hotel Les Mouettes": 4, "Best Western Plus Ajaccio Amiraute": 4},
    "sardinia": {"Jazz Hotel": 4, "Hotel Panorama Olbia": 4, "Grand Hotel President Olbia": 4,
                 "Hotel Luna Lughente - Olbia - Sardinia": 4, "The Pelican Beach & Resort Spa": 4},
    "cinque-terre": {"Hotel Porto Roca": 4},
    "kreta": {"Samaria Hotel": 4},
    "menorca": {"ARTIEM Capri": 4, "Senator Port Mahón": 4, "Catalonia Mirador des Port": 4,
                "Boutique Hotel Jardí de ses Bruixes": 4},
    "kotor": {"Hotel Vardar Kotor": 4, "Hotel Monte Cristo": 4, "Historic Boutique Hotel Cattaro": 4,
              "Hotel Porto In": 4},
    "bansko": {"Kempinski Hotel Grand Arena Bansko": 5, "Premier Luxury Mountain Resort": 5, "Regnum Bansko": 5,
               "Apart Hotel Lucky Bansko Spa & Relax": 5, "MPM Hotel Sport": 5},
    "bodrum": {"The Marmara Bodrum": 5, "Labranda TMT Bodrum": 5, "TUI MAGIC LIFE Bodrum - Adults Only": 5,
               "Salmakis Resort & Spa": 5, "Azka Otel": 5},
    "sarande": {"Demi Hotel": 4, "Hotel Jaroal": 4},
}


def hent_osm() -> list[dict]:
    r = requests.get(QLEVER, params={"query": SPORRING}, timeout=120,
                     headers={"User-Agent": kilder.USER_AGENT, "Accept": "text/csv"})
    r.raise_for_status()
    csv.field_size_limit(10**9)
    ut = []
    for rad in csv.DictReader(io.StringIO(r.content.decode("utf-8"))):
        m = re.search(r"(-?[\d.]+) (-?[\d.]+)", rad["w"])
        if m and rad["t"] in ("hotel", "resort"):
            typ, nr = rad["o"].split("/")[-2:]
            ut.append({"type": typ, "id": nr, "lat": float(m[2]), "lon": float(m[1]),
                       "tags": {"name": rad["n"], "name:en": rad["en"], "stars": rad["s"]}})
    return ut


def main() -> int:
    steder = (lagring.les_json("destinasjoner.json") or {})["destinations"]
    cache = hh.les(hh.CACHE, {})
    osm = hent_osm()
    print(f"OpenStreetMap: {len(osm)} hoteller med stjerner", flush=True)
    xo = kilder.Klient("xotelo", pause=0.3, frist=time.monotonic() + 240)

    def liste(d):
        ut = []
        for fra in (0, 100, 200):
            res = kilder.xotelo_liste(xo, cache[d["id"]]["locationKey"], fra, 100)
            if res is None:
                return None
            ut += res.get("list") or []
            if len(res.get("list") or []) < 100:
                break
        return ut

    gammel = hh.les(hh.STJERNER, {})
    ut = {}
    with ThreadPoolExecutor(4) as ex:
        lister = list(ex.map(liste, steder))
    for d, l in zip(steder, lister):
        if l is None:
            print(f"  {d['id']}: fikk ikke lista, beholder forrige")
            ut[d["id"]] = gammel.get(d["id"], {})
            continue
        kand = [h for h in l if hh.egnet(h, d, hh.MIN_ANMELDELSER_SMAA)]
        naer = [e for e in osm if abs(e["lat"] - d["lat"]) < 0.35 and abs(e["lon"] - d["lon"]) < 0.55]
        koble.sett_stjerner(kand, naer, [d["name"]])
        hand = OPPSLAG.get(d["id"], {})
        funnet = {h["key"]: hand.get(h["name"]) or h["stars"] for h in kand
                  if (hand.get(h["name"]) or h["stars"] or 0) >= hh.MIN_STJERNER}
        ukjent = set(hand) - {h["name"] for h in kand}
        if ukjent:
            print(f"  {d['id']}: fant ikke {sorted(ukjent)} i lista")
        ut[d["id"]] = funnet
    hh.STJERNER.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(ut.items()))
                           + "\n}\n", encoding="utf-8", newline="\n")
    print(f"{sum(map(len, ut.values()))} hoteller med minst 4 stjerner i {sum(1 for v in ut.values() if v)} av {len(ut)} steder")
    print("Færre enn 3:", {k: len(v) for k, v in ut.items() if len(v) < 3})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
