"""Выполняется внутри выделенного контейнера с --network none."""

import json
import os
import re
import select
import shlex
import signal
import subprocess as sp
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from topology import (
    ALT_A, ALT_B, NODES, PORT, V1_LINKS, V2_LINKS, V2_PATHS, address, host_prefix, loopback,
    primary,
)

ROOT = Path(sys.argv[1])
A, B = 4, 2


def command(node, *args):
    prefix = () if node is None else ("ip", "netns", "exec", f"pc{node}")
    return (*prefix, *map(str, args))


def note(log, text):
    with (ROOT / "verification" / f"{log}.txt").open("a") as file:
        file.write(text)


def run(log, node, *args, expect=0, data=None):
    cmd = command(node, *args)
    result = sp.run(cmd, input=data, text=True, capture_output=True, timeout=12)
    note(log, f"$ {shlex.join(cmd)}\n{result.stdout}{result.stderr}")
    if result.returncode:
        note(log, f"[код завершения {result.returncode}]\n")
    note(log, "\n")
    if result.returncode != expect:
        raise RuntimeError(f"{shlex.join(cmd)}: {result.returncode}, ожидалось {expect}\n"
                           f"{result.stdout}{result.stderr}")
    return result.stdout


def topology(variant):
    log = f"commands-v{variant}"
    links = V1_LINKS if variant == 1 else V2_LINKS
    for node in NODES:
        run(log, None, "ip", "netns", "add", f"pc{node}")
        run(log, node, "ip", "link", "set", "lo", "up")
        run(log, node, "sysctl", "-w", "net.ipv4.ip_forward=1",
            "net.ipv6.conf.all.forwarding=1", "net.ipv4.conf.all.rp_filter=0",
            "net.ipv4.conf.default.rp_filter=0", "net.ipv4.conf.all.send_redirects=0",
            "net.ipv4.conf.default.send_redirects=0", "net.ipv6.conf.default.accept_dad=0")
    for left, right in links:
        run(log, None, "ip", "link", "add", f"to{right}", "netns", f"pc{left}",
            "type", "veth", "peer", "name", f"to{left}", "netns", f"pc{right}")
        for node, peer in ((left, right), (right, left)):
            dev = f"to{peer}"
            run(log, node, "ip", "link", "set", dev, "up")
            run(log, node, "ip", "-4", "addr", "add",
                f"{address(node, peer, 4, variant)}/31", "dev", dev)
            run(log, node, "ip", "-6", "addr", "add",
                f"{address(node, peer, 6, variant)}/127", "dev", dev, "nodad")
    return log


def route(log, version, variant, node, dest, peer, *options):
    run(log, node, "ip", f"-{version}", "route", "add", dest, "via",
        address(peer, node, version, variant), "dev", f"to{peer}", *options)


def setup_basic(log):
    for version in (4, 6):
        default = {1: 3, 2: 3, 4: 3}
        for node, peer in default.items():
            route(log, version, 1, node, "default", peer)
    for node, alias in ((A, ALT_A), (B, ALT_B)):
        run(log, node, "ip", "-4", "addr", "add", f"{alias}/32", "dev", "lo")
        route(log, 4, 1, 3, f"{alias}/32", node)


def setup_v1(log, version):
    run(log, 3, "ip", f"-{version}", "rule", "add", "priority", 101,
        "from", f"{primary(4, version)}/{host_prefix(version)}", "iif", "to4",
        "lookup", 101)
    route(log, version, 1, 3, f"{primary(2, version)}/{host_prefix(version)}",
          1, "table", 101)


def setup_v2(log):
    for version in (4, 6):
        prefix = host_prefix(version)
        for node in NODES:
            run(log, node, "ip", f"-{version}", "addr", "add",
                f"{loopback(node, version)}/{prefix}", "dev", "lo")
            for source in NODES:
                table = 100 + source
                run(log, node, "ip", f"-{version}", "rule", "add", "priority", table,
                    "from", f"{loopback(source, version)}/{prefix}", "lookup", table)
                if source != node:
                    # Маршрут для служебных сообщений с адресом интерфейса.
                    route(log, version, 6, node, f"{loopback(source, version)}/{prefix}",
                          source)
        for forward in V2_PATHS:
            for path in (forward, forward[::-1]):
                source, dest = path[0], path[-1]
                for node, peer in zip(path, path[1:]):
                    route(log, version, 6, node, f"{loopback(dest, version)}/{prefix}",
                          peer, "table", 100 + source)


def snapshot(log, version, table="all"):
    for node in NODES:
        note(log, f"=== pc{node}, IPv{version} ===\n")
        run(log, node, "ip", f"-{version}", "-br", "addr")
        run(log, node, "ip", f"-{version}", "rule", "show")
        run(log, node, "ip", f"-{version}", "route", "show", "table", table)
        if version == 4:
            run(log, node, "iptables-save")


def wait_for(proc, ready, label):
    deadline = time.monotonic() + 4
    while proc.poll() is None and time.monotonic() < deadline:
        if ready():
            return
        time.sleep(0.03)
    raise RuntimeError(f"Не удалось запустить {label}")


@contextmanager
def capture(group, links, expression):
    active = []
    try:
        for left, right in links:
            stem = f"{group}-{left}{right}"
            status = ROOT / "verification" / f"{stem}-capture.txt"
            path = ROOT / "captures" / f"{stem}.pcap"
            cmd = command(left, "tcpdump", "--immediate-mode", "-U", "-s", 0, "-n", "-i", f"to{right}",
                          "-w", path, expression)
            with status.open("w") as file:
                file.write(f"$ {shlex.join(cmd)}\n")
                file.flush()
                proc = sp.Popen(cmd, stdout=file, stderr=sp.STDOUT)
            active.append(proc)
            wait_for(proc, lambda: "listening on" in status.read_text(), stem)
        yield
    finally:
        # Даём процессам tcpdump дочитать принятые кадры после последней пробы.
        time.sleep(0.2)
        for proc in active:
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
        for proc in active:
            proc.wait(timeout=5)


def ping(log, node, source, dest, *, version=4, ttl=64, size=56, ok=True):
    received = run(log, node, "ping", f"-{version}", "-n", "-c", 1, "-W",
                   2 if version == 6 else 1,
                   "-t", ttl, "-s", size, "-I", source, dest, expect=0 if ok else 1)
    if ("1 received" in received) != ok:
        raise RuntimeError("Неожиданный результат ping")


def trace(log, node, source, dest, version):
    output = run(log, node, "traceroute", f"-{version}", "-n", "-I", "-q", 1,
                 "-w", 1, "-m", 5, "-s", source, dest)
    return [line.split()[1] for line in output.splitlines()
            if re.match(r"^\s+\d+\s+", line)]


def nc(log, source, destination, *, udp=False, sport=None, dport=PORT, ok=True):
    proto = ("-u",) if udp else ()
    server = command(B, "nc", *proto, "-l", *(() if udp else ("-N",)), dport)
    note(log, f"$ {shlex.join(server)}\n")
    with sp.Popen(server, stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE) as proc:
        try:
            if not udp:
                proc.stdin.write("Иван\n".encode())
                proc.stdin.flush()

            def listening():
                return bool(sp.check_output(command(
                    B, "ss", "-H", "-lun" if udp else "-ltn", f"sport = :{dport}"
                ), text=True).strip())

            wait_for(proc, listening, f"nc на pc{B}")
            sport_option = ("-p", sport) if sport is not None else ()
            if udp:
                run(log, A, "nc", "-u", "-q", 0, "-w", 2, "-s", source,
                    *sport_option, destination, dport, data="Иван\n")
                # nc завершает отправку перед возвратом. Чтение сервера ждёт данные в pipe.
                ready, _, _ = select.select([proc.stdout], [], [], 1)
                observed = proc.stdout.readline().decode() if ready else ""
                note(log, f"pc{B}, stdout nc: {observed.strip()!r}\n\n")
            else:
                observed = run(log, A, "nc", "-w", 1, "-s", source,
                               destination, dport, expect=0 if ok else 1, data="")
            if observed != ("Иван\n" if ok else ""):
                raise RuntimeError(f"Неожиданный результат nc: {observed!r}")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=3)


@contextmanager
def firewall_rule(log, node, chain, *match):
    rule = (chain, *match, "-j", "DROP")
    run(log, node, "iptables", "-A", *rule)
    try:
        yield
        stats = run(log, node, "iptables", "-nvxL", chain)
        drops = [int(line.split()[0]) for line in stats.splitlines()
                 if len(line.split()) >= 3 and line.split()[2] == "DROP"]
        if len(drops) != 1 or drops[0] == 0:
            raise RuntimeError("Правило DROP не зарегистрировало запрещённый пакет")
        note(log, "[Отрицательная и положительная пробы подтверждены]\n\n")
    finally:
        run(log, node, "iptables", "-D", *rule)


def basic():
    log = "basic"
    with capture("basic", V1_LINKS, "ip"):
        for source in NODES:
            for target in NODES:
                if source != target:
                    ping(log, source, primary(source), primary(target))
        hops = trace(log, A, primary(A), primary(B), 4)
        if hops != [address(3, 4), primary(B)]:
            raise RuntimeError(f"Общий маршрут pc4 → pc2: {hops}")
        nc(log, primary(A), primary(B))


def firewall():
    log = "firewall"
    with capture(log, ((2, 3), (3, 4)), "ip"):
        note(log, "=== TCP: порт назначения ===\n")
        with firewall_rule(log, A, "OUTPUT", "-p", "tcp", "--dport", PORT):
            nc(log, primary(A), primary(B), ok=False)
            nc(log, primary(A), primary(B), dport=PORT + 1)
        note(log, "=== UDP: порт источника ===\n")
        with firewall_rule(log, B, "INPUT", "-p", "udp", "--sport", PORT):
            nc(log, primary(A), primary(B), udp=True, sport=PORT, ok=False)
            nc(log, primary(A), primary(B), udp=True, sport=PORT + 1)
        note(log, "=== IPv4: адрес источника A ===\n")
        with firewall_rule(log, A, "OUTPUT", "-s", f"{primary(A)}/32"):
            ping(log, A, primary(A), primary(B), ok=False)
            ping(log, A, ALT_A, primary(B))
        note(log, "=== IPv4: адрес назначения Б ===\n")
        with firewall_rule(log, B, "INPUT", "-d", f"{primary(B)}/32"):
            ping(log, A, primary(A), primary(B), ok=False)
            ping(log, A, primary(A), ALT_B)
        note(log, "=== ICMP: длина IPv4 > 1000 и TTL < 10 на OUTPUT ===\n")
        icmp = ("-p", "icmp", "-m", "length", "--length", "1001:65535",
                "-m", "ttl", "--ttl-lt", 10)
        with firewall_rule(log, A, "OUTPUT", *icmp):
            ping(log, A, primary(A), primary(B), ttl=9, size=973, ok=False)
            ping(log, A, primary(A), primary(B), ttl=9, size=972)
            ping(log, A, primary(A), primary(B), ttl=10, size=973)
        note(log, "=== ICMP: длина IPv4 > 1000 и TTL < 10 на INPUT ===\n")
        with firewall_rule(log, A, "INPUT", *icmp):
            ping(log, B, primary(B), primary(A), ttl=10, size=973, ok=False)
            ping(log, B, primary(B), primary(A), ttl=10, size=972)
            ping(log, B, primary(B), primary(A), ttl=11, size=973)
    for node in NODES:
        note(log, f"=== Исходное состояние после снятия опытных правил, pc{node} ===\n")
        run(log, node, "iptables", "-S")


def v1(version):
    log = f"v1-ipv{version}"
    source, dest = primary(4, version), primary(2, version)
    with capture(log, V1_LINKS, "icmp or icmp6"):
        ping(log, 4, source, dest, version=version)
    hops = trace(log, 4, source, dest, version)
    return_hop = address(3, 4 if version == 4 else 1, version)
    expected = [address(3, 4, version), address(1, 3, version),
                return_hop, dest]
    if hops != expected:
        raise RuntimeError(f"{log}: фактические хопы {hops}, ожидались {expected}")
    return hops


def v2(version):
    log = f"v2-ipv{version}"
    with capture(log, V2_LINKS, "icmp or icmp6"):
        for source in NODES:
            for target in NODES:
                if source != target:
                    ping(log, source, loopback(source, version),
                         loopback(target, version), version=version)
    traces = {}
    for path in V2_PATHS[:3]:
        source, *_, target = path
        dest = loopback(target, version)
        hops = trace(log, source, loopback(source, version), dest, version)
        if len(hops) != 3 or hops[-1] != dest or "*" in hops:
            raise RuntimeError(f"{log}, {source} → {target}: {hops}")
        for hop_node, ip in zip(path[1:-1], hops):
            hop_addresses = {address(hop_node, peer, version, 6)
                             for peer in NODES if peer != hop_node}
            if ip not in hop_addresses | {loopback(hop_node, version)}:
                raise RuntimeError(f"{log}: адрес {ip} не принадлежит pc{hop_node}")
        traces[f"{source}-{target}"] = hops
    return traces


def main():
    os.umask(0o022)
    for name in ("captures", "verification"):
        (ROOT / name).mkdir()
    active_links = json.loads(run("environment", None, "ip", "-j", "link", "show", "up"))
    if {link["ifname"] for link in active_links if "ifname" in link} != {"lo"}:
        raise RuntimeError("Стенд должен запускаться в выделенном контейнере --network none")
    run("environment", None, "date", "-Iseconds")
    run("environment", None, "uname", "-srmo")
    run("environment", None, "cat", "/etc/os-release")
    run("environment", None, "dpkg-query", "-W", "iproute2", "iptables",
        "iputils-ping", "netcat-openbsd", "procps", "tcpdump", "traceroute")
    log = topology(1)
    setup_basic(log)
    snapshot("state-basic", 4)
    basic()
    firewall()
    result = {}
    for version in (4, 6):
        setup_v1(log, version)
        snapshot(f"state-v1-ipv{version}", version)
        result[f"v1-ipv{version}"] = v1(version)
    for node in NODES:
        run("commands-v1", None, "ip", "netns", "delete", f"pc{node}")
    log = topology(6)
    setup_v2(log)
    for version in (4, 6):
        snapshot(f"state-v2-ipv{version}", version)
        result[f"v2-ipv{version}"] = v2(version)
    (ROOT / "verification" / "traceroute.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print(f"Опыты завершены. Дампы и журналы: {ROOT}")


if __name__ == "__main__":
    main()
