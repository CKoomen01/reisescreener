# Reisescreener – felles spesifikasjon

Denne fila er kontrakten mellom datainnhentingen (`kode/`) og nettsiden (`index.html` + `assets/`).
Alle agenter/skript følger den. Endringer i formatet skal skrives inn her først.

## Brukerens valg (låst)

- Avreise: alle store norske flyplasser – `OSL`, `TRF` (Torp, fra 2026-12-25), `BGO`, `HAU` (Haugesund, fra 2026-12-27), `SVG`, `TRD`, `TOS`. Velges i filter.
- Reisemål: **bare Europa** (inkl. Kanariøyene, Madeira, Azorene, Kypros, Island). Rundt 50 steder i første versjon, 93 fra 2026-12-20 (runde 2, bl.a. Finland om vinteren).
- Første versjon (kuttet 2026-12-20 for fart): ett bilde per sted, `sea` = null, ingen graf for prisutvikling ennå.
- Antall reisende og rom velges i siden (1–6 voksne, 1–3 rom). Standard: 2 voksne, 1 rom.
- Hotell: bare bekreftet 4–5 stjerner, aldri hostel/gjestehus/B&B (krav fra eier 2026-12-29). Stjernene ligger i `kode/hotell/stjerner.json`, laget med `hent_stjerner.py` (OpenStreetMap via QLever + oppslag for hånd). Steder uten bekreftet hotell vises «uten hotell». Filter «Hotell: Budsjett / Middels / Høy» (standard Middels). Totalen bruker et konkret hotell: billigste med TripAdvisor-vurdering ≥ 4,0 i valgt prisnivå som har pris for måneden.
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
| `hverdag`  | Korttur på hverdager | 3–4 | søn/man/tir → ons/tor/fre       |
| `uke-hverdag` | Uke på hverdager | 7 | man–fre → man–fre                    |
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
- `images`: 3–4 bilder per sted (fra 2026-12-21; før det ett), liggende format, `url` 1280 px og `thumb` 960 px bredde (Wikimedia gir bare faste bredder; 330 px finnes også ved å bytte `/960px-` med `/330px-` i `thumb`). Første bilde er hovedbilde og endres ikke uten visuell kontroll. De ekstra bildene viser noe annet enn hovedbildet (høydepunkter, natur, gatebilde) og står i `EKSTRA` i `kode/katalog/bilder_ekstra.py`. De fleste er valgt for hånd etter visuell kontroll; de som er merket «automatisk» der er valgt bare ut fra filnavn og metadata (lisens, ikke kart/logo/flagg/våpen/diagram/svart-hvitt/arkiv) med alt-tekst skrevet fra filtittel og Commons-beskrivelse. Alle har fri lisens (CC BY/BY-SA/CC0/PD), `credit`, `license`, `source` og norsk `alt` som beskriver det som faktisk vises.

## data/rundreiser.json  (skrives av kode/katalog/rundreiser.py)

Åpen kjeve: fly inn til ett sted og hjem fra et annet, med tog/buss/ferje imellom. Begge ender er steder i katalogen (`fra`/`til` = katalog-id), `inn` er flyplassen man lander på ved `fra`, `ut` flyplassen man reiser hjem fra ved `til` (begge finnes i stedets `airports`).

```json
{
  "oppdatert": "2026-12-21",
  "rundreiser": [
    {
      "id": "roma-amalfi",
      "fra": "roma", "til": "amalfi", "inn": "FCO", "ut": "NAP",
      "transport": {
        "type": "tog",
        "tid": "1 t 10 min",
        "pris": {"fra": 200, "valuta": "NOK", "per": "person", "original": {"belop": 18.9, "valuta": "EUR"}},
        "selskap": "Trenitalia (Frecciarossa)",
        "kilde": "https://www.lefrecce.it",
        "grunnlag": "Hvordan tallet er funnet (søkedato, billettype)",
        "merknad": "Valgfri: forbehold, f.eks. hvorfor pris mangler"
      },
      "forslag": "3 netter Roma, 4 netter Amalfikysten",
      "netter": [3, 4],
      "typer": ["kultur", "natur", "storby", "strand"],
      "sesong": [0, 1, 1, 3, 3, 2, 1, 1, 3, 2, 1, 0]
    }
  ]
}
```

- `transport.type`: `tog`, `buss` eller `ferje`. `tid` er tekst (raskeste eller typiske direkte avgang).
- `transport.pris.fra`: laveste enveispris **per person i NOK** (avrundet til 10 kr), regnet om med Norges Banks kurs (`kode/felles/valuta.py`). `original` er beløpet slik selskapet oppga det. Tid og pris kommer bare fra transportselskapets egne sider/bestillingssystem eller offisielle ruteopplysninger. Finnes ingen pris der, er `pris.fra` og `original` `null` og `merknad` sier hvorfor.
- `netter`: forslag til netter på [`fra`, `til`]; `forslag` er samme forslag som tekst.
- `typer`: unionen av de to stedenes typer. `sesong`: 12 tall (jan–des, 0–3), laveste av de to stedenes sesongverdi hver måned.
- Prisene er øyeblikksbilder (sjekket 2026-12-21) og oppdateres ikke daglig.

## data/fly.json  (skrives av kode/fly/)

Pris er **per person, tur–retur, NOK**, økonomi, 1 håndbagasje.

```json
{
  "updated": "2026-12-20T05:10:00Z",
  "currency": "NOK",
  "source": "Kiwi.com",
  "origins": ["OSL", "TRF", "BGO", "HAU", "SVG", "TRD", "TOS"],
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
  },
  "domestic": {
    "SVG": {
      "2027-02-05|2027-02-07": {"price": 2017, "airline": "Norwegian", "checked": "2026-12-22"}
    }
  }
}
```

- Ruten er nøkkel `ORIGIN-DEST`. Alle flyplassene i `airports` søkes og lagres hver for seg (London: `OSL-LHR`, `OSL-LGW`, `OSL-STN`, `OSL-LTN`).
  Siden velger billigste, der hver km lenger fra stedet (luftlinje, `airportInfo[kode].km` i destinasjoner.json) teller som 3 kr per person
  **bare i valget**, ikke i prisen. Alternative flyplasser over 150 km unna tas ikke med (`kode/katalog/flyplasser.py`).
- Haugesund (`HAU`) søkes ikke med 2 stopp. Flybussen dit ble nedlagt i oktober 2024, så ingen bussforbindelser går *til* `HAU`; bosted Haugesund har buss til `BGO` og `SVG`.
- Torp (`TRF`) søkes ikke med 2 stopp, og reisen til Torp er ikke med i totalen (siden sier det).
- `months` dekker de neste 12 månedene der data finnes. Manglende måned = ikke sjekket ennå.
- `level`: `lav` / `normal` / `høy` eller `null` (dagens pris mot egen historikk, se over).
- `checked`: dato prisen sist ble bekreftet. Siden viser alder.
- `stops`: største antall stopp på én av veiene (0, 1 eller 2). Vanlig søk er maks 1 stopp per vei.
  Mål som ikke fikk treff i en enhet (avreise × måned × turlengde) søkes på nytt med maks 2 stopp per vei,
  og treffet lagres som vanlig (da med `stops` = 2, eller 1). **Siden skjuler `stops` ≥ 2 som standard**
  og viser dem bare når bryteren «Tillat 2 stopp» er på (URL `stopp2=1`). Uten bryteren regnes ruten som «ingen pris».
- `dep` / `arr` (fra 2026-12-27): klokkeslett hjemmefra og for landing hjemme, lokal tid. `arrDay: 1` når flyet lander dagen etter `back`. Kan mangle.
- `domestic` hentes bare for datopar som OSL-rutene bruker, maks 8 per enhet (`INNLAND_TAK`).
- `domestic` (fra 2026-12-22): billigste **direkte** tur–retur avreise ↔ OSL per person, NOK, for `SVG`, `BGO`, `TRD`, `TOS`,
  lagret per **eksakt datopar** `"ut|hjem"` med samme ukedager og netter som turlengdene (fre–søn, tor–søn, fre–man,
  lør/søn → lør/søn 7 netter). Brukes av «Via Oslo på egne billetter» i siden. Ett kall per avreise × måned × lengde for hele
  måneden, så ett kall med eksakte datoer per datopar som mangler (Kiwi gir maks 15 reiseruter, og ett datopar har mange
  kombinasjoner av avgangstider). målt 4,4 kall per enhet i snitt (387 kall for 87 enheter); ≈ 850 kall (≈ 35 min) for en full
  runde (4 × 12 × 4 = 192 enheter). Enhetene går i samme rotasjon og tidsgrense som rutene, med nøkkel
  `innland:SVG|YYYY-MM|lengde` i `lastChecked` og litt lavere prioritet. Datopar som sjekkes uten treff fjernes; passerte
  datoer og verdier eldre enn 30 dager ryddes bort. `--bare-innland` henter bare dette (rutene står urørt), `--uten-innland` dropper det.
- Kjøretid: hver kjøring stopper pent etter `--maks-minutter` (90 i `daglig.py`) og tar enhetene i prioritert
  rekkefølge (eldst sjekket først, OSL/BGO og nære måneder foran). Med 110 flyplasser og 6 avreiser trengs ≈ 165–180 min
  for alt; jobben går 2× i døgnet, så resten tas i neste kjøring. `--uten-2stopp` dropper ekstrasøket.

## data/kabinkoffert.json  (skrives for hånd)

Flyselskapenes egne gebyr for kabinkoffert (`fra`/`til` i NOK, `perFlyvning`). Flypriser i `fly.json` med `koffert` er
billetten hos Kiwi (`bare`) + midten av gebyret tur-retur; `price` er summen. Mangler selskapet (SAS, KLM m.fl.), brukes
Kiwis pris med kabinkoffert. `grundig: 1` = funnet i søket uke for uke. Regelen ligger likt i `kabingebyr` (hent_fly.py)
og `kabinGebyr` (pakke.js).

Priser fra Norwegian og Ryanair hentes ikke inn i siden: vilkårene deres tillater bare privat bruk, ikke gjengivelse på en
offentlig side (lest 2026-12-29). Egen sjekk for privat bruk: `.claude/skills/prissjekk`.

## data/flysjekk.json  (skrives for hånd)

Stikkprøve av Kiwi-prisen mot flyselskapets egen side samme dag. Vises ved flyet når turen har ett selskap.
- `turer`: `egen` og `kiwi` er kr per person tur–retur, `avvik` er prosent Kiwi ligger over (minus = under).
- `grunnlag`: hva begge prisene inneholder, `kabinkoffert` eller `liten veske`. Tom `turer` = ikke sjekket.
- `ung`: `tekst` og eventuelt egen `lenke` som brukes når «Under 26 / student» er på (kan mangle).
- `lenke`: mal til selskapets søk. Felt: `{FRA}`, `{TIL}`, `{fra}`, `{til}`, `{n}`, `{adt}` og `{yth}` (Widerøes «adt_adt» og «yth_yth» for to), `{ut}`, `{utMnd}`, `{utDag}`, `{utKompakt}` og tilsvarende for `hjem`.

`avvikVeske` er det samme avviket når begge prisene er uten kabinkoffert.

## data/litenveske.json  (skrives av kode/fly/hent_litenveske.py, kjøres for hånd)

Hvor mange kroner billigere reisene er hos Kiwi uten kabinkoffert, per person tur–retur. Nøkkel `selskap|stopp` (0 = direkte, 1 = med stopp), `kr` = median, `lav`/`hoy` = kvartiler, `n` = antall reiser. `lav` brukes i lista når «Bare liten veske» er på. Worker-kallene `/fly`, `/kalender`, `/rundreise` og `/viaoslo` tar `veske=1` og gir da ekte pris uten kabinkoffert.

## data/bagasje.json  (skrives for hånd, kode/fly/)

Pris for **én innsjekket koffert (20–23 kg) per person per vei, NOK**, fra flyselskapenes egne sider.
Brukes bare som filter/tillegg i siden («Med innsjekket bagasje»), ikke i standard totalpris.

```json
{
  "oppdatert": "2026-12-20",
  "selskaper": [
    {"selskap": "Norwegian", "matcher": ["Norwegian"], "fra": 299, "typisk": 399, "valuta": "NOK",
     "per": "person per vei", "notat": "…", "kilde": "https://…", "sjekket": "2026-12-20"}
  ]
}
```

- `matcher`: navn slik de står i `airline` i fly.json (et ruteflyselskap «SAS + KLM» matcher flere; bruk det dyreste).
- `fra`/`typisk` er `null` når selskapet ikke oppgir tall (se `notat`); da vises «bagasjepris ukjent».
- Ekstra felter: `til` (høyeste publiserte forhåndspris), `original` (beløp i selskapets valuta + kurs fra Norges Bank),
  `kildegrunnlag` (lest direkte på siden, eller søkemotorens utdrag av selskapets side når siden blokkerer automatisk lesing).
- Lages av et engangsskript ut fra selskapenes sider; oppdateres for hånd (prisene endres sjelden).

## Fersk flypris og felles liste (Cloudflare Worker `reisescreener-api`)

URL i `assets/js/config.js` (`export const WORKER_URL = "…"`).

- `GET /fly?fra=BGO&til=LIS&ut=2027-03-12&hjem=2027-03-14&maksStopp=1` → søker Kiwi for nøyaktig de datoene
  (1 voksen, 1 håndbagasje, NOK) og gir `{"price","out","back","stops","airline","durationMin","checked","source"}`
  eller `{"error": "…"}` (HTTP 404 hvis ingen reise). `maksStopp` 0–2 (standard 1). Svar caches 10 min.
- `GET /viaoslo?fra=SVG&til=VNO&ut=2027-02-05&hjem=2027-02-07&maksStopp=1` → egne billetter via Oslo: søker OSL→`til`
  tur–retur på eksakte datoer (`maksStopp` gjelder denne), innenlands enveis `fra`→OSL på `ut` og OSL→`fra` på `hjem` (direkte).
  Gyldig kombinasjon: innenlandsflyet lander minst 2 t 30 min før avgang fra OSL, og hjemreisen til `fra` går **samme dag**
  minst 2 t 30 min etter landing i OSL. Billigste kombinasjon, med et lite påslag for ventetid over 3 t (1 kr per 10 min) så
  noen få kroner ikke gir en hel dag på Gardermoen. Svar `{"price" (sum per person), "out","back",
  "legs":[{"from","to","departure","arrival","price","ticket","airline","stops","durationMin","url"} × 4 i rekkefølge],
  "tickets":[{"price","airline","url","what"} × 3], "bufferOutMin","bufferHomeMin","stops","separate":true,"checked","source"}`.
  `legs[i].price` er prisen for billetten benet hører til (`ticket` 0 = innenlands ut, 1 = OSL tur–retur, 2 = innenlands hjem).
  404 `{"error","reason": "utland"|"innland"|"tid"}` når ingen kombinasjon finnes. Samme validering, CORS og rate-limit som `/fly`;
  cache 10 min (404 i 2 min). 3–4 Kiwi-kall.
- `GET /liste/:id` → `{"ids": [...], "updated": ISO}` (tom liste hvis ukjent). `PUT /liste/:id` med `{"ids": [...]}`
  lagrer (Workers KV). `id`: 12–32 tegn `[a-z0-9]`; maks 200 id-er à ≤ 40 tegn `[a-z0-9_-]`.
- CORS: `https://ckoomen01.github.io`, `http://localhost:*`, `http://127.0.0.1:*`. Maks 30 kall per minutt per IP.
- `GET /kalender?fra=BGO&til=LIS&lengde=helg|helg-tor|helg-man|hverdag|uke|uke-hverdag&uker=12&maksStopp=1` → billigste reise per ISO-uke
  de neste `uker` (1–16) ukene, samme ukedager som `LENGDER` i hent_fly.py. Svar
  `{"weeks":[{"week":"2027-W03","out","back","price","stops","airline","url"} | {"week","price":null}],"lengde","checked","source","calls"}`
  (+ `"incomplete": true` hvis noen Kiwi-kall feilet). Ett Kiwi-kall per 4 uker + ett per uke som mangler i et avkortet svar
  (typisk 3–6 kall for 12 uker). Cache 3 t.
- `GET /rundreise?fra=OSL&til=FCO&hjemFra=NAP&ut=…&hjem=…&maksStopp=1&fleks=0` → åpen kjeve som to enveisbilletter
  (Kiwi MCP støtter ikke åpen kjeve). `fleks` 0–3 = ± dager på begge datoer (billigste kombinasjon). Svar
  `{"price","out","back","outbound":{…},"inbound":{…},"separate":true,"fleks","checked","source","urls":[ut,hjem]}`, der hver vei er
  `{"from","to","date","departure","arrival","price","stops","airline","durationMin","url"}`. 404 `{"error"}` hvis ingen. Cache 30 min.
- `POST /assistent` med `{"sporsmal": "…" (≤ 4000 tegn), "kontekst": {…} (≤ 60 kB)}` → `{"svar","steder":[≤5 id-er],"filtre":{…}|null,"modell"}`.
  Gemini (`gemini-3.8-flash`, kan overstyres med variabelen `GEMINI_MODEL`) via secret `GEMINI_API_KEY`; uten nøkkel 503
  `{"error":"assistenten er ikke satt opp"}`. `steder` filtreres til id-er som finnes i konteksten. Maks 10/min per IP og 200/døgn totalt
  (KV-teller). Spørsmål logges ikke.

## data/hotell.json  (skrives av kode/hotell/)

**Prisene er med moms** (`taxIncluded: true`, `taxPct` per by). Xotelo gir pris uten moms; satsen per land legges til i
`kode/hotell/moms.py` (målingen og kildene står der). `observasjoner*.json` har fortsatt prisene uten moms. Faste byskatter er ikke med.
Prisloggen er regnet om én gang (`hotelsInclTax` i historikk.json).

Pris er **per rom per natt, NOK**, for 2 voksne, laveste pris blant bookingsidene (Xotelo).
To prøver per by og måned:
- **Helg**: fredag–søndag midt i måneden (første fredag fra og med den 13.). Feltene `prices`, `months`, `checked`.
- **Hverdag**: tirsdag–torsdag samme uke (fredagen + 4 dager, altså 17.–23.). Feltene `pricesWeekday`, `monthsWeekday`, `checkedWeekday`.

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
      "monthsWeekday":  {"2027-03": {"budsjett": 560, "middels": 820, "hoy": 1390}},
      "checkedWeekday": {"2027-03": "2026-12-21"},
      "weekdayFactor": 0.86,
      "weekdayPairs": 41,
      "hotels": [
        {"name": "…", "level": "budsjett", "index": 0.71, "rating": 4.5, "reviews": 1234,
         "url": "https://www.tripadvisor.com/Hotel_Review-…",
         "prices": {"2027-03": 640, "2027-04": 700},
         "pricesWeekday": {"2027-03": 540}}
      ]
    }
  }
}
```

Hotellutvalg (kode/hotell/hent_hotell.py):

- Kilde for hotell-lista: Xotelo `/list` for byens TripAdvisor-sted (`MANUELLE_STEDER`, ellers Wikidata P3134). OpenStreetMap brukes ikke.
- Egnet hotell: vurdering (`review_summary.rating`) ≥ 4,0, minst 30 anmeldelser (10 der færre enn 6 hoteller klarer 30),
  bekreftet minst 4 stjerner, ikke hostel/gjestehus/B&B/leilighet/camping, innen 25 km fra stedets koordinat.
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

- `hotels`: alle pool-hoteller med minst én helgepris. `prices`: helgepris (fre–søn) per måned der sjekket.
- `pricesWeekday`: hverdagspris (tir–tor) per måned der sjekket. Valgfritt felt: mangler når hotellet ikke er sjekket
  på hverdag ennå. Bare hoteller med helgepris (og dermed nivå) får hverdagspris; nivået regnes bare fra helgepriser.
- `months[måned][nivå]`: median av helgeprisene i nivået den måneden. `monthsWeekday`: det samme for hverdagspriser.
- `checked` / `checkedWeekday`: dato hver måned sist ble sjekket for helg / hverdag.
- `weekdayFactor`: median av (hverdagspris / helgepris) for samme hotell og måned i byen (begrenset til 0,6–1,4), eller `null` når det finnes
  færre enn 5 slike par (`weekdayPairs` = antall par). Under 1 = hverdag billigere enn helg (typisk feriested),
  over 1 = hverdag dyrere (typisk forretningsby).
- `byLevel[nivå]`: median og laveste helgepris over alle måneder, `n` = antall hoteller i nivået.

Prissjekk per kjøring: per by-måned 2 hoteller per nivå + opptil 4 hoteller uten pris ennå (helg), og 2 hoteller per nivå
på hverdag (hoteller med helgepris samme måned først). By-månedene for begge prøvetypene tas i én felles kø i rekkefølge
«aldri sjekket» → «eldst sjekket» (så nærmeste måned, helg før hverdag). En full runde (93 steder × 12 måneder × 2 prøver,
rundt 12 000 kall) tar 6–7 kjøringer, altså rundt 3–4 døgn med to kjøringer i døgnet; hver by-måned blir dermed sjekket
omtrent hvert 3.–4. døgn. Alle kall har kort tidsgrense (20 s), kilden gir opp etter 8 feil på rad, og ingen kall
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

Én verdi per nøkkel per dag (laveste observerte). Hotellnøkkel: `by|YYYY-MM|nivå` for helg og `by|YYYY-MM|nivå|hverdag`
for hverdag (nivå `budsjett`/`middels`/`hoy`; nøkler med stjerner `…|2`–`…|5` fra før 2026-12-20 ligger igjen, men brukes ikke). Siden bruker dette til «billigst å bestille»-graf når det finnes ≥ 14 dager.

## data/status.json

```json
{"updated": "…", "sources": {"fly": {"ok": true, "routes": 412, "checked": 1600, "errors": 12}, "hotell": {…}, "katalog": {…}}}
```

## Via Oslo på egne billetter (bryter i siden, URL `viaosl=1`)

Under «Mer». Bare relevant når avreise ≠ Oslo (bryteren dempes når bare Oslo er valgt). Når den er på, regnes for hvert
sted, måned og turlengde og hver valgte avreise X ≠ OSL også: `routes["OSL-DEST"]` for samme måned og lengde (bare eksakt måned)
+ `domestic[X]["ut|hjem"]` for **nøyaktig** de datoene. Mangler innenlandspris for datoparet, brukes ikke alternativet. Er det
billigere enn vanlig tilbud fra X (eller vanlig mangler), brukes det: flylinjen viser «Via Oslo: X–OSL (selskap) + OSL–DEST
(selskap)» med per person-beløp for hver del, merket «egne billetter», og en kort advarsel om separate billetter. Totalen er
«ca.» til tidene er sjekket. Ikke med «Bare direktefly», egne datoer eller lånt helgepris (datoene må stemme). Et bytte i Oslo
teller som ett stopp. Kort, kart og sortering bruker den valgte prisen. Bagasje via Oslo = innenlandsselskapets + utenlandsselskapets
pris per vei. Prisloggen i detaljvisningen viser OSL-ruten.

Detaljvisningen henter `/viaoslo` i stedet for `/fly` og viser de fire flyene med tider og overgangstid («2 t 55 min i Oslo»);
da fjernes «ca.». Finnes ingen kombinasjon med nok tid, eller blir sjekket pris høyere enn vanlig billett fra X, sier siden det
og faller tilbake til vanlig tilbud (som så sjekkes med `/fly` som før).

## Buss og tog til en annen avreiseflyplass (bryter i siden, på som standard, URL `buss=0` slår av)

`data/bakke.json` skrives av `kode/bakke/hent_bakke.py` (ukentlig i den daglige jobben): rutetider fra Entur som ukemønster, priser
lagt inn for hånd med kilde. `assets/js/bakke.js` finner avgangene. Bosted = valgt avreise; `links` går fra byen til den andre flyplassen.

- Foreslås når flypris + bussbillett tur–retur + 50 kr per time reisevei er lavere enn flyprisen hjemmefra (påslaget vises aldri).
- Ut: fremme minst 2 t før avgang (høyst 5 t). Hjem: tidligst 45 min etter landing, høyst 4 t. Går det ikke, foreslås den ikke.
- Kortturer: høyst 7 t reisevei hver vei. Uketurer har ingen grense utover timepåslaget. Ikke med egne datoer.
- Uten `dep`/`arr` foreslås den ikke. «Fra»-priser gjør totalen «ca.». Passer de ferske tidene ikke, regnes pakken uten buss.
- Kombineres ikke med «via Oslo». Forbindelser uten kjent pris brukes ikke.

## Airbnb (URL `bo=airbnb|billigst`)

`data/airbnb.json` skrives av `kode/airbnb/hent_airbnb.py`, som kjøres for hånd omtrent hvert kvartal (oppdater `DATASETT` først; ikke i den
daglige jobben). Bare kvartiler lagres, aldri enkeltannonser. Lisens CC BY 4.0, kreditering står på siden. Prisnivå budsjett/middels/høy =
nedre kvartil/median/øvre kvartil for hel bolig til 2–3, 4–5 eller 6–7 gjester. Ingen sesongjustering, så totalen er alltid «ca.».
Mangler stedet tall, brukes hotell, og det merkes.

## Pakkeregning i siden (regelbasert)

```
reisende = R, rom = K, netter = N, dager = N + 1
fly       = flypris(rute, måned, turlengde) × R
hotell    = nattpris(konkret hotell for by, måned, prisnivå, turlengde) × N × K
opphold   = dailySpend[nivå] × R × dager
total     = fly + hotell + opphold
```

Billigste avreiseflyplass blant de valgte vises, med de andre som alternativ.

Hotellet i totalen: billigste hotell med vurdering ≥ 4,0 i valgt prisnivå som har pris for akkurat den måneden
(vises som «Hotellet i prisen», med 1–2 alternativer i samme nivå). Finnes ingen slik pris, brukes nivåets median
(nærmeste måned med pris, ellers `byLevel.median`), merket «ca.», og hoteller i nivået vises som eksempler.
Mangler nivået helt i byen, brukes nærmeste nivå (middels → budsjett → høy osv.), merket «nærmeste nivå i byen».
Nattpris etter turlengde (helg = helgepris `prices`, hv = hverdagspris `pricesWeekday`, samme hotell og måned):

| Turlengde              | Netter | Nattpris                        |
|------------------------|--------|---------------------------------|
| `helg` (fre–søn)       | 2      | helg                            |
| `helg-tor` (tor–søn)   | 3      | (2 × helg + 1 × hv) / 3         |
| `helg-man` (fre–man)   | 3      | (2 × helg + 1 × hv) / 3         |
| `uke` (7 netter)       | 7      | (2 × helg + 5 × hv) / 7         |
| to uker (14 netter)    | 14     | (2 × helg + 5 × hv) / 7         |

- Mangler hotellet `pricesWeekday` for måneden: hv = helg × byens `weekdayFactor`; er den `null`, hv = helg
  (da er hele nattprisen lik helgeprisen). Vis «hverdagspris anslått» når hv er regnet slik.
- Konkret hotell for blandede turlengder: blant hotellene i nivået som har helgepris for måneden, velg det med lavest
  blandet nattpris (ikke lavest helgepris), så hotellet i prisen kan være et annet enn for en ren helg.
- Når nivåets median brukes («ca.», ingen hotellpris for måneden): helg = `months[m][nivå]` (osv. som over) og
  hv = `monthsWeekday[m][nivå]` om den finnes, ellers helg × `weekdayFactor` (eller helg).
- Totalen rundes til hele kroner etter at nattprisen er ganget med N × K.

URL: `hotell=budsjett|middels|hoy` (standard middels). Gamle lenker med `stj=2–5`: 2 → budsjett, 3 → middels, 4–5 → hoy.

## Tekst

Kort og konkret. Ingen «AI-fyll»: ingen «perle», «skjult skatt», «noe for enhver smak», «pulserende», «sjarmerende»,
ingen utropstegn i hver setning, ingen emoji-pynt. Tall og stedsnavn heller enn adjektiver.
