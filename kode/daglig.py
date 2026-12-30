"""Daglig kjøring: henter busstider, flypriser og hotellpriser. Brukes av GitHub Actions.

Hver kilde kjøres for seg med egen tidsgrense. Feiler én, beholdes forrige
data for den, og de andre kjøres likevel. Avslutter med feilkode bare hvis
alle hovedkildene (fly og hotell) feilet. Tilleggssteg («bakke») teller ikke:
de kan mangle eller feile uten følger, og de skjuler ikke at resten feilet.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROT = Path(__file__).resolve().parents[1]

# (navn, kommando, tidsgrense i minutter)
STEG = [
    ("bakke", [sys.executable, "kode/bakke/hent_bakke.py"], 6),
    ("fly", [sys.executable, "kode/fly/hent_fly.py", "--maks-minutter", "115", "--grundig-minutter", "30"], 160),
    ("hotell", [sys.executable, "kode/hotell/hent_hotell.py"], 60),
]
TILLEGG = {"bakke"}


def main() -> int:
    ok = 0
    for navn, kommando, minutter in STEG:
        if not (ROT / kommando[1]).exists():
            print(f"{navn}: hopper over, {kommando[1]} finnes ikke", flush=True)
            continue
        start = time.time()
        print(f"::group::{navn}", flush=True)
        try:
            r = subprocess.run(kommando, cwd=ROT, timeout=minutter * 60)
            lyktes = r.returncode == 0
        except subprocess.TimeoutExpired:
            print(f"{navn}: tidsgrense på {minutter} min nådd", flush=True)
            lyktes = False
        except OSError as e:
            print(f"{navn}: kunne ikke startes ({e})", flush=True)
            lyktes = False
        print("::endgroup::", flush=True)
        print(f"{navn}: {'OK' if lyktes else 'FEIL'} på {(time.time() - start) / 60:.1f} min", flush=True)
        ok += lyktes and navn not in TILLEGG
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
