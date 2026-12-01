"use strict";
const byId = id => document.getElementById(id);
const form = byId("form");
const fileInput = byId("native");
const consent = byId("consent");
const status = byId("status");
const submit = form.querySelector("button");
let clientId = localStorage.getItem("timp-lab3-client-id");
if (!clientId) {
  clientId = crypto.randomUUID();
  localStorage.setItem("timp-lab3-client-id", clientId);
}
const browser = {
  user_agent: navigator.userAgent,
  platform: navigator.platform,
  language: navigator.language,
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  logical_cpus: navigator.hardwareConcurrency || null,
  memory_gib: navigator.deviceMemory || null
};
let native = null;
const preview = () => { byId("preview").textContent = JSON.stringify({browser, native}, null, 2); };
preview();
fileInput.addEventListener("change", async () => {
  native = null;
  consent.checked = false;
  status.textContent = "Данные ещё не передавались.";
  const file = fileInput.files[0];
  if (!file) return preview();
  fileInput.disabled = submit.disabled = true;
  try {
    if (file.size > 32768) throw new Error("Файл слишком большой");
    native = JSON.parse(await file.text());
    if (!native || typeof native !== "object" || Array.isArray(native)) {
      throw new Error("Ожидается JSON-объект");
    }
  } catch {
    native = null;
    status.textContent = "Не удалось прочитать JSON. Выберите файл client-info.json.";
    fileInput.value = "";
  } finally {
    preview();
    fileInput.disabled = submit.disabled = false;
  }
});
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (!consent.checked || submit.disabled) return;
  fileInput.disabled = submit.disabled = true;
  status.textContent = "Передача…";
  try {
    const response = await fetch("/api/collect", {
      method: "POST",
      headers: {"Content-Type": "application/json", "Authorization": "Bearer " + byId("token").value},
      body: JSON.stringify({client_id: clientId, consent: true, browser, native})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Ошибка сервера");
    status.textContent = result.complete
      ? "Сохранено. Переданы сведения браузера и все обязательные поля компьютера."
      : "Сохранено. Переданы только сведения браузера; обязательные поля компьютера отсутствуют.";
  } catch (error) {
    status.textContent = "Ошибка: " + error.message;
  } finally {
    fileInput.disabled = submit.disabled = false;
  }
});
