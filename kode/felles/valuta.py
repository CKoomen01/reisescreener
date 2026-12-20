"""Valutakurser til NOK fra Norges Bank (åpent API, ingen nøkkel)."""
from __future__ import annotations

import functools

import requests

URL = "https://data.norges-bank.no/api/data/EXR/B.{kode}.NOK.SP?format=sdmx-json&lastNObservations=1"
RESERVE = {"EUR": 11.7, "USD": 10.9, "GBP": 13.9, "SEK": 1.05, "DKK": 1.57, "CHF": 12.6, "PLN": 2.7, "CZK": 0.47, "HUF": 0.030, "TRY": 0.27}


@functools.lru_cache(maxsize=None)
def kurs(kode: str) -> float:
    """NOK per 1 enhet av valutaen."""
    kode = kode.upper()
    if kode == "NOK":
        return 1.0
    try:
        r = requests.get(URL.format(kode=kode), timeout=20)
        r.raise_for_status()
        d = r.json()["data"]
        serie = next(iter(d["dataSets"][0]["series"].values()))
        verdi = float(next(iter(serie["observations"].values()))[0])
        # Noen valutaer noteres per 100 enheter
        attr = d["structure"]["attributes"]["series"]
        for a in attr:
            if a["id"] == "UNIT_MULT":
                verdi /= 10 ** int(a["values"][0]["id"])
        return verdi
    except Exception:
        if kode in RESERVE:
            return RESERVE[kode]
        raise


def til_nok(belop: float, kode: str) -> float:
    return belop * kurs(kode)
