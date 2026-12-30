---
name: prissjekk
description: Sjekker flypriser direkte hos Norwegian og Ryanair for én eller noen få ruter og sammenligner med Reisescreener. Bruk når brukeren skriver /prissjekk eller ber om å sjekke prisen hos flyselskapet selv, for eksempel «sjekk Bergen–Malaga i februar hos Norwegian».
---

# Prissjekk hos flyselskapene

Startes bare av brukeren, for turer de selv vurderer. Vilkårene til Norwegian og Ryanair tillater privat bruk, ikke
gjengivelse på en offentlig side. Derfor: svar i chatten, og skriv aldri prisene til `data/`, siden eller GitHub.
Ikke lag tidsplan for den, og hold deg til høyst seks ruter per gang.

1. Finn rute(r), måned og antall netter i det brukeren skriver. Mangler avreise, bruk Bergen, Haugesund og Stavanger.
2. **Norwegian:** åpne lavpriskalenderen i den innebygde nettleseren, én rute om gangen, og les sideteksten:
   `https://www.norwegian.com/no/lavpriskalender/?D_City=BGO&A_City=AGP&D_Month=202702&D_Day=01&R_Month=202702&R_Day=08&AdultCount=1&CurrencyCode=NOK`
   - Velg bare nødvendige informasjonskapsler. Kommer det en CAPTCHA eller sperre som ikke går bort av seg selv,
     stopp og gi brukeren lenken. Ikke prøv å komme rundt den.
   - Vent rundt 15 sekunder. Prisene kommer ikke med i `get_page_text`; les `document.body.innerText` i stedet.
     Tallene kommer som «dato. pris», først utreise, så retur.
   - Legg sammen billigste ut + hjem for riktig antall netter. Kalenderprisen er uten kabinkoffert.
3. **Ryanair** (mest fra Torp og Oslo): `python .claude/skills/prissjekk/ryanair.py TRF AGP 2027-02 --netter 3-7`
4. **Koffert:** legg til midten av gebyret i `data/kabinkoffert.json`, per vei, og skriv «ca.».
5. Sammenlign med samme rute, måned og lengde i `data/fly.json` (`price` er per person med kabinkoffert).
6. Svar på norsk med en kort tabell: rute, datoer, pris hos selskapet, pris i Reisescreener, lenke. Si hva som er billigst.
   SAS og Wizz Air avviser automatiske oppslag; gi bare lenke dit.
