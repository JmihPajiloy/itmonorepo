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
      const page = await context.newPage();
      page.on("pageerror", error => errors.push(error.message));
      let posts = 0;
      page.on("request", request => { if (request.method() === "POST") posts++; });
      await page.goto(process.env.TIMP_TEST_URL);
      await page.waitForFunction(() => document.getElementById("preview").textContent.includes("browser"));
      await page.locator("#token").fill(process.env.TIMP_TEST_COLLECT_TOKEN);
      await page.locator("#consent").check();
      await page.locator("#native").setInputFiles(process.env.TIMP_TEST_NATIVE);
      await page.waitForFunction(() => document.getElementById("preview").textContent.includes('"username"'));
      assert.equal(await page.locator("#consent").isChecked(), false, "После смены файла требуется согласие");
      await page.getByRole("button", {name: "Передать сведения"}).click();
      assert.equal(posts, 0, "Форма не должна отправляться без согласия");
      await page.locator("#consent").check();
      await page.getByRole("button", {name: "Передать сведения"}).click();
      await page.waitForFunction(() => document.getElementById("status").textContent.startsWith("Сохранено."));
      assert.equal(posts, 1);
      assert.match(await page.locator("#status").textContent(), /все обязательные/);
      const clientId = await page.evaluate(() => localStorage.getItem("timp-lab3-client-id"));
      clients.push({client: index, client_id: clientId, result: "saved", same_host: true});
      if (index === 1) {
        await page.getByRole("button", {name: "Передать сведения"}).click();
        await page.waitForFunction(() => document.getElementById("status").textContent.startsWith("Сохранено."));
        await page.screenshot({path: path.join(process.env.TIMP_TEST_OUTPUT, "browser.png"), fullPage: true});
      }
      await context.close();
    }
    assert.equal(new Set(clients.map(client => client.client_id)).size, 4);
    assert.deepEqual(errors, []);
    const context = await browser.newContext({viewport: {width: 390, height: 844}});
    const page = await context.newPage();
    await page.goto(process.env.TIMP_TEST_URL);
    await page.waitForSelector("#preview:not(:empty)", {state: "attached"});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.locator("#token").fill("wrong-token");
    await page.locator("#consent").check();
    await page.getByRole("button", {name: "Передать сведения"}).click();
    await page.waitForFunction(() => document.getElementById("status").textContent.startsWith("Ошибка:"));
    await page.screenshot({path: path.join(process.env.TIMP_TEST_OUTPUT, "browser-mobile.png"), fullPage: true});
    await context.close();
    checks.push("four_isolated_contexts", "consent_required", "file_change_resets_consent", "real_native_file_upload",
                "repeat_submission", "wrong_token_rejected", "mobile_no_overflow", "no_javascript_errors");
    fs.writeFileSync(path.join(process.env.TIMP_TEST_OUTPUT, "browser-results.json"), JSON.stringify({
      browser: "Chromium " + browser.version(), execution: "four browser contexts on one physical host",
      clients, checks, actual_hardware_profiles: 1
    }, null, 2) + "\n");
    console.log("Браузер: 4 контекста на одном хосте; передача, согласие и отказ проверены.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
