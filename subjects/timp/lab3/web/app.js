"use strict";
const byId = id => document.getElementById(id);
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
byId("native").addEventListener("change", async event => {
  native = null;
  byId("status").textContent = "Данные ещё не передавались.";
  const file = event.target.files[0];
  if (!file) return preview();
  try {
    if (file.size > 32768) throw new Error("Файл слишком большой");
    native = JSON.parse(await file.text());
  } catch {
    byId("status").textContent = "Не удалось прочитать JSON. Выберите файл client-info.json.";
    byId("native").value = "";
  }
  preview();
});
byId("form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!byId("consent").checked) return;
  const button = event.target.querySelector("button");
  button.disabled = true;
  byId("status").textContent = "Передача…";
  try {
    const response = await fetch("/api/collect", {
      method: "POST",
      headers: {"Content-Type": "application/json", "Authorization": "Bearer " + byId("token").value},
      body: JSON.stringify({client_id: clientId, consent: true, browser, native})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Ошибка сервера");
    byId("status").textContent = result.complete
      ? "Сохранено. Переданы сведения браузера и все обязательные поля компьютера."
      : "Сохранено. Переданы только сведения браузера; обязательные поля компьютера отсутствуют.";
  } catch (error) {
    byId("status").textContent = "Ошибка: " + error.message;
  } finally {
    button.disabled = false;
  }
});
