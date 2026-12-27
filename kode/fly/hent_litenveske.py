"""Måler hvor mye billigere flyreisene er hos Kiwi med bare liten veske (uten kabinkoffert).

Skriver data/litenveske.json. Kjøres for hånd nå og da: python kode/fly/hent_litenveske.py
Samme datoer søkes med og uten kabinkoffert, og reisene kobles på Kiwis id, så det er nøyaktig
de samme flyene som sammenlignes. Siden bruker nedre kvartil som et forsiktig anslag i lista (typisk rundt 100 kr feil, målt 27.12.2026); når et sted åpnes,
hentes den ekte prisen uten kabinkoffert.
"""
import json
import random
import statistics
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fly.hent_fly import flyselskap  # noqa: E402

ROT = Path(__file__).resolve().parents[2]
UA = "reisescreener/1.0 (privat hobbyprosjekt; +https://github.com/CKoomen01/reisescreener)"
PAUSE = 1.0
MAKS_SEK = 420       # gir seg uansett etter sju minutter
MIN_MAALINGER = 4    # færre målinger enn dette = ikke noe anslag


def sok(fra, til, ut, hjem, koffert):
    kd = lambda s: "/".join(reversed(s.split("-")))
    arg = {"flyFrom": fra, "flyTo": til, "departureDate": kd(ut), "departureDateTo": kd(ut),
           "returnDate": kd(hjem), "returnDateTo": kd(hjem), "currency": "NOK", "locale": "en",
           "adults": 1, "adults_hand_bags": [koffert], "cabinClass": "M", "allow_self_transfer": False,
           "max_sector_stopovers": 1, "stopover_to": 6, "sort": "price"}
    q = urllib.request.Request("https://mcp.kiwi.com", data=json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search-flight", "arguments": arg}}).encode(),
        headers={"User-Agent": UA, "Accept": "application/json, text/event-stream", "Content-Type": "application/json"})
    t = urllib.request.urlopen(q, timeout=30).read().decode()
    linjer = [x[5:].strip() for x in t.splitlines() if x.startswith("data:")]
    r = json.loads(linjer[-1] if linjer else t)["result"]
    return (r.get("structuredContent") or json.loads(r["content"][0]["text"])).get("itineraries") or []


def utvalg(fly, antall):
    """Datopar spredt på flyselskapene, så også de sjeldnere blir målt."""
    per = defaultdict(list)
    i_dag = date.today().isoformat()
    for rute, r in fly["routes"].items():
        fra, til = rute.split("-")
        for mnd in r["months"].values():
            for t in mnd.values():
                if t and t.get("out", "") > i_dag and t.get("back") and t.get("airline") and (t.get("stops") or 0) < 2:
                    per[t["airline"]].append((fra, til, t["out"], t["back"]))
    navn = sorted((n for n in per if len(per[n]) >= 40), key=lambda n: -len(per[n]))
    ut, runde = [], 0
    for n in navn:
        random.shuffle(per[n])
    while len(ut) < antall and runde < 10:
        ut += [per[n][runde] for n in navn if len(per[n]) > runde]
        runde += 1
    return list(dict.fromkeys(ut))[:antall]


def main():
    random.seed(7)
    fly = json.loads((ROT / "data/fly.json").read_text(encoding="utf8"))
    maal, start, par, feil = defaultdict(list), time.time(), 0, 0
    for tur in utvalg(fly, 150):
        if time.time() - start > MAKS_SEK or feil >= 8:
            break
        try:
            med = {i["id"]: i for i in sok(*tur, 1)}
            time.sleep(PAUSE)
            uten = {i["id"]: i for i in sok(*tur, 0)}
            time.sleep(PAUSE)
        except Exception as e:  # noqa: BLE001
            feil += 1
            print("feil:", tur, e, flush=True)
            time.sleep(5)
            continue
        par += 1
        for k in med.keys() & uten.keys():
            stopp = max(med[k]["outbound"].get("stops", 0), (med[k].get("inbound") or {}).get("stops", 0))
            diff = float(med[k]["price"]) - float(uten[k]["price"])
            maal[f"{flyselskap(med[k])}|{min(stopp, 1)}"].append(max(0, round(diff)))
    ut = {}
    for k, v in sorted(maal.items(), key=lambda x: -len(x[1])):
        if len(v) >= MIN_MAALINGER:
            q = statistics.quantiles(v, n=4)
            ut[k] = {"kr": round(statistics.median(v)), "lav": round(q[0]), "hoy": round(q[2]), "n": len(v)}
    print(par, "datopar,", feil, "feil,", sum(map(len, maal.values())), "reiser,", len(ut), "nøkler,", round(time.time() - start), "s")
    for k, v in list(ut.items())[:40]:
        print(k, v)
    if not ut:
        sys.exit("Ingen målinger. Lar fila stå.")
    (ROT / "data/litenveske.json").write_text(json.dumps(
        {"oppdatert": date.today().isoformat(), "kilde": "Kiwi.com", "selskaper": ut}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
