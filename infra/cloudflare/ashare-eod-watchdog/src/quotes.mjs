const ORIGIN = "https://gritechomepm-art.github.io";

function market(code) {
  if (/^6\d{5}$/.test(code)) return "sh";
  if (/^[03]\d{5}$/.test(code)) return "sz";
  if (/^(?:[48]\d{5}|92\d{4})$/.test(code)) return "bj";
  return "";
}

export function parseQuotes(body, codes, now = Date.now()) {
  const quotes = {};
  for (const match of body.matchAll(/v_(sh|sz|bj)(\d{6})="([^"\r\n]*)";/g)) {
    const [, exchange, code, value] = match;
    if (!codes.includes(code) || exchange !== market(code)) continue;
    const fields = value.split("~");
    const stamp = /^(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})$/.exec(fields[30] || "");
    const price = Number(fields[3]);
    if (fields[2] !== code || !stamp || !Number.isFinite(price) || price <= 0) continue;
    const [, y, m, d, h, mm, s] = stamp;
    const quote_time = `${y}-${m}-${d}T${h}:${mm}:${s}+08:00`;
    const time = Date.parse(quote_time);
    if (!Number.isFinite(time) || time > now) continue;
    const change = Number(fields[32]);
    quotes[code] = { name: fields[1], price, change_pct: Number.isFinite(change) ? change : null,
      quote_time, source: "腾讯财经 qt.gtimg.cn" };
  }
  return quotes;
}

export async function serveQuotes(request, env, ctx, fetcher = fetch, cache) {
  const url = new URL(request.url);
  if (url.pathname !== "/quotes") return new Response("Not found", { status: 404 });
  cache ??= caches.default;
  const origin = request.headers.get("Origin");
  if (origin && origin !== ORIGIN) return new Response("Forbidden", { status: 403 });
  const headers = { "Access-Control-Allow-Origin": ORIGIN, "Cache-Control": "no-store" };
  const reply = (status, error) => Response.json({ error }, { status, headers });
  if (request.method !== "GET") return reply(405, "GET required");
  const raw = url.searchParams.get("codes") || "";
  const codes = [...new Set(raw.split(","))].sort();
  if (raw.length > 279 || codes.length > 40 || codes.some(code => !market(code))) {
    return reply(400, "Provide 1 to 40 valid stock codes");
  }
  const key = request.headers.get("CF-Connecting-IP") || "unknown";
  if (!(await env.QUOTE_RATE_LIMIT.limit({ key })).success) return reply(429, "Too many requests");
  const cacheKey = new Request(url.origin + "/quotes?codes=" + codes.join(","));
  const cached = await cache.match(cacheKey);
  if (cached) return Response.json(await cached.json(), { headers });
  try {
    const symbols = codes.map(code => market(code) + code).join(",");
    const upstream = await fetcher("https://qt.gtimg.cn/utf8/q=" + symbols, {
      signal: AbortSignal.timeout(6000), redirect: "error"
    });
    if (!upstream.ok) return reply(502, "Quote source unavailable");
    const body = await upstream.text();
    const quotes = parseQuotes(body, codes);
    if (!Object.keys(quotes).length) return reply(502, "No valid quote");
    const payload = { quotes };
    if (Object.keys(quotes).length === codes.length) {
      ctx.waitUntil(cache.put(cacheKey, Response.json(payload, {
        headers: { "Cache-Control": "public, max-age=30" }
      })).catch(() => {}));
    }
    return Response.json(payload, { headers });
  } catch {
    return reply(502, "Quote source unavailable");
  }
}
