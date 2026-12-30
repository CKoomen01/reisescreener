// Regelbasert pakkeregning – se kode/SPESIFIKASJON.md, «Pakkeregning i siden».
//   fly     = flypris(rute, måned, turlengde) × reisende
//   hotell  = nattpris for konkret hotell (by, måned, prisnivå) × netter × rom
//   opphold = dailySpend[nivå] × reisende × (netter + 1)   (bare når «med opphold» er valgt)
//   bagasje = «fra»-pris (data/bagasje.json) × 2 veier × reisende   (bare når «Innsjekket bagasje» er på)
// Nattprisen for hotellet blander helge- og hverdagspris etter hvilke netter turen har.

import { mndNokkel, delMnd, dagerMellom, leggTilDager, isoDato, datoFra } from "./format.js";
import { finnBakke } from "./bakke.js";

export const AARSTIDER = {
  vinter: { navn: "Vinter", mnd: [12, 1, 2] },
  var: { navn: "Vår", mnd: [3, 4, 5] },
  sommer: { navn: "Sommer", mnd: [6, 7, 8] },
  host: { navn: "Høst", mnd: [9, 10, 11] },
};

export const LENGDER = {
  helg: { navn: "Korttur", kort: "Kort", netter: 2, fly: "helg" },
  uke: { navn: "Ukesferie", kort: "Uke", netter: 7, fly: "uke" },
  touker: { navn: "To uker", kort: "To uker", netter: 14, fly: "uke" },
};

// Varianter av korttur. «billigst» og «alle-helg» velger den varianten som gir lavest totalpris per sted.
export const HELG = {
  billigst: { navn: "Billigste dager", prov: ["fre-son", "tor-son", "fre-man", "hverdag"] },
  "alle-helg": { navn: "Billigste helg", prov: ["fre-son", "tor-son", "fre-man"] },
  "fre-son": { navn: "Fre–søn", fly: "helg", netter: 2 },
  "tor-son": { navn: "Tor–søn", fly: "helg-tor", netter: 3 },
  "fre-man": { navn: "Fre–man", fly: "helg-man", netter: 3 },
  hverdag: { navn: "Hverdager", fly: "hverdag", netter: 3 },
};

// Avreisedager for uketurer: lør/søn, hverdager eller den billigste av dem.
export const UKEDAG_VALG = { alle: ["uke", "uke-hverdag"], helg: ["uke"], hverdag: ["uke-hverdag"] };
const medUkefly = (sok, flyLengde) => (flyLengde?.startsWith("uke") ? { ...sok, ukefly: flyLengde } : sok);

// Overnatting: hotell, Airbnb (typisk pris i byen) eller det billigste av dem.
export const BOTYPER = { hotell: "Hotell", airbnb: "Airbnb", billigst: "Billigste" };

export const FLYPLASSER = {
  OSL: "Oslo", TRF: "Torp", BGO: "Bergen", HAU: "Haugesund", SVG: "Stavanger", TRD: "Trondheim", TOS: "Tromsø",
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

// Navn og avstand (km i luftlinje) for steder med flere flyplasser (destinasjoner.json `airportInfo`).
export const flyplassInfo = (sted, kode) => sted.airportInfo?.[kode] ?? null;

// En flyplass lenger unna må være så mye billigere (kr per person per ekstra km tur–retur) for å bli valgt.
// Påslaget brukes bare i valget, aldri i prisen som vises.
const KR_PER_KM = 3;

// Kabinkoffert tur-retur kjøpt hos selskapene selv, midt i prisspennet deres (data/kabinkoffert.json).
// null når et av selskapene er ukjent. Samme regel som kabingebyr i kode/fly/hent_fly.py.
export function kabinGebyr(kabin, selskap, stopp) {
  const navn = String(selskap ?? "").split(" + ").filter(Boolean);
  if (!navn.length || navn.length > 2 || navn.some((n) => !kabin?.[n])) return null;
  // Med to navn og mellomlanding kan et tredje selskap være utelatt fra navnet; da regner vi ikke
  if (navn.length === 2 && (stopp ?? 0) > 0) return null;
  return Math.round(navn.reduce((s, n) => s + ((kabin[n].fra + kabin[n].til) / 2) * (2 / navn.length) * (kabin[n].perFlyvning ? (stopp ?? 0) + 1 : 1), 0));
}

// Billigste av to svar for samme datoer: Kiwis pris med kabinkoffert, og billetten uten pluss selskapets eget gebyr.
export function billigsteKoffert(med, uten, kabin) {
  const g = Number(uten?.price) > 0 ? kabinGebyr(kabin, uten.airline, uten.stops) : null;
  const eget = g == null ? null : { ...uten, price: Number(uten.price) + g, koffert: g };
  if (!eget) return med;
  return Number(med?.price) > 0 && Number(med.price) <= eget.price ? med : eget;
}

// «Bare liten veske»: samme data, med lagrede flypriser anslått uten kabinkoffert (data/litenveske.json,
// målt per selskap hos Kiwi). Den ekte prisen hentes når et sted åpnes. Selskaper vi ikke har målt
// beholder prisen med kabinkoffert (veske: 0). Prisnivået gjelder med kabinkoffert og tas derfor bort.
export function medLitenVeske(data) {
  if (!data?.fly?.routes) return data;
  const fradrag = (t) => {
    const s = (t.stops ?? 0) > 0 ? 1 : 0;
    return (data.litenveske?.[`${t.airline}|${s}`] ?? data.litenveske?.[`${t.airline}|${1 - s}`])?.lav ?? 0; // nedre kvartil: heller litt for høy pris enn for lav
  };
  const ny = (t) => {
    if (!(t?.price > 0)) return t;
    if (t.bare > 0) return { ...t, price: t.bare, veske: null, koffert: null }; // ekte pris uten kabinkoffert
    const kr = Math.min(fradrag(t), Math.round(t.price / 2));
    return { ...t, price: t.price - kr, veske: kr };
  };
  const kart = (o, f) => Object.fromEntries(Object.entries(o ?? {}).map(([k, v]) => [k, f(v)]));
  return {
    ...data,
    utenKoffert: true,
    fly: {
      ...data.fly,
      routes: kart(data.fly.routes, (r) => ({ ...r, level: null, typicalRange: null, months: kart(r.months, (m) => kart(m, ny)) })),
      domestic: kart(data.fly.domestic, (d) => kart(d, ny)),
    },
  };
}

// Beste flytilbud for én avreiseflyplass, blant alle flyplassene ved stedet.
function flyTilbud(fly, fra, sted, mnd, flyLengde, bareDirekte, tillat2 = false) {
  const km = (t) => flyplassInfo(sted, t.til)?.km ?? 0;
  const verdi = (t) => t.pris + km(t) * KR_PER_KM;
  return (sted.airports ?? [])
    .map((til) => flyTilbudTil(fly, fra, til, mnd, flyLengde, bareDirekte, tillat2))
    .filter(Boolean)
    .sort((a, b) => a.ca - b.ca || verdi(a) - verdi(b))[0] ?? null;
}

// Tilbud mellom to flyplasser. Tilbud med 2 stopp tas bare med når «Tillat 2 stopp» er på.
function flyTilbudTil(fly, fra, til, mnd, flyLengde, bareDirekte, tillat2) {
  const rute = fly?.routes?.[`${fra}-${til}`];
  if (!rute?.months) return null;
  const funn = naermeste(rute.months, mnd, (m) => m[flyLengde]?.price != null && (tillat2 || !((m[flyLengde].stops ?? 0) >= 2)));
  if (!funn) return null;
  const t = funn.verdi[flyLengde];
  const direkte = t.stops != null ? t.stops === 0 : !!rute.direct;
  if (bareDirekte && !direkte) return null;
  return {
    fra,
    til,
    pris: t.price,
    ut: t.out,
    hjem: t.back,
    stopp: t.stops ?? (rute.direct ? 0 : null),
    selskap: t.airline ?? "",
    minutter: t.durationMin ?? null,
    dep: t.dep ?? null, arr: t.arr ?? null, arrDay: t.arrDay ?? 0,
    sjekket: t.checked ?? null,
    mndBrukt: funn.key,
    ca: !funn.eksakt,
    koffert: t.koffert ?? null, // selskapets eget koffertgebyr som er lagt til billetten (null = Kiwis pris)
    veske: t.veske ?? null, // anslått fradrag uten kabinkoffert (null = prisen er med kabinkoffert)
    nivaa: rute.level ?? null,
    typisk: rute.typicalRange ?? null,
  };
}

// «Via Oslo på egne billetter»: innenlands tur–retur avreise ↔ OSL (fly.json `domestic`, eksakt datopar)
// + OSL→mål-tilbudet for samme måned og turlengde. Bare når begge finnes for nøyaktig de samme datoene.
function viaTilbud(fly, fra, sted, mnd, flyLengde, tillat2) {
  if (fra === "OSL" || !fly?.domestic?.[fra]) return null;
  const osl = flyTilbud(fly, "OSL", sted, mnd, flyLengde, false, tillat2);
  if (!osl || osl.ca || !osl.ut || !osl.hjem) return null;
  const inn = fly.domestic[fra][`${osl.ut}|${osl.hjem}`];
  if (!(Number(inn?.price) > 0)) return null;
  const eldst = [inn.checked, osl.sjekket].filter(Boolean).sort()[0] ?? null;
  return {
    ...osl,
    fra,
    pris: osl.pris + Number(inn.price),
    veske: osl.veske == null ? null : osl.veske + (inn.veske ?? 0),
    // et bytte i Oslo kommer i tillegg til eventuelle stopp på utenlandsbilletten
    stopp: (osl.stopp ?? 0) + 1,
    selskap: [inn.airline, osl.selskap].filter(Boolean).join(" + "),
    minutter: null,
    sjekket: eldst,
    nivaa: null,
    typisk: null,
    via: {
      innland: { fra, pris: Number(inn.price), selskap: inn.airline ?? "", sjekket: inn.checked ?? null },
      utland: { pris: osl.pris, selskap: osl.selskap, stopp: osl.stopp, minutter: osl.minutter, sjekket: osl.sjekket, nivaa: osl.nivaa, typisk: osl.typisk },
    },
  };
}

// Hvorfor et sted mangler flypris: «ingen-rute» når flyplassen er søkt mot og
// avreise × måned × lengde er sjekket uten treff (maks 1 stopp), «ikke-direkte» når
// det bare finnes fly med stopp og «bare direkte» er valgt, «bare-2-stopp» når måneden
// bare har fly med 2 stopp og det ikke er tillatt, ellers «hentes».
function flyStatus(data, sted, fra, mnd, lengder, bareDirekte, tillat2) {
  if (bareDirekte && fra.some((f) => lengder.some((l) => flyTilbud(data.fly, f, sted, mnd, l, false, tillat2)))) return "ikke-direkte";
  if (!tillat2 && fra.some((f) => lengder.some((l) => (sted.airports ?? []).some((til) => (data.fly?.routes?.[`${f}-${til}`]?.months?.[mnd]?.[l]?.stops ?? 0) >= 2)))) return "bare-2-stopp";
  const maal = data.fly?.targets, sjekket = data.fly?.lastChecked;
  if (!maal || !sjekket || !maal.includes(sted.airports?.[0])) return "hentes";
  return lengder.some((l) => fra.every((f) => sjekket[`${f}|${mnd}|${l}`])) ? "ingen-rute" : "hentes";
}

// ---------- Under 26 / student (data/rabatter.json) ----------
// Bare rabatter med fast sats og trekkesFra = true trekkes fra totalen, og bare når
// hele flyturen er med selskapet. Resten vises som informasjon med lenke.

const gyldig = (r, idag) => !r.utloper || r.utloper >= idag;

function flyRabatter(fly, R, netter, rabatter, idag) {
  const deler = (fly.selskap ?? "").split("+").map((s) => s.trim()).filter(Boolean);
  const trukket = [], info = [];
  for (const r of rabatter?.fly ?? []) {
    if (!gyldig(r, idag)) continue;
    const treff = deler.filter((d) => r.matcher?.includes(d));
    if (!treff.length) continue;
    const helt = treff.length === deler.length;
    const forKort = !!r.minNetter && netter < r.minNetter;
    const fastSats = (r.type === "prosent" || r.type === "fast") && r.verdi > 0;
    if (r.trekkesFra && fastSats && helt && !forKort) {
      const belop = Math.round(r.type === "prosent" ? (fly.pris * R * r.verdi) / 100 : r.verdi * R);
      trukket.push({ ...r, belop });
    } else {
      info.push({ ...r, delvis: !helt, forKort });
    }
  }
  return { trukket, info };
}

function hotellRabatter(sted, delHotell, rabatter, idag) {
  const trukket = [], info = [];
  for (const r of rabatter?.overnatting ?? []) {
    if (!gyldig(r, idag) || (r.steder && !r.steder.includes(sted.id))) continue;
    if (r.trekkesFra && r.type === "prosent" && r.verdi > 0 && delHotell != null) trukket.push({ ...r, belop: Math.round((delHotell * r.verdi) / 100) });
    else info.push(r);
  }
  return { trukket, info };
}

// Prisnivå for hotell (data/hotell.json: tertiler av hotellets prisindeks i byen).
export const HOTELLNIVAA = {
  budsjett: { navn: "Budsjett" },
  middels: { navn: "Middels" },
  hoy: { navn: "Høy" },
};
const NIVAA_REKKE = {
  budsjett: ["budsjett", "middels", "hoy"],
  middels: ["middels", "budsjett", "hoy"],
  hoy: ["hoy", "middels", "budsjett"],
};

// Hvor mange av nettene som er helg (fre og lør) og hverdag. Med datoer telles nettene;
// ellers: fre–søn 2+0, tor–søn og fre–man 2+1, uke 2+5, to uker 4+10.
export function nattVekt(ut, netter, helg, lengde) {
  if (ut && netter > 0) {
    let h = 0;
    for (let i = 0; i < netter; i++) {
      const d = datoFra(leggTilDager(ut, i)).getDay();
      if (d === 5 || d === 6) h++;
    }
    return { helg: h, hverdag: netter - h };
  }
  if (helg === "hverdag") return { helg: 0, hverdag: netter || 3 };
  if (helg === "fre-son") return { helg: 2, hverdag: 0 };
  if (helg) return { helg: 2, hverdag: 1 };
  return lengde === "touker" ? { helg: 4, hverdag: 10 } : { helg: 2, hverdag: 5 };
}

// Nattpris = (helgenetter × helgepris + hverdagsnetter × hverdagspris) / netter.
// Mangler hverdagspris, brukes helgeprisen.
function blandNatt(helg, hverdag, v) {
  if (helg == null) return null;
  const hv = hverdag ?? helg;
  const n = (v?.helg ?? 0) + (v?.hverdag ?? 0);
  const pris = !n || !v.hverdag ? helg : Math.round((v.helg * helg + v.hverdag * hv) / n);
  return { pris, helg, hverdag: hv, harHverdag: hverdag != null, vekt: v ?? null };
}

// Hotellprisen i totalen. Først et konkret hotell: billigste med minst 4 stjerner og vurdering ≥ 4,0 i valgt
// prisnivå som har pris for måneden. Finnes ingen, brukes nivåets median (nærmeste måned,
// ellers alle måneder), merket «ca.». Mangler nivået helt i byen, brukes nærmeste nivå.
export function hotellPris(hotell, sted, mnd, nivaa, vekt = null) {
  const by = hotell?.cities?.[sted.id];
  if (!by) return null;
  const rekke = NIVAA_REKKE[nivaa] ?? NIVAA_REKKE.middels;
  const gode = (by.hotels ?? []).filter((h) => (h.stars ?? 0) >= 4 && (h.rating ?? 0) >= 4);
  for (const nv of rekke) {
    const medPris = gode
      .filter((h) => h.level === nv && h.prices?.[mnd] != null)
      .map((h) => {
        const n = blandNatt(h.prices[mnd], h.pricesWeekday?.[mnd], vekt);
        return { ...h, pris: n.pris, natt: n };
      })
      .sort((a, b) => a.pris - b.pris);
    if (medPris.length) {
      return { pris: medPris[0].pris, natt: medPris[0].natt, ca: false, mndBrukt: mnd, nivaa: nv, annetNivaa: nv !== rekke[0],
               hotell: medPris[0], alternativer: medPris.slice(1, 3) };
    }
    const funn = naermeste(by.months, mnd, (m) => m[nv] != null);
    const n = funn
      ? blandNatt(funn.verdi[nv], by.monthsWeekday?.[funn.key]?.[nv], vekt)
      : blandNatt(by.byLevel?.[nv]?.median, null, vekt);
    if (n) {
      // Eksempler i nivået, med pris fra nærmeste måned hotellet har
      const eksempler = gode
        .filter((h) => h.level === nv && h.prices && Object.keys(h.prices).length)
        .map((h) => {
          const f = naermeste(h.prices, mnd);
          return { ...h, pris: blandNatt(f.verdi, h.pricesWeekday?.[f.key], vekt).pris, prisMnd: f.key };
        })
        .sort((a, b) => mndAvstand(a.prisMnd, mnd) - mndAvstand(b.prisMnd, mnd) || a.pris - b.pris)
        .slice(0, 3);
      return { pris: n.pris, natt: n, ca: true, mndBrukt: funn?.key ?? null, nivaa: nv, annetNivaa: nv !== rekke[0],
               hotell: null, alternativer: eksempler };
    }
  }
  return null;
}

// ---------- Airbnb (data/airbnb.json) ----------
// Typisk nattpris for en hel bolig som rommer alle, fra Inside Airbnb. Nivåene er kvartiler i byen.
export function airbnbPris(airbnb, sted, R, nivaa) {
  const a = airbnb?.places?.[sted.id];
  const g = R <= 3 ? "2" : R <= 5 ? "4" : "6";
  const k = { budsjett: "lav", middels: "middels", hoy: "hoy" }[nivaa] ?? "middels";
  const t = a?.hele?.[g];
  if (!(Number(t?.[k]) > 0)) return null;
  return { pris: Number(t[k]), lav: t.lav, hoy: t.hoy, middels: t.middels, n: t.n, gjester: g, nivaa, dato: a.snapshot ?? null, rom: R <= 2 ? a.rom?.["2"] ?? null : null };
}

// ---------- Innsjekket bagasje (data/bagasje.json) ----------
// Pris per person per vei. Kombinerte selskaper («SAS + TAP»): høyeste kjente pris av selskapene.
export function bagasjePris(fly, R, bagasje) {
  if (!fly) return null;
  if (fly.via) {
    // Egne billetter: bagasjen betales hos begge selskapene (innenlands + utenlands), summen per vei
    const a = bagasjePris({ selskap: fly.via.innland.selskap }, R, bagasje);
    const b = bagasjePris({ selskap: fly.via.utland.selskap }, R, bagasje);
    if (!a?.kjent || !b?.kjent) {
      return { kjent: false, selskaper: [...(a?.kjent ? [] : a?.selskaper ?? []), ...(b?.kjent ? [] : b?.selskaper ?? [])] };
    }
    return {
      kjent: true,
      perVei: a.perVei + b.perVei,
      belop: a.belop + b.belop,
      selskap: `${a.selskap} + ${b.selskap}`,
      kombinert: true,
      alleKjent: a.alleKjent && b.alleKjent,
      brukte: a.brukte === "fra" && b.brukte === "fra" ? "fra" : "typisk",
      notat: "",
      kilde: b.kilde ?? a.kilde ?? null,
      via: { innland: a, utland: b },
    };
  }
  const deler = (fly.selskap ?? "").split("+").map((s) => s.trim()).filter(Boolean);
  const kjente = [];
  for (const d of deler) {
    const s = (bagasje?.selskaper ?? []).find((x) => (x.matcher ?? [x.selskap]).includes(d));
    const pris = s ? (s.fra ?? s.typisk) : null;
    if (s && pris != null) kjente.push({ ...s, pris, brukte: s.fra != null ? "fra" : "typisk" });
  }
  if (!kjente.length) return { kjent: false, selskaper: deler };
  const valgt = kjente.reduce((a, b) => (b.pris > a.pris ? b : a));
  return {
    kjent: true,
    perVei: valgt.pris,
    belop: valgt.pris * 2 * R,
    selskap: valgt.selskap,
    kombinert: deler.length > 1,
    alleKjent: kjente.length === deler.length,
    brukte: valgt.brukte,
    notat: valgt.notat ?? "",
    kilde: valgt.kilde ?? null,
  };
}

// Hele pakken for ett sted i én måned. Prøver de valgte dagene (korttur og uketur)
// og beholder den varianten som gir lavest totalpris.
export function regnPakke(sted, mnd, sok, data) {
  if (egneDatoer(sok)) return regnEn(sted, mnd, sok, data, null);
  let forslag;
  if (sok.lengde === "helg") {
    const valgt = HELG[sok.helg] ? sok.helg : "billigst";
    if (!HELG[valgt].prov) return regnEn(sted, mnd, sok, data, valgt, true);
    forslag = HELG[valgt].prov.map((v) => regnEn(sted, mnd, sok, data, v, false));
  } else {
    forslag = (UKEDAG_VALG[sok.ukedag] ?? UKEDAG_VALG.alle).map((f) => regnEn(sted, mnd, medUkefly(sok, f), data, null));
  }
  const inf = (x) => (x == null ? Infinity : x);
  const statuser = forslag.map((f) => f.flyStatus);
  // Ekte priser for måneden går foran priser lånt fra en annen måned
  forslag.sort((a, b) => !!b.fly - !!a.fly || !!a.fly?.ca - !!b.fly?.ca || inf(a.valgSum) - inf(b.valgSum));
  if (!forslag[0].fly) {
    forslag[0].flyStatus = ["ikke-direkte", "bare-2-stopp", "ingen-rute"].find((s) => statuser.includes(s)) ?? "hentes";
  }
  return forslag[0];
}

// Samme pakke med en fersk flypris (Worker /fly) i stedet for den lagrede.
// fersk: {price, out, back, stops, airline, durationMin}
export function medFerskFly(sted, pakke, sok, data, fersk) {
  if (!pakke?.fly || !fersk?.price) return pakke;
  if (pakke.fly.via) return pakke; // via Oslo sjekkes med medViaFersk
  const f = {
    ...pakke.fly,
    pris: fersk.price,
    ut: fersk.out || pakke.ut,
    hjem: fersk.back || pakke.hjem,
    stopp: fersk.stops ?? pakke.fly.stopp,
    selskap: fersk.airline || pakke.fly.selskap,
    minutter: fersk.durationMin ?? pakke.fly.minutter,
    dep: fersk.dep ?? null, arr: fersk.arr ?? null, arrDay: fersk.arrDay ?? 0,
    sjekket: isoDato(new Date()),
    ca: false,
    veske: null,
    koffert: fersk.koffert ?? null,
    fersk: true,
    lagretPris: pakke.fly.pris,
    ferskUrl: /^https:\/\//.test(fersk.url ?? "") ? fersk.url : null,
    ferskKilde: fersk.source ?? null,
  };
  return regnEn(sted, pakke.mnd, medUkefly(sok, pakke.flyLengde), data, pakke.helg, true, f);
}

// Samme pakke med sjekkede tider via Oslo (Worker /viaoslo). svar: {price, legs[4], tickets[3],
// bufferOutMin, bufferHomeMin, stops, source}. Prisen er ikke lenger «ca.».
export function medViaFersk(sted, pakke, sok, data, svar) {
  const v = pakke?.fly?.via;
  if (!v || !(Number(svar?.price) > 0) || !Array.isArray(svar.legs) || svar.legs.length !== 4) return pakke;
  const t = Array.isArray(svar.tickets) ? svar.tickets : [];
  const innPris = (Number(t[0]?.price) || 0) + (Number(t[2]?.price) || 0);
  const utPris = Number(t[1]?.price) || Number(svar.price) - innPris;
  const innSelskap = [...new Set([svar.legs[0].airline, svar.legs[3].airline].filter(Boolean))].join(" + ");
  const utSelskap = t[1]?.airline || [...new Set([svar.legs[1].airline, svar.legs[2].airline].filter(Boolean))].join(" + ");
  const f = {
    ...pakke.fly,
    pris: Number(svar.price),
    stopp: (Number(svar.stops) || 0) + 1,
    selskap: [innSelskap, utSelskap].filter(Boolean).join(" + "),
    sjekket: isoDato(new Date()),
    ca: false,
    veske: null,
    koffert: null,
    fersk: true,
    lagretPris: pakke.fly.pris,
    ferskUrl: null,
    ferskKilde: svar.source ?? null,
    via: {
      innland: { ...v.innland, pris: innPris, selskap: innSelskap || v.innland.selskap },
      utland: { ...v.utland, pris: utPris, selskap: utSelskap || v.utland.selskap },
      legs: svar.legs,
      bufferUt: Number(svar.bufferOutMin) || null,
      bufferHjem: Number(svar.bufferHomeMin) || null,
      sjekket: true,
    },
  };
  return regnEn(sted, pakke.mnd, medUkefly(sok, pakke.flyLengde), data, pakke.helg, true, f);
}

// Pakke for bestemte datoer fra priskalenderen (Worker /kalender). uke: {fra, price, out, back,
// stops, airline, durationMin, url, source, checked}. Hotellet regnes for måneden turen starter i.
// flyLengde: helg | helg-tor | helg-man | hverdag | uke | uke-hverdag.
export const KALENDER_HELG = { helg: "fre-son", "helg-tor": "tor-son", "helg-man": "fre-man", hverdag: "hverdag" };

export function medKalenderFly(sted, sok, data, flyLengde, uke) {
  if (!uke?.out || !uke?.back || !(Number(uke.price) > 0)) return null;
  const mnd = uke.out.slice(0, 7);
  const helg = KALENDER_HELG[flyLengde] ?? null;
  const s = medUkefly({ ...sok, naar: `mnd:${mnd}`, lengde: helg ? "helg" : sok.lengde === "touker" ? "touker" : "uke" }, flyLengde);
  const base = regnEn(sted, mnd, s, data, helg, true);
  const f = {
    fra: uke.fra,
    til: uke.til,
    pris: Number(uke.price),
    koffert: uke.koffert ?? null,
    ut: uke.out,
    hjem: uke.back,
    stopp: uke.stops ?? null,
    selskap: uke.airline ?? "",
    minutter: uke.durationMin ?? null,
    dep: uke.dep ?? null, arr: uke.arr ?? null, arrDay: uke.arrDay ?? 0,
    sjekket: uke.checked ?? isoDato(new Date()),
    mndBrukt: mnd,
    ca: false,
    fersk: true,
    kalender: true,
    lagretPris: base.fly && base.fly.fra === uke.fra && !base.fly.ca && !base.fly.via && base.flyLengde === flyLengde ? base.fly.pris : null,
    ferskUrl: /^https:\/\//.test(uke.url ?? "") ? uke.url : null,
    ferskKilde: uke.source ?? null,
    nivaa: base.fly?.fra === uke.fra ? base.fly.nivaa : null,
    typisk: base.fly?.fra === uke.fra ? base.fly.typisk : null,
  };
  const p = regnEn(sted, mnd, s, data, helg, true, f);
  p.flyLengde = flyLengde;
  return p;
}

// ---------- Rundreiser (data/rundreiser.json) ----------
// Hotell for netter[0] i sted A og netter[1] i sted B (samme nivå- og månedslogikk som pakken),
// pluss transport mellom stedene. Flyprisen (inn til A, hjem fra B) hentes fra Worker /rundreise.

// Første lørdag fra og med den 8. i måneden, men aldri nærmere enn 7 dager fra i dag.
export function standardUt(mnd, idag = new Date()) {
  const { aar, mnd: m } = delMnd(mnd);
  const d = new Date(aar, m - 1, 8);
  while (d.getDay() !== 6) d.setDate(d.getDate() + 1);
  const grense = new Date(idag.getFullYear(), idag.getMonth(), idag.getDate() + 7);
  while (d < grense) d.setDate(d.getDate() + 7);
  return isoDato(d);
}

export function rundreiseAnslag(r, data, sok, ut) {
  const finn = (id) => data.steder.find((s) => s.id === id) ?? null;
  const A = finn(r.fra), B = finn(r.til);
  const [nA, nB] = (Array.isArray(r.netter) ? r.netter : [3, 3]).map((n) => Math.max(1, Number(n) || 1));
  const R = sok.reisende, K = sok.rom;
  const utB = leggTilDager(ut, nA);
  const hjem = leggTilDager(utB, nB);
  const hotell = (sted, start, n) => {
    if (!sted) return null;
    const h = hotellPris(data.hotell, sted, start.slice(0, 7), sok.hotell, nattVekt(start, n));
    return h ? { ...h, netter: n, belop: Math.round(h.pris * n * K) } : null;
  };
  const hA = hotell(A, ut, nA), hB = hotell(B, utB, nB);
  const tp = r.transport?.pris;
  const iNok = tp && Number(tp.fra) > 0 && (!tp.valuta || tp.valuta === "NOK");
  const perPerson = !tp?.per || /person|pers/i.test(tp.per);
  const transport = iNok ? Math.round(Number(tp.fra) * (perPerson ? R : 1)) : null;
  const nivaa = sok.nivaa === "low" ? "low" : "mid";
  const opphold = sok.opphold && A?.dailySpend?.[nivaa] != null && B?.dailySpend?.[nivaa] != null
    ? A.dailySpend[nivaa] * R * nA + B.dailySpend[nivaa] * R * (nB + 1)
    : null;
  const utenFly = (hA?.belop ?? 0) + (hB?.belop ?? 0) + (transport ?? 0) + (opphold ?? 0);
  return {
    A, B, ut, utB, hjem, netter: nA + nB, nA, nB, mnd: ut.slice(0, 7),
    hotellA: hA, hotellB: hB, transport, transportPerPerson: perPerson, opphold,
    utenFly, komplett: !!hA && !!hB && (transport != null || !tp),
    ca: !!(hA?.ca || hB?.ca),
  };
}

const flyOgBuss = (t) => t.pris + (t.bakke?.pris ?? 0);

function regnEn(sted, mnd, sok, data, helg, laan, ferskFly = null) {
  const egne = egneDatoer(sok);
  const L = LENGDER[sok.lengde] ?? LENGDER.helg;
  const H = helg ? HELG[helg] : null;
  let flyLengde = egne ? (egne.netter <= 4 ? "helg" : "uke") : H ? H.fly : sok.ukefly ?? L.fly;
  const R = sok.reisende, K = sok.rom;

  const fraListe = sok.fra.length ? sok.fra : Object.keys(FLYPLASSER);
  // Via Oslo (egne billetter) brukes når det er billigere enn vanlig tilbud fra samme flyplass, eller vanlig mangler.
  // Ikke med «Bare direktefly» (bytte i Oslo), egne datoer eller lånt helgepris (datoene må stemme eksakt).
  const medVia = !!sok.viaosl && !sok.direkte && !egneDatoer(sok);
  const finn = (lengde, via = medVia) => fraListe
    .map((f) => {
      const vanlig = flyTilbud(data.fly, f, sted, mnd, lengde, sok.direkte, !!sok.stopp2);
      const v = via ? viaTilbud(data.fly, f, sted, mnd, lengde, !!sok.stopp2) : null;
      const beste = v && (!vanlig || v.pris < vanlig.pris) ? { ...v, vanligPris: vanlig?.pris ?? null } : vanlig;
      return [beste, bussTilbud(f, beste, lengde)];
    })
    .flat()
    .filter(Boolean)
    .sort((a, b) => !!a.ca - !!b.ca || flyOgBuss(a) - flyOgBuss(b));
  // Buss eller tog til en annen flyplass, når flyet derfra er så mye billigere at det lønner seg
  const bussTilbud = (bosted, hjemmefra, lengde) => {
    // Med egne datoer er ikke flytidene kjent, så bussen kan ikke sjekkes
    if (sok.buss === false || egne) return null;
    // Uten sjekket pris hjemmefra er det ingenting å sammenligne med ennå
    if ((!hjemmefra || hjemmefra.ca) && !data.fly?.lastChecked?.[`${bosted}|${mnd}|${lengde}`]) return null;
    const andre = [...new Set((data.bakke?.links ?? []).filter((l) => l.fra === bosted && !fraListe.includes(l.til)).map((l) => l.til))];
    return andre.map((x) => {
      const t = flyTilbud(data.fly, x, sted, mnd, lengde, sok.direkte, !!sok.stopp2);
      if (!t || t.ca) return null;
      const b = finnBakke(data.bakke, [bosted], t, !!sok.ung, !lengde.startsWith("uke"));
      if (!b) return null;
      if (hjemmefra && !hjemmefra.ca && t.pris + b.pris + b.omvei >= hjemmefra.pris) return null;
      return { ...t, bakke: b, hjemmefra: hjemmefra && !hjemmefra.ca ? { pris: hjemmefra.pris, via: !!hjemmefra.via } : null };
    }).filter(Boolean).sort((a, b) => (flyOgBuss(a) + a.bakke.omvei) - (flyOgBuss(b) + b.bakke.omvei))[0] ?? null;
  };
  let tilbud = finn(flyLengde);
  let laant = false;
  // Tor–søn / fre–man er ikke hentet ennå for alle ruter: lån fre–søn-prisen, merket «ca.»
  if (!tilbud.length && laan && flyLengde !== "helg" && flyLengde.startsWith("helg")) {
    tilbud = finn("helg", false).filter((t) => !t.bakke); // lånte datoer flyttes, så busstidene gjelder ikke
    laant = tilbud.length > 0;
  }
  if (ferskFly) {
    // Fersk pris gjelder akkurat disse datoene: ingen lån, ingen «ca.»
    const b = finnBakke(data.bakke, fraListe, ferskFly, !!sok.ung, false, true);
    tilbud = [{ ...ferskFly, bakke: b }, ...tilbud.filter((t) => t.fra !== ferskFly.fra)];
    laant = false;
  }
  const fly = tilbud[0] ?? null;

  // Netter og datoer
  let netter = H ? H.netter : L.netter, ut = null, hjem = null, datoCa = false;
  if (egne) {
    netter = egne.netter; ut = egne.ut; hjem = egne.hjem; datoCa = !ferskFly;
  } else if (ferskFly?.ut && ferskFly?.hjem) {
    ut = ferskFly.ut; hjem = ferskFly.hjem;
    netter = dagerMellom(ut, hjem) || netter;
  } else if (fly?.ut) {
    ut = fly.ut;
    if (laant) {
      // Lånt pris: flytt datoene til riktig helg (tor–søn eller fre–man)
      if (helg === "tor-son") ut = leggTilDager(fly.ut, -1);
      hjem = leggTilDager(ut, netter);
      datoCa = true;
    } else if (sok.lengde === "helg" && fly.hjem) {
      netter = Math.min(4, Math.max(2, dagerMellom(fly.ut, fly.hjem)));
      hjem = fly.hjem;
    } else if (sok.lengde === "uke" && fly.hjem) {
      hjem = fly.hjem;
      netter = dagerMellom(fly.ut, fly.hjem) || 7;
    } else {
      hjem = leggTilDager(fly.ut, L.netter);
      datoCa = true;
    }
  }

  const vekt = nattVekt(ut, netter, helg, egne ? null : sok.lengde);
  const h = hotellPris(data.hotell, sted, mnd, sok.hotell, vekt);
  const nivaa = sok.nivaa === "low" ? "low" : "mid";
  const dag = sted.dailySpend?.[nivaa] ?? null;

  const delFly = fly ? fly.pris * R : null;
  const delBakke = fly?.bakke ? fly.bakke.pris * R : null;
  // Overnatting: Airbnb er én bolig for alle. Mangler byen Airbnb-tall, brukes hotellet.
  const hotellSum = h ? h.pris * netter * K : null;
  const ab = sok.bo === "airbnb" || sok.bo === "billigst" ? airbnbPris(data.airbnb, sted, R, sok.hotell) : null;
  const abSum = ab ? Math.round(ab.pris * netter) : null;
  const bo = ab && (sok.bo === "airbnb" || hotellSum == null || abSum < hotellSum) ? "airbnb" : "hotell";
  const delHotell = bo === "airbnb" ? abSum : hotellSum;
  const delOpphold = dag != null ? dag * R * (netter + 1) : null;
  const medOpphold = !!sok.opphold;
  // Innsjekket bagasje: ukjent pris legges ikke til som 0, men merkes.
  const bagasje = sok.bagasje && fly ? bagasjePris(fly, R, data.bagasje) : null;
  const delBagasje = bagasje?.kjent ? bagasje.belop : null;
  // Mangler hotellpris: vis det som finnes, og merk hotell som «mangler pris» (ikke 0 kr).
  const komplett = delFly != null && (!medOpphold || delOpphold != null);

  // Under 26 / student: rabatter med fast sats trekkes fra, resten er informasjon.
  let rabatt = null;
  if (sok.ung) {
    const idag = isoDato(new Date());
    const f = fly ? flyRabatter(fly, R, netter, data.rabatter, idag) : { trukket: [], info: [] };
    const o = hotellRabatter(sted, bo === "hotell" ? delHotell : null, data.rabatter, idag);
    const trukket = [...f.trukket, ...o.trukket];
    rabatt = { fly: f.trukket, flyInfo: f.info, hotell: o.trukket, hotellInfo: o.info, sum: trukket.reduce((s, r) => s + r.belop, 0) };
  }
  const sum = komplett ? delFly + (delBakke ?? 0) + (delBagasje ?? 0) + (delHotell ?? 0) + (medOpphold ? delOpphold : 0) - (rabatt?.sum ?? 0) : null;

  let status = null;
  if (!fly) {
    const lengder = laan && flyLengde !== "helg" && flyLengde.startsWith("helg") ? [flyLengde, "helg"] : [flyLengde];
    status = flyStatus(data, sted, fraListe, mnd, lengder, sok.direkte, !!sok.stopp2);
  }

  return {
    mnd,
    netter,
    ut, hjem,
    helg,
    medOpphold,
    fly, flyAlternativer: tilbud.slice(1),
    flyStatus: status, // null når flypris finnes
    maksStopp: sok.stopp2 ? 2 : 1,
    flyLengde: fly && laant ? "helg" : flyLengde, // nøkkel i fly.json/historikk.json
    rabatt,
    flyCa: !!fly && (fly.koffert != null || !fly.fersk && (fly.ca || fly.veske != null || laant || datoCa || !!fly.via || (!H && L.fly !== sok.lengde))),
    bagasje,
    hotell: h,
    bo, airbnb: ab, boSum: { hotell: hotellSum, airbnb: abSum },
    airbnbMangler: sok.bo === "airbnb" && !ab,
    opphold: { perDag: dag, nivaa, lav: sted.dailySpend?.low ?? null, vanlig: sted.dailySpend?.mid ?? null },
    deler: { fly: delFly, bakke: delBakke, bagasje: delBagasje, hotell: delHotell, opphold: delOpphold, rabatt: rabatt?.sum ?? 0 },
    total: sum,
    perPerson: sum != null ? sum / R : null,
    // Bare til å velge mellom dager og måneder: lang reisevei til en annen flyplass teller som en kostnad
    valgSum: sum != null ? sum + (fly?.bakke?.omvei ?? 0) * R : null,
    hotellMangler: delHotell == null,
    // via Oslo er «ca.» til tidene er sjekket (Worker /viaoslo)
    ca: !!fly && (fly.ca || fly.veske != null || fly.koffert != null || laant || bo === "airbnb" || !!h?.ca || (!!fly.bakke && (fly.bakke.tider !== "ok" || !!fly.bakke.lenke.pris?.fra)) || (!!fly.via && !fly.fersk)),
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
  // «Bare direkte»: skjul steder som bevisst mangler direktefly, men ikke de som ikke er sjekket ennå.
  if (data.fly && sok.direkte && !pakker.some((p) => p.fly || p.flyStatus === "hentes")) return null;

  pakker.sort((a, b) => (a.valgSum ?? Infinity) - (b.valgSum ?? Infinity) || b.sesong - a.sesong);
  const beste = pakker[0];
  if (sok.budsjett && beste.total != null && beste.total > sok.budsjett) return null;
  return { sted, pakke: beste, verdi: beste.total != null ? beste.total / SESONGVEKT[beste.sesong] : null };
}

export function sorter(treff, maate) {
  const inf = (x) => (x == null ? Infinity : x);
  const sol = (t) => t.pakke.klima?.sunHours ?? 0;
  const s = treff.slice();
  // Steder uten hotellpris har en kunstig lav total; de kommer etter steder med full pris.
  // Steder uten flypris kommer helt nederst.
  const mangler = (t) => (!t.pakke.fly ? 2 : t.pakke.hotellMangler ? 1 : 0);
  if (maate !== "vaer") {
    s.sort((a, b) => mangler(a) - mangler(b) || (maate === "verdi" ? inf(a.verdi) - inf(b.verdi) : inf(a.pakke.total) - inf(b.pakke.total)) || b.pakke.sesong - a.pakke.sesong);
    return s;
  }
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
