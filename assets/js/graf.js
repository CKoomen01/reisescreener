// 12-måneders søylegraf (HTML/CSS, uten bibliotek).

import { delMnd, mndKort, kr, desimal, tall } from "./format.js";

const SESONGNAVN = ["frarådes", "greit", "bra", "best"];

// mnder: [{mnd:"2027-03", total, ca, sesong}], valgt: "2027-03"
export function aarsgraf(mnder, valgt) {
  const med = mnder.filter((m) => m.total != null);
  if (!med.length) return `<p class="graf-tom">Ingen priser for de neste 12 månedene ennå.</p>`;
  const maks = Math.max(...med.map((m) => m.total));
  const billigst = med.reduce((a, b) => (b.total < a.total ? b : a));

  const kolonner = mnder.map((m) => {
    const { mnd } = delMnd(m.mnd);
    const erBillig = m === billigst;
    const erValgt = m.mnd === valgt;
    const klasse = ["kol", erBillig && "billigst", erValgt && "valgt", m.ca && "ca", m.sesong === 0 && "frarades", m.total == null && "mangler"]
      .filter(Boolean).join(" ");
    const hoyde = m.total != null ? Math.max(3, (m.total / maks) * 100) : 0;
    const tittel = m.total != null
      ? `${mndKort(mnd)}: ${m.ca ? "ca. " : ""}${kr(m.total)}, sesong ${SESONGNAVN[m.sesong] ?? ""}`
      : `${mndKort(mnd)}: ingen pris`;
    const sesong = [1, 2, 3].map((n) => `<i class="${m.sesong >= n ? "paa" : ""}"></i>`).join("");
    return `<button type="button" class="${klasse}" data-mnd="${m.mnd}" title="${tittel}" aria-label="${tittel}" ${m.total == null ? "disabled" : ""}>
      <span class="kol-tall">${m.total != null ? desimal(m.total / 1000, m.total < 100000 ? 1 : 0) : ""}</span>
      <span class="kol-ramme"><span class="kol-fyll" style="height:${hoyde}%"></span></span>
      <span class="kol-mnd">${mndKort(mnd).replace(".", "")}</span>
      <span class="kol-sesong" aria-hidden="true">${sesong}</span>
    </button>`;
  }).join("");

  return `<div class="aarsgraf" role="group" aria-label="Totalpris per måned">${kolonner}</div>`;
}

// Liten SVG-linje over målte priser: punkter [["2026-12-20", 5258], …] (sortert eller ikke).
// Laveste punkt er uthevet, siste punkt er mørkt.
export function prislinje(punkter, tittel = "Prisutvikling") {
  const p = (punkter ?? [])
    .filter((x) => Array.isArray(x) && typeof x[0] === "string" && Number(x[1]) > 0)
    .map((x) => [x[0], Number(x[1])])
    .sort((a, b) => (a[0] < b[0] ? -1 : 1));
  if (p.length < 2) return "";
  const W = 270, H = 90, V = 42, Hoy = 6, T = 10, B = 20;
  const t0 = Date.parse(p[0][0]), t1 = Date.parse(p[p.length - 1][0]);
  const spenn = Math.max(1, t1 - t0);
  const verdier = p.map((x) => x[1]);
  let lo = Math.min(...verdier), hi = Math.max(...verdier);
  if (hi === lo) { lo *= 0.9; hi *= 1.1; }
  const marg = (hi - lo) * 0.12;
  lo -= marg; hi += marg;
  const x = (d) => V + ((Date.parse(d) - t0) / spenn) * (W - V - Hoy);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const sti = p.map((q, i) => `${i ? "L" : "M"}${x(q[0]).toFixed(1)},${y(q[1]).toFixed(1)}`).join(" ");
  const minI = verdier.indexOf(Math.min(...verdier));
  const maksV = Math.max(...verdier), minV = Math.min(...verdier);
  const dato = (d) => { const [, m, dd] = d.split("-").map(Number); return `${dd}. ${mndKort(m)}`; };
  const prikker = p.map((q, i) => {
    const kl = i === minI ? "pl-min" : i === p.length - 1 ? "pl-siste" : "pl-punkt";
    return `<circle class="${kl}" cx="${x(q[0]).toFixed(1)}" cy="${y(q[1]).toFixed(1)}" r="${i === minI || i === p.length - 1 ? 3.6 : 2.2}"><title>${dato(q[0])}: ${kr(q[1])}</title></circle>`;
  }).join("");
  return `<svg class="prislinje" viewBox="0 0 ${W} ${H}" role="img" aria-label="${tittel}: ${p.length} målinger fra ${dato(p[0][0])} til ${dato(p[p.length - 1][0])}">
    <line class="pl-akse" x1="${V}" x2="${W - Hoy}" y1="${H - B}" y2="${H - B}"/>
    <line class="pl-hjelp" x1="${V}" x2="${W - Hoy}" y1="${y(maksV).toFixed(1)}" y2="${y(maksV).toFixed(1)}"/>
    <line class="pl-hjelp" x1="${V}" x2="${W - Hoy}" y1="${y(minV).toFixed(1)}" y2="${y(minV).toFixed(1)}"/>
    <text class="pl-y" x="${V - 6}" y="${(y(maksV) + 3.5).toFixed(1)}" text-anchor="end">${tall(maksV)}</text>
    <text class="pl-y" x="${V - 6}" y="${(y(minV) + 3.5).toFixed(1)}" text-anchor="end">${tall(minV)}</text>
    <path class="pl-linje" d="${sti}"/>
    ${prikker}
    <text class="pl-x" x="${V}" y="${H - 5}">${dato(p[0][0])}</text>
    <text class="pl-x" x="${W - Hoy}" y="${H - 5}" text-anchor="end">${dato(p[p.length - 1][0])}</text>
  </svg>`;
}
