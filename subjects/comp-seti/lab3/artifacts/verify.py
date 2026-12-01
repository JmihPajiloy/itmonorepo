"""Перепроверяет сохранённый запуск по кадрам pcap и журналам команд."""

import argparse
import csv
import io
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from topology import ALT_A, ALT_B, NODES, PORT, V1_LINKS, V2_LINKS, V2_PATHS, loopback, primary

FIELDS = (
    "frame.number", "ip.src", "ip.dst", "ip.ttl", "ip.len",
    "ipv6.src", "ipv6.dst", "ipv6.hlim", "eth.src", "eth.dst",
    "icmp.type", "icmp.ident", "icmp.seq", "icmpv6.type",
    "icmpv6.echo.identifier", "icmpv6.echo.sequence_number",
    "tcp.srcport", "tcp.dstport", "tcp.flags.syn", "tcp.flags.ack",
    "tcp.payload", "udp.srcport", "udp.dstport", "udp.payload",
)
MACOS_TSHARK = Path("/Applications/Wireshark.app/Contents/MacOS/tshark")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def frames(root, tshark, group, links):
    result = []
    for left, right in links:
        link = f"{left}{right}"
        name = f"{group}-{link}"
        status = (root / "verification" / f"{name}-capture.txt").read_text()
        require("0 packets dropped by kernel" in status, f"tcpdump: {name}")
        cmd = [str(tshark), "-n", "-r", str(root / "captures" / f"{name}.pcap"),
               "-T", "fields", "-E", "separator=,", "-E", "occurrence=f"]
        for field in FIELDS:
            cmd.extend(("-e", field))
        table = subprocess.check_output(cmd, text=True)
        result.extend(dict(link=link, **row)
                      for row in csv.DictReader(io.StringIO(table), fieldnames=FIELDS))
    return result


def same_packet(row, version):
    columns = ("icmp.ident", "icmp.seq") if version == 4 else (
        "icmpv6.echo.identifier", "icmpv6.echo.sequence_number")
    return tuple(row[column] for column in columns)


def echo(rows, version, source, dest, *, reply=False):
    proto = "ip" if version == 4 else "ipv6"
    kind = (0 if reply else 8) if version == 4 else (129 if reply else 128)
    type_field = "icmp.type" if version == 4 else "icmpv6.type"
    return [row for row in rows
            if (row[f"{proto}.src"], row[f"{proto}.dst"], row[type_field])
            == (source, dest, str(kind))]


def assert_path(rows, version, path, start, name):
    ttl = "ip.ttl" if version == 4 else "ipv6.hlim"
    links = [f"{min(a, b)}{max(a, b)}" for a, b in zip(path, path[1:])]
    ordered = sorted(rows, key=lambda row: -int(row[ttl]))
    observed = [(row["link"], int(row[ttl])) for row in ordered]
    expected = list(zip(links, range(start, start - len(links), -1)))
    require(observed == expected, f"{name}: {observed}, ожидалось {expected}")
    require(len({same_packet(row, version) for row in ordered}) == 1,
            f"{name}: Echo через разные каналы имеет разный ID/Seq")
    return [{"link": row["link"], "frame": int(row["frame.number"]),
             "limit": int(row[ttl])} for row in ordered]


def verify_v1(root, tshark, version):
    group = f"v1-ipv{version}"
    rows = frames(root, tshark, group, V1_LINKS)
    src, dst = primary(4, version), primary(2, version)
    requests = echo(rows, version, src, dst)
    replies = echo(rows, version, dst, src, reply=True)
    request = assert_path(requests, version, (4, 3, 1, 3, 2), 64, group + " request")
    reply = assert_path(replies, version, (2, 3, 4), 64, group + " reply")
    require(same_packet(requests[0], version) == same_packet(replies[0], version),
            group + ": Echo Reply относится к другому запросу")
    first, second = (row for row in requests if row["link"] == "13")
    require((first["eth.src"], first["eth.dst"]) == (second["eth.dst"], second["eth.src"]),
            group + ": кадры на канале 13 не меняют направление")
    return {"request": request, "reply": reply}


def verify_v2(root, tshark, version):
    group = f"v2-ipv{version}"
    rows = frames(root, tshark, group, V2_LINKS)
    paths = {}
    for forward in V2_PATHS:
        for path in (forward, forward[::-1]):
            src, dst = (loopback(node, version) for node in (path[0], path[-1]))
            name = f"{path[0]}-{path[-1]}"
            requests = echo(rows, version, src, dst)
            replies = echo(rows, version, dst, src, reply=True)
            paths[name] = {
                "request": assert_path(requests, version, path, 64, group + " " + name),
                "reply": assert_path(replies, version, path[::-1], 64, group + " " + name),
            }
            require(same_packet(requests[0], version) == same_packet(replies[0], version),
                    group + ": Echo Reply относится к другому запросу")
    return paths


def verify_basic(root, tshark):
    rows = frames(root, tshark, "basic", V1_LINKS)
    for a in NODES:
        for b in NODES:
            if a != b:
                require(echo(rows, 4, primary(a), primary(b)) and
                        echo(rows, 4, primary(b), primary(a), reply=True),
                        f"Связность по IPv4: pc{a} → pc{b}")
    message = "Иван\n".encode().hex()
    sent = {row["link"] for row in rows if row["tcp.srcport"] == str(PORT)
            and row["ip.src"] == primary(2) and row["ip.dst"] == primary(4)
            and row["tcp.payload"].replace(":", "") == message}
    require(sent == {"23", "34"}, "Сообщение nc не записано на двух каналах")


def verify_firewall(root, tshark):
    rows = frames(root, tshark, "firewall", ((2, 3), (3, 4)))
    a, b = primary(4), primary(2)
    syns = {(row["tcp.dstport"], row["link"]) for row in rows
            if row["ip.src"] == a and row["ip.dst"] == b
            and row["tcp.flags.syn"] in {"1", "True"}
            and row["tcp.flags.ack"] in {"0", "False"}}
    require(syns == {(str(PORT + 1), link) for link in ("23", "34")},
            "TCP: фильтрация порта назначения")
    udp = Counter((row["link"], int(row["udp.srcport"])) for row in rows
                  if row["udp.dstport"] == str(PORT) and row["ip.dst"] == b)
    require(udp == Counter({(link, port): 1 for link in ("23", "34")
                            for port in (PORT, PORT + 1)}), "UDP: два пакета на входе Б")

    def probes(src, dst, link):
        return {(int(row["ip.len"]), int(row["ip.ttl"])): same_packet(row, 4)
                for row in echo(rows, 4, src, dst) if row["link"] == link}

    def reply_seen(src, dst, token):
        return any(same_packet(row, 4) == token for row in echo(rows, 4, dst, src, reply=True))

    outbound = probes(a, b, "34")
    blocked_destination = [row for row in echo(rows, 4, a, b) if row["ip.len"] == "84"]
    require(Counter(row["link"] for row in blocked_destination) == {"23": 1, "34": 1}
            and not reply_seen(a, b, same_packet(blocked_destination[0], 4)),
            "Обычный Echo: INPUT Б блокирует, OUTPUT А не выпускает")
    for src, dst in ((ALT_A, b), (a, ALT_B)):
        control = probes(src, dst, "34")
        require((84, 64) in control and reply_seen(src, dst, control[84, 64]),
                f"Контрольный адрес: {src} → {dst}")
    require((1001, 9) not in outbound, "ICMP OUTPUT: найден запрещённый запрос")
    for key in ((1000, 9), (1001, 10)):
        require(key in outbound and reply_seen(a, b, outbound[key]), f"ICMP OUTPUT: {key}")
    inbound = probes(b, a, "34")
    for key, allowed in (((1001, 9), False), ((1000, 9), True), ((1001, 10), True)):
        require(key in inbound and reply_seen(b, a, inbound[key]) == allowed,
                f"ICMP INPUT: {key}")

    log = (root / "verification" / "firewall.txt").read_text()
    totals = re.findall(r"^\s*(\d+)\s+(\d+)\s+DROP\s", log, re.M)
    require(len(totals) == 6 and all(int(packets) > 0 for packets, _ in totals),
            "Для всех шести правил должны быть ненулевые счётчики DROP")
    require(log.count("[Отрицательная и положительная пробы подтверждены]") == 6,
            "В журнале отсутствуют пройденные контрольные пробы")
    return [{"packets": int(packets), "bytes": int(size)} for packets, size in totals]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--tshark", default=shutil.which("tshark") or MACOS_TSHARK)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", type=Path)
    output.add_argument("--compare", type=Path)
    args = parser.parse_args()
    try:
        verify_basic(args.root, args.tshark)
        results = {"firewall": verify_firewall(args.root, args.tshark)}
        for version in (4, 6):
            results[f"v1-ipv{version}"] = verify_v1(args.root, args.tshark, version)
            results[f"v2-ipv{version}"] = verify_v2(args.root, args.tshark, version)
        if args.compare:
            require(json.loads(args.compare.read_text()) == results,
                    f"данные {args.compare} расходятся с pcap")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Проверка не пройдена: {error}\n")
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print("Подтверждены: 12 пар IPv4, две копии сообщения nc, 6 правил DROP,")
    print("два асимметричных обмена V1 и 24 трёхканальных обмена V2 в IPv4/IPv6.")


if __name__ == "__main__":
    main()
