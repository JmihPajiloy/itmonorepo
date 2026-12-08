"use strict";
// NODE_PATH должен указывать на каталог с playwright, либо установите пакет локально.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

(async () => {
  const browser = await chromium.launch({headless: true,
    ...(process.env.CHROMIUM_EXECUTABLE ? {executablePath: process.env.CHROMIUM_EXECUTABLE} :
       process.env.BROWSER_CHANNEL ? {channel: process.env.BROWSER_CHANNEL} : {})});
  const clients = [];
  const checks = [];
  const errors = [];
  try {
    for (let index = 1; index <= 4; index++) {
      const context = await browser.newContext({viewport: {width: 1100, height: 1000}});
      if (index === 1) {
        await context.addInitScript(() => {
          Object.defineProperty(Crypto.prototype, "randomUUID", {value: undefined});
        });
      }
      const page = await context.newPage();
      page.on("pageerror", error => errors.push(error.message));
      const posts = [];
      page.on("request", request => { if (request.method() === "POST") posts.push(request); });
      await page.goto(process.env.TIMP_TEST_URL);
      await page.waitForSelector("#preview dt", {state: "attached"});
      assert.equal(await page.locator("input, textarea, select").count(), 0);
      assert.equal(posts.length, 0, "Открытие страницы не должно отправлять данные");
      assert.equal(await page.evaluate(() => localStorage.getItem("timp-lab3-client-id")), null);
      const send = page.getByRole("button", {name: "Согласен отправить данные"});
      if (index === 1) {
        const summary = page.getByText("Какие данные отправятся");
        await summary.click();
        await page.waitForSelector("#preview dd");
        assert.match(await page.locator("#preview").textContent(), /IP-адрес/);
        assert.equal(posts.length, 0, "Просмотр сведений не должен отправлять данные");
        await summary.click();
      }
      await send.click();
      await page.getByText("Сведения сохранены.", {exact: true}).waitFor();
      assert.equal(posts.length, 1);
      const payload = posts[0].postDataJSON();
      assert.equal(payload.consent, true);
      assert.equal(payload.native, null);
      assert.equal(payload.browser.user_agent, await page.evaluate(() => navigator.userAgent));
      assert.equal(posts[0].headers().authorization, undefined);
      const clientId = await page.evaluate(() => localStorage.getItem("timp-lab3-client-id"));
      assert.match(clientId, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
      assert.equal(payload.client_id, clientId);
      clients.push({client: index, client_id: clientId, result: "saved", same_host: true});
      if (index === 1) {
        await page.reload();
        await page.waitForSelector("#preview dt", {state: "attached"});
        assert.equal(posts.length, 1, "Перезагрузка страницы не должна повторять отправку");
        await send.click();
        await page.getByText("Сведения сохранены.", {exact: true}).waitFor();
        assert.equal(posts.length, 2);
        assert.equal(posts[1].postDataJSON().client_id, clientId);
        await page.screenshot({path: path.join(process.env.TIMP_TEST_OUTPUT, "browser.png"), fullPage: true});
      }
      await context.close();
    }
    assert.equal(new Set(clients.map(client => client.client_id)).size, 4);
    const context = await browser.newContext({viewport: {width: 390, height: 844}});
    const page = await context.newPage();
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(process.env.TIMP_TEST_URL);
    const summary = page.getByText("Какие данные отправятся");
    await summary.click();
    await page.waitForSelector("#preview dd");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await summary.click();
    await page.screenshot({path: path.join(process.env.TIMP_TEST_OUTPUT, "browser-mobile.png"), fullPage: true});
    await context.close();
    assert.deepEqual(errors, []);
    checks.push("four_isolated_contexts", "no_input_controls", "no_submission_on_open_or_reload",
                "preview_without_submission", "consent_by_button", "browser_only_submission",
                "uuid_without_randomUUID", "repeat_submission", "no_participant_token",
                "mobile_no_overflow", "no_javascript_errors");
    fs.writeFileSync(path.join(process.env.TIMP_TEST_OUTPUT, "browser-results.json"), JSON.stringify({
      browser: "Chromium " + browser.version(), execution: "four browser contexts on one physical host",
      clients, checks, actual_hardware_profiles: 1
    }, null, 2) + "\n");
    console.log("Браузер: 4 контекста. Проверены просмотр без отправки и отправка одной кнопкой.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
