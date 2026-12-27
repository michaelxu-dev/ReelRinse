import assert from "node:assert/strict";
import { test } from "node:test";
import { devices, webkit } from "playwright";
import { preview } from "vite";

test("Sample buttons show the original or repair and keep the slider usable", async (t) => {
  const server = await preview({
    preview: { host: "127.0.0.1", port: 0, open: false },
  });
  t.after(() => server.close());
  const browser = await webkit.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ ...devices["iPhone 15"] });
  page.setDefaultTimeout(8000);
  await page.route("**/api/visits", (route) => route.fulfill({ status: 204 }));
  await page.route("**/api/stats", (route) => route.fulfill({ status: 503 }));
  await page.route("**/api/session*", (route) =>
    route.fulfill({ json: { authenticated: false } }),
  );
  await page.goto(server.resolvedUrls.local[0]);
  const sample = page.locator(".compare");
  const before = sample.getByRole("button", { name: "原片" });
  const after = sample.getByRole("button", { name: "处理后" });
  const slider = sample.getByRole("slider");
  await sample.scrollIntoViewIfNeeded();
  await page.evaluate(() => document.fonts.ready);
  // SAMPLE is fully visible on the left of the initial split.
  const { x, y, width, height } = await sample.boundingBox();
  const mark = () =>
    page.screenshot({
      clip: {
        x: x + width * 0.23,
        y: y + height * 0.14,
        width: width * 0.2,
        height: height * 0.12,
      },
    });
  const initial = await mark();
  await before.tap();
  assert.equal(await slider.inputValue(), "100");
  assert.equal(await before.getAttribute("aria-pressed"), "true");
  assert((await mark()).equals(initial));
  await after.tap();
  assert.equal(await slider.inputValue(), "0");
  assert.equal(await after.getAttribute("aria-pressed"), "true");
  assert(!(await mark()).equals(initial));
  await before.tap();
  assert((await mark()).equals(initial));
  await slider.press("ArrowLeft");
  assert.equal(await slider.inputValue(), "99");
  assert.equal(await before.getAttribute("aria-pressed"), "false");
  assert.equal(await after.getAttribute("aria-pressed"), "false");
});
