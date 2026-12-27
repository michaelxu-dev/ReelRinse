import assert from "node:assert/strict";
import { test } from "node:test";
import { devices, webkit } from "playwright";
import { preview } from "vite";
import worker from "../../deploy/proxy.js";

test("Only the edge supplies the visitor address and country", async () => {
  const origin = "https://reelrinse.example";
  const headers = {
    Origin: origin,
    "X-ReelRinse": "1",
    "CF-Connecting-IP": "192.0.2.10",
    "X-RR-Client": "192.0.2.20",
    "X-RR-Country": "US",
    "X-Forwarded-For": "192.0.2.30",
  };
  let forwarded;
  const env = {
    ORIGIN: {
      fetch(req) {
        forwarded = req;
        return new Response(null, { status: 204 });
      },
    },
  };
  const visit = (overrides = {}) => {
    const req = new Request(origin + "/api/visits", {
      method: "POST",
      headers,
      ...overrides,
    });
    req.cf = { country: "CA" };
    return worker.fetch(req, env);
  };
  assert.equal((await visit({ method: "GET" })).status, 404);
  assert.equal(
    (await visit({ headers: { ...headers, Origin: "https://other.example" } }))
      .status,
    403,
  );
  assert.equal((await visit()).status, 204);
  assert.equal(forwarded.headers.get("X-RR-Client"), "192.0.2.10");
  assert.equal(forwarded.headers.get("X-RR-Country"), "CA");
  assert.equal(forwarded.headers.get("X-Forwarded-For"), null);
  assert.equal(forwarded.body, null);
});

test("One visit per page, bilingual counter refreshes without new visits", async (t) => {
  const server = await preview({
    preview: { host: "127.0.0.1", port: 0, open: false },
  });
  t.after(() => server.close());
  const browser = await webkit.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ ...devices["iPhone 15"] });
  page.setDefaultTimeout(8000);
  let visits = 0;
  let processed = 0;
  await page.route("**/api/session*", (route) =>
    route.fulfill({ json: { authenticated: false } }),
  );
  await page.route("**/api/visits", (route) => {
    assert.equal(route.request().method(), "POST");
    assert.equal(route.request().postData(), null);
    visits++;
    return route.fulfill({ status: 204 });
  });
  await page.route("**/api/stats", (route) =>
    route.fulfill({ json: { since: 1798243200, processed } }),
  );
  await page.goto(server.resolvedUrls.local[0]);
  await page.getByText(/已处理 0 个视频/).waitFor();
  await page.locator(".nav button").first().tap();
  await page.getByText("0 videos processed since Dec 2026").waitFor();
  processed = 1;
  await page.evaluate(() =>
    document.dispatchEvent(new Event("visibilitychange")),
  );
  await page.getByText("1 video processed since Dec 2026").waitFor();
  await page.locator("summary").tap();
  await page.getByText(/IP address/).waitFor();
  assert.equal(visits, 1);
  await page.reload();
  await page.getByText("1 video processed since Dec 2026").waitFor();
  assert.equal(visits, 2);
});
