// reisescreener-api – Cloudflare Worker (gratisnivå)
//
//   GET /fly?fra=BGO&til=LIS&ut=2027-03-12&hjem=2027-03-14&maksStopp=1
//       Fersk pris fra Kiwi.com sin åpne MCP-server for nøyaktig de datoene
//       (1 voksen, 1 håndbagasje, NOK, samme regler som kode/fly/kiwi.py). Cache 10 min.
//   GET /liste/:id            -> {"ids": [...], "updated": ISO | null}
//   PUT /liste/:id {"ids":[]} -> lagrer felles liste i Workers KV
//
// CORS: https://ckoomen01.github.io, http://localhost:*, http://127.0.0.1:*

const KIWI_URL = "https://mcp.kiwi.com";
const USER_AGENT = "reisescreener/1.0 (privat hobbyprosjekt; +https://github.com/CKoomen01/reisescreener)";
const CACHE_SEK = 600;
const MAKS_PER_MIN = 30;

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
    "Access-Control-Allow-Methods": "GET, PUT, OPTIONS",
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
    signal: AbortSignal.timeout(25_000),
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
  const dUt = gyldigDato(ut), dHjem = gyldigDato(hjem);
  if (!dUt || !dHjem) return json(req, { error: "ut og hjem må være datoer (ÅÅÅÅ-MM-DD)" }, 400);
  const iDag = new Date(new Date().toISOString().slice(0, 10) + "T00:00:00Z");
  const dag = 86_400_000;
  if (dUt < iDag || dUt - iDag > 366 * dag) return json(req, { error: "ut må være fra i dag og inntil ett år fram" }, 400);
  if (dHjem < dUt || dHjem - dUt > 30 * dag) return json(req, { error: "hjem må være 0–30 dager etter ut" }, 400);
  const ukjente = [...p.keys()].filter((k) => !["fra", "til", "ut", "hjem", "maksStopp"].includes(k));
  if (ukjente.length) return json(req, { error: `ukjent parameter: ${ukjente[0]}` }, 400);

  // Cache (Cache API + minne i instansen, fordi Cache API ikke virker på alle workers.dev-oppsett)
  const nokkel = new Request(`https://cache.reisescreener/fly?fra=${fra}&til=${til}&ut=${ut}&hjem=${hjem}&s=${maksStopp}`);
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
      currency: "NOK", locale: "en", adults: 1, adults_hand_bags: [1],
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
      if (url.pathname === "/") return json(req, { ok: true, endepunkter: ["/fly", "/liste/:id"] });
      return json(req, { error: "finnes ikke" }, 404);
    } catch (e) {
      return json(req, { error: "intern feil" }, 500);
    }
  },
};
