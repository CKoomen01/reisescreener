# Reisescreener – felles spesifikasjon

Denne fila er kontrakten mellom datainnhentingen (`kode/`) og nettsiden (`index.html` + `assets/`).
Alle agenter/skript følger den. Endringer i formatet skal skrives inn her først.

## Brukerens valg (låst)

- Avreise: alle store norske flyplasser – `OSL`, `BGO`, `SVG`, `TRD`, `TOS`. Velges i filter.
- Reisemål: **bare Europa** (inkl. Kanariøyene, Madeira, Azorene, Kypros, Island). Rundt 50 steder i første versjon (flere kan legges til senere).
- Første versjon (kuttet 2026-12-20 for fart): ett bilde per sted, `sea` = null, ingen graf for prisutvikling ennå.
- Antall reisende og rom velges i siden (1–6 voksne, 1–3 rom). Standard: 2 voksne, 1 rom.
- Hotell: ingen stjerner (droppet 2026-12-20). Filter «Hotell: Budsjett / Middels / Høy» (standard Middels). Totalen bruker et konkret hotell: billigste med TripAdvisor-vurdering ≥ 4,0 i valgt prisnivå som har pris for måneden.
- Flypriser: **uten API-nøkler/kontoer**. Kilde: Kiwi.com sin åpne MCP-server (Google Flights krever signatur siden aug. 2026). `level`/`typicalRange` regnes av oss fra egen historikk (`level` er null de første 14 dagene). Fly må kjøres før hotell, ikke parallelt (felles historikk.json).
- Ferier: årstider + egne datoer. Vinter = des–feb, vår = mar–mai, sommer = jun–aug, høst = sep–nov.
- Pakker: regelbasert (ingen AI i siden).
- Stil: reisemagasin – store bilder i full bredde, kraftig typografi, rolige farger.
- Historikk: egen daglig logg fra 2026-12-20 + Google Flights sitt prisnivå (lav/normal/høy) og laveste pris per måned de neste 12 månedene.
- Bilder: Wikimedia Commons, med fotograf og lisens.
- Språk i siden: norsk bokmål. Navnet «Ema» staves med én m.
- Repo: offentlig `CKoomen01/reisescreener`, GitHub Pages fra `main` (rot). Daglig GitHub Actions-jobb.

## Mapper

```
Reisescreener/
  index.html              nettsiden (det Ema åpner via lenken)
  assets/css/             stil
  assets/js/              JavaScript-moduler (ingen byggesteg, vanlige ES-moduler)
  assets/ikoner/          favicon o.l.
  data/                   JSON som nettsiden leser (skrives av kode/)
  data/eksempel/          små eksempelfiler for utvikling av siden
  kode/felles/            delte Python-hjelpere (lagring, valuta)
  kode/katalog/           reisemålskatalog, klima, bilder
  kode/fly/               flypriser
  kode/hotell/            hotellpriser
  kode/daglig.py          kjører alt i riktig rekkefølge (brukes av Actions)
  .github/workflows/      daglig jobb
```

Python 3.11+ (lokalt 3.14). Alle skript kjøres fra repo-roten, f.eks. `python kode/fly/hent_fly.py`.
Ingen filnavn med æøå. Ingen nøkler i koden.

## Turlengder

| id       | Navn i siden | Netter | Flysøk                               |
|----------|--------------|--------|---------------------------------------|
| `helg`     | Helg fre–søn | 2      | fredag → søndag                       |
| `helg-tor` | Helg tor–søn | 3      | torsdag → søndag                      |
| `helg-man` | Helg fre–man | 3      | fredag → mandag                       |
| `uke`    | Ukesferie    | 7      | lørdag/søndag → lørdag/søndag (7 n.)  |

Helgetur har undervalg Billigste / Fre–søn / Tor–søn / Fre–man («Billigste» velger varianten med lavest total per sted). «To uker» (14 netter) bruker `uke`-flypris. Totalprisen er fly + hotell som standard; opphold legges til med en bryter (URL `medopphold=1`).

## Typer (filter)

`storby`, `strand`, `natur` (landsbygd, fjell, øyer, vin), `ski`, `kultur`. Et sted kan ha flere.

## Regioner (filter)

`Norden`, `Britiske øyer`, `Vest-Europa`, `Sentral-Europa`, `Øst-Europa`, `Iberia`, `Italia og Malta`,
`Hellas og Kypros`, `Balkan og Tyrkia`, `Atlanterhavsøyene` (Kanariøyene, Madeira, Azorene, Island regnes til Norden).

Tyrkia: bare den europeiske delen er strengt Europa, men Antalya/Istanbul tas med under `Balkan og Tyrkia`.

## data/destinasjoner.json  (skrives av kode/katalog/)

```json
{
  "generated": "2026-12-20",
  "destinations": [
    {
      "id": "lisboa",
      "name": "Lisboa",
      "country": "Portugal",
      "countryCode": "PT",
      "region": "Iberia",
      "lat": 38.72, "lon": -9.14,
      "airports": ["LIS"],
      "types": ["storby", "kultur", "strand"],
      "tripLengths": ["helg", "uke"],
      "tagline": "Bakker, trikk 28 og fado i Alfama.",
      "about": "2–3 setninger med konkrete fakta. Ingen superlativer, ingen «perle», «skjult skatt», «noe for enhver smak».",
      "highlights": ["Alfama", "Belém", "Sintra (dagstur)"],
      "season": {"1": 2, "2": 2, "3": 3, "4": 3, "5": 3, "6": 3, "7": 2, "8": 2, "9": 3, "10": 3, "11": 2, "12": 2},
      "climate": {"1": {"tmax": 15.0, "tmin": 8.6, "rainDays": 10, "sunHours": 5.0, "sea": 15}},
      "dailySpend": {"low": 550, "mid": 900},
      "images": [
        {
          "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/…/1280px-….jpg",
          "thumb": "https://upload.wikimedia.org/wikipedia/commons/thumb/…/640px-….jpg",
          "credit": "Fotografens navn",
          "license": "CC BY-SA 4.0",
          "source": "https://commons.wikimedia.org/wiki/File:….jpg",
          "alt": "Kort norsk beskrivelse av bildet"
        }
      ]
    }
  ]
}
```

- `season`: 0 = frarådes, 1 = greit, 2 = bra, 3 = best. Nøkkel er månedsnummer som streng.
- `climate`: månedsnormaler (Open-Meteo, 2015–2024). `sea` (havtemperatur °C) er `null` for innlandssteder.
- `dailySpend`: kroner **per person per døgn** til mat, lokaltransport og inngang (ikke hotell). `low` = nøktern, `mid` = vanlig.
- `images`: 3–5 bilder, liggende format, `url` 1280 px og `thumb` 640 px bredde. Første bilde er hovedbilde.

## data/fly.json  (skrives av kode/fly/)

Pris er **per person, tur–retur, NOK**, økonomi, 1 håndbagasje.

```json
{
  "updated": "2026-12-20T05:10:00Z",
  "currency": "NOK",
  "source": "Google Flights",
  "origins": ["OSL", "BGO", "SVG", "TRD", "TOS"],
  "routes": {
    "OSL-LIS": {
      "direct": true,
      "level": "lav",
      "typicalRange": [1800, 3200],
      "months": {
        "2027-03": {
          "helg": {"price": 1890, "out": "2027-03-12", "back": "2027-03-14", "stops": 0, "airline": "Norwegian", "durationMin": 260, "checked": "2026-12-20"},
          "uke":  {"price": 2450, "out": "2027-03-06", "back": "2027-03-13", "stops": 0, "airline": "Norwegian", "durationMin": 260, "checked": "2026-12-19"}
        }
      }
    }
  }
}
```

- Ruten er nøkkel `ORIGIN-DEST` med destinasjonens primære flyplass (`airports[0]`).
- `months` dekker de neste 12 månedene der data finnes. Manglende måned = ikke sjekket ennå.
- `level`: `lav` / `normal` / `høy` eller `null` (Google sitt prisnivå for siste søk).
- `checked`: dato prisen sist ble bekreftet. Siden viser alder.

## data/hotell.json  (skrives av kode/hotell/)

Pris er **per rom per natt, NOK**, for 2 voksne, laveste pris blant bookingsidene (Xotelo).
Prøvehelg: fredag–søndag midt i måneden (første fredag fra og med den 13.).

```json
{
  "updated": "2026-12-20T05:40:00Z",
  "currency": "NOK",
  "source": "Xotelo (TripAdvisor)",
  "levels": {"budsjett": "nederste tredjedel", "middels": "midterste tredjedel", "hoy": "øverste tredjedel"},
  "cities": {
    "lisboa": {
      "byLevel": {
        "budsjett": {"median": 720, "min": 560, "n": 4},
        "middels":  {"median": 1050, "min": 820, "n": 4},
        "hoy":      {"median": 1650, "min": 1200, "n": 4}
      },
      "months":  {"2027-03": {"budsjett": 690, "middels": 990, "hoy": 1580}},
      "checked": {"2027-03": "2026-12-20"},
      "hotels": [
        {"name": "…", "level": "budsjett", "index": 0.71, "rating": 4.5, "reviews": 1234,
         "url": "https://www.tripadvisor.com/Hotel_Review-…", "prices": {"2027-03": 640, "2027-04": 700}}
      ]
    }
  }
}
```

Hotellutvalg (kode/hotell/hent_hotell.py):

- Kilde for hotell-lista: Xotelo `/list` for byens TripAdvisor-sted (`MANUELLE_STEDER`, ellers Wikidata P3134). OpenStreetMap brukes ikke.
- Egnet hotell: vurdering (`review_summary.rating`) ≥ 4,0, minst 30 anmeldelser (10 der færre enn 6 hoteller klarer 30),
  ikke hostel/leilighet/camping, innen 25 km fra stedets koordinat.
- Pool: opptil 12 egnede hoteller per by (hoteller med priser fra før først, så Xotelos rekkefølge «best_value»).

Prisnivå (`level`: `budsjett` / `middels` / `hoy`, vises som Budsjett / Middels / Høy):

- Regnes fra egne observerte priser, aldri gjettet. Xotelo `/list` har ikke prisområder (`price_ranges` mangler i svaret).
- For hver måned deles hvert hotells pris på medianen blant byens pool-hoteller med pris samme måned.
  Hotellets **prisindeks** (`index`) er medianen av disse forholdstallene (har hotellet bare pris i måneder der det er alene:
  snittpris delt på byens median over alle måneder).
- Hotellene sorteres på indeks og deles i tertiler: nederste tredjedel = `budsjett`, midterste = `middels`, øverste = `hoy`.
  Med færre enn 3 hoteller med pris i byen kan nivåene ikke skilles; da er alle `middels`.
- Nivåene regnes på nytt ved hver kjøring, så et hotell kan flytte nivå når nye priser kommer inn.
- Avvik tas ut før alt dette: nattpris over 30 000 kr, eller over 4 × medianen av de andre hotellenes pris samme måned
  (typisk suite eller minimumsopphold, ikke en vanlig helg).

Felter:

- `hotels`: alle pool-hoteller med minst én pris. `prices`: pris per måned der sjekket.
- `months[måned][nivå]`: median av hotellprisene i nivået den måneden.
- `byLevel[nivå]`: median og laveste pris over alle måneder, `n` = antall hoteller i nivået.

Prissjekk per kjøring: per by-måned 2 hoteller per nivå + opptil 4 hoteller uten pris ennå. By-månedene tas i rekkefølge
«aldri sjekket» → «eldst sjekket». Alle kall har kort tidsgrense (20 s), kilden gir opp etter 8 feil på rad, og ingen kall
startes etter `--maks-minutter` (standard 35), heller ikke under klargjøringen (høyst 25 % av tiden).
By uten egnede hoteller får «ingen hoteller funnet» i `status.json` (`sources.hotell.missingReasons`).

## data/historikk.json  (oppdateres daglig, legges til – aldri slettes)

```json
{
  "since": "2026-12-20",
  "flights": {"OSL-LIS|2027-03|helg": [["2026-12-20", 1890], ["2026-12-21", 1950]]},
  "hotels":  {"lisboa|2027-03|middels": [["2026-12-20", 860]]}
}
```

Én verdi per nøkkel per dag (laveste observerte). Hotellnøkkel: `by|YYYY-MM|nivå` (nivå `budsjett`/`middels`/`hoy`; nøkler med stjerner `…|2`–`…|5` fra før 2026-12-20 ligger igjen, men brukes ikke). Siden bruker dette til «billigst å bestille»-graf når det finnes ≥ 14 dager.

## data/status.json

```json
{"updated": "…", "sources": {"fly": {"ok": true, "routes": 412, "checked": 1600, "errors": 12}, "hotell": {…}, "katalog": {…}}}
```

## Pakkeregning i siden (regelbasert)

```
reisende = R, rom = K, netter = N, dager = N + 1
fly       = flypris(rute, måned, turlengde) × R
hotell    = nattpris(konkret hotell for by, måned, prisnivå) × N × K
opphold   = dailySpend[nivå] × R × dager
total     = fly + hotell + opphold
```

Billigste avreiseflyplass blant de valgte vises, med de andre som alternativ.

Hotellet i totalen: billigste hotell med vurdering ≥ 4,0 i valgt prisnivå som har pris for akkurat den måneden
(vises som «Hotellet i prisen», med 1–2 alternativer i samme nivå). Finnes ingen slik pris, brukes nivåets median
(nærmeste måned med pris, ellers `byLevel.median`), merket «ca.», og hoteller i nivået vises som eksempler.
Mangler nivået helt i byen, brukes nærmeste nivå (middels → budsjett → høy osv.), merket «nærmeste nivå i byen».
URL: `hotell=budsjett|middels|hoy` (standard middels). Gamle lenker med `stj=2–5`: 2 → budsjett, 3 → middels, 4–5 → hoy.

## Tekst

Kort og konkret. Ingen «AI-fyll»: ingen «perle», «skjult skatt», «noe for enhver smak», «pulserende», «sjarmerende»,
ingen utropstegn i hver setning, ingen emoji-pynt. Tall og stedsnavn heller enn adjektiver.
