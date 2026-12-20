"""Månedsnormaler fra Open-Meteo sitt åpne arkiv-API (ERA5, ingen nøkkel).

Henter daglig makstemp, mintemp, nedbør og soltimer for hvert år i AAR og
regner ut gjennomsnitt per måned. Rådata caches per sted og år i cache/klima/,
så nye kjøringer bare henter det som mangler.

Open-Meteo teller et års data for ett sted som ca. 26 kall (fri grense:
600/min, 5000/time, 10 000/døgn). Derfor få år og pause mellom kallene.
Havtemperatur hentes ikke (sea = null).
"""
from __future__ import annotations

import json
import time
from collections import defaultdict
from pathlib import Path

import requests

URL = "https://archive-api.open-meteo.com/v1/archive"
AAR = [2024, 2023, 2022]
CACHE = Path(__file__).resolve().parent / "cache" / "klima"
PAUSE = 3.0  # sekunder mellom kall, holder oss under 600 vektede kall/min
HODE = {"User-Agent": "Reisescreener/1.0 (https://github.com/CKoomen01/reisescreener; hobbyprosjekt)"}


class GrenseNaadd(Exception):
    """Time- eller døgngrensen hos Open-Meteo er nådd; bruk det som er i cache."""


def _hent_aar(lat: float, lon: float, aar: int) -> dict:
    params = {
        "latitude": lat, "longitude": lon,
        "start_date": f"{aar}-01-01", "end_date": f"{aar}-12-31",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,sunshine_duration",
        "timezone": "auto",
    }
    for forsok in range(5):
        r = requests.get(URL, params=params, headers=HODE, timeout=60)
        if r.status_code == 429:
            grunn = r.text.lower()
            if "hourly" in grunn or "daily" in grunn:
                raise GrenseNaadd(r.text[:200])
            time.sleep(65)
            continue
        if r.status_code >= 500:
            time.sleep(10 * (forsok + 1))
            continue
        r.raise_for_status()
        return r.json()["daily"]
    raise RuntimeError(f"Open-Meteo svarte ikke for {lat},{lon} {aar}")


def hent_radata(steder: list[dict], logg=print) -> dict:
    """Fyller cachen. Returnerer {"hentet": n, "feil": n, "stoppet": bool}."""
    CACHE.mkdir(parents=True, exist_ok=True)
    hentet = feil = 0
    for aar in AAR:  # ett år for alle steder før neste år, så alle får minst ett år
        for s in steder:
            sti = CACHE / f"{s['id']}_{aar}.json"
            if sti.exists():
                continue
            try:
                data = _hent_aar(s["lat"], s["lon"], aar)
            except GrenseNaadd as e:
                logg(f"  Open-Meteo-grense nådd, stopper henting: {e}")
                return {"hentet": hentet, "feil": feil, "stoppet": True}
            except Exception as e:  # noqa: BLE001
                logg(f"  klima feilet for {s['id']} {aar}: {e}")
                feil += 1
                continue
            sti.write_text(json.dumps(data), encoding="utf-8")
            hentet += 1
            logg(f"  klima {s['id']} {aar}")
            time.sleep(PAUSE)
    return {"hentet": hentet, "feil": feil, "stoppet": False}


def normaler(sted_id: str) -> tuple[dict | None, list[int]]:
    """Regner månedsnormaler fra cachede år. Returnerer (climate, år brukt)."""
    sum_ = defaultdict(lambda: defaultdict(float))
    ant = defaultdict(lambda: defaultdict(int))
    brukt = []
    for aar in AAR:
        sti = CACHE / f"{sted_id}_{aar}.json"
        if not sti.exists():
            continue
        brukt.append(aar)
        d = json.loads(sti.read_text(encoding="utf-8"))
        for i, dato in enumerate(d["time"]):
            m = int(dato[5:7])
            for nokkel, felt in (("tmax", "temperature_2m_max"), ("tmin", "temperature_2m_min"),
                                 ("nedbor", "precipitation_sum"), ("sol", "sunshine_duration")):
                v = d[felt][i]
                if v is not None:
                    sum_[m][nokkel] += v
                    ant[m][nokkel] += 1
            p = d["precipitation_sum"][i]
            if p is not None:
                sum_[m]["regndag"] += 1 if p >= 1.0 else 0
    if not brukt:
        return None, []
    n_aar = len(brukt)
    klima = {}
    for m in range(1, 13):
        def snitt(k):
            return sum_[m][k] / ant[m][k] if ant[m][k] else None
        klima[str(m)] = {
            "tmax": round(snitt("tmax"), 1),
            "tmin": round(snitt("tmin"), 1),
            "rainDays": round(sum_[m]["regndag"] / n_aar),
            "sunHours": round(snitt("sol") / 3600, 1),
            "sea": None,
        }
    return klima, sorted(brukt)
