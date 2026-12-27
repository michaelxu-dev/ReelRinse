import assert from "node:assert/strict";
import { test } from "node:test";
import { webkit, devices } from "playwright";
import { preview } from "vite";
import worker from "../../deploy/proxy.js";

test("Admin proxy accepts only the intended same-origin actions", async () => {
  const origin = "https://example.test",
    headers = { "X-ReelRinse": "1", Origin: origin };
  const env = { ORIGIN: { fetch: () => Response.json({ ok: true }) } };
  const api = (path, method = "GET", extra = {}) =>
    worker.fetch(
      new Request(origin + "/api/admin/" + path, {
        method,
        headers: { ...headers, ...extra },
      }),
      env,
    );
  assert.equal((await api("session")).status, 200);
  assert.equal((await api("session", "DELETE")).status, 200);
  assert.equal(
    (await api("session", "POST", { Origin: "https://other.test" })).status,
    403,
  );
  assert.equal(
    (await api("session", "POST", { "Content-Length": "1400" })).status,
    413,
  );
  assert.equal((await api("report", "GET", { "X-ReelRinse": "" })).status, 403);
  assert.equal((await api("report", "POST")).status, 404);
  const report = await api("report?days=7");
  assert.match(report.headers.get("cache-control"), /no-store/);
});

test("Admin login, masked report, date ranges and logout do not log visits", async (t) => {
  const server = await preview({
    preview: { host: "127.0.0.1", port: 0, open: false },
  });
  t.after(() => server.close());
  const browser = await webkit.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ ...devices["iPhone 15"] });
  page.setDefaultTimeout(6500);
  const ip = "192.0.2.12";
  const now = Math.floor(Date.now() / 1000);
  let authorized = false,
    reports = 0,
    other = 0;
  await page.route("**/api/**", async (route) => {
    const req = route.request(),
      url = new URL(req.url());
    if (url.pathname === "/api/admin/session") {
      if (req.method() === "POST") authorized = true;
      if (req.method() === "DELETE") authorized = false;
      return route.fulfill({
        json: { authenticated: authorized, setup: false, expires: now + 1800 },
      });
    }
    if (url.pathname !== "/api/admin/report") {
      other++;
      return route.abort();
    }
    assert(authorized);
    reports++;
    const days = Number(url.searchParams.get("days"));
    return route.fulfill({
      json: {
        now,
        since: now - 3600,
        days,
        start: now - days * 86400,
        step: days === 1 ? 3600 : 86400,
        trend: Array(days === 1 ? 24 : days).fill(1),
        views: 24,
        total: 24,
        processed: 2,
        unique: 1,
        view: url.searchParams.get("view"),
        records: [{ opened: now, country: "CA", ip, hits: 24 }],
        regions: [{ country: "CA", views: 24, unique: 1 }],
        rows: 1,
        pages: 1,
        page: 1,
      },
    });
  });
  await page.goto(server.resolvedUrls.local[0] + "admin/");
  await page.locator("#password").fill("test");
  assert.equal(reports, 0);
  await page.locator(".primary").tap();
  await page.locator(".ip").waitFor();
  assert(!(await page.locator("body").innerText()).includes(ip));
  await page.getByText("显示 IP").tap();
  await page.getByText(ip).waitFor();
  await page.getByText("近 7 天").tap();
  await page.locator(".chart button:nth-child(7):last-child").waitFor();
  await page.getByText("逐条明细").tap();
  await page.waitForSelector(".modes button:nth-child(2)[aria-pressed=true]");
  await page.getByText("退出", { exact: true }).tap();
  await page.locator("#password").waitFor();
  assert.equal(await page.locator(".logs").count(), 0);
  assert.equal(authorized, false);
  assert.equal(other, 0);
});
