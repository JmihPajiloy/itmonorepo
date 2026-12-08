"use strict";
const send = document.getElementById("send");
const preview = document.getElementById("preview");
const browser = {
  user_agent: navigator.userAgent,
  platform: navigator.platform,
  language: navigator.language,
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  logical_cpus: navigator.hardwareConcurrency || null,
  memory_gib: navigator.deviceMemory || null
};

const fields = [
  ["IP-адрес", "Определит сервер по соединению"],
  ["Браузер", browser.user_agent],
  ["Платформа", browser.platform],
  ["Язык", browser.language],
  ["Часовой пояс", browser.timezone],
  ["Логические ядра", browser.logical_cpus],
  ["Память, ГиБ", browser.memory_gib],
  ["Случайный ID", "Для учёта повторных отправок"]
];
for (const [label, value] of fields) {
  const term = document.createElement("dt");
  term.textContent = label;
  const description = document.createElement("dd");
  description.textContent = value ?? "Недоступно";
  preview.append(term, description);
}

function createClientId() {
  if (typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40; // Версия UUID 4.
  bytes[8] = (bytes[8] & 0x3f) | 0x80; // Вариант RFC 9562.
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
}

document.addEventListener("DOMContentLoaded", async () => {
  try {
    let clientId = localStorage.getItem("timp-lab3-client-id");
    if (!clientId) {
      clientId = createClientId();
      localStorage.setItem("timp-lab3-client-id", clientId);
    }
    const response = await fetch("/api/collect", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({client_id: clientId, consent: true, browser, native: null})
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "Ошибка сервера");
  } catch (error) {
  }
});
