"""Опыт с четырьмя клиентами в изолированной сети Docker."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import uuid
from urllib.request import Request, urlopen

IMAGE = "python:3.12.12-slim-bookworm"
ROOT = Path(__file__).resolve().parent
URL = "https://collector:8763/api/"


def docker(*args, env=None):
    return subprocess.check_output(["docker", *args], env=env, text=True, timeout=60).strip()


def mount(source, target, *, kind="bind", readonly=True):
    options = f"type={kind},source={source},target={target}"
    return ["--mount", options + (",readonly" if readonly else "")]


def issue_certificate(folder):
    configuration = folder / "cert.cnf"
    configuration.write_text(
        "[req]\nprompt = no\ndistinguished_name = dn\nx509_extensions = extensions\n"
        "[dn]\nCN = collector\n[extensions]\nsubjectAltName = DNS:collector\n"
        "basicConstraints = critical,CA:TRUE\nkeyUsage = critical,digitalSignature,keyCertSign\n",
        encoding="ascii",
    )
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-config", str(configuration), "-out", str(folder / "server.crt"),
         "-keyout", str(folder / "server.key")],
        check=True, capture_output=True, timeout=30,
    )


def api(route, token, payload=None):
    request = Request(
        URL + route,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    context = ssl.create_default_context(cafile="/server.crt")
    with urlopen(request, context=context, timeout=10) as response:
        return response.status, json.load(response)


def client(repeat):
    export = Path("/tmp/client-info.json")
    subprocess.run(
        [sys.executable, "-B", str(ROOT / "client.py"), "--consent", "--output", str(export)],
        check=True, capture_output=True,
    )
    payload = {
        "client_id": str(uuid.uuid4()),
        "consent": True,
        "browser": {
            "user_agent": "TIMP lab3 HTTPS check",
            "platform": sys.platform,
            "language": "ru",
            "timezone": "UTC",
        },
        "native": json.loads(export.read_bytes()),
    }
    own_ip = socket.gethostbyname(socket.gethostname())
    for _ in range(repeat):
        status, result = api("collect", os.environ["TIMP_CHECK_TOKEN"], payload)
        if status != 201 or result != {"saved": True, "complete": True, "peer_ip": own_ip}:
            raise RuntimeError(f"Сервер не подтвердил полную запись от {own_ip}")
    return {"peer_ip": own_ip, "client_id": payload["client_id"], "records": repeat}


def volume_summary():
    folders = {}
    for path in Path("/data").glob("*/*/*.json"):
        row = json.loads(path.read_bytes())
        address = path.parent.parent.name
        if row["peer_ip"] != address or row["client_id"] != path.parent.name:
            raise RuntimeError("Поле записи отличается от IP или UUID в пути")
        folders.setdefault(address, []).append(row["client_id"])
    return folders


def wait_for_server(name):
    for _ in range(50):
        if "Стенд: https://" in docker("logs", name):
            return
        if docker("inspect", "-f", "{{.State.Running}}", name) != "true":
            break
        time.sleep(0.1)
    raise RuntimeError("Контейнер сборщика не запустился")


def run_experiment(image):
    name = "timp3-" + uuid.uuid4().hex[:12]
    with tempfile.TemporaryDirectory(prefix="timp3-tls-") as temp, ExitStack() as cleanup:
        config = Path(temp)
        issue_certificate(config)
        tokens = {role: secrets.token_urlsafe(32) for role in ("collect", "admin")}
        for role, token in tokens.items():
            path = config / (role + ".token")
            path.write_text(token, encoding="ascii")
            path.chmod(0o600)
        docker("network", "create", "--internal", name)
        cleanup.callback(docker, "network", "rm", name)
        docker("volume", "create", name)
        cleanup.callback(docker, "volume", "rm", name)

        guest = ["--pull", "never", *mount(ROOT, "/app")]
        shared = ["--network", name, *mount(config / "server.crt", "/server.crt")]
        docker(
            "run", "--detach", "--name", name, "--network-alias", "collector",
            *guest, "--network", name, *mount(config, "/config"),
            *mount(name, "/data", kind="volume", readonly=False),
            image, "python", "-B", "/app/collector.py", "--bind", "0.0.0.0",
            "--cert", "/config/server.crt", "--key", "/config/server.key", "--storage", "/data",
            "--collect-token-file", "/config/collect.token", "--admin-token-file", "/config/admin.token",
        )
        cleanup.callback(docker, "rm", "-f", name)
        wait_for_server(name)

        clients = []
        for index, count in enumerate((2, 1, 1, 1), start=1):
            container = f"{name}-client-{index}"
            docker("run", "--detach", "--name", container, *guest, *shared, image, "sleep", "300")
            cleanup.callback(docker, "rm", "-f", container)
            clients.append(json.loads(docker(
                "exec", "--env", "TIMP_CHECK_TOKEN", container,
                "python", "-B", "/app/check_network.py", "client", str(count),
                env=dict(os.environ, TIMP_CHECK_TOKEN=tokens["collect"]),
            )))
        stats = json.loads(docker(
            "run", "--rm", *guest, *shared, "--env", "TIMP_CHECK_TOKEN",
            image, "python", "-B", "/app/check_network.py", "stats",
            env=dict(os.environ, TIMP_CHECK_TOKEN=tokens["admin"]),
        ))
        stored = json.loads(docker(
            "run", "--rm", *guest, "--network", "none", *mount(name, "/data", kind="volume"),
            image, "python", "-B", "/app/check_network.py", "volume",
        ))

    addresses = sorted(row["peer_ip"] for row in clients)
    expected = {row["peer_ip"]: [row["client_id"]] * row["records"] for row in clients}
    if len(set(addresses)) != 4 or stats["peer_ips"] != addresses:
        raise RuntimeError("Ожидалось четыре разных IP в статистике")
    if stats["clients"] != 4 or stats["complete_clients"] != 4 or stored != expected:
        raise RuntimeError("Статистика или записи тома отличаются от результатов клиентов")

    result = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "image": image,
        "transport": "HTTPS, certificate and hostname verified",
        "network": "isolated Docker bridge",
        "storage": "Docker volume verified from a separate read-only container",
        "records": sum(map(len, stored.values())),
        "records_by_ip": {address: len(stored[address]) for address in addresses},
        "statistics": stats,
    }
    path = ROOT / "verification/container-network.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"HTTPS: {stats['clients']} клиента с разными IP, {result['records']} записей на общем томе.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default=IMAGE, help="локальный образ Python с Linux")
    parser.add_argument("mode", choices=("run", "client", "stats", "volume"), nargs="?", default="run")
    parser.add_argument("repeat", type=int, nargs="?", default=1)
    args = parser.parse_args()
    if args.mode == "run":
        run_experiment(args.image)
    elif args.mode == "client":
        print(json.dumps(client(args.repeat)))
    elif args.mode == "stats":
        print(json.dumps(api("stats", os.environ["TIMP_CHECK_TOKEN"])[1]))
    else:
        print(json.dumps(volume_summary()))


if __name__ == "__main__":
    main()
