// 12-måneders søylegraf (HTML/CSS, uten bibliotek).

import { delMnd, mndKort, kr, desimal } from "./format.js";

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
