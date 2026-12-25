"""Flyplasser for steder med flere aktuelle flyplasser: navn, koordinat og avstand til stedet.

Den første flyplassen i `fly` (reisemaal.py) er hovedflyplassen. Resten tas bare med når de ligger innen
MAKS_KM i luftlinje: en billig billett til en flyplass 170 km unna er ikke et reelt alternativ på helgetur.
"""
from __future__ import annotations

from math import asin, cos, radians, sin, sqrt

MAKS_KM = 150

FLYPLASS = {
    "ARN": ("Arlanda", 59.65, 17.92), "BMA": ("Bromma", 59.35, 17.94),
    "SVJ": ("Svolvær", 68.24, 14.67), "LKN": ("Leknes", 68.15, 13.61), "EVE": ("Harstad/Narvik, Evenes", 68.49, 16.68),
    "OSD": ("Östersund", 63.19, 14.50), "TRD": ("Trondheim", 63.46, 10.92),
    "LHR": ("Heathrow", 51.47, -0.46), "LGW": ("Gatwick", 51.15, -0.19), "STN": ("Stansted", 51.885, 0.235),
    "LTN": ("Luton", 51.875, -0.37),
    "CDG": ("Charles de Gaulle", 49.01, 2.55), "ORY": ("Orly", 48.72, 2.38), "BVA": ("Beauvais", 49.454, 2.113),
    "GVA": ("Genève", 46.24, 6.11), "LYS": ("Lyon", 45.726, 5.09), "CMF": ("Chambéry", 45.64, 5.88),
    "ZRH": ("Zürich", 47.46, 8.55), "BSL": ("Basel", 47.59, 7.53),
    "INN": ("Innsbruck", 47.26, 11.34), "MUC": ("München", 48.35, 11.79),
    "KRK": ("Kraków", 50.08, 19.78), "KTW": ("Katowice", 50.47, 19.08),
    "TFS": ("Tenerife sør", 28.04, -16.57), "TFN": ("Tenerife nord", 28.48, -16.34),
    "FCO": ("Fiumicino", 41.80, 12.25), "CIA": ("Ciampino", 41.80, 12.59),
    "FLR": ("Firenze", 43.81, 11.20), "PSA": ("Pisa", 43.68, 10.39), "BLQ": ("Bologna", 44.53, 11.29),
    "VCE": ("Venezia Marco Polo", 45.505, 12.35), "TSF": ("Treviso", 45.65, 12.19), "VRN": ("Verona", 45.40, 10.89),
    "GOA": ("Genova", 44.41, 8.84), "CHQ": ("Chania", 35.53, 24.15), "HER": ("Heraklion", 35.34, 25.18),
    "TIV": ("Tivat", 42.40, 18.72), "DBV": ("Dubrovnik", 42.56, 18.27),
    "IST": ("Istanbul", 41.26, 28.74), "SAW": ("Sabiha Gökçen", 40.90, 29.31),
    "BRU": ("Brussel", 50.90, 4.48), "CRL": ("Charleroi", 50.46, 4.45),
    "AJA": ("Ajaccio", 41.92, 8.80), "BIA": ("Bastia", 42.55, 9.48),
    "LJU": ("Ljubljana", 46.22, 14.46), "ZAG": ("Zagreb", 45.74, 16.07),
    "WAW": ("Chopin", 52.17, 20.97), "WMI": ("Modlin", 52.45, 20.65),
    "VIE": ("Wien", 48.11, 16.57), "BTS": ("Bratislava", 48.17, 17.21),
    "MXP": ("Malpensa", 45.63, 8.72), "LIN": ("Linate", 45.45, 9.28), "BGY": ("Bergamo", 45.67, 9.70),
    "OLB": ("Olbia", 40.90, 9.52), "CAG": ("Cagliari", 39.25, 9.05),
    "BRI": ("Bari", 41.14, 16.76), "BDS": ("Brindisi", 40.66, 17.95),
    "CFU": ("Korfu", 39.60, 19.91), "TIA": ("Tirana", 41.41, 19.72),
}


def km(lat1, lon1, lat2, lon2) -> float:
    a = sin(radians(lat2 - lat1) / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))


def for_sted(koder: list[str], lat: float, lon: float) -> tuple[list[str], dict]:
    """(flyplasser som er aktuelle, {kode: {name, km}}). Tom info for steder med én flyplass."""
    if len(koder) == 1:
        return koder, {}
    info = {k: {"name": FLYPLASS[k][0], "km": round(km(lat, lon, *FLYPLASS[k][1:]))} for k in koder}
    med = [k for i, k in enumerate(koder) if i == 0 or info[k]["km"] <= MAKS_KM]
    return med, {k: info[k] for k in med} if len(med) > 1 else {}
