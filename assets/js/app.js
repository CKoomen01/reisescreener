// Reisescreener – tilstand, URL og hendelser.

import { lastAlt, workerUrl, hentApi } from "./data.js";
import { HELG, UKEDAG_VALG, BOTYPER, HOTELLNIVAA, AARSTIDER, LENGDER, vurderSted, sorter, regnPakke, aaret, maanederISok, tolvMnd, egneDatoer, FLYPLASSER, medFerskFly, medViaFersk, medKalenderFly, medLitenVeske, billigsteKoffert, rundreiseAnslag, standardUt } from "./pakke.js";
import { visKart } from "./kart.js";
import { forside, kort, detalj, statusTekst, bunnStatus, tomtilstand, kreditering, gyldigeBilder } from "./visning.js";
import { rundreiseKort } from "./tillegg.js";
import { startAssistent } from "./assistent.js";
import { mndKort, delMnd, tall, isoDato, leggTilDager, periode, ukedag } from "./format.js";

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
  ung: true,      // Under 26 / student (data/rabatter.json); på fra start, brukerne er studenter
  stopp2: false,  // true = ta med fly med 2 stopp
  veske: false,   // true = flypris uten kabinkoffert, bare liten veske (data/litenveske.json + Worker veske=1)
  bagasje: false, // true = legg til innsjekket bagasje (data/bagasje.json)
  viaosl: false,  // true = ta med «via Oslo på egne billetter» når det er billigere
  buss: true,     // ta med buss/tog til en annen avreiseflyplass når det lønner seg
  bo: "hotell",   // hotell | airbnb | billigst
  ukedag: "alle", // avreisedag for uketurer: alle | helg | hverdag
  vis: "liste",   // "liste" eller "kart"
};

let data = null;
let dataMed = null, dataVeske = null; // flypriser med kabinkoffert, og anslått uten
// Bytter mellom prisene med og uten kabinkoffert
function velgData() {
  if (!dataMed) return;
  data = sok.veske ? (dataVeske ??= medLitenVeske(dataMed)) : dataMed;
}
let sok = { ...STANDARD };
let aapen = null;      // id for stedet i detaljvisning
let detaljMnd = null;  // valgt måned i detaljvisning
let visLagret = false;
let lagret = new Set(lesJson(LAGRET_NOKKEL, []));
let WORKER = "";       // fra assets/js/config.js; tom = ingen Worker
let listeId = null;    // delt liste (Worker-KV)
const fersk = new Map(); // nøkkel → {status, svar}
let bildeNr = 0;         // valgt bilde i galleriet
const kalender = new Map(); // «fra|til|lengde|maksStopp» → {status, uker, checked, source}
let valgtUke = null;     // {nokkel, id} – uke valgt i priskalenderen
let sisteKal = null;     // kalenderinfo for detaljvisningen som vises
let kalObs = null;       // IntersectionObserver for lat henting
const rrPris = new Map(); // rundreise-nøkkel → {status, svar}
let sisteRundreiser = [];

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
  if (sok.lengde !== "helg" && sok.ukedag !== S.ukedag) q.set("ukedag", sok.ukedag);
  if (!sok.buss) q.set("buss", "0");
  if (sok.bo !== S.bo) q.set("bo", sok.bo);
  if (sok.opphold) q.set("medopphold", "1");
  if (!sok.ung) q.set("ung", "0");
  if (sok.typer.length) q.set("type", sok.typer.join(","));
  if (sok.regioner.length) q.set("region", sok.regioner.join(","));
  if (sok.fra.join() !== S.fra.join()) q.set("fra", sok.fra.join(","));
  if (sok.reisende !== S.reisende) q.set("r", sok.reisende);
  if (sok.rom !== S.rom) q.set("rom", sok.rom);
  if (sok.hotell !== S.hotell) q.set("hotell", sok.hotell);
  if (sok.budsjett) q.set("maks", sok.budsjett);
  if (sok.direkte) q.set("direkte", "1");
  if (sok.stopp2) q.set("stopp2", "1");
  if (sok.veske) q.set("veske", "1");
  if (sok.bagasje) q.set("bagasje", "1");
  if (sok.viaosl) q.set("viaosl", "1");
  if (sok.vis !== "liste") q.set("vis", sok.vis);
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
    ukedag: UKEDAG_VALG[q.get("ukedag")] ? q.get("ukedag") : STANDARD.ukedag,
    buss: q.get("buss") !== "0",
    bo: BOTYPER[q.get("bo")] ? q.get("bo") : STANDARD.bo,
    opphold: q.get("medopphold") === "1",
    ung: q.get("ung") !== "0",
    typer: liste("type"),
    regioner: liste("region").filter((r) => REGIONER.includes(r)),
    fra: liste("fra").filter((f) => FLYPLASSER[f]),
    reisende: heltall("r", 1, 6, STANDARD.reisende),
    rom: heltall("rom", 1, 3, STANDARD.rom),
    hotell: HOTELLNIVAA[q.get("hotell")] ? q.get("hotell") : fraStjerner(q.get("stj")),
    budsjett: q.get("maks") ? heltall("maks", 1000, 10000000, null) : null,
    direkte: q.get("direkte") === "1",
    stopp2: q.get("stopp2") === "1",
    veske: q.get("veske") === "1",
    bagasje: q.get("bagasje") === "1",
    viaosl: q.get("viaosl") === "1",
    vis: ["kart", "rundreiser"].includes(q.get("vis")) ? q.get("vis") : "liste",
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
  sett("ukedag", (v) => v === sok.ukedag);
  $(`[data-felt="ukedag"]`).hidden = sok.lengde === "helg" || !!d;
  sett("bo", (v) => v === sok.bo);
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
  $("#veske").checked = sok.veske;
  $("#bagasje").checked = sok.bagasje;
  $("#viaosl").checked = sok.viaosl;
  $("#buss").checked = sok.buss;
  // Bare relevant når minst én avreise ikke er Oslo
  const bareOslo = sok.fra.every((f) => f === "OSL" || f === "TRF");
  $("#viaosl").closest(".bryter").classList.toggle("dempet", bareOslo);
  $("#viaosl-hint").hidden = !bareOslo;
  const sammendrag = [
    `${sok.reisende} ${sok.reisende === 1 ? "voksen" : "voksne"}`,
    `${sok.rom} rom`,
    `${sok.bo === "airbnb" ? "Airbnb" : sok.bo === "billigst" ? "overnatting" : "hotell"} ${HOTELLNIVAA[sok.hotell].navn.toLowerCase()}`,
    sok.buss ? null : "uten buss",
    sok.budsjett ? `maks ${tall(sok.budsjett)} kr` : null,
    sok.direkte ? "direkte" : null,
    sok.stopp2 ? "inntil 2 stopp" : null,
    sok.veske ? "bare liten veske" : null,
    sok.bagasje ? "med bagasje" : null,
    sok.viaosl && !sok.fra.every((f) => f === "OSL" || f === "TRF") ? "via Oslo" : null,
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
    } else if (felt === "ukedag") {
      sok.ukedag = v;
    } else if (felt === "bo") {
      sok.bo = v;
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
  $("#veske").addEventListener("change", (e) => { sok.veske = e.target.checked; valgtUke = null; oppdater(); });
  $("#bagasje").addEventListener("change", (e) => { sok.bagasje = e.target.checked; oppdater(); });
  $("#viaosl").addEventListener("change", (e) => { sok.viaosl = e.target.checked; oppdater(); });
  $("#buss").addEventListener("change", (e) => { sok.buss = e.target.checked; oppdater(); });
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
  velgData();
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
  $("#vis-rundreiser").hidden = !data.rundreiser.length;
  const rundreiseVis = sok.vis === "rundreiser" && data.rundreiser.length && !visLagret;
  $(".sortering").hidden = !!rundreiseVis;
  if (rundreiseVis) {
    visRundreiser();
    visForside(treff);
    return;
  }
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

// ---------- Rundreiser (lista) ----------

// Måned for en rundreise: første måned i søket som er i rundreisens sesong, ellers neste sesongmåned.
function rundreiseMnd(r) {
  const ses = Array.isArray(r.sesong) ? r.sesong.map(Number).filter(Boolean) : [];
  const iSok = maanederISok(sok);
  if (!ses.length) return iSok[0];
  return iSok.find((m) => ses.includes(delMnd(m).mnd))
    ?? tolvMnd().slice(1).find((m) => ses.includes(delMnd(m).mnd))
    ?? iSok[0];
}

function visRundreiser() {
  const liste = $("#liste");
  $("#kart").hidden = true;
  liste.hidden = false;
  const rader = data.rundreiser
    .map((r) => {
      const mnd = rundreiseMnd(r);
      return { r, a: rundreiseAnslag(r, data, sok, standardUt(mnd)) };
    })
    .filter((x) => x.a.A && x.a.B)
    .sort((x, y) => (x.a.utenFly || Infinity) - (y.a.utenFly || Infinity));
  $("#res-antall").innerHTML = `<span class="tall">${rader.length}</span> ${rader.length === 1 ? "rundreise" : "rundreiser"}`;
  liste.innerHTML = rader.length
    ? `<li class="rr-intro"><p>Fly inn til ett sted og hjem fra et annet, med tog, buss eller båt mellom. Prisen her er hotell og transport for ${sok.reisende} ${sok.reisende === 1 ? "person" : "personer"}; flyprisen hentes når du åpner rundreisen og trykker «Finn pris».</p></li>`
      + rader.map((x, i) => rundreiseKort(x, i + 1, sok).replace("data-rundreise=", `data-rr-mnd="${x.a.mnd}" data-rundreise=`)).join("")
    : tomtilstand("Ingen rundreiser ennå.", "Rundreisene legges inn for hånd og kommer etter hvert.");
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
  velgData();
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
  // Priskalender (Worker /kalender): valgt uke erstatter månedens pakke
  const kal = kalenderInfo(sted, pakke);
  sisteKal = kal;
  let kalPakke = null;
  if (kal && valgtUke?.nokkel === kal.nokkel) {
    const st = kalender.get(kal.nokkel);
    const u = st?.uker?.find((x) => (x.week || x.out) === valgtUke.id);
    if (u) kalPakke = medKalenderFly(sted, sok, data, kal.flyLengde, { ...u, fra: kal.fra, til: kal.til, checked: st.checked, source: st.source });
  }
  // Via Oslo: sjekk tidene (Worker /viaoslo). Finnes ingen kombinasjon med nok tid i Oslo,
  // regnes pakken på nytt uten via Oslo (vanlig tilbud), med en merknad.
  let viaStatus = null;
  if (!kalPakke && pakke.fly?.via) {
    const vn = viaNokkel(sted, pakke);
    const v = vn ? fersk.get(vn) : null;
    if (vn && !v) { hentVia(vn, sted); viaStatus = { status: "henter" }; }
    else if (v?.status === "ok" && pakke.fly.vanligPris != null && v.svar.price > pakke.fly.vanligPris) {
      // Med sjekkede tider ble via Oslo dyrere enn vanlig billett: bruk vanlig billett
      viaStatus = { status: "dyrere", viaPris: v.svar.price, vanligPris: pakke.fly.vanligPris, fra: pakke.fly.fra };
      pakke = regnPakke(sted, pakke.mnd, { ...sok, viaosl: false }, data);
    } else if (v?.status === "ok") pakke = medViaFersk(sted, pakke, sok, data, v.svar);
    else if (v?.status === "ingen") {
      const vanlig = regnPakke(sted, pakke.mnd, { ...sok, viaosl: false }, data);
      viaStatus = { status: "ingen", grunn: v.grunn, viaPris: pakke.fly.pris, fra: pakke.fly.fra };
      pakke = vanlig;
    } else if (v) viaStatus = v;
  }
  // Fersk flypris fra Worker for akkurat disse datoene
  let ferskStatus = null, bussNei = null;
  let nokkel = kalPakke || pakke.fly?.via ? null : ferskNokkel(sted, pakke);
  if (kalPakke) pakke = kalPakke;
  const rundreiser = rundreiserFor(sted, pakke);
  if (!kalPakke && nokkel) {
    const f = fersk.get(nokkel);
    if (!f) { hentFersk(nokkel, sted, pakke); ferskStatus = { status: "henter" }; }
    else {
      ferskStatus = f;
      if (f.status === "ok") {
        const ny = medFerskFly(sted, pakke, sok, data, f.svar);
        if (ny.fly?.bakke?.tider === "nei") {
          // De ferske flytidene passer ikke med bussen: regn uten buss og hent fersk pris for den turen
          bussNei = { fra: ny.fly.fra, pris: ny.fly.pris + ny.fly.bakke.pris };
          pakke = regnPakke(sted, pakke.mnd, { ...sok, buss: false }, data);
          nokkel = pakke.fly?.via ? null : ferskNokkel(sted, pakke);
          const g = nokkel ? fersk.get(nokkel) : null;
          if (nokkel && !g) { hentFersk(nokkel, sted, pakke); ferskStatus = { status: "henter" }; }
          else {
            ferskStatus = g;
            if (g?.status === "ok") pakke = medFerskFly(sted, pakke, { ...sok, buss: false }, data, g.svar);
          }
        } else pakke = ny;
      }
    }
  }
  const innhold = $("#detalj-innhold");
  const varAapen = !boks.hidden;
  const rull = boks.scrollTop;
  const bilder = gyldigeBilder(sted);
  if (bildeNr >= bilder.length) bildeNr = 0;
  innhold.innerHTML = detalj(sted, pakke, aar, sok, data, lagret, ferskStatus, { bildeNr, kalender: kal, rundreiser, workerPaa: !!WORKER, via: viaStatus, bussNei });
  observerKalender();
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
    if (mnd && !mnd.disabled) { detaljMnd = mnd.dataset.mnd; valgtUke = null; lagre(); visDetalj(); return; }
    const uke = e.target.closest("[data-uke]");
    if (uke) { velgUke(uke); return; }
    if (e.target.closest("[data-kalender-nullstill]")) { valgtUke = null; visDetalj(); return; }
    if (e.target.closest("[data-kalender-igjen]")) { if (sisteKal) { kalender.delete(sisteKal.nokkel); hentKalender(sisteKal); } return; }
    const rr = e.target.closest("[data-rr-pris]");
    if (rr) { hentRundreise(rr.dataset.rrPris); return; }
    const bla = e.target.closest("[data-bla]");
    if (bla) { visBilde(bildeNr + Number(bla.dataset.bla)); return; }
    const niv = e.target.closest("[data-nivaa]");
    if (niv) { sok.nivaa = niv.dataset.nivaa; oppdater(); return; }
    if (e.target.closest("[data-medopphold]")) { sok.opphold = true; oppdater(); return; }
    const bilde = e.target.closest("[data-bilde]");
    if (bilde) { visBilde(Number(bilde.dataset.bilde)); return; }
    if (e.target.closest("[data-del]")) return del();
  });

  // Sveip i galleriet (mobil)
  let start = null;
  boks.addEventListener("touchstart", (e) => {
    const g = e.target.closest(".galleri-hoved");
    start = g && e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : null;
  }, { passive: true });
  boks.addEventListener("touchend", (e) => {
    if (!start) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - start.x, dy = t.clientY - start.y;
    start = null;
    if (Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.3) visBilde(bildeNr + (dx < 0 ? 1 : -1));
  }, { passive: true });
}

// ---------- Bildegalleri ----------

function visBilde(nr) {
  const sted = aapen && data.steder.find((s) => s.id === aapen);
  const bilder = sted ? gyldigeBilder(sted) : [];
  if (bilder.length < 2) return;
  bildeNr = ((nr % bilder.length) + bilder.length) % bilder.length;
  const b = bilder[bildeNr];
  const img = $("#galleri-img");
  if (!img) return;
  img.style.animation = "none";
  void img.offsetWidth; // start toningen på nytt
  img.style.animation = "";
  img.src = b.url;
  img.alt = b.alt || sted.name;
  $("#galleri-kred").innerHTML = kreditering(b);
  const teller = $("#galleri-teller");
  if (teller) teller.textContent = `${bildeNr + 1} / ${bilder.length}`;
  $$("#detalj [data-bilde]").forEach((x) => x.setAttribute("aria-pressed", String(Number(x.dataset.bilde) === bildeNr)));
  // Last neste bilde i bakgrunnen, så blaingen går raskt
  const neste = bilder[(bildeNr + 1) % bilder.length];
  if (neste) new Image().src = neste.url;
}

// ---------- Priskalender (Worker /kalender) ----------

const KAL_LENGDER = ["helg", "helg-tor", "helg-man", "hverdag", "uke", "uke-hverdag"];

function kalenderInfo(sted, p) {
  if (!WORKER || !sted.airports?.[0]) return null;
  const fra = p?.fly?.fra ?? sok.fra[0];
  const flyLengde = KAL_LENGDER.includes(p?.flyLengde) ? p.flyLengde : sok.lengde === "helg" ? "helg" : "uke";
  const maksStopp = sok.stopp2 ? 2 : 1;
  const til = p?.fly?.til ?? sted.airports[0];
  const nokkel = [fra, til, flyLengde, maksStopp, veskeKode()].join("|");
  const st = kalender.get(nokkel);
  return {
    nokkel, fra, til, flyLengde, maksStopp,
    status: st?.status ?? "venter", uker: st?.uker ?? [], checked: st?.checked ?? null, source: st?.source ?? null,
    valgt: valgtUke?.nokkel === nokkel ? valgtUke.id : null,
  };
}

const veskeKode = () => (sok.veske ? "1" : "0");
const gyldigDato = (d) => (typeof d === "string" && /^\d{4}-\d{2}-\d{2}/.test(d) ? d.slice(0, 10) : null);

const gyldigTid = (t) => (typeof t === "string" && /^\d{2}:\d{2}$/.test(t) ? t : null);

function normUke(u) {
  if (!u || typeof u !== "object") return null;
  const out = gyldigDato(u.out ?? u.ut), back = gyldigDato(u.back ?? u.hjem);
  const pris = Number(u.price ?? u.pris);
  return {
    week: typeof u.week === "string" ? u.week : typeof u.uke === "string" ? u.uke : null,
    out, back,
    price: pris > 0 && out && back ? Math.round(pris) : null,
    stops: Number.isFinite(Number(u.stops)) && u.stops != null ? Number(u.stops) : null,
    airline: typeof u.airline === "string" ? u.airline : "",
    durationMin: Number(u.durationMin) > 0 ? Number(u.durationMin) : null,
    dep: gyldigTid(u.dep), arr: gyldigTid(u.arr), arrDay: Number(u.arrDay) || 0,
    url: typeof u.url === "string" ? u.url : null,
  };
}

async function hentKalender(k) {
  if (!k || kalender.get(k.nokkel)?.status === "henter") return;
  kalender.set(k.nokkel, { status: "henter" });
  const q = new URLSearchParams({ fra: k.fra, til: k.til, lengde: k.flyLengde, uker: "12", maksStopp: String(k.maksStopp) });
  const uten = hentApi(`${WORKER}/kalender?${q}&veske=1`, { timeout: 12000 });
  const bareVeske = k.nokkel.endsWith("|1");
  const r = await (bareVeske ? uten : hentApi(`${WORKER}/kalender?${q}`, { timeout: 12000 }));
  // Med kabinkoffert: samme uke uten koffert pluss selskapets eget gebyr, når det blir billigere
  const utenUker = bareVeske ? [] : ((await uten).json?.weeks ?? []).map(normUke).filter(Boolean);
  const j = r.json;
  const raa = Array.isArray(j?.weeks) ? j.weeks : Array.isArray(j?.uker) ? j.uker : null;
  if (!r.ok || !raa) kalender.set(k.nokkel, { status: "feil" });
  else {
    const idag = isoDato(new Date());
    const uker = raa.map(normUke).map((u) => (u?.week ? billigsteKoffert(u, utenUker.find((x) => x.week === u.week && x.price), data.kabin) : u)).filter((u) => u && (u.week || u.out)).filter((u) => !u.out || u.out >= idag).slice(0, 12);
    kalender.set(k.nokkel, { status: "ok", uker, checked: gyldigDato(j.checked), source: typeof j.source === "string" ? j.source : null });
  }
  if (aapen && sisteKal?.nokkel === k.nokkel) visDetalj();
}

function observerKalender() {
  kalObs?.disconnect();
  kalObs = null;
  const el = $("#d-kalender");
  if (!el || !sisteKal || sisteKal.status !== "venter") return;
  const k = sisteKal;
  if (!("IntersectionObserver" in window)) { hentKalender(k); return; }
  kalObs = new IntersectionObserver((e) => {
    if (!e.some((x) => x.isIntersecting)) return;
    kalObs?.disconnect();
    kalObs = null;
    hentKalender(k);
  }, { root: $("#detalj"), rootMargin: "300px 0px" });
  kalObs.observe(el);
}

function velgUke(knapp) {
  const nokkel = knapp.closest("[data-kalender]")?.dataset.kalender;
  const id = knapp.dataset.uke;
  if (!nokkel || !id) return;
  valgtUke = valgtUke?.nokkel === nokkel && valgtUke.id === id ? null : { nokkel, id };
  visDetalj();
  if (!valgtUke) return;
  const u = kalender.get(nokkel)?.uker?.find((x) => (x.week || x.out) === id);
  if (u?.out) melding(`Pakken er regnet for ${ukedag(u.out)} ${periode(u.out, u.back)}`);
  // På smal skjerm ligger pakken over kalenderen: vis totalen
  if (matchMedia("(max-width: 760px)").matches) $("#detalj .pakken-total")?.scrollIntoView({ behavior: "smooth", block: "center" });
}

// ---------- Rundreiser (Worker /rundreise) ----------

function rundreiserFor(sted, p) {
  const rr = (data.rundreiser ?? []).filter((r) => r.fra === sted.id || r.til === sted.id);
  if (!rr.length) { sisteRundreiser = []; return []; }
  const fra = p?.fly?.bakke?.bosted ?? p?.fly?.fra ?? sok.fra[0]; // rundreisen regnes hjemmefra, uten buss
  const grense = leggTilDager(isoDato(new Date()), 3);
  const maks = sok.stopp2 ? 2 : 1;
  sisteRundreiser = rr.map((r) => {
    const ut = p?.ut && p.ut >= grense ? p.ut : standardUt(p?.mnd ?? maanederISok(sok)[0]);
    const a = rundreiseAnslag(r, data, sok, ut);
    if (!a.A || !a.B) return null;
    const nokkel = [r.id, fra, r.inn, r.ut, a.ut, a.hjem, maks, veskeKode()].join("|");
    return { r, a, fra, nokkel, pris: rrPris.get(nokkel) };
  }).filter(Boolean);
  return sisteRundreiser;
}

async function hentRundreise(id) {
  const x = sisteRundreiser.find((y) => y.r.id === id);
  if (!x || !WORKER || rrPris.get(x.nokkel)?.status === "henter") return;
  rrPris.set(x.nokkel, { status: "henter" });
  visDetalj();
  const [, fra, inn, ut, utDato, hjemDato, maks, veske] = x.nokkel.split("|");
  const q = new URLSearchParams({ fra, til: inn, hjemFra: ut, ut: utDato, hjem: hjemDato, maksStopp: maks, fleks: "2", ...(veske === "1" ? { veske } : {}) });
  const r = await hentApi(`${WORKER}/rundreise?${q}`, { timeout: 20000 });
  const j = r.json;
  const pris = Number(j?.price ?? j?.pris);
  if (r.ok && j && !j.error && pris > 0) rrPris.set(x.nokkel, { status: "ok", svar: { ...j, price: pris } });
  else rrPris.set(x.nokkel, { status: r.status === 404 ? "ingen" : "feil" });
  if (aapen) visDetalj();
}

// ---------- Fersk flypris (Worker /fly) ----------

function ferskNokkel(sted, pakke) {
  if (!WORKER || !pakke?.fly || !pakke.ut || !pakke.hjem || !sted.airports?.[0]) return null;
  return [pakke.fly.fra, pakke.fly.til ?? sted.airports[0], pakke.ut, pakke.hjem, sok.stopp2 ? 2 : 1, veskeKode()].join("|");
}

async function hentFersk(nokkel, sted, pakke) {
  fersk.set(nokkel, { status: "henter" });
  const [fra, til, ut, hjem, maks, veske] = nokkel.split("|");
  const q = new URLSearchParams({ fra, til, ut, hjem, maksStopp: maks, ...(veske === "1" ? { veske } : {}) });
  const hent = async (ekstra = "") => {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 8000);
    try {
      const r = await fetch(`${WORKER}/fly?${q}${ekstra}`, { signal: ctl.signal });
      // 404 = Kiwi fant ingen reise for datoene («ingen»), ikke en feil
      return r.ok ? await r.json() : r.status === 404 ? { ingen: true } : { error: `HTTP ${r.status}` };
    } catch {
      return { error: "tidsavbrudd" };
    } finally {
      clearTimeout(t);
    }
  };
  let svar;
  if (veske === "1") svar = await hent();
  else {
    // Med kabinkoffert: også prisen uten, pluss selskapets eget gebyr. Den billigste vises
    const [med, uten] = await Promise.all([hent(), hent("&veske=1")]);
    svar = billigsteKoffert(med, uten, data.kabin);
  }
  const ok = svar && !svar.error && Number(svar.price) > 0;
  fersk.set(nokkel, ok ? { status: "ok", svar: { ...svar, price: Number(svar.price), dep: gyldigTid(svar.dep), arr: gyldigTid(svar.arr) } } : { status: svar && !svar.error ? "ingen" : "feil" });
  // Oppdater bare hvis samme pakke fortsatt vises
  if (aapen === sted.id) visDetalj();
}

// ---------- Via Oslo (Worker /viaoslo) ----------

function viaNokkel(sted, pakke) {
  if (!WORKER || !pakke?.fly?.via || !pakke.ut || !pakke.hjem || !sted.airports?.[0]) return null;
  return ["via", pakke.fly.fra, pakke.fly.til ?? sted.airports[0], pakke.ut, pakke.hjem, sok.stopp2 ? 2 : 1, veskeKode()].join("|");
}

async function hentVia(nokkel, sted) {
  fersk.set(nokkel, { status: "henter" });
  const [, fra, til, ut, hjem, maks, veske] = nokkel.split("|");
  const q = new URLSearchParams({ fra, til, ut, hjem, maksStopp: maks, ...(veske === "1" ? { veske } : {}) });
  const r = await hentApi(`${WORKER}/viaoslo?${q}`, { timeout: 20000 });
  const j = r.json;
  if (r.ok && j && !j.error && Number(j.price) > 0 && Array.isArray(j.legs) && j.legs.length === 4) {
    fersk.set(nokkel, { status: "ok", svar: { ...j, price: Number(j.price) } });
  } else if (r.status === 404 && j?.error) {
    fersk.set(nokkel, { status: "ingen", grunn: typeof j.reason === "string" ? j.reason : null });
  } else {
    fersk.set(nokkel, { status: "feil" });
  }
  if (aapen === sted.id) visDetalj();
}

function aapne(id, mnd = null) {
  for (const [k, v] of fersk) if (v.status === "feil") fersk.delete(k); // prøv igjen ved ny åpning
  for (const [k, v] of kalender) if (v.status === "feil") kalender.delete(k);
  for (const [k, v] of rrPris) if (v.status === "feil") rrPris.delete(k);
  aapen = id;
  detaljMnd = mnd;
  bildeNr = 0;
  valgtUke = null;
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
    if (a) {
      e.preventDefault();
      aapne(a.dataset.aapne, a.dataset.rrMnd || null);
      if (a.dataset.rundreise) {
        // Detaljvisningen kan tegnes på nytt (fersk pris), så elementet hentes først når vi ruller
        const id = CSS.escape(a.dataset.rundreise);
        setTimeout(() => $(`#detalj [data-rr="${id}"]`)?.scrollIntoView({ block: "start" }), 40);
      }
      return;
    }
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
    // Piltaster blar i galleriet når detaljvisningen er åpen (ikke i skjemafelt)
    if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && aapen && !e.altKey && !e.ctrlKey && !e.metaKey
        && !e.target.closest?.("input, textarea, select, .assistent, .aarsgraf")) {
      if (gyldigeBilder(data?.steder.find((s) => s.id === aapen) ?? {}).length > 1) {
        e.preventDefault();
        visBilde(bildeNr + (e.key === "ArrowRight" ? 1 : -1));
      }
    }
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

// ---------- Reiseassistent ----------

const TYPER = ["storby", "strand", "natur", "ski", "kultur"];

function assistentKontekst() {
  const treff = data.steder.length ? beregn().slice(0, 40) : [];
  return {
    idag: isoDato(new Date()),
    filtre: {
      naar: sok.naar, lengde: sok.lengde, helg: sok.lengde === "helg" ? sok.helg : null, ukedag: sok.lengde === "helg" ? null : sok.ukedag, buss: sok.buss, bo: sok.bo,
      typer: sok.typer, regioner: sok.regioner, fra: sok.fra, reisende: sok.reisende, rom: sok.rom,
      hotell: sok.hotell, budsjett: sok.budsjett, direkte: sok.direkte, stopp2: sok.stopp2, viaosl: sok.viaosl, veske: sok.veske,
      opphold: sok.opphold, ung: sok.ung, sort: sok.sort, bareLagret: visLagret,
    },
    valg: {
      naar: [...Object.keys(AARSTIDER), "mnd:YYYY-MM"], lengde: Object.keys(LENGDER), helg: Object.keys(HELG), ukedag: Object.keys(UKEDAG_VALG), bo: Object.keys(BOTYPER), typer: TYPER,
      regioner: REGIONER, fra: Object.keys(FLYPLASSER), hotell: Object.keys(HOTELLNIVAA), sort: ["pris", "vaer", "verdi"],
    },
    treff: treff.map(({ sted: s, pakke: p }) => ({
      id: s.id, navn: s.name, land: s.country, region: s.region, typer: s.types,
      total: p.total != null ? Math.round(p.total) : null, ca: p.ca || undefined,
      fly: p.deler.fly != null ? Math.round(p.deler.fly) : null,
      buss: p.fly?.bakke ? `${p.fly.bakke.bosted}–${p.fly.fra} ${Math.round(p.deler.bakke)} kr` : undefined,
      hotell: p.deler.hotell != null ? Math.round(p.deler.hotell) : null, bo: p.bo,
      maaned: p.mnd, ut: p.ut, hjem: p.hjem, netter: p.netter,
      fraFlyplass: p.fly?.fra ?? null, tilFlyplass: p.fly?.til ?? null, stopp: p.fly?.stopp ?? null, flytid: p.fly?.minutter ?? null,
      viaOslo: p.fly?.via ? "egne billetter, bytte i Oslo" : undefined,
      temp: p.klima?.tmax != null ? Math.round(p.klima.tmax) : null,
      sol: p.klima?.sunHours != null ? Math.round(p.klima.sunHours * 10) / 10 : null,
      sesong: p.sesong,
    })),
    rundreiser: data.rundreiser.map((r) => ({ id: r.id, fra: r.fra, til: r.til, forslag: r.forslag, netter: r.netter, sesong: r.sesong })),
  };
}

function assistentSted(id) {
  const s = data.steder.find((x) => x.id === id);
  if (!s) return null;
  const v = vurderSted(s, { ...sok, typer: [], regioner: [], budsjett: null }, data);
  const b = s.images?.[0];
  return { id: s.id, name: s.name, country: s.country, thumb: b?.thumb || b?.url || null, total: v?.pakke?.total ?? null, ca: !!v?.pakke?.ca };
}

// Filtre fra assistenten: bare kjente felt med gyldige verdier brukes. Gir antall felt som ble satt.
function brukFiltre(f) {
  let n = 0;
  const sett = (k, v) => { sok[k] = v; n++; };
  const liste = (v) => (Array.isArray(v) ? v : typeof v === "string" && v ? v.split(",") : []).map((x) => String(x).trim());
  const tolv = tolvMnd();
  let naar = f.naar ?? f.maaned ?? f.mnd ?? null;
  if (typeof naar === "string") {
    naar = naar.trim();
    if (/^\d{4}-\d{2}$/.test(naar)) naar = `mnd:${naar}`;
    if (AARSTIDER[naar] || (naar.startsWith("mnd:") && tolv.includes(naar.slice(4)))) sett("naar", naar);
  }
  if (["helg", "uke", "touker"].includes(f.lengde)) sett("lengde", f.lengde);
  if (HELG[f.helg]) sett("helg", f.helg);
  if (UKEDAG_VALG[f.ukedag]) sett("ukedag", f.ukedag);
  if (BOTYPER[f.bo]) sett("bo", f.bo);
  if (f.typer != null) { const t = liste(f.typer).filter((x) => TYPER.includes(x)); sett("typer", t); }
  if (f.regioner != null) { const r = liste(f.regioner).filter((x) => REGIONER.includes(x)); sett("regioner", r); }
  if (f.fra != null) { const fr = liste(f.fra).map((x) => x.toUpperCase()).filter((x) => FLYPLASSER[x]); if (fr.length) sett("fra", fr); }
  const heltall = (v, min, max) => { const x = parseInt(v, 10); return Number.isFinite(x) ? Math.min(max, Math.max(min, x)) : null; };
  if (heltall(f.reisende, 1, 6) != null) sett("reisende", heltall(f.reisende, 1, 6));
  if (heltall(f.rom, 1, 3) != null) sett("rom", Math.min(heltall(f.rom, 1, 3), sok.reisende));
  if (HOTELLNIVAA[f.hotell]) sett("hotell", f.hotell);
  const maks = f.budsjett ?? f.maks;
  if (maks === null) sett("budsjett", null);
  else if (heltall(maks, 1000, 10000000) != null) sett("budsjett", heltall(maks, 1000, 10000000));
  for (const k of ["direkte", "stopp2", "opphold", "ung", "viaosl", "buss", "veske"]) if (typeof f[k] === "boolean") sett(k, f[k]);
  if (["pris", "vaer", "verdi"].includes(f.sort)) sett("sort", f.sort);
  if (!n) return 0;
  visLagret = false;
  if (f.rundreiser === true && data.rundreiser.length) sok.vis = "rundreiser";
  else if (sok.vis === "rundreiser") sok.vis = "liste";
  if (aapen) { aapen = null; detaljMnd = null; skjulDetalj(); }
  $("#egen-tid").dataset.aapen = sok.naar.startsWith("mnd:") ? "1" : "";
  oppdater();
  melding("Filtrene fra assistenten er brukt");
  $("#resultater").scrollIntoView({ behavior: "smooth", block: "start" });
  return n;
}

async function start() {
  fraUrl();
  byggSkjema();
  koblSkjema();
  koblDetalj();
  koblFelles();
  const [d, w] = await Promise.all([lastAlt(), workerUrl()]);
  dataMed = d;
  velgData();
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
  if (sok.vis === "rundreiser" && !data.rundreiser.length) sok.vis = "liste";
  startAssistent({ worker: WORKER, kontekst: assistentKontekst, sted: assistentSted, brukFiltre, aapne });
  oppdater();
  if (listeId) {
    if (fraLenke === listeId) { visLagret = true; oppdater(); }
    synkListe();
  }
}

start();
