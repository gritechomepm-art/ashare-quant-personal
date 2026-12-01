import assert from "node:assert/strict";
import { test } from "node:test";
import worker, { checkIntraday } from "../src/index.mjs";
import { serveQuotes } from "../src/quotes.mjs";

const now = new Date("2026-12-02T03:25:00Z");

test("watchdog skips fresh and active snapshots, claims stale dispatch once", async () => {
  let quoteTime = "2026-12-02T11:18:00+08:00";
  let runs = [];
  let claimed = false;
  let posts = 0;
  const fetcher = async (url, init) => {
    if (url.includes("raw.githubusercontent.com")) {
      return Response.json({ schema: 1, status: "ok", fresh_quote_count: 1, quote_time_latest: quoteTime });
    }
    if (url.includes("/runs?")) return Response.json({ workflow_runs: runs });
    assert.equal(init.method, "POST");
    assert.equal(init.headers.Authorization, "Bearer test");
    posts++;
    return new Response(null, { status: 204 });
  };
  const run = () => checkIntraday({ now, fetcher, secret: "test", claimDispatch: async () => {
    if (claimed) return false;
    claimed = true;
    return true;
  } });
  assert.equal((await run()).status, "INTRADAY_FRESH");
  quoteTime = "2026-12-02T11:17:59+08:00";
  runs = [{ head_branch: "main", status: "queued" }];
  assert.equal((await run()).status, "INTRADAY_ALREADY_RUNNING_OR_DISPATCHED");
  runs = [];
  const results = await Promise.all([run(), run()]);
  assert.deepEqual(results.map(result => result.status).sort(), ["INTRADAY_ALREADY_CLAIMED", "INTRADAY_DISPATCHED"]);
  assert.equal(posts, 1);
});

test("HTTP quote batch uses source time, rejects invalid input and has no dispatch route", async () => {
  const fields = Array(35).fill("");
  Object.assign(fields, { 1: "天山铝业", 2: "002532", 3: "10.22", 30: "20261201161500", 32: "2.40" });
  let upstream = 0;
  let allowed = true;
  let cached;
  const env = { QUOTE_RATE_LIMIT: { limit: async () => ({ success: allowed }) } };
  const ctx = { waitUntil: () => {} };
  const request = path => new Request("https://example.test" + path);
  const fetcher = async url => {
    assert.match(url, /\/utf8\/q=sz002532$/);
    upstream++;
    return new Response('v_sz002532="' + fields.join("~") + '";');
  };
  const cache = { match: async () => cached?.clone(), put: async (_, value) => { cached = value.clone(); } };
  const get = path => serveQuotes(request(path), env, ctx, fetcher, cache);
  assert.equal((await get("/quotes?codes=xxx")).status, 400);
  assert.equal((await worker.fetch(request("/dispatch"), env, ctx)).status, 404);
  const response = await get("/quotes?codes=002532,002532");
  assert.equal(response.headers.get("Access-Control-Allow-Origin"), "https://gritechomepm-art.github.io");
  const { quotes } = await response.json();
  assert.equal(quotes["002532"].price, 10.22);
  assert.equal(quotes["002532"].quote_time, "2026-12-01T16:15:00+08:00");
  await get("/quotes?codes=002532");
  assert.equal(upstream, 1);
  allowed = false;
  assert.equal((await get("/quotes?codes=002532")).status, 429);
});
