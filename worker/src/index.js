// reisescreener-api – Cloudflare Worker (gratisnivå)
//
//   GET /fly?fra=BGO&til=LIS&ut=2027-03-12&hjem=2027-03-14&maksStopp=1
//       Fersk pris fra Kiwi.com sin åpne MCP-server for nøyaktig de datoene
//       (1 voksen, 1 håndbagasje, NOK, samme regler som kode/fly/kiwi.py). Cache 10 min.
//   GET /liste/:id            -> {"ids": [...], "updated": ISO | null}
//   PUT /liste/:id {"ids":[]} -> lagrer felles liste i Workers KV
//   GET /kalender?fra=BGO&til=LIS&lengde=helg&uker=12&maksStopp=1
//       Billigste reise per ISO-uke de neste `uker` ukene (helg/helg-tor/helg-man/uke/hverdag/uke-hverdag). Cache 3 t.
//   GET /rundreise?fra=OSL&til=FCO&hjemFra=NAP&ut=…&hjem=…&maksStopp=1&fleks=0
//       Åpen kjeve som to enveissøk (Kiwi MCP har ikke åpen kjeve). Cache 30 min.
//   GET /viaoslo?fra=SVG&til=VNO&ut=…&hjem=…&maksStopp=1
//       Egne billetter via Oslo: innenlands fra→OSL + OSL→til tur–retur + OSL→fra, minst 2 t 30 min
//       i Oslo begge veier (samme dag). Cache 10 min.
//   POST /assistent {"sporsmal","kontekst"} -> Gemini-svar (secret GEMINI_API_KEY). Spørsmål logges ikke.
//
// CORS: https://ckoomen01.github.io, http://localhost:*, http://127.0.0.1:*

const KIWI_URL = "https://mcp.kiwi.com";
const USER_AGENT = "reisescreener/1.0 (privat hobbyprosjekt; +https://github.com/CKoomen01/reisescreener)";
const CACHE_SEK = 600;
const MAKS_PER_MIN = 60;

const FLYSELSKAP = {
  "Norwegian Air Shuttle": "Norwegian", "Norwegian Air Sweden": "Norwegian",
  "Norwegian Air International": "Norwegian", "Norwegian Air UK": "Norwegian",
  "Scandinavian Airlines": "SAS", "SAS Connect": "SAS", "KLM Royal Dutch Airlines": "KLM",
  "TAP Portugal": "TAP", "TAP Air Portugal": "TAP", "Deutsche Lufthansa": "Lufthansa",
  "Swiss International Air Lines": "Swiss", "Aegean Airlines": "Aegean",
  "Turkish Airlines": "Turkish", "Finnair": "Finnair",
};

// --- hjelpere ---------------------------------------------------------------

function tillattOpphav(origin) {
  if (!origin) return false;
  if (origin === "https://ckoomen01.github.io") return true;
  return /^http:\/\/(localhost|127\.0\.0\.1)(:\d{1,5})?$/.test(origin);
}

function corsHoder(req) {
  const origin = req.headers.get("Origin");
  if (!tillattOpphav(origin)) return {};
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "GET, PUT, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function json(req, data, status = 200, ekstra = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...corsHoder(req), ...ekstra },
  });
}

// Rate-limit per IP: Cloudflare sin rate-limit-binding (BEGRENS), ellers minne i instansen
const treff = new Map();
async function forMange(env, ip) {
  if (env.BEGRENS) {
    try {
      const { success } = await env.BEGRENS.limit({ key: ip });
      return !success;
    } catch { /* faller tilbake til minnet under */ }
  }
  const naa = Date.now();
  const liste = (treff.get(ip) || []).filter((t) => naa - t < 60_000);
  liste.push(naa);
  treff.set(ip, liste);
  if (treff.size > 5000) treff.clear();
  return liste.length > MAKS_PER_MIN;
}

function gyldigDato(s) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s || "")) return null;
  const d = new Date(s + "T00:00:00Z");
  return isNaN(d) || d.toISOString().slice(0, 10) !== s ? null : d;
}

const kiwidato = (s) => `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}`;

function flyselskap(itin) {
  const navn = [];
  for (const leg of [itin.outbound || {}, itin.inbound || {}]) {
    for (const seg of leg.segments || []) {
      const n = FLYSELSKAP[seg.carrierName] || seg.carrierName || seg.carrier;
      if (n && !navn.includes(n)) navn.push(n);
    }
  }
  return navn.length ? navn.slice(0, 2).join(" + ") : null;
}

// Lokale klokkeslett (HH:MM): dep = avgang ut fra avreiseflyplassen, arr = landing hjemme,
// arrDay = 1 bare når hjemreisen lander dagen etter at den gikk. Som klokkeslett() i kode/fly/hent_fly.py.
function klokkeslett(itin) {
  const avgang = itin.outbound?.departureTime || "";
  const fra = itin.inbound?.departureTime || "", til = itin.inbound?.arrivalTime || "";
  const ut = {};
  if (avgang.length >= 16) ut.dep = avgang.slice(11, 16);
  if (til.length >= 16) {
    ut.arr = til.slice(11, 16);
    const dager = Math.round((Date.parse(til.slice(0, 10)) - Date.parse(fra.slice(0, 10))) / 86_400_000);
    if (dager > 0) ut.arrDay = dager;
  }
  return ut;
}

// --- /fly -------------------------------------------------------------------

async function kiwiSok(args) {
  const body = {
    jsonrpc: "2.0", id: 1, method: "tools/call",
    params: { name: "search-flight", arguments: args },
  };
  const r = await fetch(KIWI_URL, {
    method: "POST",
    headers: {
      "User-Agent": USER_AGENT,
      "Accept": "application/json, text/event-stream",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(30_000),
  });
  if (!r.ok) throw new Error(`Kiwi svarte HTTP ${r.status}`);
  let tekst = await r.text();
  if ((r.headers.get("content-type") || "").includes("text/event-stream")) {
    const linjer = tekst.split(/\r?\n/).filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim());
    tekst = linjer.length ? linjer[linjer.length - 1] : "";
  }
  const d = JSON.parse(tekst);
  if (d.error) throw new Error("Kiwi: JSON-RPC-feil");
  const res = d.result || {};
  if (res.isError) throw new Error("Kiwi: verktøyfeil");
  const sc = res.structuredContent || JSON.parse(res.content?.[0]?.text || "{}");
  if (sc.error) throw new Error("Kiwi: søkefeil");
  return sc.itineraries || [];
}

// Antall kabinkofferter i prisen: 1 som standard, 0 med veske=1 (bare liten veske)
const kofferter = (p) => (p.get("veske") === "1" ? 0 : 1);

async function fly(req, url, ctx, env) {
  const p = url.searchParams;
  const fra = (p.get("fra") || "").toUpperCase();
  const til = (p.get("til") || "").toUpperCase();
  const ut = p.get("ut") || "";
  const hjem = p.get("hjem") || "";
  const maksStopp = p.has("maksStopp") ? p.get("maksStopp") : "1";

  if (!/^[A-Z]{3}$/.test(fra)) return json(req, { error: "fra må være en IATA-kode (3 bokstaver)" }, 400);
  if (!/^[A-Z]{3}(,[A-Z]{3}){0,2}$/.test(til) || til.split(",").includes(fra))
    return json(req, { error: "til må være IATA-kode(r) (3 bokstaver, maks 3 kommaseparert)" }, 400);
  if (!/^[0-2]$/.test(maksStopp)) return json(req, { error: "maksStopp må være 0, 1 eller 2" }, 400);
  if (!/^[01]$/.test(p.get("veske") ?? "0")) return json(req, { error: "veske må være 0 eller 1" }, 400);
  const dUt = gyldigDato(ut), dHjem = gyldigDato(hjem);
  if (!dUt || !dHjem) return json(req, { error: "ut og hjem må være datoer (ÅÅÅÅ-MM-DD)" }, 400);
  const iDag = new Date(new Date().toISOString().slice(0, 10) + "T00:00:00Z");
  const dag = 86_400_000;
  if (dUt < iDag || dUt - iDag > 366 * dag) return json(req, { error: "ut må være fra i dag og inntil ett år fram" }, 400);
  if (dHjem < dUt || dHjem - dUt > 30 * dag) return json(req, { error: "hjem må være 0–30 dager etter ut" }, 400);
  const ukjente = [...p.keys()].filter((k) => !["fra", "til", "ut", "hjem", "maksStopp", "veske"].includes(k));
  if (ukjente.length) return json(req, { error: `ukjent parameter: ${ukjente[0]}` }, 400);

  // Cache (Cache API + minne i instansen, fordi Cache API ikke virker på alle workers.dev-oppsett)
  const nokkel = new Request(`https://cache.reisescreener/fly?fra=${fra}&til=${til}&ut=${ut}&hjem=${hjem}&s=${maksStopp}&b=${kofferter(p)}`);
  const cache = caches.default;
  const lagret = minne.get(nokkel.url);
  if (lagret && Date.now() - lagret.t < CACHE_SEK * 1000) return json(req, lagret.data, lagret.status, { "X-Cache": "HIT" });
  const treffCache = await cache.match(nokkel);
  if (treffCache) {
    const data = await treffCache.json();
    return json(req, data, treffCache.status, { "X-Cache": "HIT" });
  }

  const ip = req.headers.get("CF-Connecting-IP") || "ukjent";
  if (await forMange(env, ip)) return json(req, { error: "for mange søk – vent litt" }, 429, { "Retry-After": "60" });

  let itins;
  try {
    itins = await kiwiSok({
      flyFrom: fra, flyTo: til,
      departureDate: kiwidato(ut), departureDateTo: kiwidato(ut),
      returnDate: kiwidato(hjem), returnDateTo: kiwidato(hjem),
      currency: "NOK", locale: "en", adults: 1, adults_hand_bags: [kofferter(p)],
      cabinClass: "M", allow_self_transfer: false, max_sector_stopovers: Number(maksStopp),
      stopover_to: 6, sort: "price",
    });
  } catch (e) {
    return json(req, { error: `fikk ikke svar fra Kiwi.com (${e.message})` }, 502);
  }

  // Kiwi tolker f.eks. OSL som «Oslo by» (Torp/Rygge): krev riktig flyplass og nøyaktige datoer
  const gode = itins.filter((it) => {
    const o = it.outbound || {}, i = it.inbound || {};
    return (o.route || [])[0] === fra && (i.route || []).slice(-1)[0] === fra
      && (o.departureTime || "").slice(0, 10) === ut && (i.departureTime || "").slice(0, 10) === hjem
      && Math.max(o.stops || 0, i.stops || 0) <= Number(maksStopp);
  }).sort((a, b) => a.price - b.price);

  let data, status = 200;
  if (!gode.length) {
    data = { error: "fant ingen reise for de datoene", checked: new Date().toISOString(), source: "Kiwi.com" };
    status = 404;
  } else {
    const it = gode[0], o = it.outbound, i = it.inbound || {};
    data = {
      price: Math.round(Number(it.price)),
      out: o.departureTime.slice(0, 10),
      back: (i.departureTime || "").slice(0, 10) || null,
      stops: Math.max(o.stops || 0, i.stops || 0),
      airline: flyselskap(it),
      durationMin: Math.round((o.durationSeconds || 0) / 60) || null,
      ...klokkeslett(it),
      checked: new Date().toISOString(),
      source: "Kiwi.com",
      url: it.bookingUrl || null,
    };
  }
  minne.set(nokkel.url, { t: Date.now(), data, status });
  if (minne.size > 500) minne.clear();
  ctx.waitUntil(cache.put(nokkel, new Response(JSON.stringify(data), {
    status, headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${CACHE_SEK}` },
  })));
  return json(req, data, status, { "X-Cache": "MISS" });
}
const minne = new Map();

// --- /liste/:id ---------------------------------------------------------------

async function liste(req, id, env) {
  if (!/^[a-z0-9]{12,32}$/.test(id)) return json(req, { error: "id må være 12–32 tegn a–z og 0–9" }, 400);
  const nokkel = `liste:${id}`;
  if (req.method === "GET") {
    const v = await env.LISTER.get(nokkel, "json");
    return json(req, v || { ids: [], updated: null }, 200, { "Cache-Control": "no-store" });
  }
  // PUT
  const ip = req.headers.get("CF-Connecting-IP") || "ukjent";
  if (await forMange(env, ip)) return json(req, { error: "for mange lagringer – vent litt" }, 429, { "Retry-After": "60" });
  if (!(req.headers.get("Content-Type") || "").includes("application/json"))
    return json(req, { error: "Content-Type må være application/json" }, 415);
  const tekst = await req.text();
  if (tekst.length > 16_000) return json(req, { error: "for stor" }, 413);
  let body;
  try { body = JSON.parse(tekst); } catch { return json(req, { error: "ugyldig JSON" }, 400); }
  if (!body || typeof body !== "object" || Array.isArray(body) || !Array.isArray(body.ids)
      || Object.keys(body).some((k) => k !== "ids"))
    return json(req, { error: 'forventer {"ids": [...]}' }, 400);
  if (body.ids.length > 200) return json(req, { error: "maks 200 id-er" }, 400);
  if (!body.ids.every((x) => typeof x === "string" && /^[a-z0-9_-]{1,40}$/.test(x)))
    return json(req, { error: "hver id må være 1–40 tegn a–z, 0–9, - eller _" }, 400);
  const v = { ids: [...new Set(body.ids)], updated: new Date().toISOString() };
  await env.LISTER.put(nokkel, JSON.stringify(v));
  return json(req, v);
}

// --- felles for /kalender og /rundreise -------------------------------------------

const DAG_MS = 86_400_000;
// adults_hand_bags settes per søk med kofferter(p)
const KIWI_GRUNN = {
  currency: "NOK", locale: "en", adults: 1,
  cabinClass: "M", allow_self_transfer: false, stopover_to: 6, sort: "price",
};
const IATA_LISTE = /^[A-Z]{3}(,[A-Z]{3}){0,2}$/;

const iso = (d) => d.toISOString().slice(0, 10);
const plussDager = (d, n) => new Date(d.getTime() + n * DAG_MS);
const iDagUtc = () => new Date(new Date().toISOString().slice(0, 10) + "T00:00:00Z");

function isoUke(d) {
  const t = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
  const dag = t.getUTCDay() || 7;
  t.setUTCDate(t.getUTCDate() + 4 - dag);
  const aar = t.getUTCFullYear();
  const uke = Math.ceil(((t - Date.UTC(aar, 0, 1)) / DAG_MS + 1) / 7);
  return `${aar}-W${String(uke).padStart(2, "0")}`;
}

function ukjentParameter(p, tillatt) {
  return [...p.keys()].find((k) => !tillatt.includes(k)) || null;
}

// Cache med valgfri levetid: minne i instansen + Cache API
const minneLang = new Map();
async function fraCache(nokkelUrl) {
  const m = minneLang.get(nokkelUrl);
  if (m && Date.now() < m.utloper) return m;
  const r = await caches.default.match(new Request(nokkelUrl));
  if (r) return { data: await r.json(), status: r.status };
  return null;
}
function tilCache(ctx, nokkelUrl, data, status, sek) {
  minneLang.set(nokkelUrl, { utloper: Date.now() + sek * 1000, data, status });
  if (minneLang.size > 500) minneLang.clear();
  ctx.waitUntil(caches.default.put(new Request(nokkelUrl), new Response(JSON.stringify(data), {
    status, headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${sek}` },
  })));
}

// Kjører oppgaver med begrenset samtidighet (høflig mot Kiwi)
async function iTur(oppgaver, samtidig) {
  const res = new Array(oppgaver.length);
  let neste = 0;
  async function arbeider() {
    while (neste < oppgaver.length) {
      const i = neste++;
      try { res[i] = { ok: true, v: await oppgaver[i]() }; } catch (e) { res[i] = { ok: false, e }; }
    }
  }
  await Promise.all(Array.from({ length: Math.min(samtidig, oppgaver.length) }, arbeider));
  return res;
}

// --- /kalender ---------------------------------------------------------------------

// Som LENGDER i kode/fly/hent_fly.py. netter = [min, maks]. utOff = avreisedag(er) som dager etter mandag;
// −1 = søndagen før, som da hører til uka reisen faktisk er i.
const KAL_LENGDER = {
  "helg": { netter: [2, 2], ut: "5", hjem: "0", utOff: [4] },        // fre → søn
  "helg-tor": { netter: [3, 3], ut: "4", hjem: "0", utOff: [3] },    // tor → søn
  "helg-man": { netter: [3, 3], ut: "5", hjem: "1", utOff: [4] },    // fre → man
  "uke": { netter: [7, 7], ut: "6,0", hjem: "6,0", utOff: [5, 6] },  // lør/søn → lør/søn
  "hverdag": { netter: [3, 4], ut: "0,1,2", hjem: "3,4,5", utOff: [-1, 0, 1] },                    // søn/man/tir → ons/tor/fre
  "uke-hverdag": { netter: [7, 7], ut: "1,2,3,4,5", hjem: "1,2,3,4,5", utOff: [0, 1, 2, 3, 4] },   // man–fre → man–fre
};

// Uka (ISO) en reise med avreise `ut` og hjemreise `hjem` hører til, eller null hvis ukedager/netter ikke stemmer
function kalenderUke(L, ut, hjem) {
  const dUt = gyldigDato(ut), dHjem = gyldigDato(hjem);
  if (!dUt || !dHjem) return null;
  const netter = (dHjem - dUt) / DAG_MS;
  if (netter < L.netter[0] || netter > L.netter[1]) return null;
  if (!L.ut.split(",").includes(String(dUt.getUTCDay())) || !L.hjem.split(",").includes(String(dHjem.getUTCDay()))) return null;
  return isoUke(L.utOff.includes(-1) && dUt.getUTCDay() === 0 ? plussDager(dUt, 1) : dUt);
}
const KAL_CACHE_SEK = 3 * 3600;
const UKER_PER_KALL = 4;
const MAKS_OPPFOLGING = 12;   // maks ett ekstra kall per uke (16 uker: 4 + 12)

async function kalender(req, url, ctx, env) {
  const p = url.searchParams;
  const fra = (p.get("fra") || "").toUpperCase();
  const til = (p.get("til") || "").toUpperCase();
  const lengde = p.get("lengde") || "helg";
  const uker = p.has("uker") ? p.get("uker") : "12";
  const maksStopp = p.has("maksStopp") ? p.get("maksStopp") : "1";

  if (!/^[A-Z]{3}$/.test(fra)) return json(req, { error: "fra må være en IATA-kode (3 bokstaver)" }, 400);
  if (!IATA_LISTE.test(til) || til.split(",").includes(fra))
    return json(req, { error: "til må være IATA-kode(r) (3 bokstaver, maks 3 kommaseparert)" }, 400);
  if (!Object.hasOwn(KAL_LENGDER, lengde))
    return json(req, { error: `lengde må være en av ${Object.keys(KAL_LENGDER).join(", ")}` }, 400);
  if (!/^\d{1,2}$/.test(uker) || +uker < 1 || +uker > 16) return json(req, { error: "uker må være 1–16" }, 400);
  if (!/^[0-2]$/.test(maksStopp)) return json(req, { error: "maksStopp må være 0, 1 eller 2" }, 400);
  if (!/^[01]$/.test(p.get("veske") ?? "0")) return json(req, { error: "veske må være 0 eller 1" }, 400);
  const ukjent = ukjentParameter(p, ["fra", "til", "lengde", "uker", "maksStopp", "veske"]);
  if (ukjent) return json(req, { error: `ukjent parameter: ${ukjent}` }, 400);

  const L = KAL_LENGDER[lengde];
  const iDag = iDagUtc();
  const nokkelUrl = `https://cache.reisescreener/kalender?v=2&d=${iso(iDag)}&fra=${fra}&til=${til}&l=${lengde}&u=${uker}&s=${maksStopp}&b=${kofferter(p)}`;
  const c = await fraCache(nokkelUrl);
  if (c) return json(req, c.data, c.status, { "X-Cache": "HIT" });

  const ip = req.headers.get("CF-Connecting-IP") || "ukjent";
  if (await forMange(env, ip)) return json(req, { error: "for mange søk – vent litt" }, 429, { "Retry-After": "60" });

  // Ukene: første uke med en avreisedag fra i morgen
  const imorgen = plussDager(iDag, 1);
  let mandag = plussDager(imorgen, -(((imorgen.getUTCDay() || 7) - 1)));
  const maxOff = Math.max(...L.utOff), minOff = Math.min(...L.utOff);
  if (plussDager(mandag, maxOff) < imorgen) mandag = plussDager(mandag, 7);
  const ukeliste = Array.from({ length: +uker }, (_, i) => {
    const m = plussDager(mandag, 7 * i);
    return { mandag: m, uke: isoUke(m) };
  });

  const tilListe = til.split(",");
  const beste = {};   // uke -> itinerary
  let kall = 0, feil = 0;

  const sokPeriode = async (fraUke, tilUke) => {
    const dFra = new Date(Math.max(plussDager(fraUke.mandag, minOff), imorgen));
    const dTil = plussDager(tilUke.mandag, maxOff);
    kall++;
    const itins = await kiwiSok({
      ...KIWI_GRUNN, adults_hand_bags: [kofferter(p)], flyFrom: fra, flyTo: til,
      departureDate: kiwidato(iso(dFra)), departureDateTo: kiwidato(iso(dTil)),
      returnDate: kiwidato(iso(plussDager(dFra, L.netter[0]))), returnDateTo: kiwidato(iso(plussDager(dTil, L.netter[1]))),
      nights_in_dst_from: L.netter[0], nights_in_dst_to: L.netter[1],
      fly_days: L.ut, ret_fly_days: L.hjem, max_sector_stopovers: Number(maksStopp),
    });
    for (const it of itins) {
      const o = it.outbound || {}, i = it.inbound || {};
      const ut = (o.departureTime || "").slice(0, 10), hjem = (i.departureTime || "").slice(0, 10);
      const uke = kalenderUke(L, ut, hjem);
      if (!uke) continue;
      if ((o.route || [])[0] !== fra || (i.route || []).slice(-1)[0] !== fra) continue;
      if (!tilListe.includes((o.route || []).slice(-1)[0])) continue;
      if (Math.max(o.stops || 0, i.stops || 0) > Number(maksStopp)) continue;
      if (!beste[uke] || it.price < beste[uke].price) beste[uke] = it;
    }
    return itins.length;   // 15 = svaret kan være avkortet
  };

  // 1) Ett kall per 4 uker
  const biter = [];
  for (let i = 0; i < ukeliste.length; i += UKER_PER_KALL) biter.push(ukeliste.slice(i, i + UKER_PER_KALL));
  const r1 = await iTur(biter.map((b) => () => sokPeriode(b[0], b[b.length - 1])), 2);
  // 2) Uker som mangler i et avkortet (15 treff) eller feilet svar: eget kall per uke
  const oppfolging = [];
  r1.forEach((r, i) => {
    if (!r.ok) feil++;
    if (!r.ok || r.v >= 15) for (const u of biter[i]) if (!beste[u.uke]) oppfolging.push(u);
  });
  const r2 = await iTur(oppfolging.slice(0, MAKS_OPPFOLGING).map((u) => () => sokPeriode(u, u)), 2);
  feil += r2.filter((r) => !r.ok).length;
  if (feil === kall) return json(req, { error: "fikk ikke svar fra Kiwi.com" }, 502);

  const weeks = ukeliste.map(({ uke }) => {
    const it = beste[uke];
    if (!it) return { week: uke, price: null };
    const o = it.outbound, i = it.inbound || {};
    return {
      week: uke,
      out: o.departureTime.slice(0, 10),
      back: (i.departureTime || "").slice(0, 10),
      price: Math.round(Number(it.price)),
      stops: Math.max(o.stops || 0, i.stops || 0),
      airline: flyselskap(it),
      ...klokkeslett(it),
      url: it.bookingUrl || null,
    };
  });
  const data = { weeks, lengde, checked: new Date().toISOString(), source: "Kiwi.com", calls: kall };
  if (feil) data.incomplete = true;
  // Ufullstendige svar caches kort
  tilCache(ctx, nokkelUrl, data, 200, feil ? 300 : KAL_CACHE_SEK);
  return json(req, data, 200, { "X-Cache": "MISS" });
}

// --- /rundreise (åpen kjeve) ---------------------------------------------------------
// Kiwi MCP sitt search-flight har bare flyFrom/flyTo (+ returdatoer for vanlig tur–retur),
// ingen «hjem fra annen by». Derfor to enveissøk som summeres (separate: true = to billetter).

const RUND_CACHE_SEK = 1800;

function legg(it) {
  const o = it.outbound || {};
  return {
    from: (o.route || [])[0] || null,
    to: (o.route || []).slice(-1)[0] || null,
    date: (o.departureTime || "").slice(0, 10),
    departure: o.departureTime || null,
    arrival: o.arrivalTime || null,
    price: Math.round(Number(it.price)),
    stops: o.stops || 0,
    airline: flyselskap(it),
    durationMin: Math.round((o.durationSeconds || 0) / 60) || null,
    url: it.bookingUrl || null,
  };
}

async function rundreise(req, url, ctx, env) {
  const p = url.searchParams;
  const fra = (p.get("fra") || "").toUpperCase();
  const til = (p.get("til") || "").toUpperCase();
  const hjemFra = (p.get("hjemFra") || "").toUpperCase();
  const ut = p.get("ut") || "", hjem = p.get("hjem") || "";
  const maksStopp = p.has("maksStopp") ? p.get("maksStopp") : "1";
  const fleks = p.has("fleks") ? p.get("fleks") : "0";

  if (!/^[A-Z]{3}$/.test(fra)) return json(req, { error: "fra må være en IATA-kode (3 bokstaver)" }, 400);
  if (!IATA_LISTE.test(til) || til.split(",").includes(fra))
    return json(req, { error: "til må være IATA-kode(r) (3 bokstaver, maks 3 kommaseparert)" }, 400);
  if (!IATA_LISTE.test(hjemFra) || hjemFra.split(",").includes(fra))
    return json(req, { error: "hjemFra må være IATA-kode(r) (3 bokstaver, maks 3 kommaseparert)" }, 400);
  if (!/^[0-2]$/.test(maksStopp)) return json(req, { error: "maksStopp må være 0, 1 eller 2" }, 400);
  if (!/^[01]$/.test(p.get("veske") ?? "0")) return json(req, { error: "veske må være 0 eller 1" }, 400);
  if (!/^[0-3]$/.test(fleks)) return json(req, { error: "fleks må være 0–3 (dager ±)" }, 400);
  const dUt = gyldigDato(ut), dHjem = gyldigDato(hjem);
  if (!dUt || !dHjem) return json(req, { error: "ut og hjem må være datoer (ÅÅÅÅ-MM-DD)" }, 400);
  const iDag = iDagUtc();
  if (dUt < iDag || dUt - iDag > 366 * DAG_MS) return json(req, { error: "ut må være fra i dag og inntil ett år fram" }, 400);
  if (dHjem < dUt || dHjem - dUt > 30 * DAG_MS) return json(req, { error: "hjem må være 0–30 dager etter ut" }, 400);
  const ukjent = ukjentParameter(p, ["fra", "til", "hjemFra", "ut", "hjem", "maksStopp", "fleks", "veske"]);
  if (ukjent) return json(req, { error: `ukjent parameter: ${ukjent}` }, 400);

  const nokkelUrl = `https://cache.reisescreener/rundreise?fra=${fra}&til=${til}&hf=${hjemFra}&ut=${ut}&hjem=${hjem}&s=${maksStopp}&f=${fleks}&b=${kofferter(p)}`;
  const c = await fraCache(nokkelUrl);
  if (c) return json(req, c.data, c.status, { "X-Cache": "HIT" });

  const ip = req.headers.get("CF-Connecting-IP") || "ukjent";
  if (await forMange(env, ip)) return json(req, { error: "for mange søk – vent litt" }, 429, { "Retry-After": "60" });

  const f = Number(fleks), ms0 = Number(maksStopp);
  const onsketDager = (dHjem - dUt) / DAG_MS;
  const vindu = (d) => [new Date(Math.max(plussDager(d, -f), iDag)), plussDager(d, f)];
  const [utFra, utTil] = vindu(dUt), [hjFra, hjTil] = vindu(dHjem);

  // Søk og kombiner for et gitt stopptak. Finnes ingenting, prøves ett stopp mer (maks 2).
  const sok = async (ms) => {
    const enVei = (a, b, d1, d2) => kiwiSok({
      ...KIWI_GRUNN, adults_hand_bags: [kofferter(p)], flyFrom: a, flyTo: b,
      departureDate: kiwidato(iso(d1)), departureDateTo: kiwidato(iso(d2)), max_sector_stopovers: ms,
    });
    const [utItins, hjItins] = await Promise.all([enVei(fra, til, utFra, utTil), enVei(hjemFra, fra, hjFra, hjTil)]);
    // Billigste per dato for hver vei, med riktig flyplass i begge ender
    const perDato = (itins, fraListe, tilListe, d1, d2) => {
      const m = {};
      for (const it of itins) {
        const o = it.outbound || {};
        const d = (o.departureTime || "").slice(0, 10);
        if (!fraListe.includes((o.route || [])[0]) || !tilListe.includes((o.route || []).slice(-1)[0])) continue;
        if (d < iso(d1) || d > iso(d2) || (o.stops || 0) > ms) continue;
        if (!m[d] || it.price < m[d].price) m[d] = it;
      }
      return Object.values(m);
    };
    const utvalg = perDato(utItins, [fra], til.split(","), utFra, utTil);
    const hjvalg = perDato(hjItins, hjemFra.split(","), [fra], hjFra, hjTil);
    let best = null;
    for (const a of utvalg) {
      for (const b of hjvalg) {
        const ankomst = a.outbound.arrivalTime || a.outbound.departureTime;
        if ((b.outbound.departureTime || "") <= ankomst) continue;
        const dager = (gyldigDato(b.outbound.departureTime.slice(0, 10)) - gyldigDato(a.outbound.departureTime.slice(0, 10))) / DAG_MS;
        // fleksible datoer skal ikke endre turlengden mer enn ± fleks dager
        if (dager > 30 || Math.abs(dager - onsketDager) > f) continue;
        const sum = Number(a.price) + Number(b.price);
        if (!best || sum < best.sum) best = { sum, a, b };
      }
    }
    return best;
  };

  let best = null, brukteStopp = ms0;
  try {
    best = await sok(ms0);
    if (!best && ms0 < 2) { brukteStopp = 2; best = await sok(2); }
  } catch (e) {
    return json(req, { error: `fikk ikke svar fra Kiwi.com (${e.message})` }, 502);
  }

  let data, status = 200;
  const checked = new Date().toISOString();
  if (!best) {
    data = { error: "fant ingen kombinasjon for de datoene", checked, source: "Kiwi.com" };
    status = 404;
  } else {
    const outbound = legg(best.a), inbound = legg(best.b);
    data = {
      price: outbound.price + inbound.price,
      out: outbound.date, back: inbound.date,
      outbound, inbound,
      separate: true,
      fleks: f,
      maksStopp: brukteStopp,
      flereStopp: brukteStopp > ms0,
      checked, source: "Kiwi.com",
      urls: [outbound.url, inbound.url],
    };
  }
  tilCache(ctx, nokkelUrl, data, status, RUND_CACHE_SEK);
  return json(req, data, status, { "X-Cache": "MISS" });
}

// --- /viaoslo (egne billetter via Oslo) -------------------------------------------------
// Tre billetter: innenlands fra→OSL (enveis, direkte), OSL→til tur–retur, OSL→fra (enveis, direkte).
// Gyldig bare når innenlandsflyet lander minst 2 t 30 min før utreisen fra OSL, og hjemreisen til
// fra går samme dag minst 2 t 30 min etter landing i OSL. Alle tider er lokale (Oslo) fra Kiwi.

const VIA_BUFFER_MIN = 150;

// "2027-02-05T07:20:00" (lokal tid) -> minutter siden epoke, regnet som UTC (bare til differanser)
const minutter = (t) => Math.round(Date.parse(String(t).slice(0, 19) + "Z") / 60_000);

function viaBen(it, leg, pris, billett) {
  const o = leg || {};
  return {
    from: (o.route || [])[0] || o.from || null,
    to: (o.route || []).slice(-1)[0] || o.to || null,
    departure: o.departureTime || null,
    arrival: o.arrivalTime || null,
    price: pris,          // prisen for billetten benet hører til (tur–retur-billetten står på begge sine ben)
    ticket: billett,      // 0 = innenlands ut, 1 = OSL tur–retur, 2 = innenlands hjem
    airline: (() => {
      const navn = [];
      for (const seg of o.segments || []) {
        const n = FLYSELSKAP[seg.carrierName] || seg.carrierName || seg.carrier;
        if (n && !navn.includes(n)) navn.push(n);
      }
      return navn.length ? navn.slice(0, 2).join(" + ") : flyselskap(it);
    })(),
    stops: o.stops || 0,
    durationMin: Math.round((o.durationSeconds || 0) / 60) || null,
    url: it.bookingUrl || null,
  };
}

async function viaoslo(req, url, ctx, env) {
  const p = url.searchParams;
  const fra = (p.get("fra") || "").toUpperCase();
  const til = (p.get("til") || "").toUpperCase();
  const ut = p.get("ut") || "", hjem = p.get("hjem") || "";
  const maksStopp = p.has("maksStopp") ? p.get("maksStopp") : "1";

  if (!/^[A-Z]{3}$/.test(fra) || fra === "OSL") return json(req, { error: "fra må være en IATA-kode (3 bokstaver) og ikke OSL" }, 400);
  if (!IATA_LISTE.test(til) || til.split(",").some((x) => x === fra || x === "OSL"))
    return json(req, { error: "til må være IATA-kode(r) (3 bokstaver, maks 3 kommaseparert, ikke OSL)" }, 400);
  if (!/^[0-2]$/.test(maksStopp)) return json(req, { error: "maksStopp må være 0, 1 eller 2" }, 400);
  if (!/^[01]$/.test(p.get("veske") ?? "0")) return json(req, { error: "veske må være 0 eller 1" }, 400);
  const dUt = gyldigDato(ut), dHjem = gyldigDato(hjem);
  if (!dUt || !dHjem) return json(req, { error: "ut og hjem må være datoer (ÅÅÅÅ-MM-DD)" }, 400);
  const iDag = iDagUtc();
  if (dUt < iDag || dUt - iDag > 366 * DAG_MS) return json(req, { error: "ut må være fra i dag og inntil ett år fram" }, 400);
  if (dHjem < dUt || dHjem - dUt > 30 * DAG_MS) return json(req, { error: "hjem må være 0–30 dager etter ut" }, 400);
  const ukjent = ukjentParameter(p, ["fra", "til", "ut", "hjem", "maksStopp", "veske"]);
  if (ukjent) return json(req, { error: `ukjent parameter: ${ukjent}` }, 400);

  const nokkelUrl = `https://cache.reisescreener/viaoslo?fra=${fra}&til=${til}&ut=${ut}&hjem=${hjem}&s=${maksStopp}&b=${kofferter(p)}`;
  const c = await fraCache(nokkelUrl);
  if (c) return json(req, c.data, c.status, { "X-Cache": "HIT" });

  const ip = req.headers.get("CF-Connecting-IP") || "ukjent";
  if (await forMange(env, ip)) return json(req, { error: "for mange søk – vent litt" }, 429, { "Retry-After": "60" });

  const ms = Number(maksStopp);
  const tilListe = til.split(",");
  const utland = (ekstra = {}) => kiwiSok({
    ...KIWI_GRUNN, adults_hand_bags: [kofferter(p)], flyFrom: "OSL", flyTo: til,
    departureDate: kiwidato(ut), departureDateTo: kiwidato(ut),
    returnDate: kiwidato(hjem), returnDateTo: kiwidato(hjem), max_sector_stopovers: ms, ...ekstra,
  });
  const enVei = (a, b, dato) => kiwiSok({
    ...KIWI_GRUNN, adults_hand_bags: [kofferter(p)], flyFrom: a, flyTo: b,
    departureDate: kiwidato(dato), departureDateTo: kiwidato(dato), max_sector_stopovers: 0,
  });

  let intl, domUt, domHjem;
  try {
    [intl, domUt, domHjem] = await Promise.all([utland(), enVei(fra, "OSL", ut), enVei("OSL", fra, hjem)]);
  } catch (e) {
    return json(req, { error: `fikk ikke svar fra Kiwi.com (${e.message})` }, 502);
  }

  const godIntl = (it) => {
    const o = it.outbound || {}, i = it.inbound || {};
    return (o.route || [])[0] === "OSL" && (i.route || []).slice(-1)[0] === "OSL"
      && tilListe.includes((o.route || []).slice(-1)[0])
      && (o.departureTime || "").slice(0, 10) === ut && (i.departureTime || "").slice(0, 10) === hjem
      && Math.max(o.stops || 0, i.stops || 0) <= ms;
  };
  const godDom = (it, a, b, dato) => {
    const o = it.outbound || {};
    return (o.route || []).join("-") === `${a}-${b}` && !(o.stops) && (o.departureTime || "").slice(0, 10) === dato
      && (o.arrivalTime || "").slice(0, 10) === dato;
  };
  // Kiwi gir av og til et tomt svar; prøv innenlandssøket én gang til før vi sier «ingen fly»
  try {
    if (!domUt.length) domUt = await enVei(fra, "OSL", ut);
    if (!domHjem.length) domHjem = await enVei("OSL", fra, hjem);
  } catch { /* behold det vi har */ }
  domUt = domUt.filter((it) => godDom(it, fra, "OSL", ut));
  domHjem = domHjem.filter((it) => godDom(it, "OSL", fra, hjem));

  const kombiner = (liste) => {
    let best = null;
    for (const I of liste.filter(godIntl)) {
      const avgang = minutter(I.outbound.departureTime), landing = minutter(I.inbound.arrivalTime);
      // innenlands hjem må gå samme dag som landingen i OSL
      const landDato = (I.inbound.arrivalTime || "").slice(0, 10);
      // Billigste innenlandsfly som rekker, med et lite påslag for lang venting (1 kr per 10 min over 3 t),
      // så noen få kroner ikke gir en hel dag på Gardermoen.
      const vent = (min) => Math.max(0, min - 180) / 10;
      const a = domUt.filter((x) => minutter(x.outbound.arrivalTime) <= avgang - VIA_BUFFER_MIN)
        .map((x) => ({ x, v: Number(x.price) + vent(avgang - minutter(x.outbound.arrivalTime)) }))
        .sort((p1, p2) => p1.v - p2.v)[0]?.x;
      const b = domHjem.filter((x) => x.outbound.departureTime.slice(0, 10) === landDato
        && minutter(x.outbound.departureTime) >= landing + VIA_BUFFER_MIN)
        .map((x) => ({ x, v: Number(x.price) + vent(minutter(x.outbound.departureTime) - landing) }))
        .sort((p1, p2) => p1.v - p2.v)[0]?.x;
      if (!a || !b) continue;
      const sum = Number(a.price) + Number(I.price) + Number(b.price);
      const verdi = sum + vent(avgang - minutter(a.outbound.arrivalTime)) + vent(minutter(b.outbound.departureTime) - landing);
      if (!best || verdi < best.verdi) best = { sum, verdi, a, I, b };
    }
    return best;
  };

  let best = kombiner(intl);
  // De 15 billigste utenlandskombinasjonene kan alle ha for tidlig avgang / for sen landing.
  // Da ett søk til, avgrenset til tider som rekker innenlandsflyene.
  if (!best && domUt.length && domHjem.length) {
    const tidligst = Math.min(...domUt.map((x) => minutter(x.outbound.arrivalTime) - minutter(ut + "T00:00:00") + VIA_BUFFER_MIN));
    const senest = Math.max(...domHjem.map((x) => minutter(x.outbound.departureTime) - minutter(hjem + "T00:00:00") - VIA_BUFFER_MIN));
    const fraTime = Math.ceil(tidligst / 60), tilTime = Math.floor(senest / 60);
    if (fraTime <= 23 && tilTime >= 0) {
      try {
        const ekstra = await utland({ dtime_from: Math.max(0, fraTime), ret_atime_to: Math.min(23, tilTime) });
        best = kombiner(ekstra);
      } catch { /* behold «ingen» */ }
    }
  }

  let data, status = 200;
  const checked = new Date().toISOString();
  if (!best) {
    const grunn = !intl.some(godIntl) ? "utland" : !domUt.length || !domHjem.length ? "innland" : "tid";
    data = {
      error: grunn === "utland" ? `fant ingen fly OSL–${til} for de datoene`
        : grunn === "innland" ? `fant ingen direktefly ${fra}–OSL / OSL–${fra} for de datoene`
        : `ingen kombinasjon med minst 2 t 30 min i Oslo begge veier`,
      reason: grunn, checked, source: "Kiwi.com",
    };
    status = 404;
  } else {
    const { a, I, b } = best;
    const pa = Math.round(Number(a.price)), pi = Math.round(Number(I.price)), pb = Math.round(Number(b.price));
    const legs = [viaBen(a, a.outbound, pa, 0), viaBen(I, I.outbound, pi, 1), viaBen(I, I.inbound, pi, 1), viaBen(b, b.outbound, pb, 2)];
    data = {
      price: pa + pi + pb,
      out: ut, back: hjem,
      legs,
      tickets: [
        { price: pa, airline: legs[0].airline, url: legs[0].url, what: `${fra}–OSL` },
        { price: pi, airline: flyselskap(I), url: legs[1].url, what: `OSL–${legs[1].to} tur–retur` },
        { price: pb, airline: legs[3].airline, url: legs[3].url, what: `OSL–${fra}` },
      ],
      bufferOutMin: minutter(I.outbound.departureTime) - minutter(a.outbound.arrivalTime),
      bufferHomeMin: minutter(b.outbound.departureTime) - minutter(I.inbound.arrivalTime),
      stops: Math.max(I.outbound.stops || 0, I.inbound.stops || 0),
      separate: true,
      checked, source: "Kiwi.com",
    };
  }
  // «Ingen» caches kort (2 min) i tilfelle det var et tomt svar fra Kiwi
  tilCache(ctx, nokkelUrl, data, status, status === 200 ? CACHE_SEK : 120);
  return json(req, data, status, { "X-Cache": "MISS" });
}

// --- /assistent (Gemini) ---------------------------------------------------------------
// Modell: gemini-3.8-flash (nyeste stabile Flash med gratisnivå i Gemini-dokumentasjonen, des. 2026).
// Kan overstyres med Worker-variabelen GEMINI_MODEL. Faller tilbake til Flash-Lite hvis modellen er borte.

const GEMINI_MODELL = "gemini-3.5-flash-lite"; // 3.8-flash var for treg (over 25 s / HTTP 503) i test 22.12.2026
const GEMINI_RESERVE = "gemini-3.8-flash";
const AI_PER_MIN = 10;
const AI_PER_DOGN = 200;
const treffAi = new Map();

const SYSTEMINSTRUKS = `Du er reiseassistenten i «Reisescreener», en privat side for to personer (brukeren og Ema) som planlegger ferier i Europa fra Norge.
Regler:
- Bruk BARE tallene og stedene i KONTEKST (aktive filtre og treff med id, navn, land, type, totalpris, fly, hotell, måned, datoer, temperatur/sol). Finn aldri på priser, datoer, temperaturer eller steder som ikke står der. Mangler et tall, si at det ikke finnes i dataene.
- Priser er i NOK slik de står i konteksten; ikke regn om eller anslå nye priser.
- Skriv stedsnavn, aldri id-er, i selve svarteksten. Id-ene hører bare hjemme i json-blokken til slutt.
- Svar kort og konkret på norsk bokmål (helst under 150 ord), gjerne med en kort punktliste.
- Filtrene skal bruke nøklene og verdiene i KONTEKST.valg. lengde "helg" er korttur (2–4 netter); helg velger dagene ("hverdag" = søn–fre, "alle-helg" = billigste helg), ukedag velger avreisedag for uketurer. bo = hotell/airbnb/billigst (Airbnb-tall er prisnivå, ikke ledige boliger). veske (true/false) = flypris med bare liten veske, uten kabinkoffert. buss (true/false) = ta med buss til en billigere flyplass; feltet buss på et treff betyr at reisen starter med buss, og prisen er med i totalen.
- Avslutt ALLTID med en egen kodeblokk som starter med \`\`\`json og inneholder {"steder": [inntil 5 id-er fra konteksten, beste først], "filtre": {valgfritt, bare hvis et filter bør endres, ellers null}}.`;

async function aiForMange(env, ip) {
  if (env.BEGRENS_AI) {
    try {
      const { success } = await env.BEGRENS_AI.limit({ key: ip });
      return !success;
    } catch { /* minne under */ }
  }
  const naa = Date.now();
  const liste = (treffAi.get(ip) || []).filter((t) => naa - t < 60_000);
  liste.push(naa);
  treffAi.set(ip, liste);
  if (treffAi.size > 5000) treffAi.clear();
  return liste.length > AI_PER_MIN;
}

function samleIder(v, ut = new Set(), dybde = 0) {
  if (dybde > 6 || v === null || typeof v !== "object") return ut;
  if (Array.isArray(v)) { for (const x of v) samleIder(x, ut, dybde + 1); return ut; }
  for (const [k, x] of Object.entries(v)) {
    if (k === "id" && typeof x === "string") ut.add(x);
    else samleIder(x, ut, dybde + 1);
  }
  return ut;
}

async function geminiKall(env, modell, innhold) {
  return fetch(`https://generativelanguage.googleapis.com/v1beta/models/${modell}:generateContent`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-goog-api-key": env.GEMINI_API_KEY },
    body: JSON.stringify({
      systemInstruction: { parts: [{ text: SYSTEMINSTRUKS }] },
      contents: [{ role: "user", parts: [{ text: innhold }] }],
      generationConfig: { maxOutputTokens: 4096, thinkingConfig: { thinkingLevel: "LOW" } },
    }),
    signal: AbortSignal.timeout(30_000),
  });
}

async function assistent(req, env) {
  if (!env.GEMINI_API_KEY) return json(req, { error: "assistenten er ikke satt opp" }, 503);
  if (!(req.headers.get("Content-Type") || "").includes("application/json"))
    return json(req, { error: "Content-Type må være application/json" }, 415);

  const ip = req.headers.get("CF-Connecting-IP") || "ukjent";
  if (await aiForMange(env, ip)) return json(req, { error: "for mange spørsmål – vent litt" }, 429, { "Retry-After": "60" });

  const tekst = await req.text();
  if (tekst.length > 70_000) return json(req, { error: "for stor forespørsel" }, 413);
  let body;
  try { body = JSON.parse(tekst); } catch { return json(req, { error: "ugyldig JSON" }, 400); }
  if (!body || typeof body !== "object" || Array.isArray(body)) return json(req, { error: 'forventer {"sporsmal", "kontekst"}' }, 400);
  const sporsmal = typeof body.sporsmal === "string" ? body.sporsmal.trim() : "";
  if (!sporsmal) return json(req, { error: "sporsmal mangler" }, 400);
  if (sporsmal.length > 4000) return json(req, { error: "sporsmal kan være maks 4000 tegn" }, 413);
  const kontekst = body.kontekst ?? {};
  if (typeof kontekst !== "object" || kontekst === null) return json(req, { error: "kontekst må være et objekt" }, 400);
  const kontekstTekst = JSON.stringify(kontekst);
  if (new TextEncoder().encode(kontekstTekst).length > 60_000) return json(req, { error: "kontekst kan være maks 60 kB" }, 413);

  // Felles døgnkvote (KV-teller, nullstilles ved UTC-midnatt)
  const tellerNokkel = `teller:assistent:${new Date().toISOString().slice(0, 10)}`;
  const brukt = Number(await env.LISTER.get(tellerNokkel)) || 0;
  if (brukt >= AI_PER_DOGN) return json(req, { error: "dagens kvote for assistenten er brukt opp – prøv igjen i morgen" }, 429);
  await env.LISTER.put(tellerNokkel, String(brukt + 1), { expirationTtl: 2 * 86400 });

  const innhold = `KONTEKST (JSON – eneste kilde til tall og steder):\n${kontekstTekst}\n\nSPØRSMÅL:\n${sporsmal}`;
  let modell = env.GEMINI_MODEL || GEMINI_MODELL;
  let r;
  try {
    r = await geminiKall(env, modell, innhold);
    if (r.status === 404 && modell !== GEMINI_RESERVE) {
      modell = GEMINI_RESERVE;
      r = await geminiKall(env, modell, innhold);
    }
  } catch (e) {
    return json(req, { error: e.name === "TimeoutError" ? "assistenten brukte for lang tid" : "fikk ikke kontakt med Gemini" }, 504);
  }
  if (r.status === 429) return json(req, { error: "Gemini-kvoten er brukt opp for nå – prøv igjen senere" }, 429);
  if (r.status === 400 || r.status === 401 || r.status === 403) {
    let grunn = "";
    try { grunn = String((await r.json())?.error?.message || "").slice(0, 300); } catch {}
    return json(req, { error: `Gemini avviste kallet (HTTP ${r.status})`, grunn, modell }, 502);
  }
  if (!r.ok) return json(req, { error: `Gemini svarte HTTP ${r.status}` }, 502);

  let d;
  try { d = await r.json(); } catch { return json(req, { error: "ugyldig svar fra Gemini" }, 502); }
  const deler = d?.candidates?.[0]?.content?.parts || [];
  const rå = deler.filter((x) => !x.thought && typeof x.text === "string").map((x) => x.text).join("").trim();
  if (!rå) return json(req, { error: "assistenten ga et tomt svar" }, 502);

  // Siste ```json-blokk -> steder/filtre
  let steder = [], filtre = null, svar = rå;
  const blokker = [...rå.matchAll(/```json\s*([\s\S]*?)```/gi)];
  if (blokker.length) {
    const siste = blokker[blokker.length - 1];
    svar = (rå.slice(0, siste.index) + rå.slice(siste.index + siste[0].length)).trim();
    try {
      const j = JSON.parse(siste[1]);
      const kjente = samleIder(kontekst);
      if (Array.isArray(j.steder))
        steder = [...new Set(j.steder.filter((s) => typeof s === "string" && /^[a-z0-9_-]{1,40}$/.test(s)
          && (!kjente.size || kjente.has(s))))].slice(0, 5);
      if (j.filtre && typeof j.filtre === "object" && !Array.isArray(j.filtre) && JSON.stringify(j.filtre).length < 4000)
        filtre = j.filtre;
    } catch { /* ugyldig blokk – bare tekst */ }
  }
  // modellen skriver av og til «(ID: lisboa)» i teksten – fjern det
  svar = svar.replace(/\s*\((?:id|ID|Id)\s*:?\s*`?[a-z0-9_-]+`?\)/g, "").replace(/`([a-z0-9_-]+)`/g, "$1");
  return json(req, { svar, steder, filtre, modell }, 200, { "Cache-Control": "no-store" });
}

// --- ruter ----------------------------------------------------------------------

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const origin = req.headers.get("Origin");
    if (origin && !tillattOpphav(origin)) return new Response("Forbidden origin", { status: 403 });

    if (req.method === "OPTIONS") {
      if (!origin) return new Response(null, { status: 400 });
      return new Response(null, { status: 204, headers: corsHoder(req) });
    }
    try {
      if (url.pathname === "/fly") {
        if (req.method !== "GET") return json(req, { error: "bare GET" }, 405, { Allow: "GET, OPTIONS" });
        return await fly(req, url, ctx, env);
      }
      const m = url.pathname.match(/^\/liste\/([^/]+)$/);
      if (m) {
        if (req.method !== "GET" && req.method !== "PUT")
          return json(req, { error: "bare GET og PUT" }, 405, { Allow: "GET, PUT, OPTIONS" });
        return await liste(req, m[1], env);
      }
      if (url.pathname === "/kalender" || url.pathname === "/rundreise" || url.pathname === "/viaoslo") {
        if (req.method !== "GET") return json(req, { error: "bare GET" }, 405, { Allow: "GET, OPTIONS" });
        if (url.pathname === "/viaoslo") return await viaoslo(req, url, ctx, env);
        return url.pathname === "/kalender" ? await kalender(req, url, ctx, env) : await rundreise(req, url, ctx, env);
      }
      if (url.pathname === "/assistent") {
        if (req.method !== "POST") return json(req, { error: "bare POST" }, 405, { Allow: "POST, OPTIONS" });
        return await assistent(req, env);
      }
      if (url.pathname === "/")
        return json(req, { ok: true, endepunkter: ["/fly", "/liste/:id", "/kalender", "/rundreise", "/viaoslo", "/assistent"] });
      return json(req, { error: "finnes ikke" }, 404);
    } catch (e) {
      return json(req, { error: "intern feil" }, 500);
    }
  },
};
