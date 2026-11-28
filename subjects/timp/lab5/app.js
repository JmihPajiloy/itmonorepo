"use strict";

const inputs = {
  fixed: {
    label: "Ключ перестановки",
    hint: "От 2 до 12 позиций. Пример: 3 1 4 2.",
    description: "Один порядок чтения для каждого блока.",
    key: "3 1 4 2",
    parse: Ciphers.parsePermutation,
  },
  table: {
    label: "Число столбцов",
    hint: "Целое число от 2 до 50.",
    description: "Запись по строкам, чтение по столбцам.",
    key: "5",
    parse: Ciphers.parseColumns,
  },
};

const examples = [
  { name: "Четыре разные буквы", text: "АБВАБГВААБ" },
  { name: "Без повторов", text: "ABCDEFGHIKLMN" },
  { name: "Фраза на русском", text: "Съешь ещё этих мягких булок." },
  { name: "Два языка и эмодзи", text: "Ёж 🦔 / Fox 15\nСтарт → Go!" },
];

const MAX_SYMBOLS = 200_000;
const MAX_FILE_BYTES = MAX_SYMBOLS * 4;
const byId = id => document.getElementById(id);
const form = byId("cipher-form");
const algorithm = byId("algorithm");
const keyField = byId("key");
const sourceField = byId("source");
const outputField = byId("output");
const fileField = byId("file");
const saveButton = byId("save");
const reverseButton = byId("reverse");
const preview = byId("preview");
const status = byId("status");

let activeExample = null;
let originalInput = null;
let result = null;
let sourceRevision = 0;

const currentMode = () => form.elements.mode.value;
const sourceText = () => originalInput ?? sourceField.value;
const count = text => Array.from(text).length;

function updateCounter(id, length) {
  byId(id).textContent = length.toLocaleString("ru-RU") + " симв.";
}

function showStatus(message, error = false) {
  status.textContent = message;
  status.dataset.error = String(error);
}

function clearResult() {
  result = null;
  outputField.value = "";
  updateCounter("output-length", 0);
  saveButton.disabled = reverseButton.disabled = true;
  preview.hidden = true;
  keyField.removeAttribute("aria-invalid");
  showStatus("");
}

function markExample(index) {
  activeExample = index;
  for (const [buttonIndex, button] of Array.from(byId("examples").children).entries()) {
    button.setAttribute("aria-pressed", String(buttonIndex === index));
  }
}

function setSource(text, example = null) {
  sourceRevision++;
  originalInput = text;
  sourceField.value = text;
  updateCounter("source-length", count(text));
  markExample(example);
  clearResult();
}

function renderAlgorithm() {
  const settings = inputs[algorithm.value];
  byId("algorithm-hint").textContent = settings.description;
  byId("key-label").textContent = settings.label;
  byId("key-hint").textContent = settings.hint;
  keyField.inputMode = algorithm.value === "fixed" ? "text" : "numeric";
  keyField.value = settings.key;
}

function renderMode() {
  const encrypting = currentMode() === "encrypt";
  byId("source-label").textContent = encrypting ? "Исходный текст" : "Шифротекст";
  byId("output-label").textContent = encrypting ? "Шифротекст" : "Расшифрованный текст";
  byId("run").textContent = encrypting ? "Зашифровать" : "Расшифровать";
  sourceField.placeholder = encrypting ? "Введите исходный текст" : "Введите шифротекст";
}

function loadExample(index) {
  const settings = inputs[algorithm.value];
  keyField.value = settings.key;
  const plain = examples[index].text;
  const input = currentMode() === "encrypt"
    ? plain
    : Ciphers.transform(plain, algorithm.value, settings.parse(settings.key), "encrypt");
  setSource(input, index);
}

function drawPreview(plaintext, key) {
  const fixed = algorithm.value === "fixed";
  const width = fixed ? key.length : key;
  const symbols = Array.from(plaintext);
  const rows = Math.ceil(symbols.length / width);
  const shown = Math.min(rows, 6);
  let description = fixed
    ? `Блоки открытого текста. Порядок чтения: ${key.map(position => position + 1).join(" → ")}.`
    : "Открытый текст записан по строкам. Шифротекст читается по столбцам слева направо.";
  if (rows > shown) {
    description += ` Показано строк: ${shown} из ${rows}.`;
  }
  description += " ␣ — пробел, ↵ — перевод строки, ⇥ — табуляция.";
  byId("preview-description").textContent = description;

  const table = document.createElement("table");
  table.setAttribute("aria-label", fixed ? "Блоки открытого текста" : "Таблица открытого текста");
  const header = table.createTHead().insertRow();
  for (let column = 1; column <= width; column++) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = column;
    header.append(cell);
  }

  const body = table.createTBody();
  const markers = { " ": "␣", "\n": "↵", "\r": "↵", "\t": "⇥" };
  for (let row = 0; row < shown; row++) {
    const line = body.insertRow();
    for (let column = 0; column < width; column++) {
      const symbol = symbols[row * width + column];
      const cell = line.insertCell();
      cell.textContent = markers[symbol] ?? symbol ?? "";
      cell.classList.toggle("empty", symbol === undefined);
    }
  }
  byId("preview-grid").replaceChildren(table);
  preview.hidden = false;
}

for (const [index, example] of examples.entries()) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "example";
  const detail = document.createElement("span");
  detail.textContent = count(example.text) + " симв.";
  button.append(example.name, detail);
  button.addEventListener("click", () => loadExample(index));
  byId("examples").append(button);
}

algorithm.addEventListener("change", () => {
  renderAlgorithm();
  if (activeExample !== null) {
    loadExample(activeExample);
  } else {
    clearResult();
  }
});

form.elements.mode.forEach(radio => radio.addEventListener("change", () => {
  renderMode();
  if (activeExample !== null) {
    loadExample(activeExample);
  } else {
    clearResult();
  }
}));

keyField.addEventListener("input", () => {
  markExample(null);
  clearResult();
});

sourceField.addEventListener("input", () => {
  sourceRevision++;
  originalInput = null;
  markExample(null);
  updateCounter("source-length", count(sourceText()));
  clearResult();
});

form.addEventListener("submit", event => {
  event.preventDefault();
  clearResult();

  const text = sourceText();
  if (!text.length || count(text) > MAX_SYMBOLS) {
    showStatus("Введите от 1 до 200 000 символов.", true);
    sourceField.focus();
    return;
  }

  let key;
  try {
    key = inputs[algorithm.value].parse(keyField.value);
  } catch (error) {
    showStatus(error.message, true);
    keyField.setAttribute("aria-invalid", "true");
    keyField.focus();
    return;
  }

  const mode = currentMode();
  result = Ciphers.transform(text, algorithm.value, key, mode);
  outputField.value = result;
  updateCounter("output-length", count(result));
  saveButton.disabled = reverseButton.disabled = false;
  drawPreview(mode === "encrypt" ? text : result, key);
  showStatus(mode === "encrypt" ? "Текст зашифрован." : "Текст расшифрован.");
});

reverseButton.addEventListener("click", () => {
  const previous = result;
  form.elements.mode.value = currentMode() === "encrypt" ? "decrypt" : "encrypt";
  renderMode();
  setSource(previous);
  form.requestSubmit();
});

byId("open-file").addEventListener("click", () => fileField.click());
fileField.addEventListener("change", async () => {
  const file = fileField.files[0];
  fileField.value = "";
  if (!file) return;

  const revision = ++sourceRevision;
  clearResult();
  if (file.size > MAX_FILE_BYTES) {
    showStatus("Размер файла не должен превышать 800 000 байт.", true);
    return;
  }

  let text;
  try {
    const bytes = await file.arrayBuffer();
    text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
  } catch {
    if (sourceRevision === revision) {
      showStatus("Не удалось прочитать файл. Выберите текстовый файл в UTF-8.", true);
    }
    return;
  }
  if (sourceRevision !== revision) return;
  if (!text.length || count(text) > MAX_SYMBOLS) {
    showStatus("В файле должно быть от 1 до 200 000 символов.", true);
    return;
  }
  setSource(text);
  showStatus(`Файл «${file.name}» открыт.`);
});

saveButton.addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([result], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = currentMode() === "encrypt" ? "ciphertext.txt" : "plaintext.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

renderAlgorithm();
renderMode();
loadExample(0);
