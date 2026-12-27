// Browser checks use the bundled sample and a fake API in an isolated context.
// No real credentials, uploads, or running processor are required.
import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { test } from "node:test";
import { webkit, devices } from "playwright";
import { preview } from "vite";

test("The family code gates uploads only", async (t) => {
  const server = await preview({
    preview: { host: "127.0.0.1", port: 0, open: false },
  });
  t.after(() => server.close());
  const browser = await webkit.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({ ...devices["iPhone 15"] });
  page.setDefaultTimeout(8000);
  const code = randomBytes(12).toString("hex");
  let authorized = false;
  const uploads = [];
  const choices = [];
  await page.route("**/api/visits", (route) => route.fulfill({ status: 204 }));
  await page.route("**/api/stats", (route) => route.fulfill({ status: 503 }));
  await page.route("**/api/session*", async (route) => {
    const req = route.request();
    if (req.method() === "DELETE") authorized = false;
    if (req.method() === "POST") {
      if (req.postData() !== code)
        return route.fulfill({ status: 401, json: { detail: "code" } });
      choices.push(new URL(req.url()).searchParams.get("remember"));
      authorized = true;
    }
    return route.fulfill({ json: { authenticated: authorized } });
  });
  await page.route("**/api/jobs*", (route) => {
    const req = route.request();
    if (req.method() === "POST") {
      uploads.push({ authorized, url: new URL(req.url()) });
      // A busy response leaves the current local preview intact.
      return route.fulfill({ status: 409, json: { detail: "busy" } });
    }
    return route.fulfill({ json: [] });
  });
  await page.goto(server.resolvedUrls.local[0]);
  const picker = page.locator(".drop");
  const dialog = page.locator("dialog[open]");
  const rect = page.locator(".rect");
  const start = page.locator(".panel .cta");
  await picker.waitFor();
  assert.equal(await dialog.count(), 0);
  await page.getByRole("button", { name: "先用示例试试" }).tap();
  await rect.waitFor();
  const selection = await rect.getAttribute("style");
  await start.tap();
  await dialog.waitFor();
  assert(await dialog.locator("input[name=remember]").isChecked());
  await dialog.locator("#pass").fill("wrong");
  await dialog.locator(".cta").tap();
  await dialog.locator("[role=alert]").waitFor();
  await dialog.locator(".link").tap();
  assert.equal(await rect.getAttribute("style"), selection);
  assert.equal(uploads.length, 0);
  await start.tap();
  await dialog.locator("#pass").fill(code);
  await dialog.locator(".cta").tap();
  await page.locator(".panel [role=alert]").waitFor();
  assert.deepEqual(choices, ["true"]);
  assert.equal(uploads.length, 1);
  assert.equal(uploads[0].url.searchParams.get("mode"), "box");
  assert(uploads[0].url.searchParams.has("box"));
  await page.reload();
  await page.getByRole("button", { name: "先用示例试试" }).tap();
  await start.tap();
  await page.locator(".panel [role=alert]").waitFor();
  assert.equal(await dialog.count(), 0);
  assert.equal(uploads.length, 2);
  authorized = false;
  await start.tap();
  await dialog.waitFor();
  assert.equal(uploads.length, 2);
  await dialog.locator("input[name=remember]").uncheck();
  await dialog.locator("#pass").fill(code);
  await dialog.locator(".cta").tap();
  await page.locator(".panel [role=alert]").waitFor();
  assert.deepEqual(choices, ["true", "false"]);
  assert.equal(uploads.length, 3);
  assert(uploads.every((u) => u.authorized));
});
