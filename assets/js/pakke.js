// Regelbasert pakkeregning – se kode/SPESIFIKASJON.md, «Pakkeregning i siden».
//   fly     = flypris(rute, måned, turlengde) × reisende
//   hotell  = hotellpris(by, måned, stjerner) × netter × rom
//   opphold = dailySpend[nivå] × reisende × (netter + 1)

import { mndNokkel, delMnd, dagerMellom, leggTilDager } from "./format.js";

export const AARSTIDER = {
  vinter: { navn: "Vinter", mnd: [12, 1, 2] },
  var: { navn: "Vår", mnd: [3, 4, 5] },
  sommer: { navn: "Sommer", mnd: [6, 7, 8] },
  host: { navn: "Høst", mnd: [9, 10, 11] },
};

export const LENGDER = {
  helg: { navn: "Helgetur", kort: "Helg", netter: 2, fly: "helg" },
  langhelg: { navn: "Langhelg", kort: "Langhelg", netter: 4, fly: "helg" },
  uke: { navn: "Ukesferie", kort: "Uke", netter: 7, fly: "uke" },
  touker: { navn: "To uker", kort: "To uker", netter: 14, fly: "uke" },
};

export const FLYPLASSER = {
  OSL: "Oslo", BGO: "Bergen", SVG: "Stavanger", TRD: "Trondheim", TOS: "Tromsø",
};

const SESONGVEKT = { 0: 0.4, 1: 0.7, 2: 0.85, 3: 1 };

// De neste 12 månedene fra og med inneværende måned.
export function tolvMnd(idag = new Date()) {
  const ut = [];
  for (let i = 0; i < 12; i++) {
    const d = new Date(idag.getFullYear(), idag.getMonth() + i, 1);
    ut.push(mndNokkel(d.getFullYear(), d.getMonth() + 1));
  }
  return ut;
}

// Hvilke måneder (YYYY-MM) et søk dekker.
export function maanederISok(sok, idag = new Date()) {
  const alle = tolvMnd(idag);
  if (sok.naar.startsWith("mnd:")) return [sok.naar.slice(4)];
  if (sok.naar.startsWith("dato:")) return [sok.naar.slice(5, 12)];
  const a = AARSTIDER[sok.naar] ?? AARSTIDER.vinter;
  return alle.filter((k) => a.mnd.includes(delMnd(k).mnd));
}

export function egneDatoer(sok) {
  if (!sok.naar.startsWith("dato:")) return null;
  const [ut, hjem] = sok.naar.slice(5).split("_");
  if (!ut || !hjem || dagerMellom(ut, hjem) < 1) return null;
  return { ut, hjem, netter: dagerMellom(ut, hjem) };
}

const mndAvstand = (a, b) => {
  const x = delMnd(a), y = delMnd(b);
  return Math.abs((x.aar * 12 + x.mnd) - (y.aar * 12 + y.mnd));
};

// Nærmeste måned som finnes i et objekt med YYYY-MM-nøkler (og som oppfyller krav).
function naermeste(obj, key, ok = () => true) {
  if (!obj) return null;
  if (obj[key] && ok(obj[key])) return { key, verdi: obj[key], eksakt: true };
  let best = null;
  for (const k of Object.keys(obj)) {
    if (!ok(obj[k])) continue;
    const d = mndAvstand(k, key);
    if (!best || d < best.d || (d === best.d && k > best.key)) best = { key: k, verdi: obj[k], d };
  }
  return best ? { key: best.key, verdi: best.verdi, eksakt: false } : null;
}

// Flytilbud for én avreiseflyplass.
function flyTilbud(fly, fra, sted, mnd, flyLengde, bareDirekte) {
  const rute = fly?.routes?.[`${fra}-${sted.airports?.[0]}`];
  if (!rute?.months) return null;
  const funn = naermeste(rute.months, mnd, (m) => m[flyLengde]?.price != null);
  if (!funn) return null;
  const t = funn.verdi[flyLengde];
  const direkte = t.stops != null ? t.stops === 0 : !!rute.direct;
  if (bareDirekte && !direkte) return null;
  return {
    fra,
    pris: t.price,
    ut: t.out,
    hjem: t.back,
    stopp: t.stops ?? (rute.direct ? 0 : null),
    selskap: t.airline ?? "",
    minutter: t.durationMin ?? null,
    sjekket: t.checked ?? null,
    mndBrukt: funn.key,
    ca: !funn.eksakt,
    nivaa: rute.level ?? null,
    typisk: rute.typicalRange ?? null,
  };
}

export function hotellPris(hotell, sted, mnd, stjerner) {
  const by = hotell?.cities?.[sted.id];
  if (!by) return null;
  const s = String(stjerner);
  const funn = naermeste(by.months, mnd, (m) => m[s] != null);
  if (funn) return { pris: funn.verdi[s], ca: !funn.eksakt, mndBrukt: funn.key, stjerner };
  if (by.byStars?.[s]?.median != null) return { pris: by.byStars[s].median, ca: true, mndBrukt: null, stjerner };
  // Mangler klassen helt: bruk nærmeste stjerneklasse som finnes, merket ca.
  for (const alt of [stjerner - 1, stjerner + 1, stjerner - 2, stjerner + 2]) {
    const m = by.byStars?.[String(alt)]?.median;
    if (m != null) return { pris: m, ca: true, mndBrukt: null, stjerner: alt, annenKlasse: true };
  }
  return null;
}

// Konkret hotellforslag: billigste med vurdering ≥ 4,0 i valgt klasse, helst samme måned.
export function hotellForslag(hotell, sted, mnd, stjerner) {
  const liste = hotell?.cities?.[sted.id]?.hotels ?? [];
  const god = liste.filter((h) => (h.rating ?? 0) >= 4 && h.price != null);
  const kandidater = god.filter((h) => h.stars === stjerner);
  const pool = kandidater.length ? kandidater : god.filter((h) => Math.abs((h.stars ?? 0) - stjerner) === 1);
  return pool
    .slice()
    .sort((a, b) => {
      const da = a.month ? mndAvstand(a.month, mnd) : 6, db = b.month ? mndAvstand(b.month, mnd) : 6;
      return (da > 1) - (db > 1) || a.price - b.price;
    })
    .slice(0, 3);
}

// Hele pakken for ett sted i én måned.
export function regnPakke(sted, mnd, sok, data) {
  const egne = egneDatoer(sok);
  const L = LENGDER[sok.lengde] ?? LENGDER.helg;
  const flyLengde = egne ? (egne.netter <= 4 ? "helg" : "uke") : L.fly;
  const R = sok.reisende, K = sok.rom;

  const tilbud = (sok.fra.length ? sok.fra : Object.keys(FLYPLASSER))
    .map((f) => flyTilbud(data.fly, f, sted, mnd, flyLengde, sok.direkte))
    .filter(Boolean)
    .sort((a, b) => a.pris - b.pris);
  const fly = tilbud[0] ?? null;

  // Netter og datoer
  let netter = L.netter, ut = null, hjem = null, datoCa = false;
  if (egne) {
    netter = egne.netter; ut = egne.ut; hjem = egne.hjem; datoCa = true;
  } else if (fly?.ut) {
    ut = fly.ut;
    if (sok.lengde === "helg" && fly.hjem) {
      netter = Math.min(3, Math.max(2, dagerMellom(fly.ut, fly.hjem)));
      hjem = fly.hjem;
    } else if (sok.lengde === "uke" && fly.hjem) {
      hjem = fly.hjem;
      netter = dagerMellom(fly.ut, fly.hjem) || 7;
    } else {
      hjem = leggTilDager(fly.ut, L.netter);
      datoCa = true;
    }
  }

  const h = hotellPris(data.hotell, sted, mnd, sok.stjerner);
  const nivaa = sok.nivaa === "low" ? "low" : "mid";
  const dag = sted.dailySpend?.[nivaa] ?? null;

  const delFly = fly ? fly.pris * R : null;
  const delHotell = h ? h.pris * netter * K : null;
  const delOpphold = dag != null ? dag * R * (netter + 1) : null;
  // Mangler hotellpris: vis fly + opphold, og merk hotell som «mangler pris» (ikke 0 kr).
  const komplett = delFly != null && delOpphold != null;
  const sum = komplett ? delFly + (delHotell ?? 0) + delOpphold : null;

  return {
    mnd,
    netter,
    ut, hjem,
    fly, flyAlternativer: tilbud.slice(1),
    flyCa: !!fly && (fly.ca || datoCa || L.fly !== sok.lengde),
    hotell: h,
    opphold: { perDag: dag, nivaa, lav: sted.dailySpend?.low ?? null, vanlig: sted.dailySpend?.mid ?? null },
    deler: { fly: delFly, hotell: delHotell, opphold: delOpphold },
    total: sum,
    perPerson: sum != null ? sum / R : null,
    hotellMangler: delHotell == null,
    ca: !!fly && fly.ca,
    sesong: Number(sted.season?.[String(delMnd(mnd).mnd)] ?? 1),
    klima: sted.climate?.[String(delMnd(mnd).mnd)] ?? null,
  };
}

// Beste måned for et sted innenfor søket. Returnerer null hvis stedet ikke passer.
export function vurderSted(sted, sok, data, idag = new Date()) {
  if (sok.typer.length && !sok.typer.some((t) => sted.types?.includes(t))) return null;
  if (sok.regioner.length && !sok.regioner.includes(sted.region)) return null;
  if (!egneDatoer(sok) && sted.tripLengths?.length && !sted.tripLengths.includes(LENGDER[sok.lengde]?.fly)) return null;

  const mnder = maanederISok(sok, idag);
  let pakker = mnder.map((m) => regnPakke(sted, m, sok, data)).filter((p) => p.sesong > 0);
  if (!pakker.length) return null;

  // Har vi ekte flypris for noen måned i perioden, ser vi bort fra måneder som bare har «nærmeste måned».
  const eksakte = pakker.filter((p) => p.fly && !p.fly.ca);
  if (eksakte.length) pakker = eksakte;
  if (data.fly && sok.direkte && !pakker.some((p) => p.fly)) return null;

  pakker.sort((a, b) => (a.total ?? Infinity) - (b.total ?? Infinity) || b.sesong - a.sesong);
  const beste = pakker[0];
  if (sok.budsjett && beste.total != null && beste.total > sok.budsjett) return null;
  return { sted, pakke: beste, verdi: beste.total != null ? beste.total / SESONGVEKT[beste.sesong] : null };
}

export function sorter(treff, maate) {
  const inf = (x) => (x == null ? Infinity : x);
  const sol = (t) => t.pakke.klima?.sunHours ?? 0;
  const s = treff.slice();
  if (maate === "vaer") s.sort((a, b) => b.pakke.sesong - a.pakke.sesong || sol(b) - sol(a) || inf(a.pakke.total) - inf(b.pakke.total));
  else if (maate === "verdi") s.sort((a, b) => inf(a.verdi) - inf(b.verdi) || b.pakke.sesong - a.pakke.sesong);
  else s.sort((a, b) => inf(a.pakke.total) - inf(b.pakke.total) || b.pakke.sesong - a.pakke.sesong);
  return s;
}

// 12 måneder for detaljgrafen.
export function aaret(sted, sok, data, idag = new Date()) {
  const sokUtenDato = egneDatoer(sok) ? { ...sok, naar: "vinter" } : sok;
  return tolvMnd(idag).map((m) => regnPakke(sted, m, sokUtenDato, data));
}
