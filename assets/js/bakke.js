// Buss og tog til en annen avreiseflyplass (data/bakke.json, se kode/SPESIFIKASJON.md).
// Rutetidene er et ukemønster fra Entur; prisene er lagt inn for hånd fra selskapenes egne sider.

import { datoFra, leggTilDager } from "./format.js";

const BUFFER_UT = 120;    // minutter på flyplassen før avgang
const BUFFER_HJEM = 45;   // minutter fra landing til bussen går
const MAKS_VENT_HJEM = 240; // lengste ventetid etter landing
const MAKS_VENT_UT = 300; // tidligste ankomst før avgang (ikke en hel natt på flyplassen)
const MAKS_REISE_KORT = 420; // lengste reisevei per vei på en korttur
// Bussreisen må spare minst så mye per person per time ekstra reisevei for å bli foreslått.
// Brukes bare i valget, aldri i prisen som vises.
export const KR_PER_TIME = 50;

const min = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3, 5));
const isoUkedag = (dato) => String(((datoFra(dato).getDay() + 6) % 7) + 1);

// Avganger rundt en dato, i minutter regnet fra midnatt den datoen (dagen før gir negative tall).
function avganger(monster, dato) {
  const ut = [];
  for (const skift of [-1, 0, 1]) {
    const dag = leggTilDager(dato, skift);
    for (const [ga, an, selskap, neste] of monster?.[isoUkedag(dag)] ?? []) {
      const a = min(ga) + skift * 1440;
      ut.push({ dato: dag, ga, an, selskap: selskap ?? "", start: a, slutt: min(an) + (skift + (neste ? 1 : 0)) * 1440, neste: !!neste });
    }
  }
  return ut;
}

// Hvilke avganger passer flyet? tider: "ok" | "ukjent" (flytiden er ikke hentet ennå) | "nei".
export function finnAvganger(lenke, fly) {
  if (!fly.ut || !fly.hjem || !fly.dep || !fly.arr) return { tider: "ukjent" };
  const flyr = min(fly.dep), lander = min(fly.arr) + (fly.arrDay ? 1440 : 0);
  const ut = avganger(lenke.ut, fly.ut)
    .filter((a) => a.slutt <= flyr - BUFFER_UT && a.slutt >= flyr - MAKS_VENT_UT)
    .sort((a, b) => b.start - a.start)[0] ?? null;
  const hjem = avganger(lenke.hjem, fly.hjem)
    .filter((a) => a.start >= lander + BUFFER_HJEM && a.start <= lander + MAKS_VENT_HJEM)
    .sort((a, b) => a.slutt - b.slutt)[0] ?? null;
  return { tider: ut && hjem ? "ok" : "nei", utreise: ut, hjemreise: hjem, mangler: ut ? (hjem ? null : "hjem") : "ut" };
}

// Billigste brukbare buss/tog fra en av bostedene til flyplassen flyet går fra.
// Gir null når flyet går hjemmefra, eller når ingen forbindelse har kjent pris.
// Bare forbindelser der tidene er sjekket og går opp tas med. På kortturer er reiseveien begrenset.
// behold = true: ta med forbindelsen uansett (flyet er alt valgt, så siden sier fra i stedet).
export function finnBakke(bakke, bosteder, fly, ung, kort, behold = false) {
  if (!fly || fly.via || bosteder.includes(fly.fra)) return null;
  const kandidater = (bakke?.links ?? [])
    .filter((l) => l.til === fly.fra && bosteder.includes(l.fra))
    .map((l) => {
      const student = ung && Number(l.pris?.student) > 0;
      const enVei = Number(student ? l.pris.student : l.pris?.voksen);
      if (!(enVei > 0)) return null;
      const t = finnAvganger(l, fly);
      const minutter = t.tider === "ok"
        ? (t.utreise.slutt - t.utreise.start) + (t.hjemreise.slutt - t.hjemreise.start)
        : 2 * (Number(l.min) || 0);
      return { ...t, lenke: l, bosted: l.fra, enVei, student, pris: Math.round(enVei * 2), minutter, omvei: (minutter / 60) * KR_PER_TIME };
    })
    .filter((x) => x && (behold || (x.tider === "ok" && (!kort || Math.max(x.utreise.slutt - x.utreise.start, x.hjemreise.slutt - x.hjemreise.start) <= MAKS_REISE_KORT))));
  const rang = { ok: 0, ukjent: 1, nei: 2 };
  return kandidater.sort((a, b) => rang[a.tider] - rang[b.tider] || (a.pris + a.omvei) - (b.pris + b.omvei))[0] ?? null;
}
