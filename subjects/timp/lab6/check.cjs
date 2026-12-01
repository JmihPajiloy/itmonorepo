"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");
const { chromium } = require("playwright");

const publicUrl = "https://todomvc.com/examples/javascript-es5/dist/";
const origin = "http://todomvc.test";
const demoPath = "/examples/javascript-es5/dist/";
const vendor = path.join(__dirname, "vendor", "todomvc");
const output = path.join(__dirname, "verification");
const first = "Купить чай";
const second = "Сдать отчёт";

async function loadSnapshot() {
  const files = new Map();
  for (const name of await fs.readdir(path.join(vendor, demoPath))) {
    files.set(demoPath + name, path.join(vendor, demoPath, name));
  }
  files.set(demoPath, files.get(demoPath + "index.html"));
  files.set("/learn.json", path.join(vendor, "learn.json"));
  return files;
}

function todo(page) {
  const input = page.getByPlaceholder("What needs to be done?");
  const items = page.locator(".todo-list li");
  const bulk = page.locator(".toggle-all");
  return {
    input,
    items,
    bulk,
    async add(title) {
      await input.fill(title);
      await input.press("Enter");
    },
    async edit(index, title) {
      await items.nth(index).locator("label").dblclick();
      const field = items.nth(index).locator(".edit");
      await field.fill(title);
      return field;
    },
    toggle(index) {
      return items.nth(index).getByRole("checkbox").click();
    },
    toggleAll() {
      return page.getByText("Mark all as complete", { exact: true }).click();
    },
    async filter(name) {
      await page.getByRole("link", { name, exact: true }).click();
      await page.locator(".filters .selected").getByText(name, { exact: true }).waitFor();
    },
    rows() {
      return items.evaluateAll((elements) => elements.map((row) => [
        row.querySelector("label").textContent,
        row.querySelector("input.toggle").checked,
      ]));
    },
    count() {
      return page.locator(".todo-count").innerText();
    },
    async screenshot(name) {
      const box = await page.locator(".todoapp").boundingBox();
      const heading = await page.locator(".todoapp h1").boundingBox();
      const y = Math.max(0, Math.floor(heading.y - 12));
      const clip = {
        x: Math.floor(box.x - 16), y,
        width: Math.ceil(box.width + 32), height: Math.ceil(box.y + box.height - y + 18),
      };
      await page.screenshot({ clip, path: path.join(output, name + ".png") });
    },
  };
}

const cases = [
  ["T01", "Пустой список и добавление с обрезкой пробелов", {
    main: false, footer: false, focused: true, rows: [[first, false]], input: "", counter: "1 item left",
  }, async (page, app) => {
    const main = await page.locator(".main").isVisible();
    const footer = await page.locator(".footer").isVisible();
    const focused = await app.input.evaluate((field) => field === document.activeElement);
    await app.add(`  ${first}  `);
    return { main, footer, focused, rows: await app.rows(), input: await app.input.inputValue(), counter: await app.count() };
  }],
  ["T02", "Строка из пробелов не создаёт задачу", [], async (_page, app) => {
    await app.add("   ");
    return app.rows();
  }],
  ["T03", "Поштучное завершение и возврат в активные", {
    completed: [[first, true]], completedCounter: "0 items left", reopened: [[first, false]], reopenedCounter: "1 item left",
  }, async (_page, app) => {
    await app.add(first);
    await app.toggle(0);
    const completed = await app.rows();
    const completedCounter = await app.count();
    await app.toggle(0);
    return { completed, completedCounter, reopened: await app.rows(), reopenedCounter: await app.count() };
  }],
  ["T04", "Фильтры и переход задачи из Active в Completed", {
    active: [[second, false]], activeAfterToggle: [], completed: [[first, true], [second, true]], all: [[first, true], [second, true]],
  }, async (_page, app) => {
    await app.add(first);
    await app.add(second);
    await app.toggle(0);
    await app.filter("Active");
    const active = await app.rows();
    await app.screenshot("filters-active");
    await app.toggle(0);
    const activeAfterToggle = await app.rows();
    await app.filter("Completed");
    const completed = await app.rows();
    await app.filter("All");
    return { active, activeAfterToggle, completed, all: await app.rows() };
  }],
  ["T05", "Редактирование и сохранение по Enter", {
    rows: [["Купить кофе", false]], editing: false,
  }, async (page, app) => {
    await app.add(first);
    await (await app.edit(0, "  Купить кофе  ")).press("Enter");
    return { rows: await app.rows(), editing: await page.locator(".edit").isVisible() };
  }],
  ["T06", "Сохранение при уходе из поля редактирования", {
    rows: [["Купить кофе", false]], editing: false,
  }, async (page, app) => {
    await app.add(first);
    await app.edit(0, "Купить кофе");
    await app.input.click();
    return { rows: await app.rows(), editing: await page.locator(".edit").isVisible() };
  }],
  ["T07", "Отмена редактирования по Escape", {
    rows: [[first, false]], editing: false,
  }, async (page, app) => {
    await app.add(first);
    await (await app.edit(0, "Черновик")).press("Escape");
    return { rows: await app.rows(), editing: await page.locator(".edit").isVisible() };
  }],
  ["T08", "Пустое название при редактировании удаляет задачу", {
    rows: [], main: false, footer: false,
  }, async (page, app) => {
    await app.add(first);
    await (await app.edit(0, "   ")).press("Enter");
    return { rows: await app.rows(), main: await page.locator(".main").isVisible(), footer: await page.locator(".footer").isVisible() };
  }],
  ["T09", "Удаление выбранной задачи кнопкой ×", [[second, false]], async (_page, app) => {
    await app.add(first);
    await app.add(second);
    await app.items.first().hover();
    await app.items.first().locator(".destroy").click();
    return app.rows();
  }],
  ["T10", "Очистка только выполненных задач", {
    before: false, rows: [[second, false]], after: false, counter: "1 item left",
  }, async (page, app) => {
    await app.add(first);
    await app.add(second);
    const clear = page.locator(".clear-completed");
    const before = await clear.isVisible();
    await app.toggle(0);
    await clear.click();
    return { before, rows: await app.rows(), after: await clear.isVisible(), counter: await app.count() };
  }],
  ["T11", "Два массовых переключения из исходного активного состояния", {
    completed: [[first, true], [second, true]], reopened: [[first, false], [second, false]],
  }, async (_page, app) => {
    await app.add(first);
    await app.add(second);
    await app.toggleAll();
    const completed = await app.rows();
    await app.toggleAll();
    return { completed, reopened: await app.rows() };
  }],
  ["T12", "Массовый переключатель после поштучного завершения", {
    checkedBeforeClick: true, afterFirstClick: [[first, false], [second, false]],
  }, async (_page, app) => {
    await app.add(first);
    await app.add(second);
    await app.toggle(0);
    await app.toggle(1);
    const checkedBeforeClick = await app.bulk.isChecked();
    await app.toggleAll();
    return { checkedBeforeClick, afterFirstClick: await app.rows() };
  }],
  ["T13", "Сохранение списка и маршрута после перезагрузки", {
    before: [[second, false]], activeAfterReload: [[second, false]], activeSelected: true,
    allAfterReload: [[first, true], [second, false]],
  }, async (page, app) => {
    await app.add(first);
    await app.add(second);
    await app.toggle(0);
    await app.filter("Active");
    const before = await app.rows();
    await page.reload();
    const activeAfterReload = await app.rows();
    const activeSelected = (await page.locator(".filters .selected").getAttribute("href")) === "#/active";
    await app.screenshot("after-reload");
    // Маршрут All доступен по адресу даже при скрытой панели фильтров.
    await page.goto(origin + demoPath + "#/");
    await page.waitForFunction(() => document.querySelector(".filters .selected").getAttribute("href") === "#/");
    return { before, activeAfterReload, activeSelected, allAfterReload: await app.rows() };
  }],
  ["W01", "Ветви контроллера addItem", { blank: [], normal: [[first, false]] }, async (page) => {
    return page.evaluate((title) => {
      const model = new window.app.Model(new window.app.Store("white-box-add"));
      const controller = new window.app.Controller(model, new window.app.View(new window.app.Template()));
      controller.setView("#/");
      const read = () => {
        let rows;
        model.read((items) => { rows = items.map((item) => [item.title, item.completed]); });
        return rows;
      };
      controller.addItem("  ");
      const blank = read();
      controller.addItem(` ${title} `);
      return { blank, normal: read() };
    }, first);
  }],
  ["W02", "Ветви контроллера editItemSave", { renamed: ["Купить кофе"], removed: [] }, async (page) => {
    return page.evaluate((title) => {
      const model = new window.app.Model(new window.app.Store("white-box-edit"));
      const view = { bind() {}, render() {} };
      const controller = new window.app.Controller(model, view);
      controller.setView("#/");
      controller.addItem(title);
      let id;
      model.read((items) => { id = items[0].id; });
      controller.editItemSave(id, "  Купить кофе  ");
      let renamed;
      model.read((items) => { renamed = items.map((item) => item.title); });
      controller.editItemSave(id, "   ");
      let removed;
      model.read((items) => { removed = items.map((item) => item.title); });
      return { renamed, removed };
    }, first);
  }],
  ["W03", "Создание и повторное использование именованного Store", {
    fresh: [], sameName: [[first, true]], otherName: [], persistentKeys: [],
  }, async (page) => {
    return page.evaluate((title) => {
      const read = (store) => {
        let rows;
        store.findAll((items) => { rows = items.map((item) => [item.title, item.completed]); });
        return rows;
      };
      const store = new window.app.Store("white-box-store");
      const fresh = read(store);
      store.save({ title, completed: true });
      return {
        fresh,
        sameName: read(new window.app.Store("white-box-store")),
        otherName: read(new window.app.Store("another-store")),
        persistentKeys: Object.keys(localStorage),
      };
    }, first);
  }],
];

async function main() {
  const files = await loadSnapshot();
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({ channel: "chrome", chromiumSandbox: true });
  const results = [];
  try {
    for (const [id, name, expected, run] of cases) {
      const context = await browser.newContext({ viewport: { width: 1100, height: 720 } });
      try {
        await context.route("**/*", (route) => {
          const url = new URL(route.request().url());
          const file = url.origin === origin && files.get(url.pathname);
          return file ? route.fulfill({ path: file }) : route.fulfill({ status: 404 });
        });
        const page = await context.newPage();
        page.setDefaultTimeout(4000);
        const pageErrors = [];
        page.on("pageerror", (error) => pageErrors.push(error.message));
        let actual;
        let status = "PASS";
        let errorMessage;
        try {
          const response = await page.goto(origin + demoPath);
          if (!response?.ok()) throw new Error("Не загрузилась локальная копия TodoMVC");
          actual = await run(page, todo(page));
          assert.deepEqual(actual, expected);
        } catch (error) {
          status = error instanceof assert.AssertionError ? "FAIL" : "ERROR";
          if (status === "ERROR") errorMessage = error.message;
        }
        if (pageErrors.length) status = "ERROR";
        results.push({ id, name, status, expected, actual, errorMessage, pageErrors });
        console.log(`${id} ${status} — ${name}`);
      } finally {
        await context.close();
      }
    }
    const totals = { PASS: 0, FAIL: 0, ERROR: 0 };
    for (const result of results) totals[result.status]++;
    const evidence = {
      generatedAt: new Date().toISOString(), publicUrl, checkedUrl: origin + demoPath,
      chrome: browser.version(), playwright: require("playwright/package.json").version,
      platform: { name: os.platform(), version: os.version(), arch: os.arch() },
      viewport: { width: 1100, height: 720 }, totals, results,
    };
    await fs.writeFile(path.join(output, "automated-results.json"), JSON.stringify(evidence, null, 2) + "\n");
    console.log(`Всего ${results.length}, успешно ${totals.PASS}, дефекты ${totals.FAIL}, ошибки запуска сценариев ${totals.ERROR}.`);
    if (totals.FAIL || totals.ERROR) process.exitCode = 1;
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
