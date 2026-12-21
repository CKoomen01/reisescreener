// Reiseassistent: panel med spørsmål til Worker /assistent. Siste samtale ligger i sessionStorage.
//   startAssistent({ worker, kontekst: () => obj, sted: (id) => {...}|null, brukFiltre: (f) => antall, aapne: (id) => void })

import { esc, tall } from "./format.js";
import { hentApi } from "./data.js";

const NOKKEL = "reisescreener-assistent";
const MAKS_TUR = 6;
const MAKS_KONTEKST = 60000; // tegn i JSON
const EKSEMPLER = [
  "Sol i mars, under 10 000 for to",
  "Langhelg i Norden med fly under 2 timer",
  "Rundreise i Italia i mai",
];

const $ = (s, r = document) => r.querySelector(s);

function lesSamtale() {
  try {
    const s = JSON.parse(sessionStorage.getItem(NOKKEL) || "[]");
    return Array.isArray(s) ? s.slice(-MAKS_TUR) : [];
  } catch {
    return [];
  }
}
function lagreSamtale(s) {
  try { sessionStorage.setItem(NOKKEL, JSON.stringify(s.slice(-MAKS_TUR))); } catch { /* full eller sperret */ }
}

// Svaret er ren tekst: escapes, deretter avsnitt, punktlister og **fet**.
export function formaterSvar(tekst) {
  const fet = (s) => s.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
  return String(tekst ?? "")
    .replace(/\r\n?/g, "\n")
    .trim()
    .split(/\n\s*\n/)
    .map((avsnitt) => {
      const linjer = avsnitt.split("\n").map((l) => l.trim()).filter(Boolean);
      if (!linjer.length) return "";
      if (linjer.every((l) => /^([-*•]|\d+[.)])\s+/.test(l))) {
        const tag = /^\d/.test(linjer[0]) ? "ol" : "ul";
        return `<${tag}>${linjer.map((l) => `<li>${fet(esc(l.replace(/^([-*•]|\d+[.)])\s+/, "")))}</li>`).join("")}</${tag}>`;
      }
      return `<p>${linjer.map((l) => fet(esc(l))).join("<br>")}</p>`;
    })
    .join("");
}

// Krymper treff-lista til konteksten er under grensen.
function kompakt(kontekst) {
  const k = { ...kontekst, treff: [...(kontekst.treff ?? [])] };
  let json = JSON.stringify(k);
  while (json.length > MAKS_KONTEKST && k.treff.length) {
    k.treff.length = Math.max(0, k.treff.length - 5);
    json = JSON.stringify(k);
  }
  if (json.length > MAKS_KONTEKST) { delete k.rundreiser; delete k.samtale; }
  return k;
}

export function startAssistent({ worker, kontekst, sted, brukFiltre, aapne }) {
  const knapp = $("#knapp-assistent");
  const panel = $("#assistent");
  if (!knapp || !panel) return;
  if (!worker) { knapp.hidden = true; panel.hidden = true; return; }
  knapp.hidden = false;

  const samtaleEl = $("#assistent-samtale", panel);
  const skjema = $("#assistent-skjema", panel);
  const felt = $("#assistent-tekst", panel);
  const send = $("button[type=submit]", skjema);
  let samtale = lesSamtale();
  let venter = false;

  $("#assistent-eksempler", panel).innerHTML = EKSEMPLER.map((e) => `<button type="button" data-eksempel="${esc(e)}">${esc(e)}</button>`).join("");

  function stedKort(ids) {
    const kort = (ids ?? []).map((id) => sted(id)).filter(Boolean);
    if (!kort.length) return "";
    return `<ul class="as-steder">${kort.map((s) => `<li><a href="#" data-as-sted="${esc(s.id)}">
      ${s.thumb ? `<img src="${esc(s.thumb)}" alt="" loading="lazy" decoding="async">` : `<span class="as-uten-bilde"></span>`}
      <span class="as-navn">${esc(s.name)}</span>
      <span class="as-info">${esc(s.country)}${s.total != null ? ` · ${s.ca ? "ca. " : ""}${tall(s.total)} kr` : ""}</span>
    </a></li>`).join("")}</ul>`;
  }

  function vis() {
    if (!samtale.length && !venter) {
      samtaleEl.innerHTML = "";
      $("#assistent-eksempler", panel).hidden = false;
      return;
    }
    $("#assistent-eksempler", panel).hidden = samtale.length > 0 || venter;
    samtaleEl.innerHTML = samtale.map((t, i) => `
      <div class="as-tur">
        <p class="as-sporsmal">${esc(t.sporsmal)}</p>
        ${t.feil
          ? `<p class="as-feil">${esc(t.feil)}</p>`
          : `<div class="as-svar">${formaterSvar(t.svar)}</div>
             ${stedKort(t.steder)}
             ${t.filtre && Object.keys(t.filtre).length ? `<button type="button" class="as-filtre" data-as-filtre="${i}">Bruk filtrene</button>` : ""}`}
      </div>`).join("") + (venter ? `<div class="as-tur"><p class="as-venter">Tenker …</p></div>` : "");
    samtaleEl.scrollTop = samtaleEl.scrollHeight;
  }

  async function spor(tekst) {
    const sporsmal = String(tekst ?? "").trim().slice(0, 600);
    if (!sporsmal || venter) return;
    venter = true;
    send.disabled = true;
    samtale.push({ sporsmal, svar: "", steder: [], filtre: null, pending: true });
    vis();
    const k = kompakt({
      ...kontekst(),
      samtale: samtale.filter((t) => !t.pending && !t.feil).slice(-2).map((t) => ({ sporsmal: t.sporsmal, svar: String(t.svar).slice(0, 800) })),
    });
    const r = await hentApi(`${worker}/assistent`, { method: "POST", body: { sporsmal, kontekst: k }, timeout: 45000 });
    const tur = samtale[samtale.length - 1];
    delete tur.pending;
    const j = r.json;
    if (r.ok && j && typeof j.svar === "string" && j.svar.trim()) {
      tur.svar = j.svar;
      tur.steder = Array.isArray(j.steder) ? j.steder.filter((x) => typeof x === "string").slice(0, 8) : [];
      tur.filtre = j.filtre && typeof j.filtre === "object" && !Array.isArray(j.filtre) ? j.filtre : null;
    } else if (r.status === 503 || /ikke satt opp/i.test(j?.error ?? "")) {
      tur.feil = "Assistenten er ikke slått på ennå.";
    } else if (r.status === 429) {
      tur.feil = "For mange spørsmål på kort tid. Vent et minutt og prøv igjen.";
    } else if (r.status === "tidsavbrudd") {
      tur.feil = "Svaret tok for lang tid. Prøv igjen, gjerne med et kortere spørsmål.";
    } else {
      tur.feil = "Fikk ikke svar nå. Prøv igjen om litt.";
    }
    venter = false;
    send.disabled = false;
    lagreSamtale(samtale);
    vis();
  }

  function aapnePanel() {
    panel.hidden = false;
    knapp.setAttribute("aria-expanded", "true");
    document.body.classList.add("assistent-aapen");
    vis();
    requestAnimationFrame(() => { panel.classList.add("inn"); felt.focus({ preventScroll: true }); });
  }
  function lukkPanel() {
    panel.classList.remove("inn");
    panel.hidden = true;
    knapp.setAttribute("aria-expanded", "false");
    document.body.classList.remove("assistent-aapen");
  }

  knapp.addEventListener("click", () => (panel.hidden ? aapnePanel() : lukkPanel()));
  skjema.addEventListener("submit", (e) => {
    e.preventDefault();
    const t = felt.value;
    felt.value = "";
    spor(t);
  });
  felt.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); skjema.requestSubmit(); }
  });
  panel.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.stopPropagation(); lukkPanel(); knapp.focus(); }
  });
  panel.addEventListener("click", (e) => {
    if (e.target.closest("[data-assistent-lukk]")) return lukkPanel();
    if (e.target.closest("[data-assistent-tom]")) { samtale = []; lagreSamtale(samtale); vis(); felt.focus(); return; }
    const eks = e.target.closest("[data-eksempel]");
    if (eks) return spor(eks.dataset.eksempel);
    const s = e.target.closest("[data-as-sted]");
    if (s) { e.preventDefault(); lukkPanel(); aapne(s.dataset.asSted); return; }
    const f = e.target.closest("[data-as-filtre]");
    if (f) {
      const tur = samtale[Number(f.dataset.asFiltre)];
      const n = tur?.filtre ? brukFiltre(tur.filtre) : 0;
      if (n) lukkPanel();
      else f.replaceWith(Object.assign(document.createElement("p"), { className: "as-feil", textContent: "Fant ingen filtre siden kan bruke." }));
    }
  });
}
