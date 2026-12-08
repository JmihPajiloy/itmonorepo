"""Клиент REST API контроллера GNS3 2.2 и консолей узлов (telnet)."""

import json
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
OPTION_COMMANDS = (DO, DONT, WILL, WONT)
# Управляющие последовательности ANSI в выводе справки VPCS
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


class ApiError(RuntimeError):
    """Ответ API с кодом ошибки."""


class Controller:
    """REST API сервера GNS3 (контроллера или вычислительного сервера)."""

    def __init__(self, url="http://127.0.0.1:3080/v2"):
        self.url = url.rstrip("/")

    def request(self, method, path, body=None, timeout=120, raw=False):
        data, headers = None, {}
        if body is not None and not isinstance(body, (bytes, bytearray)):
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        elif body is not None:
            data = bytes(body)
            headers["Content-Type"] = "application/octet-stream"
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                payload = response.read()
        except urllib.error.HTTPError as error:
            text = error.read().decode(errors="replace")
            raise ApiError(f"{method} {path}: HTTP {error.code}: {text}") from None
        if raw:
            return payload
        return json.loads(payload) if payload else None

    def get(self, path, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path, body=None, **kwargs):
        return self.request("POST", path, body, **kwargs)

    def put(self, path, body=None, **kwargs):
        return self.request("PUT", path, body, **kwargs)

    def delete(self, path, **kwargs):
        return self.request("DELETE", path, **kwargs)

    def running(self):
        try:
            return self.get("/version", timeout=3)["version"]
        except (OSError, ApiError, KeyError, ValueError):
            return None


def ensure_controller(app="/Applications/GNS3.app", log=None):
    """Вернуть контроллер GNS3 на этом компьютере, запустив его при необходимости."""

    controller = Controller()
    if controller.running():
        return controller
    server = Path(app) / "Contents/MacOS/gns3server"
    if not server.is_file():
        raise FileNotFoundError(f"Не найден сервер GNS3: {server}")
    log = Path(log) if log else Path.home() / "GNS3/gns3_server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as output:
        subprocess.Popen(
            [str(server), "--local", "--port", "3080"],
            stdout=output, stderr=output, stdin=subprocess.DEVNULL, start_new_session=True,
        )
    for _ in range(60):
        if controller.running():
            return controller
        time.sleep(0.5)
    raise RuntimeError(f"Контроллер GNS3 не запустился, см. журнал {log}")


class Console:
    """Telnet-клиент консоли узла: команды, ожидание приглашения, журнал сеанса."""

    # Приглашение IOS (R1>, IOU1(config-if)#) и VPCS (PC1>) в конце принятых данных
    PROMPT = re.compile(r"(?:\A|[\r\n])\r?[^\r\n]{1,100}[>#] ?\Z", re.S)
    # Строка приглашения целиком — чтобы отрезать её от вывода команды
    PROMPT_LINE = re.compile(r"[\r\n]+[^\r\n]{1,100}[>#] ?\Z")

    def __init__(self, host, port, transcript=None):
        self.host, self.port = host, port
        self.transcript = Path(transcript) if transcript else None
        self.socket = None
        self.buffer = b""
        self.pending = ""
        self.log = None
        self.opened = False

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.close()

    def connect(self):
        self.socket = socket.create_connection((self.host, self.port), timeout=10)
        self.socket.settimeout(0.25)
        if self.transcript:
            self.transcript.parent.mkdir(parents=True, exist_ok=True)
            self.log = self.transcript.open("ab")
        # VPCS не выводит приглашение, пока клиент не ответит на согласование telnet
        self._pump(0.5)
        self._pump(0.3)

    def close(self):
        if self.socket:
            self.socket.close()
            self.socket = None
        if self.log:
            self.log.close()
            self.log = None

    def _receive(self, timeout):
        """Принять данные до тайм-аута; команды согласования telnet отбрасываются."""
        self.socket.settimeout(timeout)
        try:
            data = self.socket.recv(65536)
        except socket.timeout:
            return
        if not data:
            raise ConnectionError(f"Консоль {self.host}:{self.port} закрыта")
        if self.log:
            self.log.write(data)
            self.log.flush()
        self.buffer += data

    def _clean(self):
        """Убрать команды telnet из буфера и ответить отказами на согласование параметров."""
        out, reply, i = bytearray(), bytearray(), 0
        data, self.buffer = self.buffer, b""
        while i < len(data):
            byte = data[i]
            if byte != IAC:
                out.append(byte)
                i += 1
                continue
            if i + 1 >= len(data):
                # Команда обрезана — дождаться её продолжения
                self.buffer = data[i:]
                break
            command = data[i + 1]
            if command == IAC:
                out.append(IAC)
                i += 2
            elif command in OPTION_COMMANDS:
                if i + 2 >= len(data):
                    self.buffer = data[i:]
                    break
                if command == DO:
                    reply += bytes((IAC, WONT, data[i + 2]))
                elif command == WILL:
                    reply += bytes((IAC, DONT, data[i + 2]))
                i += 3
            elif command == SB:
                end = data.find(bytes((IAC, SE)), i + 2)
                if end < 0:
                    self.buffer = data[i:]
                    break
                i = end + 2
            else:
                i += 2
        if reply:
            self.socket.sendall(reply)
        return bytes(out)

    def _pump(self, timeout):
        """Дочитать доступные данные и добавить текст к ожидающему выводу."""
        self._receive(timeout)
        self.pending += self._clean().decode("utf-8", errors="replace")

    def read_until(self, pattern, timeout=30):
        """Дождаться шаблона в конце данных и вернуть весь накопленный текст."""
        regex = re.compile(pattern, re.S) if isinstance(pattern, str) else pattern
        deadline = time.monotonic() + timeout
        while not regex.search(self.pending):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(
                    f"Нет ответа на консоли {self.host}:{self.port}: ждали {pattern.pattern!r}")
            self._pump(min(0.25, remaining))
        # Приглашение может прийти не целиком; берём краткую паузу и забираем остаток
        self._pump(0.3)
        text, self.pending = self.pending, ""
        return text

    def sendline(self, line=""):
        if self.socket is None:
            raise ConnectionError("Консоль не подключена")
        self.socket.sendall(line.encode() + b"\n")

    def wait_prompt(self, timeout=60):
        """Дождаться приглашения. Перевод строки посылается один раз при подключении:
        пустая строка в приглашении VPCS повторяет предыдущую команду."""
        if not self.opened:
            self.sendline()
            self.opened = True
        return self.read_until(self.PROMPT, timeout)

    def command(self, line, timeout=60):
        """Выполнить команду и вернуть вывод без повторённой команды и приглашения."""
        self.sendline(line)
        output = self.read_until(self.PROMPT, timeout)
        start = output.find(line)
        if start >= 0:
            output = output[start + len(line):]
        output = ANSI.sub("", output)
        output = self.PROMPT_LINE.sub("", output)
        return output.replace("\r\n", "\n").replace("\r", "").lstrip("\n").rstrip()
