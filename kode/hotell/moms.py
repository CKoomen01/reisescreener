"""Moms og prosentvise avgifter på hotellovernatting.

Xotelo gir prisene UTEN moms. Det står ikke i dokumentasjonen, men er målt 2026-12-25: samme hotell, samme
datoer (19.–21. mars 2027) og samme bookingside hos Xotelo og på trivago.no (som viser pris med moms) i 25 land.
Forholdet lå på landets hotellmoms eller litt over (byskatt): Norge 1,13, Danmark 1,24, Storbritannia 1,23,
Spania 1,10, Estland 1,13, Irland 1,14, Polen 1,09, Tyskland 1,07, Ungarn 1,09, Tyrkia 1,12, Finland 1,13.
Siden viser derfor pris × (1 + sats). Faste byskatter per person per natt er IKKE med (betales ofte på stedet).

Satser gjelder overnatting per des. 2026. Kilder: PwC Worldwide Tax Summaries (IS, CH, AT, FI, SI, GR, PT, ME, AL, HU),
Eurofiscalis' tabell over EU-satser (sjekket 28.9.2026), Parlamento de Canarias (IGIC 7 %).
"""
from __future__ import annotations

SATS = {   # prosent
    "SE": 12, "DK": 25, "IS": 11, "NO": 12, "GB": 20, "IE": 13.5, "FR": 10, "NL": 21, "DE": 7, "AT": 10,
    "CH": 3.8, "CZ": 12, "PL": 8, "EE": 13, "PT": 6, "ES": 10, "IT": 10, "MT": 7, "GR": 13, "HR": 13,
    "ME": 15, "FI": 13.5, "BE": 12, "SI": 9.5, "LV": 12, "LT": 12, "SK": 5, "AL": 6, "BG": 9,
    "HU": 9,    # 5 % moms + 4 % turismeutviklingsbidrag
    "TR": 11,   # 10 % moms + 1 % overnattingsavgift (2 % i lov, satt ned til 1 % ut 2026, meldt forlenget ut 2027)
}
EGNE = {   # steder med egen sats
    "madeira": 4, "azorene": 4,
    "gran-canaria": 7, "tenerife": 7, "lanzarote": 7, "fuerteventura": 7,   # IGIC
}


def sats(by_id: str, landkode: str | None) -> float:
    if by_id in EGNE:
        return EGNE[by_id]
    if landkode not in SATS:
        raise KeyError(f"mangler hotellmoms for {by_id} ({landkode}) i kode/hotell/moms.py")
    return SATS[landkode]
