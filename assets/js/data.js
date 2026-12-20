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
  const [destinasjoner, fly, hotell, historikk, status, rabatter, bagasje] = await Promise.all([
    ...["destinasjoner", "fly", "hotell", "historikk", "status"].map((n) => hent(n)),
    hent("rabatter", "data/"), // rabattlista er lik for ekte data og eksempeldata
    hent("bagasje").then((b) => b ?? (EKSEMPEL ? hent("bagasje", "data/") : null)), // bagasjepriser per selskap (kan mangle)
  ]);
  return {
    eksempel: EKSEMPEL,
    steder: destinasjoner?.destinations ?? [],
    fly: fly?.routes ? fly : null,
    hotell: hotell?.cities ? hotell : null,
    historikk: historikk ?? null,
    status: status ?? null,
    rabatter: rabatter ?? null,
    bagasje: bagasje?.selskaper ? bagasje : null,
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
