// Små formateringshjelpere (norsk bokmål).

const MND_KORT = ["jan.", "feb.", "mars", "apr.", "mai", "juni", "juli", "aug.", "sep.", "okt.", "nov.", "des."];
const MND_LANG = ["januar", "februar", "mars", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "desember"];
const MND_BOKSTAV = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];

export const mndKort = (m) => MND_KORT[m - 1];
export const mndLang = (m) => MND_LANG[m - 1];
export const mndBokstav = (m) => MND_BOKSTAV[m - 1];

// 12450 -> "12 450"  (smalt mellomrom som tusenskille)
export function tall(n) {
  if (n == null || !isFinite(n)) return "–";
  return Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
}
export const kr = (n) => `${tall(n)} kr`;

export function desimal(n, d = 1) {
  if (n == null || !isFinite(n)) return "–";
  return n.toFixed(d).replace(".", ",");
}

// "2027-03" -> {aar, mnd}
export function delMnd(key) {
  const [a, m] = key.split("-").map(Number);
  return { aar: a, mnd: m };
}
export const mndNokkel = (aar, mnd) => `${aar}-${String(mnd).padStart(2, "0")}`;

export function datoFra(iso) {
  const [a, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(a, m - 1, d);
}
export function isoDato(dato) {
  return `${dato.getFullYear()}-${String(dato.getMonth() + 1).padStart(2, "0")}-${String(dato.getDate()).padStart(2, "0")}`;
}
export function leggTilDager(iso, n) {
  const d = datoFra(iso);
  d.setDate(d.getDate() + n);
  return isoDato(d);
}
export function dagerMellom(a, b) {
  return Math.round((datoFra(b) - datoFra(a)) / 86400000);
}

// "2027-03-12","2027-03-14" -> "12.–14. mars"
export function periode(ut, hjem) {
  if (!ut) return "";
  const a = datoFra(ut), b = hjem ? datoFra(hjem) : null;
  if (!b) return `${a.getDate()}. ${mndKort(a.getMonth() + 1)}`;
  if (a.getMonth() === b.getMonth()) return `${a.getDate()}.–${b.getDate()}. ${mndKort(b.getMonth() + 1)}`;
  return `${a.getDate()}. ${mndKort(a.getMonth() + 1)} – ${b.getDate()}. ${mndKort(b.getMonth() + 1)}`;
}

const UKEDAG = ["søn.", "man.", "tir.", "ons.", "tor.", "fre.", "lør."];
export function ukedag(iso) {
  return UKEDAG[datoFra(iso).getDay()];
}

// Alder på en pris: "sjekket i dag", "i går", "for 3 dager siden"
export function alder(iso, idag = new Date()) {
  if (!iso) return "";
  const t = new Date(idag.getFullYear(), idag.getMonth(), idag.getDate());
  const n = Math.round((t - datoFra(iso)) / 86400000);
  if (n <= 0) return "sjekket i dag";
  if (n === 1) return "sjekket i går";
  if (n < 14) return `sjekket for ${n} dager siden`;
  if (n < 60) return `sjekket for ${Math.round(n / 7)} uker siden`;
  return `sjekket ${datoFra(iso).getDate()}. ${mndKort(datoFra(iso).getMonth() + 1)}`;
}

export function tidspunkt(isoTid) {
  if (!isoTid) return "";
  const d = new Date(isoTid);
  if (isNaN(d)) return "";
  const kl = `${String(d.getHours()).padStart(2, "0")}.${String(d.getMinutes()).padStart(2, "0")}`;
  return `${d.getDate()}. ${mndKort(d.getMonth() + 1)} kl. ${kl}`;
}

export function varighet(min) {
  if (!min) return "";
  const t = Math.floor(min / 60), m = min % 60;
  return m ? `${t} t ${m} min` : `${t} t`;
}

export const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
