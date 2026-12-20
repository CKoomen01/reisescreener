// Henter JSON-filene. Ekte data ligger i data/, eksempeldata i data/eksempel/ (kun med ?eksempel i URL-en).

export const EKSEMPEL = new URLSearchParams(location.search).has("eksempel");
const MAPPE = EKSEMPEL ? "data/eksempel/" : "data/";

async function hent(navn) {
  try {
    const svar = await fetch(`${MAPPE}${navn}.json`, { cache: "no-cache" });
    if (!svar.ok) return null;
    return await svar.json();
  } catch {
    return null;
  }
}

export async function lastAlt() {
  const [destinasjoner, fly, hotell, historikk, status] = await Promise.all(
    ["destinasjoner", "fly", "hotell", "historikk", "status"].map(hent)
  );
  return {
    eksempel: EKSEMPEL,
    steder: destinasjoner?.destinations ?? [],
    fly: fly?.routes ? fly : null,
    hotell: hotell?.cities ? hotell : null,
    historikk: historikk ?? null,
    status: status ?? null,
  };
}
