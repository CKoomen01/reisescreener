// Reisescreener – tilstand, URL og hendelser.

import { lastAlt, workerUrl } from "./data.js";
import { HELG, HOTELLNIVAA, vurderSted, sorter, regnPakke, aaret, maanederISok, tolvMnd, egneDatoer, FLYPLASSER, medFerskFly } from "./pakke.js";
import { visKart } from "./kart.js";
import { forside, kort, detalj, statusTekst, bunnStatus, tomtilstand, kreditering } from "./visning.js";
import { mndKort, delMnd, tall, isoDato } from "./format.js";

const REGIONER = ["Norden", "Britiske øyer", "Vest-Europa", "Sentral-Europa", "Øst-Europa", "Iberia", "Italia og Malta", "Hellas og Kypros", "Balkan og Tyrkia", "Atlanterhavsøyene"];
const LAGRET_NOKKEL = "reisescreener-lagret";
const LISTE_NOKKEL = "reisescreener-liste";        // id for delt liste i Worker-KV
const LISTE_SIST_NOKKEL = "reisescreener-liste-sist"; // sist synkede innhold (for sammenslåing)

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

function sesongNaa() {
  const m = new Date().getMonth() + 2; // neste måned
  const mm = ((m - 1) % 12) + 1;
  if ([12, 1, 2].includes(mm)) return "vinter";
  if ([3, 4, 5].includes(mm)) return "var";
  if ([6, 7, 8].includes(mm)) return "sommer";
  return "host";
}

const STANDARD = {
  naar: sesongNaa(), lengde: "helg", helg: "billigst", typer: [], regioner: [], fra: ["BGO"],
  reisende: 2, rom: 1, hotell: "middels", budsjett: null, direkte: false, sort: "pris", nivaa: "mid",
  opphold: false, // false = totalpris er fly + hotell
  ung: false,     // true = Under 26 / student (data/rabatter.json)
  stopp2: false,  // true = ta med fly med 2 stopp
  bagasje: false, // true = legg til innsjekket bagasje (data/bagasje.json)
  vis: "liste",   // "liste" eller "kart"
};

let data = null;
let sok = { ...STANDARD };
let aapen = null;      // id for stedet i detaljvisning
let detaljMnd = null;  // valgt måned i detaljvisning
let visLagret = false;
let lagret = new Set(lesJson(LAGRET_NOKKEL, []));
let WORKER = "";       // fra assets/js/config.js; tom = ingen Worker
let listeId = null;    // delt liste (Worker-KV)
const fersk = new Map(); // nøkkel → {status, svar}

function lesJson(nokkel, std) {
  try { return JSON.parse(localStorage.getItem(nokkel) || "null") ?? std; } catch { return std; }
}

// ---------- URL ----------

function tilUrl() {
  const q = new URLSearchParams();
  const S = STANDARD;
  if (sok.naar !== S.naar) q.set("naar", sok.naar);
  if (sok.lengde !== S.lengde) q.set("lengde", sok.lengde);
  if (sok.lengde === "helg" && sok.helg !== S.helg) q.set("helg", sok.helg);
  if (sok.opphold) q.set("medopphold", "1");
  if (sok.ung) q.set("ung", "1");
  if (sok.typer.length) q.set("type", sok.typer.join(","));
  if (sok.regioner.length) q.set("region", sok.regioner.join(","));
  if (sok.fra.join() !== S.fra.join()) q.set("fra", sok.fra.join(","));
  if (sok.reisende !== S.reisende) q.set("r", sok.reisende);
  if (sok.rom !== S.rom) q.set("rom", sok.rom);
  if (sok.hotell !== S.hotell) q.set("hotell", sok.hotell);
  if (sok.budsjett) q.set("maks", sok.budsjett);
  if (sok.direkte) q.set("direkte", "1");
  if (sok.stopp2) q.set("stopp2", "1");
  if (sok.bagasje) q.set("bagasje", "1");
  if (sok.vis === "kart") q.set("vis", "kart");
  if (sok.sort !== S.sort) q.set("sort", sok.sort);
  if (sok.nivaa !== S.nivaa) q.set("opphold", sok.nivaa);
  if (visLagret) q.set("lagret", "1");
  if (aapen) q.set("sted", aapen);
  if (aapen && detaljMnd) q.set("mnd", detaljMnd);
  const s = q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":");
  return location.pathname + location.search + (s ? `#${s}` : "");
}

// Gamle lenker med stjerner (stj=2–5): 2 → budsjett, 3 → middels, 4–5 → høy.
function fraStjerner(stj) {
  const n = parseInt(stj, 10);
  if (!Number.isFinite(n)) return STANDARD.hotell;
  return n <= 2 ? "budsjett" : n === 3 ? "middels" : "hoy";
}

function fraUrl() {
  const q = new URLSearchParams(location.hash.slice(1));
  const liste = (k) => (q.get(k) ? q.get(k).split(",").filter(Boolean) : []);
  const heltall = (k, min, max, std) => {
    const n = parseInt(q.get(k), 10);
    return Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : std;
  };
  sok = {
    naar: q.get("naar") || STANDARD.naar,
    lengde: ["helg", "uke", "touker"].includes(q.get("lengde")) ? q.get("lengde") : STANDARD.lengde,
    helg: HELG[q.get("helg")] ? q.get("helg") : q.get("lengde") === "langhelg" ? "billigst" : STANDARD.helg,
    opphold: q.get("medopphold") === "1",
    ung: q.get("ung") === "1",
    typer: liste("type"),
    regioner: liste("region").filter((r) => REGIONER.includes(r)),
    fra: liste("fra").filter((f) => FLYPLASSER[f]),
    reisende: heltall("r", 1, 6, STANDARD.reisende),
    rom: heltall("rom", 1, 3, STANDARD.rom),
    hotell: HOTELLNIVAA[q.get("hotell")] ? q.get("hotell") : fraStjerner(q.get("stj")),
    budsjett: q.get("maks") ? heltall("maks", 1000, 10000000, null) : null,
    direkte: q.get("direkte") === "1",
    stopp2: q.get("stopp2") === "1",
    bagasje: q.get("bagasje") === "1",
    vis: q.get("vis") === "kart" ? "kart" : "liste",
    sort: ["pris", "vaer", "verdi"].includes(q.get("sort")) ? q.get("sort") : STANDARD.sort,
    nivaa: q.get("opphold") === "low" ? "low" : "mid",
  };
  if (!sok.fra.length) sok.fra = [...STANDARD.fra];
  if (sok.naar.startsWith("dato:") && !egneDatoer(sok)) sok.naar = STANDARD.naar;
  visLagret = q.get("lagret") === "1";
  aapen = q.get("sted") || null;
  detaljMnd = q.get("mnd") || null;
}

function lagre() {
  const url = tilUrl();
  if (url === location.pathname + location.search + location.hash) return;
  history.replaceState(history.state, "", url);
}

// ---------- Skjema ----------

function byggSkjema() {
  $("#valg-region").insertAdjacentHTML("beforeend", REGIONER.map((r) => `<button type="button" data-v="${r}">${r}</button>`).join(""));
  const mnder = tolvMnd();
  $("#valg-mnd").innerHTML = mnder
    .map((k) => {
      const { aar, mnd } = delMnd(k);
      return `<button type="button" data-v="mnd:${k}">${mndKort(mnd).replace(".", "")}${mnd === 1 ? ` <small>${aar}</small>` : ""}</button>`;
    })
    .join("");
  const idag = isoDato(new Date());
  $("#dato-ut").min = idag;
  $("#dato-hjem").min = idag;
}

function visSkjema() {
  const sett = (felt, aktiv) => $$(`[data-felt="${felt}"] > .valg > button`).forEach((b) => b.setAttribute("aria-pressed", String(aktiv(b.dataset.v))));
  const egen = sok.naar.startsWith("mnd:") || sok.naar.startsWith("dato:");
  sett("naar", (v) => (v === "egen" ? egen : v === sok.naar));
  $$("#valg-mnd button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === sok.naar)));
  $("#egen-tid").hidden = !egen && !$("#egen-tid").dataset.aapen;
  const d = egneDatoer(sok);
  $("#dato-ut").value = d?.ut ?? "";
  $("#dato-hjem").value = d?.hjem ?? "";
  sett("lengde", (v) => v === sok.lengde);
  $(`[data-felt="lengde"]`).classList.toggle("dempet", !!d);
  sett("helg", (v) => v === sok.helg);
  $(`[data-felt="helg"]`).hidden = sok.lengde !== "helg" || !!d;
  sett("pris", (v) => (v === "med") === sok.opphold);
  sett("ung", (v) => (v === "ja") === sok.ung);
  sett("typer", (v) => sok.typer.includes(v));
  sett("regioner", (v) => (v === "" ? !sok.regioner.length : sok.regioner.includes(v)));
  sett("fra", (v) => sok.fra.includes(v));
  $$(`[data-felt="hotell"] button`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === sok.hotell)));
  $("#ut-reisende").value = sok.reisende;
  $("#ut-rom").value = sok.rom;
  if (document.activeElement !== $("#budsjett")) $("#budsjett").value = sok.budsjett ? tall(sok.budsjett) : "";
  $("#direkte").checked = sok.direkte;
  $("#stopp2").checked = sok.stopp2;
  $("#bagasje").checked = sok.bagasje;
  const sammendrag = [
    `${sok.reisende} ${sok.reisende === 1 ? "voksen" : "voksne"}`,
    `${sok.rom} rom`,
    `hotell ${HOTELLNIVAA[sok.hotell].navn.toLowerCase()}`,
    sok.budsjett ? `maks ${tall(sok.budsjett)} kr` : null,
    sok.direkte ? "direkte" : null,
    sok.stopp2 ? "inntil 2 stopp" : null,
    sok.bagasje ? "med bagasje" : null,
  ].filter(Boolean).join(" · ");
  $("#flere-sammendrag").textContent = sammendrag;
  $$(".sortering button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.sort === sok.sort)));
  $$(".visning button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.vis === sok.vis)));
  $("#knapp-lagret").setAttribute("aria-pressed", String(visLagret));
  $("#antall-lagret").textContent = lagret.size;
}

function koblSkjema() {
  $("#sok").addEventListener("click", (e) => {
    const knapp = e.target.closest(".valg > button");
    if (!knapp) return;
    const rad = knapp.closest("[data-felt]");
    const felt = rad.dataset.felt, v = knapp.dataset.v;
    if (felt === "naar") {
      if (v === "egen") {
        const ege = $("#egen-tid");
        ege.dataset.aapen = ege.hidden ? "1" : "";
        if (!sok.naar.startsWith("mnd:") && !sok.naar.startsWith("dato:")) {
          // Velg neste måned som start, så resultatene følger med
          sok.naar = `mnd:${tolvMnd()[1]}`;
        }
      } else {
        $("#egen-tid").dataset.aapen = "";
        sok.naar = v;
      }
    } else if (knapp.closest("#valg-mnd")) {
      sok.naar = v;
    } else if (felt === "lengde") {
      sok.lengde = v;
      if (sok.naar.startsWith("dato:")) sok.naar = `mnd:${sok.naar.slice(5, 12)}`;
    } else if (felt === "helg") {
      sok.helg = v;
    } else if (felt === "pris") {
      sok.opphold = v === "med";
    } else if (felt === "ung") {
      sok.ung = v === "ja";
    } else if (felt === "hotell") {
      sok.hotell = HOTELLNIVAA[v] ? v : STANDARD.hotell;
    } else if (felt === "regioner" && v === "") {
      sok.regioner = [];
    } else {
      const liste = sok[felt];
      const i = liste.indexOf(v);
      if (i >= 0) liste.splice(i, 1);
      else liste.push(v);
      if (felt === "fra" && !liste.length) liste.push(v); // minst én flyplass
    }
    oppdater();
  });

  $$(".teller").forEach((t) =>
    t.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-steg]");
      if (!b) return;
      const felt = t.dataset.felt, maks = felt === "rom" ? 3 : 6;
      sok[felt] = Math.min(maks, Math.max(1, sok[felt] + Number(b.dataset.steg)));
      if (felt === "reisende" && sok.rom > sok.reisende) sok.rom = sok.reisende;
      if (felt === "rom" && sok.rom > sok.reisende) sok.rom = sok.reisende;
      oppdater();
    })
  );

  const datoer = () => {
    const ut = $("#dato-ut").value, hjem = $("#dato-hjem").value;
    if (ut && !hjem) $("#dato-hjem").min = ut;
    if (ut && hjem && hjem > ut) {
      sok.naar = `dato:${ut}_${hjem}`;
      oppdater();
    }
  };
  $("#dato-ut").addEventListener("change", datoer);
  $("#dato-hjem").addEventListener("change", datoer);

  $("#budsjett").addEventListener("input", (e) => {
    const n = parseInt(e.target.value.replace(/\D/g, ""), 10);
    sok.budsjett = Number.isFinite(n) && n > 0 ? n : null;
    clearTimeout(koblSkjema.t);
    koblSkjema.t = setTimeout(oppdater, 350);
  });
  $("#budsjett").addEventListener("blur", visSkjema);
  $("#direkte").addEventListener("change", (e) => { sok.direkte = e.target.checked; oppdater(); });
  $("#stopp2").addEventListener("change", (e) => { sok.stopp2 = e.target.checked; oppdater(); });
  $("#bagasje").addEventListener("change", (e) => { sok.bagasje = e.target.checked; oppdater(); });
  $$(".visning button").forEach((b) => b.addEventListener("click", () => { sok.vis = b.dataset.vis; oppdater(); }));

  $$(".sortering button").forEach((b) => b.addEventListener("click", () => { sok.sort = b.dataset.sort; oppdater(); }));
  $("#knapp-lagret").addEventListener("click", () => {
    visLagret = !visLagret;
    oppdater();
    $("#resultater").scrollIntoView({ behavior: "smooth", block: "start" });
  });
}

// ---------- Resultater ----------

function beregn() {
  const grunnlag = visLagret ? { ...sok, typer: [], regioner: [], budsjett: null } : sok;
  let treff = data.steder.map((s) => vurderSted(s, grunnlag, data)).filter(Boolean);
  if (visLagret) {
    const ids = new Set(treff.map((t) => t.sted.id));
    treff = treff.filter((t) => lagret.has(t.sted.id));
    // Lagrede steder som ikke passer perioden vises likevel, med beste måned i året
    for (const id of lagret) {
      if (ids.has(id)) continue;
      const s = data.steder.find((x) => x.id === id);
      if (!s) continue;
      const aar = aaret(s, sok, data).filter((p) => p.total != null && p.sesong > 0).sort((a, b) => a.total - b.total);
      if (aar[0]) treff.push({ sted: s, pakke: aar[0], verdi: aar[0].total });
    }
  }
  return sorter(treff, sok.sort);
}

function visResultater() {
  const liste = $("#liste");
  visDelListe();
  if (!data.steder.length) {
    $("#kart").hidden = true;
    liste.hidden = false;
    $("#res-antall").innerHTML = "";
    liste.innerHTML = tomtilstand(
      "Prisene er ikke hentet ennå.",
      `Første innhenting av fly, hotell og reisemål kjører i natt. Kom tilbake i morgen.${data.eksempel ? "" : ` <a href="?eksempel">Se hvordan siden ser ut med eksempeldata</a>.`}`
    );
    visForside([]);
    return;
  }
  const treff = beregn();
  const n = treff.length;
  $("#res-antall").innerHTML = visLagret
    ? `<span class="tall">${n}</span> lagret`
    : `<span class="tall">${n}</span> ${n === 1 ? "reisemål" : "reisemål"}`;
  const kartVis = sok.vis === "kart" && n > 0;
  liste.hidden = kartVis;
  $("#kart").hidden = !kartVis;
  if (!n) {
    liste.innerHTML = visLagret
      ? tomtilstand("Ingen lagrede ennå.", `Trykk på hjertet på et reisemål for å legge det her. ${listeId ? "Listen deles med den som har lenken." : "Listen ligger i denne nettleseren."}`)
      : tomtilstand("Ingen treff.", "Prøv en annen periode, flere typer eller fjern budsjettet.");
  } else if (kartVis) {
    liste.innerHTML = "";
    visKart($("#kart"), treff, aapne);
  } else {
    liste.innerHTML = treff.map((t, i) => kort(t, i + 1, lagret)).join("");
  }
  visForside(treff);
}

function visForside(treff) {
  const f = forside(treff, sok, data);
  const img = $("#forside-img");
  const fallback = data.steder[0]?.images?.[0];
  const b = f.bilde ?? fallback;
  if (b && img.dataset.src !== b.url) {
    img.classList.remove("klar");
    img.onload = () => img.classList.add("klar");
    img.src = b.url;
    img.alt = b.alt || "";
    img.dataset.src = b.url;
  }
  $("#forside").classList.toggle("uten-bilde", !b);
  $("#forside-tekst").innerHTML = f.html || `<p class="overline">Reisescreener</p><h1 class="forside-navn">Hvor skal vi?</h1><p class="forside-linje">Fly, hotell og opphold i Europa, regnet sammen.</p>`;
  $("#forside-kred").innerHTML = f.kred || (b ? kreditering(b) : "");
}

// ---------- Detalj ----------

function visDetalj() {
  const boks = $("#detalj");
  const sted = aapen && data.steder.find((s) => s.id === aapen);
  if (!sted) {
    skjulDetalj();
    return;
  }
  const aar = aaret(sted, sok, data);
  let mnd = detaljMnd && aar.some((p) => p.mnd === detaljMnd) ? detaljMnd : null;
  let pakke;
  if (mnd) pakke = regnPakke(sted, mnd, sok, data);
  else {
    const v = vurderSted(sted, { ...sok, typer: [], regioner: [], budsjett: null }, data);
    pakke = v?.pakke ?? aar.filter((p) => p.total != null).sort((a, b) => a.total - b.total)[0] ?? regnPakke(sted, maanederISok(sok)[0], sok, data);
  }
  // Fersk flypris fra Worker for akkurat disse datoene
  let ferskStatus = null;
  const nokkel = ferskNokkel(sted, pakke);
  if (nokkel) {
    const f = fersk.get(nokkel);
    if (!f) { hentFersk(nokkel, sted, pakke); ferskStatus = { status: "henter" }; }
    else {
      ferskStatus = f;
      if (f.status === "ok") pakke = medFerskFly(sted, pakke, sok, data, f.svar);
    }
  }
  const innhold = $("#detalj-innhold");
  const varAapen = !boks.hidden;
  const rull = boks.scrollTop;
  innhold.innerHTML = detalj(sted, pakke, aar, sok, data, lagret, ferskStatus);
  if (!varAapen) {
    boks.hidden = false;
    boks.scrollTop = 0;
    document.body.classList.add("laast");
    requestAnimationFrame(() => boks.classList.add("inn"));
    $(".lukk", boks)?.focus({ preventScroll: true });
    document.title = `${sted.name} – Reisescreener`;
  } else {
    boks.scrollTop = rull;
  }
}

function koblDetalj() {
  const boks = $("#detalj");
  boks.addEventListener("click", (e) => {
    if (e.target.closest("[data-lukk]")) return lukk();
    const mnd = e.target.closest("[data-mnd]");
    if (mnd && !mnd.disabled) { detaljMnd = mnd.dataset.mnd; lagre(); visDetalj(); return; }
    const niv = e.target.closest("[data-nivaa]");
    if (niv) { sok.nivaa = niv.dataset.nivaa; oppdater(); return; }
    if (e.target.closest("[data-medopphold]")) { sok.opphold = true; oppdater(); return; }
    const bilde = e.target.closest("[data-bilde]");
    if (bilde) {
      const sted = data.steder.find((s) => s.id === aapen);
      const b = sted.images[Number(bilde.dataset.bilde)];
      const img = $("#galleri-img");
      img.src = b.url;
      img.alt = b.alt || sted.name;
      $("#galleri-kred").innerHTML = kreditering(b);
      $$("[data-bilde]", boks).forEach((x) => x.setAttribute("aria-pressed", String(x === bilde)));
      return;
    }
    if (e.target.closest("[data-del]")) return del();
  });
}

// ---------- Fersk flypris (Worker /fly) ----------

function ferskNokkel(sted, pakke) {
  if (!WORKER || !pakke?.fly || !pakke.ut || !pakke.hjem || !sted.airports?.[0]) return null;
  return [pakke.fly.fra, sted.airports[0], pakke.ut, pakke.hjem, sok.stopp2 ? 2 : 1].join("|");
}

async function hentFersk(nokkel, sted, pakke) {
  fersk.set(nokkel, { status: "henter" });
  const [fra, til, ut, hjem, maks] = nokkel.split("|");
  const q = new URLSearchParams({ fra, til, ut, hjem, maksStopp: maks });
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 8000);
  let svar = null;
  try {
    const r = await fetch(`${WORKER}/fly?${q}`, { signal: ctl.signal });
    svar = r.ok ? await r.json() : { error: `HTTP ${r.status}` };
  } catch {
    svar = { error: "tidsavbrudd" };
  } finally {
    clearTimeout(t);
  }
  const ok = svar && !svar.error && Number(svar.price) > 0;
  fersk.set(nokkel, ok ? { status: "ok", svar: { ...svar, price: Number(svar.price) } } : { status: svar && !svar.error ? "ingen" : "feil" });
  // Oppdater bare hvis samme pakke fortsatt vises
  if (aapen === sted.id) visDetalj();
}

function aapne(id) {
  for (const [k, v] of fersk) if (v.status === "feil") fersk.delete(k); // prøv igjen ved ny åpning
  aapen = id;
  detaljMnd = null;
  history.pushState({ fraListe: true }, "", tilUrl());
  visDetalj();
}

function skjulDetalj() {
  const boks = $("#detalj");
  if (boks.hidden) return;
  boks.classList.remove("inn");
  boks.hidden = true;
  document.body.classList.remove("laast");
  document.title = "Reisescreener";
}

function lukk() {
  if (history.state?.fraListe) { history.back(); return; }
  aapen = null;
  detaljMnd = null;
  lagre();
  skjulDetalj();
}

async function del() {
  const url = location.href;
  const sted = data.steder.find((s) => s.id === aapen);
  if (navigator.share && matchMedia("(pointer: coarse)").matches) {
    try { await navigator.share({ title: `${sted?.name} – Reisescreener`, url }); return; } catch { /* avbrutt */ }
  }
  try {
    await navigator.clipboard.writeText(url);
    melding("Lenken er kopiert");
  } catch {
    melding("Kopier lenken fra adressefeltet");
  }
}

function melding(tekst) {
  const m = $("#melding");
  m.textContent = tekst;
  m.hidden = false;
  clearTimeout(melding.t);
  melding.t = setTimeout(() => (m.hidden = true), 2200);
}

// ---------- Felles ----------

function veksleLagret(id) {
  if (lagret.has(id)) lagret.delete(id);
  else lagret.add(id);
  localStorage.setItem(LAGRET_NOKKEL, JSON.stringify([...lagret]));
  if (listeId) {
    clearTimeout(veksleLagret.t);
    veksleLagret.t = setTimeout(() => sendListe(), 400);
  }
}

// ---------- Delt liste (Worker /liste/:id) ----------

const gyldigId = (id) => typeof id === "string" && /^[a-z0-9]{12,32}$/.test(id);

function nyListeId() {
  const tegn = "abcdefghijklmnopqrstuvwxyz0123456789";
  const b = crypto.getRandomValues(new Uint8Array(20));
  return [...b].map((x) => tegn[x % tegn.length]).join("");
}

const listeLenke = () => `${location.origin}${location.pathname}?liste=${listeId}`;

async function listeKall(metode, ids) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 8000);
  try {
    const r = await fetch(`${WORKER}/liste/${listeId}`, {
      method: metode,
      signal: ctl.signal,
      ...(metode === "PUT" ? { headers: { "content-type": "application/json" }, body: JSON.stringify({ ids }) } : {}),
    });
    if (metode === "GET" && r.status === 404) return { ids: [] };
    if (!r.ok) return null;
    return await r.json().catch(() => ({}));
  } catch {
    return null;
  } finally {
    clearTimeout(t);
  }
}

function settLagret(ids) {
  lagret = new Set(ids);
  localStorage.setItem(LAGRET_NOKKEL, JSON.stringify([...lagret]));
}

async function sendListe() {
  const ids = [...lagret];
  const svar = await listeKall("PUT", ids);
  if (svar) localStorage.setItem(LISTE_SIST_NOKKEL, JSON.stringify(ids));
  else melding("Fikk ikke lagret den delte listen. Prøver igjen ved neste endring.");
  return !!svar;
}

// Treveis sammenslåing: fjernt − det som er fjernet her + det som er lagt til her siden sist.
async function synkListe() {
  if (!WORKER || !listeId) return;
  const fjernt = await listeKall("GET");
  if (!fjernt || !Array.isArray(fjernt.ids)) return;
  const sist = new Set(lesJson(LISTE_SIST_NOKKEL, []));
  const lagtTil = [...lagret].filter((id) => !sist.has(id));
  const fjernet = new Set([...sist].filter((id) => !lagret.has(id)));
  const ny = [...new Set([...fjernt.ids.filter((id) => !fjernet.has(id)), ...lagtTil])];
  const endret = ny.length !== lagret.size || ny.some((id) => !lagret.has(id));
  settLagret(ny);
  const ulikFjernt = ny.length !== fjernt.ids.length || ny.some((id) => !fjernt.ids.includes(id));
  if (ulikFjernt) await sendListe();
  else localStorage.setItem(LISTE_SIST_NOKKEL, JSON.stringify(ny));
  if (endret && data) oppdater();
}

async function delListe() {
  if (!WORKER) return;
  if (!listeId) {
    listeId = nyListeId();
    if (!(await sendListe())) {
      listeId = null;
      melding("Fikk ikke laget delt liste nå. Prøv igjen senere.");
      return;
    }
    localStorage.setItem(LISTE_NOKKEL, listeId);
    visDelListe();
  }
  const url = listeLenke();
  if (navigator.share && matchMedia("(pointer: coarse)").matches) {
    try { await navigator.share({ title: "Lagrede reisemål – Reisescreener", url }); return; } catch { /* avbrutt */ }
  }
  try {
    await navigator.clipboard.writeText(url);
    melding("Lenken til den delte listen er kopiert");
  } catch {
    $(".liste-lenke")?.select();
    melding("Kopier lenken fra feltet");
  }
}

function forlatListe() {
  listeId = null;
  localStorage.removeItem(LISTE_NOKKEL);
  localStorage.removeItem(LISTE_SIST_NOKKEL);
  const u = new URL(location.href);
  if (u.searchParams.has("liste")) {
    u.searchParams.delete("liste");
    history.replaceState(history.state, "", u.pathname + u.search + u.hash);
  }
  melding("Listen er ikke delt lenger her. Hjertene ligger igjen i denne nettleseren.");
  visDelListe();
}

function visDelListe() {
  const boks = $("#del-liste");
  if (!WORKER || !visLagret) { boks.hidden = true; return; }
  boks.hidden = false;
  boks.innerHTML = listeId
    ? `<p>Delt liste: hjertene synkes med alle som har lenken.</p>
       <input class="liste-lenke" type="text" readonly value="${listeLenke()}" aria-label="Lenke til delt liste" onfocus="this.select()">
       <button type="button" class="del" data-del-liste>Kopier lenken</button>
       <button type="button" class="lenkeknapp" data-forlat-liste>Slutt å dele her</button>`
    : `<p>Listen ligger bare i denne nettleseren.</p>
       <button type="button" class="del" data-del-liste>Del liste med Ema</button>`;
}

function oppdater() {
  lagre();
  visSkjema();
  visResultater();
  visDetalj();
}

function koblFelles() {
  document.addEventListener("click", (e) => {
    const a = e.target.closest("[data-aapne]");
    if (a) { e.preventDefault(); aapne(a.dataset.aapne); return; }
    if (e.target.closest("[data-del-liste]")) { delListe(); return; }
    if (e.target.closest("[data-forlat-liste]")) { forlatListe(); return; }
    const h = e.target.closest("[data-lagre]");
    if (h) {
      e.preventDefault();
      veksleLagret(h.dataset.lagre);
      oppdater();
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && aapen) lukk();
  });
  window.addEventListener("popstate", () => { fraUrl(); oppdater(); });
  window.addEventListener("hashchange", () => { fraUrl(); oppdater(); });
  window.addEventListener("storage", (e) => {
    if (e.key === LAGRET_NOKKEL) {
      try { lagret = new Set(JSON.parse(e.newValue || "[]")); } catch { lagret = new Set(); }
      oppdater();
    }
  });
  // Hent endringer i den delte listen når siden blir synlig igjen
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") synkListe();
  });
}

async function start() {
  fraUrl();
  byggSkjema();
  koblSkjema();
  koblDetalj();
  koblFelles();
  const [d, w] = await Promise.all([lastAlt(), workerUrl()]);
  data = d;
  WORKER = /^https:\/\//.test(w) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(w) ? w : "";
  const fraLenke = new URLSearchParams(location.search).get("liste");
  if (gyldigId(fraLenke)) {
    if (fraLenke !== localStorage.getItem(LISTE_NOKKEL)) localStorage.removeItem(LISTE_SIST_NOKKEL);
    localStorage.setItem(LISTE_NOKKEL, fraLenke);
  }
  const lagretId = localStorage.getItem(LISTE_NOKKEL);
  listeId = WORKER && gyldigId(lagretId) ? lagretId : null;
  $("#topp-status").textContent = data.eksempel ? "Eksempeldata" : statusTekst(data);
  $("#bunn-status").innerHTML = bunnStatus(data);
  if (data.eksempel) document.body.classList.add("eksempel");
  document.body.classList.remove("laster");
  oppdater();
  if (listeId) {
    if (fraLenke === listeId) { visLagret = true; oppdater(); }
    synkListe();
  }
}

start();
