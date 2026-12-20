"""HTTP mot kildene for hotellpriser: Xotelo (hotell-lister og priser) og Wikidata (stedsnøkler).

Alle kall går gjennom `Klient`: én fast User-Agent, felles pause mellom kall,
kort tidsgrense per kall, backoff på 429/5xx, en sikring som stopper kilden etter
noen feil på rad, og en felles frist (`frist`) som gjør at ingen kall startes
– og ingen backoff venter – etter at kjøringens tidsbudsjett er brukt opp.

OpenStreetMap/Overpass (`osm_overnatting`) brukes ikke lenger (fra 2026-12-20: tregt og
hullete stjernedata). Funksjonen ligger igjen ubrukt.
"""
from __future__ import annotations

import threading
import time

import requests

USER_AGENT = "Reisescreener/1.0 (privat hobbyprosjekt; https://github.com/CKoomen01/reisescreener)"

XOTELO = "https://data.xotelo.com/api"
WIKIDATA_SPARQL = "https://query.wikidata.org/sparql"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]


class KildeStoppet(Exception):
    """Kilden har feilet for mange ganger på rad; resten av kjøringen hopper over den."""


class TidenUte(KildeStoppet):
    """Kjøringens tidsbudsjett er brukt opp; ingen nye kall startes."""


class Klient:
    def __init__(self, navn: str, pause: float, maks_feil_paa_rad: int = 8, tidsavbrudd: float = 20,
                 frist: float | None = None):
        self.navn = navn
        self.frist = frist  # time.monotonic()-tidspunkt; etter dette startes ingen kall
        self.pause = pause
        self.maks_feil = maks_feil_paa_rad
        self.tidsavbrudd = tidsavbrudd
        self._laas = threading.Lock()
        self._neste = 0.0
        self._lokal = threading.local()
        self.feil_paa_rad = 0
        self.kall = 0
        self.feil = 0
        self.stoppet = False

    def _okt(self) -> requests.Session:
        s = getattr(self._lokal, "okt", None)
        if s is None:
            s = requests.Session()
            s.headers["User-Agent"] = USER_AGENT
            s.headers["Accept"] = "application/json"
            self._lokal.okt = s
        return s

    def _vent_tur(self) -> None:
        # Felles takt for alle tråder: minst `pause` sekunder mellom hver forespørsel som startes.
        with self._laas:
            naa = time.monotonic()
            start = max(naa, self._neste)
            self._neste = start + self.pause
        if start > naa:
            time.sleep(start - naa)

    def _registrer(self, ok: bool) -> None:
        with self._laas:
            self.kall += 1
            if ok:
                self.feil_paa_rad = 0
            else:
                self.feil += 1
                self.feil_paa_rad += 1
                if self.feil_paa_rad >= self.maks_feil:
                    self.stoppet = True

    def _hent_en(self, metode: str, url: str, **kw) -> requests.Response:
        """Ett kall med hard total tidsgrense: `tidsavbrudd` sekunder fra start til hele svaret er lest
        (og aldri forbi `frist`). requests' egen timeout gjelder bare per lesing, så et svar som
        drypper inn sakte kunne ellers holde tråden lenge."""
        t0 = time.monotonic()
        grense = t0 + self.tidsavbrudd
        if self.frist is not None:
            grense = min(grense, self.frist + 5)
        lese = max(1.0, min(10.0, grense - t0))
        r = self._okt().request(metode, url, timeout=(5, lese), stream=True, **kw)
        try:
            deler = []
            for del_ in r.iter_content(16384):
                deler.append(del_)
                if time.monotonic() > grense:
                    raise requests.Timeout(f"{self.navn}: over {self.tidsavbrudd:.0f} s")
            r._content = b"".join(deler)
            r._content_consumed = True
        finally:
            r.close()
        return r

    def hent(self, metode: str, url: str, forsok: int = 2, **kw):
        """Returnerer requests.Response med status 2xx/4xx (unntatt 429), eller None ved vedvarende feil."""
        if self.stoppet:
            raise KildeStoppet(self.navn)
        vent = 4.0
        for i in range(forsok):
            self._vent_tur()
            if self.frist is not None and time.monotonic() > self.frist:
                raise TidenUte(self.navn)
            try:
                r = self._hent_en(metode, url, **kw)
            except requests.RequestException:
                r = None
            if r is not None and r.status_code < 500 and r.status_code != 429:
                self._registrer(True)
                return r
            if i < forsok - 1:
                etter = r.headers.get("Retry-After") if r is not None else None
                try:
                    pause = min(float(etter), 120) if etter else vent
                except ValueError:
                    pause = vent
                if self.frist is not None:
                    pause = min(pause, max(0.0, self.frist - time.monotonic()))
                time.sleep(pause)
                vent *= 3
        self._registrer(False)
        if self.stoppet:
            raise KildeStoppet(self.navn)
        return None


# ---------------------------------------------------------------- Xotelo

def xotelo_liste(k: Klient, location_key: str, offset: int = 0, limit: int = 100) -> dict | None:
    r = k.hent("GET", f"{XOTELO}/list", params={"location_key": location_key, "offset": offset,
                                                 "limit": limit, "sort": "best_value"})
    if r is None:
        return None
    try:
        d = r.json()
    except ValueError:
        return None
    return d.get("result") if not d.get("error") else None


def xotelo_pris(k: Klient, hotel_key: str, inn: str, ut: str, voksne: int = 2, valuta: str = "EUR"):
    """Laveste pris per rom per natt blant OTA-ene, i `valuta`.

    Returnerer (pris, ota-navn), (None, None) når hotellet ikke har tilbud,
    eller False ved teknisk feil.
    """
    r = k.hent("GET", f"{XOTELO}/rates", params={"hotel_key": hotel_key, "chk_in": inn, "chk_out": ut,
                                                  "adults": voksne, "rooms": 1, "currency": valuta})
    if r is None:
        return False
    try:
        d = r.json()
    except ValueError:
        return False
    if d.get("error") or not d.get("result"):
        return (None, None)
    rater = [x for x in d["result"].get("rates") or [] if isinstance(x.get("rate"), (int, float)) and x["rate"] > 5]
    if not rater:
        return (None, None)
    best = min(rater, key=lambda x: x["rate"])
    return (float(best["rate"]), best.get("name") or best.get("code"))


# ---------------------------------------------------------------- Wikidata

SPARQL_STED = """
SELECT ?item ?ta ?dist ?pop (GROUP_CONCAT(DISTINCT ?l; separator="|") AS ?navn) WHERE {
  SERVICE wikibase:around {
    ?item wdt:P625 ?loc .
    bd:serviceParam wikibase:center "Point(%(lon)s %(lat)s)"^^geo:wktLiteral .
    bd:serviceParam wikibase:radius "%(radius)s" .
    bd:serviceParam wikibase:distance ?dist .
  }
  ?item wdt:P3134 ?ta .
  OPTIONAL { ?item wdt:P1082 ?pop }
  OPTIONAL { ?item rdfs:label|skos:altLabel ?l .
             FILTER(LANG(?l) IN ("nb","nn","en","de","fr","es","it","pt","hr","cs","el","pl","sv","da")) }
} GROUP BY ?item ?ta ?dist ?pop
"""


def wikidata_steder(k: Klient, lat: float, lon: float, radius_km: int = 25) -> list[dict]:
    """Wikidata-objekter med TripAdvisor-ID (P3134) rundt et punkt."""
    q = SPARQL_STED % {"lat": lat, "lon": lon, "radius": radius_km}
    r = k.hent("POST", WIKIDATA_SPARQL, data={"query": q},
               headers={"Accept": "application/sparql-results+json"})
    if r is None or r.status_code != 200:
        return []
    ut = []
    for b in r.json()["results"]["bindings"]:
        ta = b["ta"]["value"].strip()
        if not ta.isdigit():
            continue
        ut.append({
            "wikidata": b["item"]["value"].rsplit("/", 1)[-1],
            "ta": ta,
            "dist": float(b["dist"]["value"]),
            "pop": float(b["pop"]["value"]) if "pop" in b else 0.0,
            "navn": [n for n in b.get("navn", {}).get("value", "").split("|") if n],
        })
    return ut


# ---------------------------------------------------------------- OpenStreetMap (ubrukt siden 2026-12-20)

def osm_overnatting(k: Klient, sor: float, vest: float, nord: float, ost: float) -> list[dict] | None:
    """Alle navngitte overnattingssteder i et område, med tags (inkl. `stars` der det finnes)."""
    q = (f'[out:json][timeout:50];nwr["tourism"~"^(hotel|guest_house|hostel|apartment|motel|chalet)$"]'
         f'["name"]({sor:.4f},{vest:.4f},{nord:.4f},{ost:.4f});out center tags;')
    for url in OVERPASS:
        if k.stoppet:
            break
        r = k.hent("POST", url, data={"data": q}, forsok=1)
        if r is not None and r.status_code == 200:
            try:
                return r.json().get("elements", [])
            except ValueError:
                continue
    return None
