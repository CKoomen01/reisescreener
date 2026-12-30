// HTML for priskalender, prisutvikling og rundreiser i detaljvisningen og lista.

import { esc, kr, tall, periode, ukedag, mndLang, mndKort, delMnd, varighet, alder } from "./format.js";
import { FLYPLASSER, HOTELLNIVAA } from "./pakke.js";
import { prislinje } from "./graf.js";

const LENGDENAVN = { helg: "fre–søn", "helg-tor": "tor–søn", "helg-man": "fre–man", hverdag: "3–4 netter søn–fre", uke: "7 netter, lør/søn", "uke-hverdag": "7 netter, man–fre" };
const pil = `<svg class="pil" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg>`;

// ---------- Priskalender (Worker /kalender) ----------

// k: {fra, til, flyLengde, status: "venter"|"henter"|"ok"|"feil", uker: [{week, out, back, price, …}], valgt}
export function kalenderBlokk(k) {
  if (!k) return "";
  // Navn på det en rad i kalenderen er: helg, tur på hverdager eller uke
  const [en, flere] = k.flyLengde.startsWith("uke") ? ["en uke", "ukene"] : k.flyLengde === "hverdag" ? ["en tur", "ukene"] : ["en helg", "helgene"];
  const tittel = `Billigste ${k.flyLengde.startsWith("uke") ? "uker" : k.flyLengde === "hverdag" ? "hverdagsturer" : "helger"} fremover`;
  const forklaring = `Fly tur–retur per person fra ${esc(FLYPLASSER[k.fra] ?? k.fra)}, ${LENGDENAVN[k.flyLengde] ?? ""}${k.maksStopp === 2 ? ", inntil 2 stopp" : ", maks 1 stopp"}`;
  let innhold;
  if (k.status === "ok" && k.uker.some((u) => u.price != null)) {
    const med = k.uker.filter((u) => u.price != null);
    const maks = Math.max(...med.map((u) => u.price));
    const billigst = med.reduce((a, b) => (b.price < a.price ? b : a));
    innhold = `<ol class="kalender" aria-label="${tittel}">${k.uker.map((u) => {
      const id = u.week || u.out;
      const valgt = k.valgt && k.valgt === id;
      const dato = u.out ? `${ukedag(u.out)} ${periode(u.out, u.back)}` : esc(u.week ?? "");
      if (u.price == null) {
        return `<li><span class="uke tom"><span class="uke-dato">${dato}</span><span class="uke-strek"></span><span class="uke-pris">–</span></span></li>`;
      }
      const kl = ["uke", u === billigst && "billigst", valgt && "valgt"].filter(Boolean).join(" ");
      const info = [u.airline, u.stops === 0 ? "direkte" : u.stops != null ? `${u.stops} stopp` : ""].filter(Boolean).join(", ");
      return `<li><button type="button" class="${kl}" data-uke="${esc(id)}" aria-pressed="${!!valgt}" title="${esc(info)}">
        <span class="uke-dato">${dato}</span>
        <span class="uke-strek" aria-hidden="true"><i style="width:${Math.max(4, (u.price / maks) * 100).toFixed(1)}%"></i></span>
        <span class="uke-pris">${tall(u.price)}${u === billigst ? ` <small>billigst</small>` : ""}</span>
      </button></li>`;
    }).join("")}</ol>
    <p class="kalender-fot">Trykk på ${en} for å regne pakken for de datoene. ${k.checked ? `Priser ${esc(alder(k.checked))}` : "Priser hentet nå"}${k.source ? ` fra ${esc(k.source)}` : ""}.</p>`;
  } else if (k.status === "ok") {
    innhold = `<p class="kalender-status">Fant ingen fly for de neste 12 ${flere}.</p>`;
  } else if (k.status === "feil") {
    innhold = `<p class="kalender-status">Fikk ikke hentet kalenderen nå. <button type="button" class="lenkeknapp" data-kalender-igjen>Prøv igjen</button></p>`;
  } else {
    innhold = `<p class="kalender-status">Henter priser for de neste 12 ${flere} …</p>`;
  }
  return `<section class="d-kalender" id="d-kalender" data-kalender="${esc(k.nokkel)}">
    <h3 class="seksjon-tittel">${tittel} <span>${forklaring}</span></h3>
    ${innhold}
  </section>`;
}

// Merke i pakken når en uke fra kalenderen er valgt.
export function kalenderValgtLinje(p) {
  if (!p?.fly?.kalender) return "";
  return `<p class="kalender-valgt">Regnet for ${ukedag(p.ut)} ${periode(p.ut, p.hjem)} fra kalenderen, med fersk flypris. <button type="button" class="lenkeknapp" data-kalender-nullstill>Tilbake til månedens pris</button></p>`;
}

// ---------- Prisutvikling (data/historikk.json) ----------

// Eldre punkter er regnet på en annen måte (Kiwis koffertpris, hoteller under 4 stjerner) og kan ikke sammenlignes.
// Samme dato som NY_REGNEMAATE i kode/felles/lagring.py.
const NY_REGNEMAATE = "2026-12-30";

function vurdering(punkter, naaPris = null) {
  const v = punkter.map((x) => Number(x[1]));
  if (v.length < 5) return `For få målinger ennå (${v.length})`;
  const naa = Number(naaPris) > 0 ? Number(naaPris) : v[v.length - 1];
  const under = v.filter((x) => x < naa).length / (v.length - 1);
  const ord = under <= 0.25 ? "lav" : under >= 0.75 ? "høy" : "normal";
  return `Nå: <strong class="niv-${ord}">${ord}</strong> mot våre ${v.length} målinger`;
}

// naa: prisen pakken bruker nå (fly), ellers siste måling.
function serie(punkter, etikett, enhet, naa = null) {
  const p = (punkter ?? []).filter((x) => Array.isArray(x) && x[0] >= NY_REGNEMAATE && Number(x[1]) > 0).slice().sort((a, b) => (a[0] < b[0] ? -1 : 1));
  if (!p.length) return "";
  const dato = (d) => { const [, m, dd] = d.split("-").map(Number); return `${dd}. ${mndKort(m)}`; };
  const min = p.reduce((a, b) => (b[1] < a[1] ? b : a));
  const tekst = p.length === 1
    ? `Én måling så langt: ${kr(p[0][1])}${enhet} (${dato(p[0][0])}). For få målinger ennå.`
    : `Laveste vi har sett: ${kr(min[1])}${enhet} (${dato(min[0])}) · ${vurdering(p, naa)}`;
  return `<div class="pu-serie">
    <p class="pu-etikett">${etikett}</p>
    ${prislinje(p, etikett)}
    <p class="post-regn">${tekst}</p>
  </div>`;
}

export function prisutvikling(p, sted, data) {
  const h = data.historikk;
  if (!h || !p?.fly || !sted.airports?.[0]) return "";
  const mnd = p.fly.mndBrukt ?? p.mnd;
  // via Oslo: prisloggen for flyet fra Oslo (innenlandsdelen logges ikke)
  const fra = p.fly.via ? "OSL" : p.fly.fra;
  const til = p.fly.til ?? sted.airports[0];
  const flyNokkel = `${fra}-${til}|${mnd}|${p.flyLengde ?? "helg"}`;
  const fly = h.flights?.[flyNokkel];
  const hn = p.hotell?.nivaa;
  const hotellMnd = p.hotell?.mndBrukt ?? p.mnd;
  const hotell = hn ? h.hotels?.[`${sted.id}|${hotellMnd}|${hn}`] : null;
  const m = mndLang(delMnd(mnd).mnd);
  const deler = [
    serie(fly, `Fly ${esc(fra)}–${esc(til)}, ${m}, ${LENGDENAVN[p.flyLengde] ?? ""}${data.utenKoffert ? ", med kabinkoffert" : ""}`, " per person", p.fly.ca || data.utenKoffert ? null : p.fly.via ? p.fly.via.utland.pris : p.fly.pris),
    hotell ? serie(hotell, `Hotell, typisk helgepris, ${esc((HOTELLNIVAA[hn]?.navn ?? "").toLowerCase())}, ${mndLang(delMnd(hotellMnd).mnd)}`, " per natt") : "",
  ].filter(Boolean);
  if (!deler.length) {
    return `<div class="post prisutv"><div class="post-hode"><h4>Prisutvikling</h4></div><p class="post-regn">Ingen målinger ennå. Loggen startet på nytt 30. desember 2026, da prisene fikk ny regnemåte.</p></div>`;
  }
  return `<div class="post prisutv"><div class="post-hode"><h4>Prisutvikling <span>våre daglige målinger</span></h4></div>${deler.join("")}</div>`;
}

// ---------- Rundreiser ----------

const TRANSPORTORD = { tog: "tog", buss: "buss", ferje: "ferje", baat: "båt", båt: "båt", fly: "fly", bil: "leiebil", leiebil: "leiebil" };

function transportTekst(t, R) {
  if (!t) return "";
  const type = TRANSPORTORD[String(t.type ?? "").toLowerCase()] ?? esc(t.type ?? "transport");
  const deler = [type];
  if (t.tid) deler.push(esc(typeof t.tid === "number" ? varighet(t.tid) : t.tid));
  if (t.selskap) deler.push(esc(t.selskap));
  const t2 = deler.join(" · ");
  return t2.charAt(0).toUpperCase() + t2.slice(1);
}

function rundreiseFly(svar) {
  const del = (x, ord) => {
    if (!x) return "";
    const dato = x.out ?? x.date ?? x.dato ?? x.departure ?? null;
    const info = [x.airline, x.stops === 0 ? "direkte" : x.stops != null ? `${x.stops} stopp` : "", varighet(x.durationMin)].filter(Boolean).join(", ");
    return `${ord}${dato && /^\d{4}-\d{2}-\d{2}/.test(dato) ? ` ${ukedag(dato)} ${periode(dato.slice(0, 10))}` : ""}${info ? ` (${esc(info)})` : ""}`;
  };
  return [del(svar.outbound, "Ut"), del(svar.inbound, "hjem")].filter(Boolean).join(", ");
}

// rr: {r, a (rundreiseAnslag), pris: {status, svar}|undefined, fra}
export function rundreiseBlokk(liste, sok, workerPaa) {
  if (!liste?.length) return "";
  const R = sok.reisende;
  const artikler = liste.map(({ r, a, pris, fra }) => {
    const p = pris?.status === "ok" ? pris.svar : null;
    const flyBelop = p ? Math.round(p.price * R) : null;
    const total = flyBelop != null ? a.utenFly + flyBelop : null;
    const hotellRad = (h, sted, n) => h
      ? `<div><dt>Hotell ${esc(sted.name)} <span>${n} netter${h.ca ? ", typisk pris" : ""}</span></dt><dd>${h.ca ? "ca. " : ""}${tall(h.belop)}</dd></div>`
      : `<div><dt>Hotell ${esc(sted?.name ?? "")} <span>${n} netter</span></dt><dd class="mangler-pris">mangler pris</dd></div>`;
    const tp = r.transport?.pris;
    const transport = `<div><dt>${esc(transportTekst(r.transport, R) || "Transport")} <span>${esc(a.A.name)} – ${esc(a.B.name)}${tp?.fra ? `, fra ${kr(tp.fra)}${a.transportPerPerson ? " per person" : ""}` : ""}</span></dt><dd>${a.transport != null ? tall(a.transport) : `<span class="mangler-pris">pris ukjent</span>`}</dd></div>`;
    const opphold = a.opphold != null ? `<div><dt>Opphold <span>mat, lokaltransport og inngang</span></dt><dd>${tall(a.opphold)}</dd></div>` : "";
    let flyDd;
    if (p) flyDd = tall(flyBelop);
    else if (pris?.status === "henter") flyDd = `<span class="mangler-pris">henter …</span>`;
    else if (workerPaa) flyDd = `<button type="button" class="rr-knapp" data-rr-pris="${esc(r.id)}">Finn pris</button>`;
    else flyDd = `<span class="mangler-pris">ikke hentet</span>`;
    const flyInfo = p
      ? `${R} × ${kr(p.price)}${p.separate ? " · to enveisbilletter" : ""}${p.flereStopp ? " · bare funnet med 2 stopp" : ""}${p.out && p.back ? ` · ${p.out.slice(8,10)}.${p.out.slice(5,7)}.–${p.back.slice(8,10)}.${p.back.slice(5,7)}.` : ""}${rundreiseFly(p) ? ` · ${rundreiseFly(p)}` : ""}`
      : pris?.status === "feil" ? "Fikk ikke hentet flypris nå. Prøv igjen."
      : pris?.status === "ingen" ? "Fant ingen fly for disse datoene."
      : `${ukedag(a.ut)} ${periode(a.ut, a.hjem)}`;
    const lenker = p ? [p.url, ...(Array.isArray(p.urls) ? p.urls : [])].filter((u) => /^https:\/\//.test(u ?? "")) : [];
    return `<article class="rr" data-rr="${esc(r.id)}">
      <p class="rr-rute">${esc(a.A.name)} <span aria-hidden="true">→</span><span class="sr">til</span> ${esc(a.B.name)}</p>
      <p class="rr-forslag">${esc(r.forslag ?? "")}</p>
      <p class="rr-naar">${ukedag(a.ut)} ${periode(a.ut, a.hjem)} · ${a.nA} + ${a.nB} netter · ${R} ${R === 1 ? "person" : "pers."} · ${sok.rom} rom</p>
      <dl class="rr-deler">
        <div><dt>Fly <span>${esc(fra)} – ${esc(r.inn)}, hjem ${esc(r.ut)} – ${esc(fra)} · ${flyInfo}</span></dt><dd>${flyDd}</dd></div>
        ${hotellRad(a.hotellA, a.A, a.nA)}
        ${hotellRad(a.hotellB, a.B, a.nB)}
        ${transport}
        ${opphold}
      </dl>
      <div class="rr-total">
        <span>${total != null ? "Totalt" : "Uten fly"}</span>
        <span class="rr-belop">${(total == null || a.ca || !a.komplett) ? "<small>ca.</small>" : ""}${tall(total ?? a.utenFly)}<span class="valuta">kr</span></span>
      </div>
      ${lenker.length ? `<div class="rr-lenker">${lenker.slice(0, 2).map((u, i) => `<a class="ut-lenke" href="${esc(u)}" target="_blank" rel="noopener">${lenker.length > 1 ? (i ? "Hjemreisen" : "Utreisen") : "Se flyene"} ${pil}</a>`).join("")}</div>` : ""}
    </article>`;
  }).join("");
  return `<section class="rundreise" id="rundreise">
    <h3 class="seksjon-tittel">Rundreise <span>Fly inn ett sted, hjem fra et annet</span></h3>
    ${artikler}
  </section>`;
}

// Kort i lista «Rundreiser»: hotell + transport som anslag, fly hentes i detaljvisningen.
export function rundreiseKort({ r, a }, nr, sok) {
  const b = a.A.images?.[0];
  const m = mndLang(delMnd(a.mnd).mnd);
  const land = a.A.country === a.B.country ? a.A.country : `${a.A.country} og ${a.B.country}`;
  return `<li class="kort rr-kort" style="--i:${Math.min(nr, 12)}">
    <a class="kort-lenke" href="#" data-aapne="${esc(a.A.id)}" data-rundreise="${esc(r.id)}">
      <figure class="kort-bilde">${b ? `<img src="${esc(b.thumb || b.url)}" alt="${esc(b.alt || a.A.name)}" loading="lazy" decoding="async">` : ""}</figure>
      <div class="kort-tekst">
        <p class="kort-meta"><span class="nr">${String(nr).padStart(2, "0")}</span><span>${esc(land)}</span><span class="vaer">${m}</span></p>
        <h3 class="kort-navn">${esc(a.A.name)} <span class="rr-pluss">+</span> ${esc(a.B.name)}</h3>
        <p class="kort-linje">${esc(r.forslag ?? "")}</p>
        <p class="kort-pris"><span class="belop">${a.utenFly > 0 ? `<small>ca.</small>${tall(a.utenFly)}<span class="valuta">kr</span>` : "–"}</span></p>
        <p class="kort-naar">Hotell${a.transport != null ? " og " + esc(TRANSPORTORD[String(r.transport?.type ?? "").toLowerCase()] ?? "transport") : ""} for ${sok.reisende} ${sok.reisende === 1 ? "person" : "pers."} · ${a.nA} + ${a.nB} netter · fly kommer i tillegg</p>
      </div>
    </a>
  </li>`;
}
