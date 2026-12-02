# AShare watchdog and personal quote endpoint

The existing Worker runs in Beijing time at 11:25, 19:45 and 21:45 on weekdays. The intraday slot checks the source timestamp in `quote-feed` and may dispatch the existing `quotes.yml` on main when the snapshot is stale. GitHub runs already active on main suppress dispatch. The internal SQLite Durable Object stores one date and atomically reserves at most one dispatch attempt for that date. A failed or ambiguous POST does not retry. The two existing BaoStock EOD watchdog slots retain their original behavior.

`GET /quotes?codes=002532,600000` reads Tencent's public UTF-8 quote feed. The endpoint accepts at most 40 valid symbols, has a 30-second cache and a per-IP rate-limit binding. The Pages origin is allowed by CORS. All other paths return 404; HTTP requests cannot dispatch GitHub jobs. The GitHub token remains a Worker secret.

## Release on the existing Worker

1. In the existing authorized Wrangler environment, run `npx wrangler deployments list` in this directory and record the current Worker version and triggers. Use the existing `GITHUB_ACTIONS_TOKEN` secret. The intraday claim is a SQLite-backed Durable Object and the first deployment applies the `quote-dispatch-v1` migration.
2. Deploy with `npx wrangler deploy` to the existing `ashare-eod-watchdog` service. Record the version and the account's Worker URL. Verify that `GET /quotes?codes=002532` returns Tencent source time and that the Worker has all three Cron slots.
3. Set the GitHub Pages build variable `ASHARE_QUOTE_WORKER_ORIGIN` to the verified `https://ashare-eod-watchdog.<account-subdomain>.workers.dev` origin. The existing Pages workflow injects this public URL into the app. Check the published `/app.html` and existing mobile landing after deployment.
4. Verify the next actual 11:25 invocation in Worker logs and correlate its outcome with GitHub Actions and the published quote-feed timestamp. An accepted POST only confirms dispatch acceptance.
5. On rollback, restore the previously recorded Worker version and verify its Cron configuration separately. Restore the previous Pages build if needed.

Run focused Worker tests with `node --test test/*.test.mjs`.
