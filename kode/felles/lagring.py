"""Felles lagring: lese/skrive JSON i data/ og føre daglig historikk."""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
DATA = ROT / "data"


def les_json(navn: str, standard=None):
    sti = DATA / navn
    if not sti.exists():
        return standard
    with open(sti, encoding="utf-8") as f:
        return json.load(f)


def skriv_json(navn: str, innhold, kompakt: bool = False) -> Path:
    """Skriver atomisk (tmp + rename) så siden aldri leser en halv fil."""
    sti = DATA / navn
    sti.parent.mkdir(parents=True, exist_ok=True)
    tmp = sti.with_suffix(sti.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        if kompakt:
            json.dump(innhold, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(innhold, f, ensure_ascii=False, indent=1)
    os.replace(tmp, sti)
    return sti


def naa_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def i_dag() -> str:
    return date.today().isoformat()


# Fra denne dagen er flypriser med flyselskapets eget koffertgebyr og hoteller med minst 4 stjerner. Eldre punkter
# i historikk.json beholdes, men sammenlignes ikke med nye. Samme dato som NY_REGNEMAATE i assets/js/tillegg.js.
NY_REGNEMAATE = "2026-12-30"


def logg_historikk(seksjon: str, verdier: dict[str, float]) -> None:
    """Legger til dagens laveste verdi per nøkkel i data/historikk.json.

    seksjon: "flights" eller "hotels". verdier: {nokkel: pris}.
    Én verdi per nøkkel per dag; finnes dagen fra før, beholdes den laveste.
    """
    hist = les_json("historikk.json") or {"since": i_dag(), "flights": {}, "hotels": {}}
    hist.setdefault(seksjon, {})
    dag = i_dag()
    for nokkel, pris in verdier.items():
        if pris is None:
            continue
        rekke = hist[seksjon].setdefault(nokkel, [])
        if rekke and rekke[-1][0] == dag:
            rekke[-1][1] = min(rekke[-1][1], round(pris))
        else:
            rekke.append([dag, round(pris)])
    skriv_json("historikk.json", hist, kompakt=True)


def oppdater_status(kilde: str, info: dict) -> None:
    status = les_json("status.json") or {"sources": {}}
    status["updated"] = naa_iso()
    status["sources"][kilde] = {**info, "at": naa_iso()}
    skriv_json("status.json", status)
