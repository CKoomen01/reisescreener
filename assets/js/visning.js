// HTML for forside, kort og detaljvisning.

import { esc, kr, tall, desimal, periode, ukedag, alder, mndLang, mndKort, delMnd, varighet, tidspunkt } from "./format.js";
import { flyplassInfo, FLYPLASSER, LENGDER, AARSTIDER, HOTELLNIVAA, egneDatoer } from "./pakke.js";
import { aarsgraf } from "./graf.js";
import { kalenderBlokk, kalenderValgtLinje, prisutvikling, rundreiseBlokk } from "./tillegg.js";

const TYPENAVN = { storby: "Storby", strand: "Strand", natur: "Natur", ski: "Ski", kultur: "Kultur" };
const SESONGORD = ["Frarådes", "Greit", "Bra", "Best"];

const hjerte = (paa) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.6a4.3 4.3 0 0 1 7.5 2.7c0 5.6-7.5 10.2-7.5 10.2Z"/></svg><span class="sr">${paa ? "Fjern fra lagret" : "Lagre"}</span>`;
const pil = `<svg class="pil" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg>`;

const bilde = (sted, i = 0) => sted.images?.[i] ?? null;

export function kreditering(b) {
  if (!b) return "";
  const navn = String(b.credit ?? "").replace(/^\s*(foto|photo)\s*:\s*/i, "").trim() || "ukjent fotograf";
  const lisens = String(b.license ?? "").trim();
  const lenke = b.source ? `<a href="${esc(b.source)}" target="_blank" rel="noopener">${esc(navn)}</a>` : esc(navn);
  return `Foto: ${lenke}${lisens ? ` · ${esc(lisens)}` : ""}`;
}

const FLYSTATUS = {
  "ingen-rute": "Ingen flyrute funnet (maks 1 stopp)",
  "ikke-direkte": "Ingen direktefly funnet",
  "bare-2-stopp": "Bare fly med 2 stopp",
  hentes: "Flypris hentes snart",
};
const FLYSTATUS_FORKLARING = {
  "ingen-rute": "Søket fant ingen tur–retur med høyst 1 stopp fra valgte flyplasser for denne måneden og turlengden.",
  "ikke-direkte": "Det finnes fly med stopp. Slå av «Bare direktefly» under «Mer» for å se dem.",
  "bare-2-stopp": "Det finnes bare fly med 2 stopp denne måneden. Slå på «Tillat 2 stopp» under «Mer» for å se dem.",
  hentes: "Ruten er ikke sjekket ennå for valgt måned og turlengde.",
};
const flyStatusTekst = (p) => {
  if (p.flyStatus === "ingen-rute" && p.maksStopp === 2) return "Ingen flyrute funnet (maks 2 stopp)";
  return FLYSTATUS[p.flyStatus] ?? FLYSTATUS.hentes;
};
const flyStatusForklaring = (p) => {
  if (p.flyStatus === "ingen-rute" && p.maksStopp === 2) return "Søket fant ingen tur–retur med høyst 2 stopp fra valgte flyplasser for denne måneden og turlengden.";
  return FLYSTATUS_FORKLARING[p.flyStatus] ?? FLYSTATUS_FORKLARING.hentes;
};

function belop(p) {
  if (p.total == null) return p.fly
    ? `<span class="belop mangler">Pris kommer</span>`
    : `<span class="belop mangler status">${flyStatusTekst(p)}</span>`;
  return `<span class="belop">${p.ca ? `<small>ca.</small>` : ""}${tall(p.total)}<span class="valuta">kr</span></span>${p.hotellMangler ? `<span class="uten-hotell">uten hotell</span>` : ""}${p.bagasje && !p.bagasje.kjent ? `<span class="uten-hotell">bagasjepris ukjent</span>` : ""}${p.deler.rabatt > 0 ? `<span class="merke merke-rabatt">Ungdomsrabatt −${tall(p.deler.rabatt)}</span>` : ""}`;
}

const sumBelop = (liste) => (liste ?? []).reduce((s, r) => s + r.belop, 0);

function naarTekst(p, sok) {
  const deler = [];
  const b = p.fly?.bakke;
  if (b) deler.push(`${b.lenke.type === "tog" ? "Tog" : "Buss"} fra ${FLYPLASSER[b.bosted] ?? b.bosted}, fly fra ${FLYPLASSER[p.fly.fra] ?? p.fly.fra}`);
  else if (p.fly) deler.push(`Fra ${FLYPLASSER[p.fly.fra] ?? p.fly.fra}${p.fly.via ? " via Oslo" : ""}`);
  if (p.ut) deler.push(`${ukedag(p.ut)} ${periode(p.ut, p.hjem)}`);
  else deler.push(mndLang(delMnd(p.mnd).mnd));
  deler.push(`${p.netter} netter`);
  return deler.join(" · ");
}

function fordeling(p) {
  // Med ungdomsrabatt vises fly og hotell etter rabatt, så delene summerer til totalen.
  // Innsjekket bagasje og buss til flyplassen regnes inn i fly-delen.
  const fly = p.deler.fly + (p.deler.bakke ?? 0) + (p.deler.bagasje ?? 0) - sumBelop(p.rabatt?.fly);
  const flyNavn = ["Fly", p.deler.bakke ? (p.fly.bakke.lenke.type === "tog" ? "tog" : "buss") : "", p.deler.bagasje ? "bag." : ""].filter(Boolean).join(" + ");
  const hotell = p.deler.hotell == null ? null : p.deler.hotell - sumBelop(p.rabatt?.hotell);
  const opphold = p.deler.opphold;
  if (p.total == null) return "";
  const pst = (x) => (((x ?? 0) / p.total) * 100).toFixed(1);
  const med = p.medOpphold;
  return `<div class="fordeling">
    <div class="fordeling-strek" aria-hidden="true"><i class="d-fly" style="width:${pst(fly)}%"></i><i class="d-hotell" style="width:${pst(hotell)}%"></i>${med ? `<i class="d-opphold" style="width:${pst(opphold)}%"></i>` : ""}</div>
    <dl><div><dt>${flyNavn}</dt><dd>${tall(fly)}</dd></div><div><dt>${p.bo === "airbnb" ? "Airbnb" : "Hotell"}</dt><dd>${hotell == null ? "mangler pris" : tall(hotell)}</dd></div>${med ? `<div><dt>Opphold</dt><dd>${tall(opphold)}</dd></div>` : ""}</dl>
  </div>`;
}

function vaerKort(p) {
  const k = p.klima;
  if (!k) return "";
  const deler = [`${Math.round(k.tmax)}°`];
  if (k.sunHours != null) deler.push(`${desimal(k.sunHours, 0)} t sol`);
  if (k.sea != null) deler.push(`sjø ${Math.round(k.sea)}°`);
  return deler.join(" · ");
}

// ---------- Forside ----------

export function forside(treff, sok, data) {
  const t = treff[0];
  if (!t) return { bilde: null, html: "", kred: "" };
  const s = t.sted, p = t.pakke, b = bilde(s);
  const L = egneDatoer(sok) ? `${egneDatoer(sok).netter} netter` : LENGDER[sok.lengde]?.navn;
  const naar = sok.naar.startsWith("mnd:") || sok.naar.startsWith("dato:") ? mndLang(delMnd(p.mnd).mnd) : AARSTIDER[sok.naar]?.navn.toLowerCase();
  const html = `
    <p class="overline">${esc(L)} · ${esc(naar)} · ${sok.reisende} ${sok.reisende === 1 ? "person" : "personer"}</p>
    <h1 class="forside-navn"><a href="#" data-aapne="${esc(s.id)}">${esc(s.name)}</a></h1>
    <p class="forside-linje">${esc(s.tagline ?? "")}</p>
    <p class="forside-pris">${p.total != null ? `${p.ca ? "ca. " : ""}${tall(p.total)} kr <span>totalt${p.deler.rabatt > 0 ? " med ungdomsrabatt" : ""} · ${esc(naarTekst(p))}</span>` : `<span>${p.fly ? "Pris kommer" : flyStatusTekst(p)}</span>`}</p>
    <a class="forside-knapp" href="#" data-aapne="${esc(s.id)}">Se pakken ${pil}</a>`;
  return { bilde: b, html, kred: b ? kreditering(b) : "" };
}

// ---------- Kort ----------

export function kort(t, nr, lagret) {
  const s = t.sted, p = t.pakke, b = bilde(s);
  const paa = lagret.has(s.id);
  return `<li class="kort" style="--i:${Math.min(nr, 12)}">
    <a class="kort-lenke" href="#" data-aapne="${esc(s.id)}">
      <figure class="kort-bilde">${b ? `<img src="${esc(b.thumb || b.url)}" alt="${esc(b.alt || s.name)}" loading="lazy" decoding="async">` : ""}</figure>
      <div class="kort-tekst">
        <p class="kort-meta"><span class="nr">${String(nr).padStart(2, "0")}</span><span>${esc(s.country)}</span><span class="vaer">${vaerKort(p)}</span></p>
        <h3 class="kort-navn">${esc(s.name)}</h3>
        <p class="kort-linje">${esc(s.tagline ?? "")}</p>
        <p class="kort-pris">${belop(p)}</p>
        ${fordeling(p)}
        <p class="kort-naar">${esc(naarTekst(p))}${p.fly?.via ? ` <span class="merke merke-via">egne billetter</span>` : ""}${p.airbnbMangler ? ` <span class="merke merke-stopp">hotell, uten Airbnb-tall</span>` : ""}${p.fly?.stopp >= 2 && !p.fly?.via ? ` <span class="merke merke-stopp">2 stopp</span>` : ""}${p.sesong === 3 ? ` <span class="merke">Beste sesong</span>` : ""}</p>
      </div>
    </a>
    <button type="button" class="hjerte${paa ? " paa" : ""}" data-lagre="${esc(s.id)}" aria-pressed="${paa}">${hjerte(paa)}</button>
  </li>`;
}

// ---------- Detalj ----------

// Fersk pris fra Worker: fersk = {status: "henter"|"ok"|"feil"|"ingen"} (null = ingen Worker)
function ferskLinje(p, sok, fersk) {
  const f = p.fly;
  const lagretOrd = sok.veske ? "anslått pris" : "lagret pris";
  if (f?.kalender) {
    const lagret = f.lagretPris != null
      ? ` · ${f.pris === f.lagretPris ? `samme som ${lagretOrd}` : `${f.pris > f.lagretPris ? "+" : "−"}${kr(Math.abs(f.pris - f.lagretPris) * sok.reisende)} mot ${lagretOrd} for måneden`}`
      : "";
    const lenke = f.ferskUrl ? ` · <a href="${esc(f.ferskUrl)}" target="_blank" rel="noopener">se på ${esc(f.ferskKilde || "kilden")}</a>` : "";
    return `<p class="fersk fersk-ok"><strong>Fra priskalenderen: ${kr(f.pris)} per person</strong>${lagret}${lenke}</p>`;
  }
  if (f?.fersk) {
    const diff = (f.pris - f.lagretPris) * sok.reisende;
    const forskjell = diff === 0 ? `samme som ${lagretOrd}` : `${diff > 0 ? "+" : "−"}${kr(Math.abs(diff))} mot ${lagretOrd} (${kr(f.lagretPris)} per person)`;
    const lenke = f.ferskUrl ? ` · <a href="${esc(f.ferskUrl)}" target="_blank" rel="noopener">se på ${esc(f.ferskKilde || "kilden")}</a>` : "";
    return `<p class="fersk fersk-ok"><strong>Fersk pris nå: ${kr(f.pris)} per person</strong> (oppdatert nå) · ${forskjell}${lenke}</p>`;
  }
  if (!fersk) return "";
  if (fersk.status === "henter") return `<p class="fersk">Henter fersk pris …</p>`;
  if (fersk.status === "feil") return `<p class="fersk">Fikk ikke hentet fersk pris nå. Viser ${lagretOrd}.</p>`;
  if (fersk.status === "ingen") return `<p class="fersk">Fant ingen fersk pris for disse datoene. Viser ${lagretOrd}.</p>`;
  return "";
}

// ---------- Via Oslo på egne billetter ----------

const VIA_ADVARSEL = `<p class="via-advarsel"><strong>To separate billetter.</strong> Mister dere flyet videre fra Oslo, dekker ikke flyselskapet ny billett. Sett av minst 2–3 timer, og helst samme bagasjeregler.</p>`;
const klokke = (t) => (typeof t === "string" && t.length >= 16 ? t.slice(11, 16).replace(":", ".") : "");

function viaBen(l) {
  const dato = typeof l.departure === "string" ? l.departure.slice(0, 10) : null;
  const info = [l.airline, l.stops ? `${l.stops} stopp` : "direkte"].filter(Boolean).join(", ");
  const nesteDag = l.arrival && dato && l.arrival.slice(0, 10) !== dato ? " (+1)" : "";
  return `<li><span class="via-rute">${esc(l.from)}–${esc(l.to)}</span><span class="via-tid">${dato ? `${ukedag(dato)} ${periode(dato)} ` : ""}kl. ${klokke(l.departure)}–${klokke(l.arrival)}${nesteDag}</span><span class="via-info">${esc(info)}</span></li>`;
}

// via: status for tidssjekken {status: "henter"|"feil"} (ok gir fly.via.legs)
function viaLinje(p, sted, sok, via) {
  const f = p.fly, v = f.via, R = sok.reisende;
  const til = f.til ?? sted.airports?.[0] ?? "";
  const overskrift = `Via Oslo: ${esc(f.fra)}–OSL (${esc(v.innland.selskap || "?")}) + OSL–${esc(til)} (${esc(v.utland.selskap || "?")})`;
  const deler = `${esc(f.fra)}–OSL tur–retur ${kr(v.innland.pris)} + OSL–${esc(til)} tur–retur ${kr(v.utland.pris)} per person`;
  let sjekk;
  if (v.legs) {
    const [a, b, c, d] = v.legs;
    const lenker = [...new Set(v.legs.map((l) => l.url).filter((u) => /^https:\/\//.test(u ?? "")))];
    const navn = [`${f.fra}–OSL`, `OSL–${til} tur–retur`, `OSL–${f.fra}`];
    sjekk = `<p class="fersk fersk-ok"><strong>Tidene er sjekket nå: ${kr(f.pris)} per person</strong>${f.lagretPris ? ` · ${f.pris === f.lagretPris ? "samme som anslaget" : `${f.pris > f.lagretPris ? "+" : "−"}${kr(Math.abs(f.pris - f.lagretPris) * R)} mot anslaget`}` : ""}</p>
      <ol class="via-ben">
        ${viaBen(a)}
        <li class="via-bytte">${v.bufferUt ? `${varighet(v.bufferUt)} i Oslo` : "bytte i Oslo"}</li>
        ${viaBen(b)}
        ${viaBen(c)}
        <li class="via-bytte">${v.bufferHjem ? `${varighet(v.bufferHjem)} i Oslo` : "bytte i Oslo"}</li>
        ${viaBen(d)}
      </ol>
      ${lenker.length ? `<p class="post-regn">Billetter: ${lenker.slice(0, 3).map((u, i) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(navn[i] ?? "billett")}</a>`).join(" · ")}${f.ferskKilde ? ` (${esc(f.ferskKilde)})` : ""}</p>` : ""}`;
  } else if (via?.status === "henter") {
    sjekk = `<p class="fersk">Sjekker flytider og overgang i Oslo …</p>`;
  } else if (via?.status === "feil") {
    sjekk = `<p class="fersk">Fikk ikke sjekket tidene nå. Prisen er et anslag fra lagrede priser.</p>`;
  } else {
    sjekk = `<p class="fersk">Prisen er et anslag til tidene er sjekket.</p>`;
  }
  const vanlig = f.vanligPris != null ? ` · vanlig billett fra ${esc(FLYPLASSER[f.fra] ?? f.fra)}: ${kr(f.vanligPris)} per person` : ` · ingen vanlig billett funnet fra ${esc(FLYPLASSER[f.fra] ?? f.fra)}`;
  const alt = andreAvreiser(p, R);
  return `<div class="post post-via">
    <div class="post-hode"><h4>Fly <span>${esc(f.fra)} – OSL – ${esc(til)}</span> <span class="merke merke-via">egne billetter</span></h4><span class="post-sum">${p.flyCa ? "ca. " : ""}${tall(p.deler.fly)}</span></div>
    <p class="post-info">${p.ut ? `${ukedag(p.ut)} ${periode(p.ut, p.hjem)} · ` : ""}${overskrift}</p>
    <p class="post-regn">${R} × ${kr(f.pris)} · ${deler}${f.fersk ? "" : ` · <span class="alder">${alder(f.sjekket)}</span>`}${f.fersk ? "" : vanlig}</p>
    ${flyplassLinje(f, sted)}
    ${sjekk}
    ${sok.veske ? `<p class="post-regn">${f.veske == null ? "Prisen er med bare liten veske under setet." : "Anslått pris med bare liten veske under setet."}</p>` : ""}
    ${VIA_ADVARSEL}
    ${alt}
  </div>`;
}

// Merknad når via Oslo ikke gikk (ingen kombinasjon med nok tid) og pakken bruker vanlig tilbud
function viaIngen(via, sok) {
  if (via?.status === "dyrere") {
    return `<p class="via-ingen">Via Oslo med sjekkede tider ble ${kr(via.viaPris)} per person, dyrere enn vanlig billett fra ${esc(FLYPLASSER[via.fra] ?? via.fra)} (${kr(via.vanligPris)} i lagret pris). Viser vanlig billett i stedet.</p>`;
  }
  if (via?.status !== "ingen") return "";
  const grunn = via.grunn === "tid"
    ? "ingen kombinasjon med minst 2 t 30 min i Oslo begge veier"
    : via.grunn === "utland" ? "flyet fra Oslo finnes ikke lenger for de datoene"
    : via.grunn === "innland" ? `ingen direktefly ${esc(via.fra)}–Oslo de dagene`
    : "fant ingen kombinasjon";
  return `<p class="via-ingen">Via Oslo (ca. ${kr(via.viaPris)} per person) gikk ikke: ${grunn}. Viser vanlig billett i stedet.</p>`;
}

// ---------- Buss eller tog til en annen flyplass ----------

const klokkeslett = (t) => t.replace(":", ".");
const alternativNavn = (a) => `${FLYPLASSER[a.fra] ?? a.fra}${a.via ? " via Oslo" : ""}${a.bakke ? ` med ${a.bakke.lenke.type === "tog" ? "tog" : "buss"}` : ""}`;
const andreAvreiser = (p, R) => p.flyAlternativer.length
  ? `<p class="post-alt">Andre: ${p.flyAlternativer.map((a) => `${esc(alternativNavn(a))} ${tall((a.pris + (a.bakke?.pris ?? 0)) * R)}`).join(" · ")}</p>`
  : "";

function bakkeLinje(p, sok) {
  const f = p.fly, b = f?.bakke;
  if (!b) return "";
  const l = b.lenke, R = sok.reisende;
  const type = l.type === "tog" ? "Tog" : l.type === "blandet" ? "Buss og tog" : "Buss";
  const hjemme = FLYPLASSER[b.bosted] ?? b.bosted;
  const ben = (a, fra, til) => `<li><span class="via-rute">${a === b.utreise ? "Ut" : "Hjem"}</span><span class="via-tid">${ukedag(a.dato)} ${periode(a.dato)} kl. ${klokkeslett(a.ga)}–${klokkeslett(a.an)}${a.neste ? " (+1)" : ""}</span><span class="via-info">${esc(fra)} – ${esc(til)}${a.selskap ? `, ${esc(a.selskap)}` : ""}</span></li>`;
  let tider;
  if (b.tider === "ok") {
    tider = `<ol class="via-ben">${ben(b.utreise, l.fraSted, l.tilSted)}<li class="via-bytte">flyet går kl. ${klokkeslett(f.dep)}</li><li class="via-bytte">flyet hjem lander kl. ${klokkeslett(f.arr)}${f.arrDay ? " dagen etter" : ""}</li>${ben(b.hjemreise, l.tilSted, l.fraSted)}</ol>
    <p class="post-regn">Minst 2 timer på flyplassen før avgang og 45 min etter landing. Rutetidene er fra en vanlig uke, og på helligdager går det færre avganger, så sjekk dem for datoen deres.</p>`;
  } else if (b.tider === "nei") {
    tider = `<p class="via-advarsel"><strong>Tidene går ikke opp ${b.mangler === "ut" ? "på utreisen" : "på hjemreisen"}.</strong> Flyet går kl. ${klokkeslett(f.dep)} og lander hjemme kl. ${klokkeslett(f.arr)}. Dere må trolig overnatte ved flyplassen, og det er ikke med i prisen.</p>`;
  } else {
    tider = `<p class="post-regn">Rundt ${varighet(l.min)} hver vei. Flytidene er ikke sjekket mot rutetidene ennå.</p>`;
  }
  const spart = f.hjemmefra ? (f.hjemmefra.pris - f.pris - b.pris) * R : null;
  const sammenlign = f.hjemmefra
    ? `<p class="post-regn"><strong>${spart > 0 ? `Sparer ${l.pris.fra ? "rundt " : ""}${kr(spart)}` : `Koster ${kr(-spart)} mer`}</strong> mot fly fra ${esc(hjemme)}${f.hjemmefra.via ? " via Oslo" : ""} (${kr(f.hjemmefra.pris)} per person)${b.minutter ? `, for ${varighet(Math.round(b.minutter / 30) * 30)} reisevei til sammen` : ""}.</p>`
    : `<p class="post-regn">Fant ingen vanlig billett fra ${esc(hjemme)} for denne måneden og turlengden.</p>`;
  const lenke = /^https:\/\//.test(l.url ?? "") ? ` · <a href="${esc(l.url)}" target="_blank" rel="noopener">rutetider og billetter</a>` : "";
  const kilde = /^https:\/\//.test(l.pris?.kilde ?? "") ? ` · <a href="${esc(l.pris.kilde)}" target="_blank" rel="noopener">priskilde</a>` : "";
  return `<div class="post post-bakke">
    <div class="post-hode"><h4>${type} <span>${esc(hjemme)} – ${esc(l.tilSted)}</span></h4><span class="post-sum">${l.pris.fra ? "fra " : ""}${tall(p.deler.bakke)}</span></div>
    <p class="post-info">${esc(l.navn)}${l.bytter ? ` · ${l.bytter} ${l.bytter === 1 ? "bytte" : "bytter"}` : ""}</p>
    <p class="post-regn">${R} × 2 × ${l.pris.fra ? "fra " : ""}${kr(b.enVei)}${b.student ? " (student/ungdom)" : ""}${lenke}${kilde}</p>
    ${l.pris.notat ? `<p class="post-regn">${esc(l.pris.notat)}</p>` : ""}
    ${sammenlign}
    ${tider}
  </div>`;
}

function bussIngen(b, sok) {
  if (!b) return "";
  return `<p class="via-ingen">Buss til ${esc(FLYPLASSER[b.fra] ?? b.fra)} ville gitt ${kr(b.pris * sok.reisende)} for flyet og bussen, men de ferske flytidene passer ikke med bussen. Viser det nest beste i stedet.</p>`;
}

// Hvilken flyplass prisen gjelder når stedet har flere, og reisevei til Torp
function flyplassLinje(f, sted) {
  const i = flyplassInfo(sted, f.til);
  const deler = [
    i ? `Lander på ${esc(i.name)} (${esc(f.til)}), ca. ${i.km} km fra ${esc(sted.name)} i luftlinje.` : "",
    f.fra === "TRF" ? "Fra Torp ved Sandefjord, rundt 110 km sør for Oslo. Reisen dit er ikke med i totalen." : "",
  ].filter(Boolean);
  return deler.length ? `<p class="post-regn">${deler.join(" ")}</p>` : "";
}

// Lenke til flyselskapets eget søk, og hvor mye Kiwi avvek i stikkprøven (data/flysjekk.json)
function selskapLinje(p, sted, sok, flysjekk) {
  const f = p.fly;
  const med = f.koffert != null ? `Ca. ${kr(f.koffert)} av prisen er kabinkoffert tur–retur, regnet med flyselskapets eget gebyr (midt i spennet de oppgir). Kjøp billett og koffert hos selskapet; hos Kiwi er kofferten ofte dyrere.`
    : !sok.veske ? "Kabinkoffert er med i prisen."
    : f.veske == null ? "Prisen er med bare liten veske under setet."
    : f.veske > 0 ? `Anslått pris med bare liten veske: ${kr(f.veske)} under prisen med kabinkoffert.`
    : "Vi har ikke noe sikkert anslag uten kabinkoffert for denne billetten. Prisen er med kabinkoffert og kan bli lavere.";
  const s = flysjekk?.selskaper.find((x) => x.matcher.includes(f.selskap));
  if (!s) return `<p class="post-regn">${med}</p>`;
  const ung = sok.ung ? s.ung : null; // egen ungdomspris hos selskapet
  let avvik = `Vi fikk ikke sammenlignet Kiwi med ${esc(s.selskap)} sine egne priser.`;
  const liten = sok.veske || f.koffert != null || s.grunnlag === "liten veske";
  const maalt = s.turer.map((t) => (liten ? t.avvikVeske : t.avvik)).filter((x) => x != null);
  if (maalt.length) {
    const a = maalt, lav = Math.min(...a), hoy = Math.max(...a);
    const d = delMnd(s.sjekket.slice(0, 7));
    const hvor = lav === hoy ? `${Math.abs(hoy)} % ${hoy < 0 ? "under" : "over"}` : hoy < 0 ? `${-hoy}–${-lav} % under` : lav < 0 ? `mellom ${-lav} % under og ${hoy} % over` : `${lav}–${hoy} % over`;
    avvik = `Kiwi lå ${hvor} ${esc(s.selskap)} sin egen pris${liten ? " uten kabinkoffert" : ""} på ${a.length} ${a.length === 1 ? "tur" : "turer"} vi sjekket ${Number(s.sjekket.slice(8))}. ${mndLang(d.mnd)} ${d.aar}.`;
  }
  const til = f.til ?? sted.airports?.[0];
  let lenke = "";
  if (p.ut && p.hjem && f.fra && til) {
    const verdi = {
      FRA: f.fra, TIL: til, fra: f.fra.toLowerCase(), til: til.toLowerCase(), n: sok.reisende, adt: Array(sok.reisende).fill("adt").join("_"), yth: Array(sok.reisende).fill("yth").join("_"),
      ut: p.ut, utMnd: p.ut.slice(0, 7).replace("-", ""), utDag: p.ut.slice(8), utKompakt: p.ut.replaceAll("-", ""),
      hjem: p.hjem, hjemMnd: p.hjem.slice(0, 7).replace("-", ""), hjemDag: p.hjem.slice(8), hjemKompakt: p.hjem.replaceAll("-", ""),
    };
    const url = (ung?.lenke ?? s.lenke).replace(/\{(\w+)\}/g, (_, k) => encodeURIComponent(verdi[k] ?? ""));
    lenke = ` <a href="${esc(url)}" target="_blank" rel="noopener">Sjekk ${ung?.lenke ? "ungdomsprisen" : "prisen"} hos ${esc(s.selskap)}</a>`;
  }
  return `<p class="post-regn post-selskap">${med} ${avvik}${ung ? ` ${esc(ung.tekst)}` : ""}${lenke}</p>`;
}

function flyLinje(p, sted, sok, fersk, via = null, flysjekk = null) {
  const f = p.fly;
  if (f?.via) return viaLinje(p, sted, sok, via);
  if (!f) return `<div class="post"><div class="post-hode"><h4>Fly</h4><span class="post-sum">–</span></div><p class="post-info">${flyStatusTekst(p)}.</p><p class="post-regn">${flyStatusForklaring(p)}</p></div>`;
  const stopp = f.stopp === 0 ? "direkte" : f.stopp == null ? "" : `${f.stopp} stopp`;
  const info = [f.selskap, stopp, varighet(f.minutter)].filter(Boolean).join(" · ");
  const alt = andreAvreiser(p, sok.reisende);
  return `<div class="post">
    <div class="post-hode"><h4>Fly <span>${esc(f.fra)} – ${esc(f.til ?? sted.airports?.[0] ?? "")}</span></h4><span class="post-sum">${p.flyCa ? "ca. " : ""}${tall(p.deler.fly)}</span></div>
    <p class="post-info">${p.ut ? `${ukedag(p.ut)} ${periode(p.ut, p.hjem)}` : ""}${info ? ` · ${esc(info)}` : ""}</p>
    <p class="post-regn">${sok.reisende} × ${kr(f.pris)} · ${f.fersk ? `<span class="alder">fersk pris</span>` : `<span class="alder">${alder(f.sjekket)}</span>`}${f.ca ? ` · pris fra ${mndLang(delMnd(f.mndBrukt).mnd)}` : ""}</p>
    ${flyplassLinje(f, sted)}
    ${ferskLinje(p, sok, fersk)}
    ${selskapLinje(p, sted, sok, flysjekk)}
    ${alt}
  </div>`;
}

function bagasjeLinje(p, sok) {
  const b = p.bagasje;
  if (!b) return "";
  if (!b.kjent) return `<div class="post post-bagasje">
    <div class="post-hode"><h4>Innsjekket bagasje</h4><span class="post-sum mangler-pris">pris ukjent</span></div>
    <p class="post-regn">Bagasjepris ukjent for ${esc(b.selskaper.join(" + ") || "selskapet")}. Ikke med i totalen.</p>
  </div>`;
  const hvem = b.kombinert
    ? ` · ${b.alleKjent ? "høyeste av selskapene" : "eneste kjente av selskapene"}: ${esc(b.selskap)}`
    : ` · ${esc(b.selskap)}`;
  const kilde = b.kilde ? ` · <a href="${esc(b.kilde)}" target="_blank" rel="noopener">kilde</a>` : "";
  return `<div class="post post-bagasje">
    <div class="post-hode"><h4>Innsjekket bagasje</h4><span class="post-sum">${tall(b.belop)}</span></div>
    <p class="post-regn">${b.brukte === "fra" ? "fra " : "typisk "}${kr(b.perVei)} × 2 veier × ${sok.reisende} pers.${b.via ? ` · egne billetter, betales hos begge: ${esc(b.via.innland.selskap)} ${kr(b.via.innland.perVei)} + ${esc(b.via.utland.selskap)} ${kr(b.via.utland.perVei)} per vei` : hvem}${kilde}</p>
    ${b.notat ? `<p class="post-regn">${esc(b.notat)}</p>` : ""}
  </div>`;
}

const hotellInfo = (x) => `${x.stars ? `${x.stars} stjerner · ` : ""}${desimal(x.rating, 1)}/5 på TripAdvisor${x.reviews ? ` · ${tall(x.reviews)} omtaler` : ""}`;

function hotellRad(x, mnd) {
  const annenMnd = x.prisMnd && x.prisMnd !== mnd ? ` (${mndKort(delMnd(x.prisMnd).mnd)})` : "";
  return `<li><a href="${esc(x.url)}" target="_blank" rel="noopener"><span class="h-navn">${esc(x.name)}</span><span class="h-info">${hotellInfo(x)}</span><span class="h-pris">${kr(x.pris)}/natt${annenMnd}</span></a></li>`;
}

// Lenke til Airbnb sitt søk med sted, datoer og gjester fylt ut
function airbnbLenke(p, sted, sok) {
  const q = new URLSearchParams({ adults: sok.reisende, currency: "NOK" });
  if (p.ut && p.hjem) { q.set("checkin", p.ut); q.set("checkout", p.hjem); }
  q.append("room_types[]", "Entire home/apt");
  const navn = sted.name.replace(/\s*\(.*?\)/g, "").trim();
  const hvor = navn === sted.country ? navn : `${navn}--${sted.country}`;
  return `https://www.airbnb.no/s/${encodeURIComponent(hvor)}/homes?${q}`;
}

function airbnbLinje(p, sted, sok) {
  const a = p.airbnb, d = a.dato ? delMnd(a.dato.slice(0, 7)) : null;
  const ord = { budsjett: "rimelig", middels: "middels", hoy: "dyrere" }[a.nivaa];
  const hotell = p.boSum.hotell != null ? `<p class="post-alt">Hotell i samme nivå: ${p.hotell.ca ? "ca. " : ""}${kr(p.boSum.hotell)}</p>` : "";
  return `<div class="post">
    <div class="post-hode"><h4>Airbnb <span>hel bolig, ${ord}</span></h4><span class="post-sum">ca. ${tall(p.deler.hotell)}</span></div>
    <p class="post-regn">ca. ${kr(a.pris)} per natt × ${p.netter} netter · typisk pris i ${esc(sted.name)} for ${tall(a.n)} boliger${d ? `, målt i ${mndLang(d.mnd)} ${d.aar}` : ""}</p>
    <p class="post-regn">Vanlig ${tall(a.lav)}–${kr(a.hoy)} per natt. ${AIRBNB_FORBEHOLD}</p>
    <p class="post-regn"><a href="${esc(airbnbLenke(p, sted, sok))}" target="_blank" rel="noopener">Se ledige boliger for datoene på Airbnb</a> · egne beregninger fra <a href="https://insideairbnb.com/get-the-data/" target="_blank" rel="noopener">Inside Airbnb</a> (<a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>)</p>
    ${hotell}
  </div>`;
}
const AIRBNB_FORBEHOLD = "Dette er byens prisnivå, ikke en ledig bolig for datoene deres. Høysesong og helligdager koster ofte mer. Gebyrer er normalt med, men sjekk totalen hos Airbnb.";

function hotellLinje(p, sted, sok) {
  if (p.bo === "airbnb") return airbnbLinje(p, sted, sok);
  const h = p.hotell;
  if (!h) return `<div class="post"><div class="post-hode"><h4>Hotell</h4><span class="post-sum mangler-pris">mangler pris</span></div><p class="post-info">Hotell mangler pris. Totalen er ${p.medOpphold ? "fly + opphold" : "bare fly"}.</p></div>`;
  const nivaaTekst = `${HOTELLNIVAA[h.nivaa]?.navn ?? ""}${h.annetNivaa ? " (nærmeste nivå i byen)" : ""}`;
  const valgt = h.hotell
    ? `<p class="h-etikett">Hotellet i prisen</p><ul class="hoteller hotell-valgt">${hotellRad(h.hotell, p.mnd)}</ul>`
    : "";
  const alt = h.alternativer?.length
    ? `<p class="h-etikett">${h.hotell ? "Alternativer i samme nivå" : "Eksempler i nivået"}</p><ul class="hoteller">${h.alternativer.map((x) => hotellRad(x, p.mnd)).join("")}</ul>`
    : "";
  const regn = h.hotell
    ? `${kr(h.pris)} per natt × ${p.netter} netter × ${sok.rom} rom · billigste med minst 4 stjerner og vurdering 4,0+ i nivået, ${mndLang(delMnd(p.mnd).mnd)}`
    : `ca. ${kr(h.pris)} per natt × ${p.netter} netter × ${sok.rom} rom · typisk pris i nivået${h.mndBrukt && h.mndBrukt !== p.mnd ? `, ${mndLang(delMnd(h.mndBrukt).mnd)}` : ""} (ingen hotellpris for denne måneden ennå)`;
  return `<div class="post">
    <div class="post-hode"><h4>Hotell <span>${esc(nivaaTekst)}</span></h4><span class="post-sum">${h.ca ? "ca. " : ""}${tall(p.deler.hotell)}</span></div>
    <p class="post-regn">${regn}</p>
    ${nattSammensetning(h)}
    ${p.airbnbMangler ? `<p class="via-ingen">Vi har ingen Airbnb-tall for ${esc(sted.name)}, så totalen bruker hotell. <a href="${esc(airbnbLenke(p, sted, sok))}" target="_blank" rel="noopener">Se Airbnb for datoene</a></p>` : ""}
    ${valgt}
    ${alt}
    ${p.airbnb ? `<p class="post-alt">Airbnb, typisk pris: ca. ${kr(p.boSum.airbnb)}</p>` : ""}
  </div>`;
}

// Hvordan nattprisen er satt sammen av helge- og hverdagspris.
function nattSammensetning(h) {
  const n = h.natt, v = n?.vekt;
  if (!n || !v) return "";
  const natt = (x) => `${x} ${x === 1 ? "natt" : "netter"}`;
  if (!v.hverdag) return `<p class="post-regn natt-regn">Nattpris: helgepris (fre–lør)</p>`;
  if (!v.helg) return `<p class="post-regn natt-regn">Nattpris: ${n.harHverdag ? "hverdagspris" : "helgepris (hverdagspris mangler)"}</p>`;
  if (!n.harHverdag) return `<p class="post-regn natt-regn">Nattpris: helgepris for alle netter (hverdagspris mangler)</p>`;
  return `<p class="post-regn natt-regn">Nattpris: ${natt(v.helg)} helg à ${kr(n.helg)} + ${natt(v.hverdag)} hverdag à ${kr(n.hverdag)}, snitt ${kr(n.pris)}</p>`;
}

function oppholdLinje(p, sok) {
  const o = p.opphold;
  if (o.perDag == null) return "";
  if (!p.medOpphold) return `<div class="post post-av">
    <div class="post-hode"><h4>Opphold</h4><span class="post-sum">ikke med</span></div>
    <p class="post-regn">Mat, lokaltransport og inngang er ikke regnet med. Anslag: ${kr(o.perDag)} × ${sok.reisende} pers. × ${p.netter + 1} dager = ${kr(p.deler.opphold)}. <button type="button" class="lenkeknapp" data-medopphold="1">Ta med i totalen</button></p>
  </div>`;
  return `<div class="post">
    <div class="post-hode"><h4>Opphold</h4><span class="post-sum">${tall(p.deler.opphold)}</span></div>
    <div class="nivaa" role="radiogroup" aria-label="Nivå">
      <button type="button" data-nivaa="low" aria-pressed="${o.nivaa === "low"}">Nøktern ${o.lav != null ? kr(o.lav) : ""}</button>
      <button type="button" data-nivaa="mid" aria-pressed="${o.nivaa === "mid"}">Vanlig ${o.vanlig != null ? kr(o.vanlig) : ""}</button>
    </div>
    <p class="post-regn">${kr(o.perDag)} × ${sok.reisende} pers. × ${p.netter + 1} dager · mat, lokaltransport og inngang</p>
  </div>`;
}

// ---------- Under 26 / student ----------

const kildeLenke = (r) => `<a href="${esc(r.kilde)}" target="_blank" rel="noopener">${esc(r.lenketekst || "kilde")}</a>`;

function prisord(r) {
  const g = r.gjelder ?? "";
  if (/^student/.test(g)) return "studentpriser";
  if (/student/.test(g)) return "ungdoms- og studentpriser";
  return "ungdomspriser";
}

function rabattInfo(r, fly) {
  const navn = `${esc(r.selskap)} (${esc(r.program)}, ${esc(r.gjelder)})`;
  let tekst;
  if (r.type === "egen pris") tekst = `${esc(r.selskap)} har egne ${prisord(r)} for ${esc(r.gjelder)} (${esc(r.program)}) – sjekk på ${kildeLenke(r)}.`;
  else if (r.delvis) tekst = `${navn}: ${r.type === "prosent" ? `${r.verdi} %` : kr(r.verdi)} gjelder bare strekningene ${esc(r.selskap)} flyr på denne reisen (${esc(fly?.selskap ?? "")}) – ikke trukket fra. ${kildeLenke(r)}`;
  else if (r.grunnlag === "uten skatter") tekst = `${navn}: ${r.verdi} % av billettprisen uten skatter – ikke trukket fra, fordi skatteandelen er ukjent. ${kildeLenke(r)}`;
  else tekst = `${navn}: ${r.type === "prosent" ? `${r.verdi} %` : kr(r.verdi)} – ikke trukket fra. ${kildeLenke(r)}`;
  if (r.forKort) tekst += ` Krever minst ${r.minNetter} netter.`;
  return `<li title="${esc(r.vilkaar ?? "")}">${tekst}</li>`;
}

function rabattBlokk(p, sok) {
  const r = p.rabatt;
  if (!r) return "";
  const trukket = [...r.fly, ...r.hotell].map((x) => {
    const grunn = x.type === "prosent"
      ? `${x.verdi} % av ${r.fly.includes(x) ? `flyprisen ${kr(p.deler.fly)}` : `hotellprisen ${kr(p.deler.hotell)}`}`
      : `${kr(x.verdi)} × ${sok.reisende} pers.`;
    return `<div class="post post-rabatt">
      <div class="post-hode"><h4>Ungdomsrabatt <span>${esc(x.selskap)}</span></h4><span class="post-sum">−${tall(x.belop)}</span></div>
      <p class="post-regn">${grunn} · ${esc(x.program)}, ${esc(x.gjelder)} · ${kildeLenke(x)}</p>
      <p class="post-regn">${esc(x.vilkaar ?? "")}</p>
    </div>`;
  }).join("");
  const overnatting = (x) => `<li title="${esc(x.vilkaar ?? "")}">${esc(x.selskap)} gir ${x.type === "prosent" ? `${x.verdi} %` : esc(x.type)} til ${esc(x.gjelder)}. Gjelder deres egne priser, ikke hotellprisen her – ikke trukket fra. ${kildeLenke(x)}</li>`;
  const info = [...r.flyInfo.map((x) => rabattInfo(x, p.fly)), ...r.hotellInfo.map(overnatting)];
  const ingen = !trukket && !info.length
    ? `<p class="post-regn">${p.fly ? `Fant ingen ungdoms- eller studentrabatt for ${esc(p.fly.selskap)}.` : "Ingen flypris å regne rabatt på ennå."}</p>`
    : "";
  return `${trukket}${info.length || ingen ? `<div class="post post-ung">
    <div class="post-hode"><h4>Under 26 / student</h4><span class="post-sum">${trukket ? "" : "ikke trukket fra"}</span></div>
    ${info.length ? `<ul class="rabatt-info">${info.join("")}</ul>` : ""}${ingen}
  </div>` : ""}`;
}

function klimaBlokk(p) {
  const k = p.klima;
  if (!k) return "";
  const m = mndLang(delMnd(p.mnd).mnd);
  const tall4 = [
    [`${Math.round(k.tmax)}°`, `dag · natt ${Math.round(k.tmin)}°`],
    k.sunHours != null ? [`${desimal(k.sunHours, 0)} t`, "sol per dag"] : null,
    k.rainDays != null ? [`${Math.round(k.rainDays)}`, "dager med regn"] : null,
    k.sea != null ? [`${Math.round(k.sea)}°`, "i sjøen"] : null,
  ].filter(Boolean);
  return `<section class="klima">
    <h3 class="seksjon-tittel">Vær i ${m} <span>${SESONGORD[p.sesong] ?? ""} sesong</span></h3>
    <dl class="klima-tall">${tall4.map(([v, t]) => `<div><dd>${v}</dd><dt>${t}</dt></div>`).join("")}</dl>
  </section>`;
}

function prisnivaa(p) {
  const f = p.fly;
  if (!f?.nivaa && !f?.typisk) return "";
  const ord = { lav: "lavt", normal: "normalt", "høy": "høyt" }[f.nivaa];
  return `<p class="nivaa-linje">${ord ? `Prisnivået er <strong class="niv-${esc(f.nivaa)}">${ord}</strong> for ruten nå, målt mot vår egen prislogg.` : ""}${f.typisk ? ` Vanlig ${tall(f.typisk[0])}–${kr(f.typisk[1])} per person.` : ""}</p>`;
}

function lenker(p, sted, sok) {
  const ut = [];
  if (p.fly && p.ut && p.hjem) {
    const q = `Flights from ${p.fly.via ? "OSL" : p.fly.fra} to ${p.fly.til ?? sted.airports[0]} on ${p.ut} through ${p.hjem}`;
    ut.push(`<a class="ut-lenke" href="https://www.google.com/travel/flights?q=${encodeURIComponent(q)}&curr=NOK&hl=no" target="_blank" rel="noopener">Fly på Google Flights ${pil}</a>`);
  }
  if (p.ut && p.hjem) {
    const b = new URLSearchParams({ ss: `${sted.name}, ${sted.country}`, checkin: p.ut, checkout: p.hjem, group_adults: sok.reisende, no_rooms: sok.rom, group_children: 0, selected_currency: "NOK" });
    ut.push(`<a class="ut-lenke" href="https://www.booking.com/searchresults.no.html?${b}" target="_blank" rel="noopener">Hotell på Booking ${pil}</a>`);
    ut.push(`<a class="ut-lenke" href="${esc(airbnbLenke(p, sted, sok))}" target="_blank" rel="noopener">Boliger på Airbnb ${pil}</a>`);
  }
  return ut.length ? `<div class="ut-lenker">${ut.join("")}</div>` : "";
}

// Bildegalleri: hovedbildet lastes, de andre først når de vises. Piler, sveip og piltaster (app.js).
const gyldigeBilder = (sted) => (sted.images ?? []).filter((b) => b && b.url);

export function galleri(sted, nr = 0) {
  const bilder = gyldigeBilder(sted);
  if (!bilder.length) return "";
  const i = ((nr % bilder.length) + bilder.length) % bilder.length;
  const b = bilder[i];
  const n = bilder.length;
  const pilSvg = (retning) => `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="${retning < 0 ? "M10 3 5 8l5 5" : "M6 3l5 5-5 5"}"/></svg>`;
  return `<figure class="galleri" data-antall="${n}">
    <div class="galleri-hoved"${n > 1 ? ` tabindex="0" aria-roledescription="bildevisning" aria-label="Bilder av ${esc(sted.name)}. Bruk piltastene for å bla."` : ""}>
      <img id="galleri-img" src="${esc(b.url)}" alt="${esc(b.alt || sted.name)}" decoding="async">
      ${n > 1 ? `<button type="button" class="galleri-pil forrige" data-bla="-1" aria-label="Forrige bilde">${pilSvg(-1)}</button>
      <button type="button" class="galleri-pil neste" data-bla="1" aria-label="Neste bilde">${pilSvg(1)}</button>
      <span class="galleri-teller" id="galleri-teller" aria-live="polite">${i + 1} / ${n}</span>` : ""}
    </div>
    <figcaption id="galleri-kred">${kreditering(b)}</figcaption>
    ${n > 1 ? `<div class="galleri-rad">${bilder.map((x, j) => `<button type="button" data-bilde="${j}" aria-pressed="${j === i}" aria-label="Bilde ${j + 1} av ${n}"><img src="${esc(x.thumb || x.url)}" alt="" loading="lazy" decoding="async"></button>`).join("")}</div>` : ""}
  </figure>`;
}
export { gyldigeBilder };

// ekstra: {bildeNr, kalender, rundreiser, workerPaa}
export function detalj(sted, p, aar, sok, data, lagret, fersk = null, ekstra = {}) {
  const paa = lagret.has(sted.id);
  const m = mndLang(delMnd(p.mnd).mnd);
  const aarTall = delMnd(p.mnd).aar;
  return `
  <div class="detalj-verktoy">
    <button type="button" class="lukk" data-lukk>${pil.replace('class="pil"', 'class="pil tilbake"')} Alle reisemål</button>
    <div class="verktoy-hoyre">
      <button type="button" class="del" data-del>Del</button>
      <button type="button" class="hjerte stor${paa ? " paa" : ""}" data-lagre="${esc(sted.id)}" aria-pressed="${paa}">${hjerte(paa)}</button>
    </div>
  </div>

  <header class="d-hode">
    <p class="overline">${esc(sted.country)} · ${esc(sted.region)} · ${(sted.types ?? []).map((t) => TYPENAVN[t] ?? t).join(", ")}</p>
    <h2 id="detalj-navn" class="d-navn">${esc(sted.name)}</h2>
    <p class="d-linje">${esc(sted.tagline ?? "")}</p>
  </header>

  ${galleri(sted, ekstra.bildeNr ?? 0)}

  <div class="d-oppslag">
    <div class="d-venstre">
      <p class="d-om">${esc(sted.about ?? "")}</p>
      ${sted.highlights?.length ? `<section><h3 class="seksjon-tittel">Ikke gå glipp av</h3><ol class="hoydepunkt">${sted.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}</ol></section>` : ""}
      ${klimaBlokk(p)}
    </div>

    <aside class="pakken" aria-label="Pakken">
      <p class="pakken-hode"><span>Pakken</span><span>${m} ${aarTall} · ${sok.reisende} ${sok.reisende === 1 ? "person" : "pers."} · ${sok.rom} rom · ${p.netter} netter</span></p>
      ${kalenderValgtLinje(p)}
      ${viaIngen(ekstra.via, sok)}
      ${bussIngen(ekstra.bussNei, sok)}
      ${bakkeLinje(p, sok)}
      ${flyLinje(p, sted, sok, fersk, ekstra.via, data.flysjekk)}
      ${bagasjeLinje(p, sok)}
      ${hotellLinje(p, sted, sok)}
      ${oppholdLinje(p, sok)}
      ${rabattBlokk(p, sok)}
      <div class="pakken-total">
        <span>Totalt${p.deler.rabatt > 0 ? " etter rabatt" : ""}${p.fly?.kalender ? `<small class="total-merke">valgt ${p.flyLengde?.startsWith("uke") ? "uke" : p.flyLengde === "hverdag" ? "tur" : "helg"}</small>` : ""}</span>
        <span class="pakken-belop">${p.total != null ? `${p.ca ? "<small>ca.</small>" : ""}${tall(p.total)}<span class="valuta">kr</span>` : "–"}</span>
      </div>
      ${p.perPerson != null && sok.reisende > 1 ? `<p class="pakken-pp">${kr(p.perPerson)} per person</p>` : ""}
      ${lenker(p, sted, sok)}
      ${prisutvikling(p, sted, data)}
    </aside>
  </div>

  ${kalenderBlokk(ekstra.kalender)}

  <section class="d-aar">
    <h3 class="seksjon-tittel">Når er det billigst? <span>Totalpris for samme pakke, tusen kr. Trykk på en måned.</span></h3>
    ${aarsgraf(aar, p.mnd)}
    <p class="graf-forklaring"><span class="fk-billig"></span>billigst <span class="fk-ca"></span>ca. (nærmeste måned) <span class="fk-sesong"><i class="paa"></i><i class="paa"></i><i></i></span>sesong, tre er best</p>
    ${prisnivaa(p)}
  </section>

  ${rundreiseBlokk(ekstra.rundreiser, sok, !!ekstra.workerPaa)}

  `;
}

export function statusTekst(data) {
  const t = data.status?.updated ?? data.fly?.updated ?? data.hotell?.updated;
  if (!t) return "";
  return `Priser oppdatert ${tidspunkt(t)}`;
}

export function bunnStatus(data) {
  const deler = [];
  if (data.fly?.updated) deler.push(`Fly: ${tidspunkt(data.fly.updated)}${data.fly.routes ? `, ${Object.keys(data.fly.routes).length} ruter` : ""}`);
  if (data.hotell?.updated) deler.push(`Hotell: ${tidspunkt(data.hotell.updated)}, ${Object.keys(data.hotell.cities).length} byer`);
  if (data.bakke?.updated) deler.push(`Buss og tog: ${tidspunkt(data.bakke.updated)}`);
  if (data.airbnb?.updated) deler.push(`Airbnb-nivå: ${Object.keys(data.airbnb.places).length} steder`);
  if (data.historikk?.since) deler.push(`Prislogg siden ${periode(data.historikk.since)} ${data.historikk.since.slice(0, 4)}`);
  if (data.eksempel) deler.push(`<strong>Eksempeldata – ikke ekte priser.</strong>`);
  return deler.join("<br>") || "Ingen prisdata ennå.";
}

export function tomtilstand(tittel, tekst) {
  return `<li class="tom"><h3>${tittel}</h3><p>${tekst}</p></li>`;
}
