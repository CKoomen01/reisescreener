"""Kobling på navn og posisjon: by -> TripAdvisor-sted (Wikidata) og hotell -> stjerner (OpenStreetMap).

Stjerner gjettes aldri ut fra pris. Et hotell får stjerner bare når det finnes et
OSM-objekt med samme navn på nesten samme sted og objektet har taggen `stars`.
"""
from __future__ import annotations

import difflib
import math
import re
import unicodedata

GENERISKE = {"hotel", "hotels", "hotell", "hotelli", "hôtel", "the", "by", "and", "&", "spa", "suites", "suite",
             "boutique", "resort", "collection", "rooms", "apartments", "aparthotel", "an", "a", "de", "da", "do",
             "del", "la", "le", "el", "il", "ihg", "curio", "autograph", "hilton", "marriott", "member", "of"}


def ascii_smaa(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def ord_i(s: str) -> list[str]:
    return ascii_smaa(s).split()


def kjerne(navn: str, byord: set[str]) -> str:
    """Navnet uten generiske ord og bynavn. Faller tilbake til hele navnet hvis ingenting blir igjen."""
    alle = ord_i(navn)
    rest = [w for w in alle if w not in GENERISKE and w not in byord]
    return " ".join(rest or alle)


def avstand_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    x = (lon2 - lon1) * p * math.cos((lat1 + lat2) / 2 * p)
    y = (lat2 - lat1) * p
    return 6371000 * math.hypot(x, y)


def lik(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


# ------------------------------------------------------------------ by -> TripAdvisor-sted

def velg_sted(navn: str, kandidater: list[dict]) -> dict | None:
    """Velger Wikidata-objektet som best svarer til bynavnet.

    Krever navnelikhet: enten samme navn i en av språkversjonene, eller at bynavnet
    er starten på/inngår i et navn (Las Palmas -> Las Palmas de Gran Canaria).
    Ved flere treff vinner det nærmeste, deretter det mest folkerike.
    """
    maal = ascii_smaa(navn).strip()
    if not maal:
        return None
    beste = None
    for k in kandidater:
        navnene = [ascii_smaa(n).strip() for n in k["navn"]]
        if maal in navnene:
            score = 3.0
        elif any(n.startswith(maal + " ") or (" " + maal + " ") in f" {n} " for n in navnene):
            score = 2.0
        elif any(lik(maal, n) >= 0.85 for n in navnene):
            score = 1.5
        else:
            continue
        # nærhet teller mest, så folketall (skiller by fra fylke/kommune med samme navn)
        score += max(0.0, 1.0 - k["dist"] / 15.0) + min(k["pop"], 5e6) / 5e7
        if beste is None or score > beste[0]:
            beste = (score, k)
    return beste[1] if beste else None


# ------------------------------------------------------------------ hotell -> stjerner

STJERNE_RE = re.compile(r"^\s*([1-5])(?:[.,]0)?\s*s?\s*$", re.I)


def tolk_stjerner(verdi: str | None) -> int | None:
    if not verdi:
        return None
    m = STJERNE_RE.match(verdi)
    return int(m.group(1)) if m else None


def finn_osm(hotell: dict, osm: list[dict], byord: set[str]) -> tuple[dict | None, float, float]:
    """Beste OSM-objekt for et hotell fra Xotelo-lista: (objekt, likhet, avstand i meter)."""
    geo = hotell.get("geo") or {}
    lat, lon = geo.get("latitude"), geo.get("longitude")
    if lat is None or lon is None:
        return (None, 0.0, 0.0)
    hk = kjerne(hotell["name"], byord)
    hord = set(hk.split())
    beste = (None, 0.0, 0.0)
    for e in osm:
        c = e.get("center") or e
        if "lat" not in c:
            continue
        d = avstand_m(lat, lon, c["lat"], c["lon"])
        if d > 250:
            continue
        t = e.get("tags", {})
        for felt in ("name", "name:en", "official_name", "alt_name", "old_name"):
            if not t.get(felt):
                continue
            ok_ = kjerne(t[felt], byord)
            s = lik(hk, ok_)
            oord = set(ok_.split())
            delmengde = min(len(hord), len(oord)) >= 2 and (hord <= oord or oord <= hord)
            godkjent = (hk == ok_ or s >= 0.88 or (s >= 0.75 and d <= 80) or (delmengde and d <= 150))
            if godkjent and (s > beste[1] or (s == beste[1] and d < beste[2])):
                beste = (e, s, d)
    return beste


def sett_stjerner(hoteller: list[dict], osm: list[dict], bynavn: list[str]) -> None:
    """Legger `stars` (int eller None) og `osm` (OSM-id for treffet) på hver hotell-dict."""
    byord = set()
    for n in bynavn:
        byord.update(ord_i(n))
    for h in hoteller:
        e, s, d = finn_osm(h, osm, byord)
        h["stars"] = tolk_stjerner(e["tags"].get("stars")) if e else None
        h["osm"] = f'{e["type"]}/{e["id"]}' if e else None
