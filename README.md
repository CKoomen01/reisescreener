# Reisescreener

Finn helgeturer og ferier i Europa ut fra årstid, turlengde og type reise, med totalpris for fly, hotell og opphold.

**Siden:** https://ckoomen01.github.io/reisescreener/

## Mapper

| Mappe | Innhold |
|---|---|
| `index.html` | Nettsiden |
| `assets/` | Stil (`css/`), JavaScript (`js/`) og ikoner |
| `data/` | Prisene og reisemålene siden leser. Oppdateres hver natt |
| `kode/katalog/` | Reisemål, klima (Open-Meteo) og bilder (Wikimedia Commons) |
| `kode/fly/` | Flypriser |
| `kode/hotell/` | Hotellpriser |
| `kode/felles/` | Delte hjelpere (lagring, valuta fra Norges Bank) |
| `kode/SPESIFIKASJON.md` | Dataformatet mellom koden og siden |

## Kjøre lokalt

```
pip install -r kode/requirements.txt
python kode/daglig.py
python -m http.server 8000
```

Åpne http://localhost:8000. Med `?eksempel` bak adressen bruker siden eksempeldataene i `data/eksempel/`.

## Oppdatering

GitHub Actions (`.github/workflows/daglig.yml`) henter priser hver 3. time i rotasjon, lagrer dem i `data/` og publiserer siden. Den kan også startes for hånd under *Actions → Daglige priser og publisering → Run workflow*.

Prisene er veiledende. Sjekk alltid hos flyselskapet eller hotellet før du bestiller.
