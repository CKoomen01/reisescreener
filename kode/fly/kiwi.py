"""Klient for Kiwi.com sin offentlige MCP-server (https://mcp.kiwi.com).

Hvorfor denne kilden:
- Nøkkelfri og kontofri, laget av Kiwi.com for programmatisk bruk (MCP / JSON-RPC over HTTP).
- Godtar en ærlig User-Agent (Google Flights svarer "unsupported browser" på det, og
  Google sine kalender-endepunkter krever siden aug. 2026 en signatur bare deres egen
  JavaScript kan lage).
- Ett kall dekker en hel måned med datoer, turlengde (netter), ukedager og opptil
  15 reisemål samtidig (`one_for_city`). Det gjør 5 avreiser × ~90 mål × 12 mnd × 2
  turlengder overkommelig hver dag.

Høflighet: én fast User-Agent, pause mellom kall, eksponentiell backoff på 429/5xx,
ingen parallelle kall, ingen proxyer.
"""
from __future__ import annotations

import json
import time

import requests

URL = "https://mcp.kiwi.com"
USER_AGENT = "reisescreener/1.0 (privat hobbyprosjekt; +https://github.com/CKoomen01/reisescreener)"
MAKS_PER_KALL = 15  # serveren returnerer maks 15 reiseruter per kall


class KiwiFeil(Exception):
    """Kallet feilet (etter eventuelle nye forsøk)."""


class Kiwi:
    def __init__(self, pause: float = 1.5, timeout: float = 60, forsok: int = 4):
        self.pause = pause
        self.timeout = timeout
        self.forsok = forsok
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        })
        self._siste = 0.0
        self._id = 0
        self.kall = 0          # antall søkekall (tools/call)
        self.sekunder = 0.0    # samlet ventetid på svar fra serveren
        self.startet = False

    # --- lavnivå -------------------------------------------------------------

    def _vent(self) -> None:
        igjen = self.pause - (time.monotonic() - self._siste)
        if igjen > 0:
            time.sleep(igjen)

    def _post(self, metode: str, params: dict | None = None, varsel: bool = False):
        body: dict = {"jsonrpc": "2.0", "method": metode}
        if params is not None:
            body["params"] = params
        if not varsel:
            self._id += 1
            body["id"] = self._id

        ventetid = 5.0
        for forsok in range(1, self.forsok + 1):
            self._vent()
            t0 = time.monotonic()
            try:
                # timeout i requests gjelder hver lesing, ikke hele svaret: les selv og gi opp etter
                # self.timeout sekunder totalt, så et svar som drypper inn ikke henger kjøringen i timevis
                r = self.s.post(URL, json=body, timeout=(15, self.timeout), stream=True)
                deler = []
                for bit in r.iter_content(16384):
                    deler.append(bit)
                    if time.monotonic() - t0 > self.timeout:
                        r.close()
                        raise requests.Timeout(f"svaret tok over {self.timeout:.0f} s")
                r._content = b"".join(deler)
                status = r.status_code
            except requests.RequestException as e:
                r, status = None, f"nettverk: {e.__class__.__name__}"
            self._siste = time.monotonic()
            self.sekunder += self._siste - t0

            if r is not None and status < 400:
                if varsel:
                    return None
                return self._les_svar(r)

            # 4xx (bortsett fra 408/429) er vår feil – ikke prøv igjen
            if r is not None and 400 <= status < 500 and status not in (408, 429):
                raise KiwiFeil(f"HTTP {status}: {r.text[:200]}")
            if forsok == self.forsok:
                raise KiwiFeil(f"ga opp etter {forsok} forsøk ({status})")
            vent = ventetid
            if r is not None and r.headers.get("Retry-After", "").isdigit():
                vent = max(vent, float(r.headers["Retry-After"]))
            print(f"  ! {status} – venter {vent:.0f} s og prøver igjen", flush=True)
            time.sleep(vent)
            ventetid *= 2
        raise KiwiFeil("uventet")  # pragma: no cover

    @staticmethod
    def _les_svar(r: requests.Response) -> dict:
        tekst = r.content.decode("utf-8", errors="replace")
        if "text/event-stream" in (r.headers.get("content-type") or ""):
            linjer = [l[5:].strip() for l in tekst.splitlines() if l.startswith("data:")]
            tekst = linjer[-1] if linjer else ""
        try:
            d = json.loads(tekst)
        except ValueError as e:
            raise KiwiFeil(f"ugyldig JSON: {tekst[:200]}") from e
        if "error" in d:
            raise KiwiFeil(f"JSON-RPC-feil: {d['error']}")
        return d.get("result") or {}

    # --- offentlig ---------------------------------------------------------

    def start(self) -> None:
        self._post("initialize", {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "reisescreener", "version": "1.0"},
        })
        self._post("notifications/initialized", varsel=True)
        self.startet = True

    def sok(self, **argumenter) -> list[dict]:
        """Kjører search-flight og returnerer listen med reiseruter."""
        if not self.startet:
            self.start()
        self.kall += 1
        res = self._post("tools/call", {"name": "search-flight", "arguments": argumenter})
        if res.get("isError"):
            tekst = " ".join(c.get("text", "") for c in res.get("content", []))
            raise KiwiFeil(f"verktøyfeil: {tekst[:300]}")
        sc = res.get("structuredContent")
        if sc is None:
            try:
                sc = json.loads(res["content"][0]["text"])
            except (KeyError, IndexError, ValueError) as e:
                raise KiwiFeil("svar uten innhold") from e
        if sc.get("error"):
            raise KiwiFeil(f"søkefeil: {sc['error']}")
        return sc.get("itineraries") or []
