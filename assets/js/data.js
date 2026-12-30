// Henter JSON-filene. Ekte data ligger i data/, eksempeldata i data/eksempel/ (kun med ?eksempel i URL-en).

export const EKSEMPEL = new URLSearchParams(location.search).has("eksempel");
const MAPPE = EKSEMPEL ? "data/eksempel/" : "data/";

async function hent(navn, mappe = MAPPE) {
  try {
    const svar = await fetch(`${mappe}${navn}.json`, { cache: "no-cache" });
    if (!svar.ok) return null;
    return await svar.json();
  } catch {
    return null;
  }
}

export async function lastAlt() {
  const [destinasjoner, fly, hotell, historikk, status, rabatter, bagasje, rundreiser, bakke, airbnb, flysjekk, kabinkoffert, litenveske] = await Promise.all([
    ...["destinasjoner", "fly", "hotell", "historikk", "status"].map((n) => hent(n)),
    hent("rabatter", "data/"), // rabattlista er lik for ekte data og eksempeldata
    hent("bagasje").then((b) => b ?? (EKSEMPEL ? hent("bagasje", "data/") : null)), // bagasjepriser per selskap (kan mangle)
    hent("rundreiser").then((r) => r ?? (EKSEMPEL ? hent("rundreiser", "data/") : null)), // kan mangle
    hent("bakke"),  // buss og tog mellom avreiseflyplassene (kan mangle)
    hent("airbnb"), // typiske Airbnb-priser per by (kan mangle)
    hent("flysjekk", "data/"), // stikkprøve av Kiwi mot flyselskapenes egne priser (kan mangle)
    hent("kabinkoffert", "data/"), // flyselskapenes egne gebyr for kabinkoffert (kan mangle)
    hent("litenveske", "data/"), // målt prisforskjell med og uten kabinkoffert (kan mangle)
  ]);
  const steder = destinasjoner?.destinations ?? [];
  const ids = new Set(steder.map((s) => s.id));
  // Rundreiser uten gyldige steder eller flyplasser tas ikke med
  const gyldigeRundreiser = (Array.isArray(rundreiser?.rundreiser) ? rundreiser.rundreiser : [])
    .filter((r) => r && r.id && ids.has(r.fra) && ids.has(r.til) && /^[A-Z]{3}$/.test(r.inn ?? "") && /^[A-Z]{3}$/.test(r.ut ?? ""));
  return {
    eksempel: EKSEMPEL,
    steder,
    fly: fly?.routes ? fly : null,
    hotell: hotell?.cities ? hotell : null,
    historikk: historikk ?? null,
    status: status ?? null,
    rabatter: rabatter ?? null,
    bagasje: bagasje?.selskaper ? bagasje : null,
    rundreiser: gyldigeRundreiser,
    bakke: Array.isArray(bakke?.links) ? bakke : null,
    airbnb: airbnb?.places ? airbnb : null,
    kabin: kabinkoffert?.selskaper ?? {},
    litenveske: litenveske?.selskaper ?? {},
    flysjekk: Array.isArray(flysjekk?.selskaper) ? flysjekk : null,
  };
}

// Worker-adresse fra assets/js/config.js (kan mangle). Tom streng = ingen Worker.
export async function workerUrl() {
  try {
    const m = await import("./config.js");
    return String(m.WORKER_URL ?? "").trim().replace(/\/+$/, "");
  } catch {
    return "";
  }
}

// Kall mot Worker med tidsavbrudd. Gir alltid {ok, status, json}; json er null ved feil.
export async function hentApi(url, { timeout = 12000, method = "GET", body = null } = {}) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeout);
  try {
    const r = await fetch(url, {
      method,
      signal: ctl.signal,
      ...(body != null ? { headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {}),
    });
    const json = await r.json().catch(() => null);
    return { ok: r.ok, status: r.status, json };
  } catch (e) {
    return { ok: false, status: e?.name === "AbortError" ? "tidsavbrudd" : "nett", json: null };
  } finally {
    clearTimeout(t);
  }
}
