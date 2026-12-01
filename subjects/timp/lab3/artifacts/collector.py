"""Сервер согласованного сбора данных на локальный или смонтированный сетевой диск."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import threading
import uuid

from common import canonical, private_dir, write_private

MAX_BODY = 65536
WEB_ROOT = Path(__file__).resolve().parent / "web"


def validate_payload(obj):
    if not isinstance(obj, dict) or obj.get("consent") is not True:
        raise ValueError("Требуется согласие пользователя")
    client_id = obj.get("client_id")
    if not isinstance(client_id, str):
        raise ValueError("Неверный UUID клиента")
    client_id = str(uuid.UUID(client_id))
    browser = obj.get("browser")
    if not isinstance(browser, dict):
        raise ValueError("Нет сведений браузера")
    for name in ("user_agent", "platform", "language", "timezone"):
        if not isinstance(browser.get(name), str) or len(browser[name]) > 1024:
            raise ValueError("Неверное поле браузера: " + name)
    for name in ("logical_cpus", "memory_gib"):
        value = browser.get(name)
        if value is not None and (type(value) not in (int, float) or not 0 < value <= 1048576):
            raise ValueError("Неверное числовое поле")
    browser = {name: browser.get(name) for name in
               ("user_agent", "platform", "language", "timezone", "logical_cpus", "memory_gib")}
    native = obj.get("native")
    if native is not None:
        if not isinstance(native, dict):
            raise ValueError("Неверный файл локального сборщика")
        for name in ("username", "hostname", "cpu", "os", "os_version", "architecture"):
            if not isinstance(native.get(name), str) or not 0 < len(native[name]) <= 1024:
                raise ValueError("Нет обязательного поля локального сборщика: " + name)
        for name in ("logical_cpus", "memory_bytes"):
            if type(native.get(name)) is not int or not 0 < native[name] <= 2**60:
                raise ValueError("Нет числового поля локального сборщика: " + name)
        native = {name: native[name] for name in
                  ("username", "hostname", "cpu", "logical_cpus", "memory_bytes",
                   "os", "os_version", "architecture")}
    return {"client_id": client_id, "consent": True, "browser": browser, "native": native}


class CollectorServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, storage, collect_token, admin_token):
        if collect_token == admin_token:
            raise ValueError("Токены участника и администратора должны различаться")
        if ":" in address[0]:
            self.address_family = socket.AF_INET6
        self.storage = storage.resolve()
        private_dir(self.storage)
        self.collect_token = collect_token
        self.admin_token = admin_token
        self.storage_lock = threading.Lock()
        super().__init__(address, Handler)

    def store(self, record):
        ip_folder = self.storage / record["peer_ip"].replace(":", "_")
        folder = ip_folder / record["client_id"]
        data = canonical(record)
        with self.storage_lock:
            private_dir(ip_folder)
            private_dir(folder)
            write_private(folder / (str(uuid.uuid4()) + ".json"), data)

    def statistics(self):
        # Последняя запись на браузерный client_id; повтор не увеличивает число клиентов.
        latest = {}
        for path in sorted(self.storage.glob("*/*/*.json")):
            obj = json.loads(path.read_bytes())
            old = latest.get(obj["client_id"])
            if old is None or obj["received_at"] > old["received_at"]:
                latest[obj["client_id"]] = obj
        native = [obj["native"] for obj in latest.values() if obj["native"]]
        ram = [obj["memory_bytes"] / 2**30 for obj in native]
        cpus = [obj["logical_cpus"] for obj in native]
        return {"clients": len(latest), "complete_clients": len(native),
                "peer_ips": sorted({obj["peer_ip"] for obj in latest.values()}),
                "os_counts": dict(Counter(obj["os"] for obj in native)),
                "cpu_counts": dict(Counter(obj["cpu"] for obj in native)),
                "memory_gib": {"min": min(ram), "max": max(ram), "mean": sum(ram) / len(ram)} if ram else None,
                "logical_cpus": {"min": min(cpus), "max": max(cpus), "mean": sum(cpus) / len(cpus)} if cpus else None}


class Handler(BaseHTTPRequestHandler):
    server_version = "TIMP-Lab3"

    def log_message(self, *_):
        pass  # Не сохраняем токены, URL и персональные данные в access log.

    def reply(self, status, data, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else canonical(data)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; "
                         "script-src 'self'; style-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self, token):
        supplied = self.headers.get("Authorization", "")
        return hmac.compare_digest(supplied.encode(), ("Bearer " + token).encode())

    def do_GET(self):
        if self.path == "/api/stats":
            if not self.authorized(self.server.admin_token):
                return self.reply(401, {"error": "Требуется токен администратора"})
            with self.server.storage_lock:
                statistics = self.server.statistics()
            return self.reply(200, statistics)
        files = {"/": ("index.html", "text/html; charset=utf-8"),
                 "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                 "/style.css": ("style.css", "text/css; charset=utf-8")}
        if self.path not in files:
            return self.reply(404, {"error": "Не найдено"})
        name, mime = files[self.path]
        self.reply(200, (WEB_ROOT / name).read_bytes(), mime)

    def do_POST(self):
        if self.path != "/api/collect":
            return self.reply(404, {"error": "Не найдено"})
        if not self.authorized(self.server.collect_token):
            return self.reply(401, {"error": "Неверный токен участника"})
        try:
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, {"error": "Нужен application/json"})
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                return self.reply(413, {"error": "Допустимо 1–65536 байт"})
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Тело запроса получено не полностью")
            obj = validate_payload(json.loads(body))
            # Только адрес TCP-соединения; X-Forwarded-For не является доверенным.
            peer_ip = str(ipaddress.ip_address(self.client_address[0]))
            obj.update(peer_ip=peer_ip, received_at=datetime.now(timezone.utc).isoformat())
            self.server.store(obj)
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "Некорректные данные или отсутствует согласие"})
        except OSError:
            return self.reply(500, {"error": "Серверу не удалось сохранить сведения"})
        self.reply(201, {"saved": True, "complete": obj["native"] is not None, "peer_ip": peer_ip})


def get_token(path):
    if path.exists():
        token = path.read_text().strip()
        if len(token) < 32:
            raise ValueError("Токен должен содержать не менее 32 символов")
        return token
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    token = secrets.token_urlsafe(32)
    write_private(path, token.encode())
    return token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8763)
    parser.add_argument("--storage", type=Path, default=Path("work/network-share"))
    parser.add_argument("--collect-token-file", type=Path, default=Path("work/collect.token"))
    parser.add_argument("--admin-token-file", type=Path, default=Path("work/admin.token"))
    parser.add_argument("--cert", type=Path)
    parser.add_argument("--key", type=Path)
    args = parser.parse_args()
    if bool(args.cert) != bool(args.key):
        parser.error("--cert и --key указываются вместе")
    if args.bind not in ("127.0.0.1", "::1", "localhost") and not args.cert:
        parser.error("Для прослушивания локальной сети нужны --cert и --key (HTTPS)")
    context = None
    try:
        if args.cert:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(str(args.cert), str(args.key))
        collect_token = get_token(args.collect_token_file)
        admin_token = get_token(args.admin_token_file)
        with CollectorServer((args.bind, args.port), args.storage, collect_token, admin_token) as server:
            if context:
                server.socket = context.wrap_socket(server.socket, server_side=True)
            scheme = "https" if context else "http"
            host = f"[{args.bind}]" if ":" in args.bind else args.bind
            print(f"Стенд: {scheme}://{host}:{server.server_port}/", flush=True)
            print("Участник вводит токен из " + str(args.collect_token_file), flush=True)
            print("Статистика /api/stats доступна с отдельным токеном администратора.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Не удалось запустить сервер: {exc}\n")


if __name__ == "__main__":
    main()
