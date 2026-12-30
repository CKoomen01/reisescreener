"""Billigste Ryanair-datoer for én rute og måned, til privat bruk. Skriver bare til skjermen.

    python .claude/skills/prissjekk/ryanair.py TRF AGP 2027-01 --netter 3-7
"""
import argparse
import json
import sys
import time
import urllib.request
from datetime import date

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("fra"), ap.add_argument("til"), ap.add_argument("mnd")
ap.add_argument("--netter", default="2-7")
a = ap.parse_args()
lo, hi = map(int, a.netter.split("-"))
aar, m = map(int, a.mnd.split("-"))
ut, hjem = {}, {}
for mnd in (a.mnd, f"{aar + m // 12}-{m % 12 + 1:02d}"):
    url = (f"https://services-api.ryanair.com/farfnd/v4/roundTripFares/{a.fra}/{a.til}/cheapestPerDay"
           f"?outboundMonthOfDate={mnd}-01&inboundMonthOfDate={mnd}-01&currency=NOK")
    r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Reisescreener/1.0"}), timeout=20))
    for navn, d in (("outbound", ut), ("inbound", hjem)):
        d.update({x["day"]: x["price"]["value"] for x in r[navn]["fares"] if x.get("price")})
    time.sleep(1)
par = sorted((round(p + q), u, h) for u, p in ut.items() if u.startswith(a.mnd) for h, q in hjem.items()
             if lo <= (date.fromisoformat(h) - date.fromisoformat(u)).days <= hi)
print(f"Ryanair {a.fra}–{a.til}, per person tur-retur, bare liten veske:")
for pris, u, h in par[:8]:
    print(f"  {pris} kr  {u} – {h}")
if not par:
    print("  ingen flyvninger")
