// Europakart med totalpris per reisemål. Leaflet lastes fra unpkg første gang kartet vises.

import { esc, tall } from "./format.js";

const LEAFLET_CSS = { href: "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css", integrity: "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" };
const LEAFLET_JS = { src: "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js", integrity: "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" };
// CARTO light_all krever nå API-nøkkel (svarer med «API KEY REQUIRED»-fliser), så vi bruker
// OpenStreetMap sine standardfliser, gjort rolige med CSS-filter (.leaflet-tile-pane i stil.css).
const FLISER = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const KREDIT = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>-bidragsytere';

let lasting = null;
let kart = null;
let lag = null;
let sisteIds = "";
let merker = []; // [{marker, rang}] i prisrekkefølge

function lastLeaflet() {
  if (window.L) return Promise.resolve(window.L);
  lasting ??= new Promise((ok, feil) => {
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = LEAFLET_CSS.href;
    css.integrity = LEAFLET_CSS.integrity;
    css.crossOrigin = "";
    document.head.append(css);
    const js = document.createElement("script");
    js.src = LEAFLET_JS.src;
    js.integrity = LEAFLET_JS.integrity;
    js.crossOrigin = "";
    js.onload = () => (window.L ? ok(window.L) : feil(new Error("Leaflet mangler")));
    js.onerror = () => { lasting = null; js.remove(); feil(new Error("Leaflet lastet ikke")); };
    document.head.append(js);
  });
  return lasting;
}

function etikett(t, rang) {
  const p = t.pakke;
  const pris = p.total != null ? `${p.ca ? "<small>ca.</small>" : ""}${tall(p.total)}` : "–";
  const klasse = ["kart-etikett", p.total == null && "uten", rang < 3 && p.total != null && "topp"].filter(Boolean).join(" ");
  return `<span class="${klasse}"><span class="kart-navn">${esc(t.sted.name)}</span><span class="kart-belop">${pris}</span></span>`;
}

// treff: sortert liste fra app.js; aapne(id) åpner detaljvisningen.
export async function visKart(el, treff, aapne) {
  let L;
  try {
    L = await lastLeaflet();
  } catch {
    el.innerHTML = `<p class="kart-feil">Kartet kunne ikke lastes. Sjekk nettforbindelsen og prøv igjen.</p>`;
    return;
  }
  if (!kart) {
    el.innerHTML = "";
    kart = L.map(el, { zoomSnap: 0.5, minZoom: 3, maxZoom: 11, scrollWheelZoom: false, worldCopyJump: false, attributionControl: true });
    kart.attributionControl.setPrefix(false);
    L.tileLayer(FLISER, { attribution: KREDIT, maxZoom: 19 }).addTo(kart);
    lag = L.layerGroup().addTo(kart);
    kart.setView([50, 10], 4);
    // Musehjul zoomer først etter et klikk i kartet, så siden kan rulles forbi
    kart.on("click", () => kart.scrollWheelZoom.enable());
    kart.on("mouseout", () => kart.scrollWheelZoom.disable());
    kart.on("zoomend moveend resize", rydd);
  }
  // Beholderen kan nettopp ha blitt synlig: mål størrelsen på nytt etter layout
  kart.invalidateSize();
  await new Promise((r) => requestAnimationFrame(r));
  kart.invalidateSize();
  lag.clearLayers();
  merker = [];
  const med = treff.filter((t) => Number.isFinite(t.sted.lat) && Number.isFinite(t.sted.lon));
  const n = med.length;
  med.forEach((t, i) => {
    const ikon = L.divIcon({ className: "kart-merke", html: etikett(t, i), iconSize: [0, 0], iconAnchor: [0, 0] });
    const p = t.pakke;
    const tittel = `${t.sted.name}${p.total != null ? `: ${p.ca ? "ca. " : ""}${tall(p.total)} kr` : ""}`;
    const m = L.marker([t.sted.lat, t.sted.lon], { icon: ikon, title: tittel, alt: tittel, keyboard: true, riseOnHover: true, zIndexOffset: (n - i) * 10 })
      .on("click", () => aapne(t.sted.id))
      .addTo(lag);
    merker.push(m);
  });
  const ids = med.map((t) => t.sted.id).sort().join(",");
  if (ids !== sisteIds && n) {
    sisteIds = ids;
    const grenser = L.latLngBounds(med.map((t) => [t.sted.lat, t.sted.lon]));
    kart.fitBounds(grenser, { padding: [40, 40], maxZoom: 6 });
  }
  rydd();
}

// Prislapper som ville dekket en billigere lapp vises som en prikk (full lapp ved hover/fokus).
// merker er i prisrekkefølge, så de billigste beholder lappen.
function rydd() {
  if (!kart) return;
  const plassert = [];
  for (const m of merker) {
    const el = m.getElement()?.querySelector(".kart-etikett");
    if (!el) continue;
    const pt = kart.latLngToContainerPoint(m.getLatLng());
    const boks = { x1: pt.x - 38, x2: pt.x + 38, y1: pt.y - 30, y2: pt.y };
    const kolliderer = plassert.some((b) => boks.x1 < b.x2 && boks.x2 > b.x1 && boks.y1 < b.y2 && boks.y2 > b.y1);
    el.classList.toggle("prikk", kolliderer);
    if (!kolliderer) plassert.push(boks);
  }
}
