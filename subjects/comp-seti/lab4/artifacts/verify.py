"""Перепроверяет сохранённый запуск по выводам команд, файлам pcap и итогам эксперимента."""

import argparse
import csv
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

import topology
from experiment import DHCP_LEASE, REPLY, slug, trunk_vlans, vlan_ports

MACOS_TSHARK = Path("/Applications/Wireshark.app/Contents/MacOS/tshark")
FIELDS = ("frame.number", "vlan.id", "ip.src", "ip.dst", "ip.ttl", "icmp.type", "icmp.ident", "icmp.seq")
# Пробы, в которых ответов быть не должно: маршрутизатор ещё не настроен
EXPECTED_FAIL = ("l2-pc1-gw-ping", "l2-pc1-pc3-ping", "l2-pc1-pc4-ping")
# Шесть проб до маршрутизатора, пять после настройки R1 и две по адресам DHCP
EXPECTED_PINGS = 13
# Направления проверяемых Echo Request на транке к маршрутизатору.
ROUTED_REQUESTS = (("PC1", "PC3"), ("PC1", "PC4"), ("PC3", "PC4"), ("PC4", "PC2"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def trunk_row(text, port):
    """Параметры транка из первого блока show interfaces trunk."""
    for line in text.splitlines():
        fields = line.split()
        if fields[:1] == [f"Et0/{port}"]:
            return fields
    raise ValueError(f"в выводе нет строки порта Et0/{port}")


def verify_switches(root):
    """VLAN 90, 100, 110 активны; порты доступа и транки соответствуют плану."""
    result = {}
    for name in topology.SWITCHES:
        vlans = (root / f"{slug(name + '-show vlan brief')}.txt").read_text()
        trunks = (root / f"{slug(name + '-show interfaces trunk')}.txt").read_text()
        for vlan, title in topology.VLANS.items():
            row = vlan_ports(vlans, vlan)
            require(row and row[1] == "active" and row[0] == title,
                    f"{name}: VLAN {vlan} active с именем {title}")
        ports = {}
        for port in range(4):
            peer = topology.peer(name, port)
            if not peer:
                continue
            if peer[0] in topology.PCS:
                vlan = topology.PC_VLAN[peer[0]]
                require(f"Et0/{port}" in vlan_ports(vlans, vlan)[2],
                        f"{name}: Et0/{port} — порт доступа VLAN {vlan}")
                ports[f"Et0/{port}"] = {"mode": "access", "vlan": vlan, "peer": peer[0]}
            else:
                fields = trunk_row(trunks, port)
                require(fields[1:4] == ["on", "802.1q", "trunking"], f"{name}: Et0/{port} — транк 802.1Q")
                allowed = trunk_vlans(trunks, port)
                active = trunk_vlans(trunks, port, "vlans allowed and active")
                require(set(topology.TRUNK_VLANS) == active == allowed,
                        f"{name}: на транке Et0/{port} активны VLAN 90, 100, 110")
                ports[f"Et0/{port}"] = {"mode": "trunk", "vlans": sorted(active), "peer": peer[0]}
        result[name] = ports
    return result


def verify_pings(root):
    """Все сохранённые пробы ping соответствуют ожидаемому результату."""
    result = {}
    for path in sorted(root.glob("*-ping.txt")):
        text = path.read_text()
        output = text.rsplit("--- попытка", 1)[-1]
        replies = len(REPLY.findall(output))
        expect_reply = path.stem not in EXPECTED_FAIL
        require(replies == (3 if expect_reply else 0), f"ping: {path.name}")
        result[path.stem] = {"replies": replies, "attempts": text.count("--- попытка"),
                             "expected": "success" if expect_reply else "fail"}
    require(len(result) == EXPECTED_PINGS, f"ping: сохранено {len(result)} проб, ожидалось {EXPECTED_PINGS}")
    return result


def verify_router(root):
    """Сабинтерфейсы 802.1Q с адресами шлюзов и аренды DHCP на маршрутизаторе."""
    brief = (root / "r1-show-ip-interface-brief.txt").read_text()
    gateways = {}
    for vlan in topology.VLANS:
        row = next(line.split() for line in brief.splitlines()
                   if line.split()[:1] == [f"Ethernet0/0.{vlan}"])
        require(row[1:3] == [topology.gateway(vlan), "YES"] and row[-2:] == ["up", "up"],
                f"R1: Ethernet0/0.{vlan} {topology.gateway(vlan)} up/up")
        gateways[str(vlan)] = topology.gateway(vlan)
    dhcp = (root / "r1-show-running-config-section-dhcp.txt").read_text()
    verify_dhcp_config(dhcp)
    leases = {}
    for pc in topology.PCS:
        vlan = topology.PC_VLAN[pc]
        lease = DHCP_LEASE.search((root / f"dhcp-{pc.lower()}-ip-dhcp.txt").read_text())
        require(lease, f"{pc}: адрес получен по DHCP")
        address = lease.group(1)
        last = int(address.rsplit(".", 1)[1])
        require(address.startswith(f"10.{vlan}.0.") and topology.DHCP_FIRST <= last <= topology.DHCP_LAST
                and lease.group(3) == topology.gateway(vlan),
                f"{pc}: {address} из диапазона 10.{vlan}.0.10–10.{vlan}.0.100")
        info = (root / f"dhcp-{pc.lower()}-show-ip.txt").read_text()
        require(f"IP/MASK     : {address}/{topology.PREFIX}" in info
                and f"GATEWAY     : {topology.gateway(vlan)}" in info,
                f"{pc}: show ip показывает {address}")
        leases[pc] = {"address": address, "vlan": vlan, "gateway": lease.group(3)}
    binding = (root / "r1-show-ip-dhcp-binding.txt").read_text()
    bound = re.findall(r"^(\d+\.\d+\.\d+\.\d+)\s", binding, re.M)
    addresses = {lease["address"] for lease in leases.values()}
    require(len(addresses) == len(topology.PCS) and addresses <= set(bound),
            f"R1: show ip dhcp binding содержит {sorted(bound)}")
    return {"gateways": gateways, "leases": leases}


def verify_dhcp_config(text):
    exclusions = set(re.findall(r"^ip dhcp excluded-address (\S+) (\S+)$", text, re.M))
    pools = dict(re.findall(r"^ip dhcp pool (\S+)\n((?:[ \t]+[^\n]+\n?)+)", text, re.M))
    for vlan in topology.VLANS:
        subnet = f"10.{vlan}"
        require({(f"{subnet}.0.1", f"{subnet}.0.{topology.DHCP_FIRST - 1}"),
                 (f"{subnet}.0.{topology.DHCP_LAST + 1}", f"{subnet}.255.254")} <= exclusions,
                f"VLAN {vlan}: исключения DHCP должны охватывать весь /16 за пределами пула")
        options = pools.get(f"VLAN{vlan}", "").splitlines()
        require({f"network {subnet}.0.0 {topology.NETMASK}", f"default-router {topology.gateway(vlan)}"}
                <= {line.strip() for line in options}, f"VLAN {vlan}: сеть или шлюз DHCP расходятся с планом")


def verify_configs(root):
    verify_dhcp_config((root / "R1-dhcp.cfg").read_text())
    router = (root / "R1.cfg").read_text()
    for vlan in topology.VLANS:
        require(f"interface Ethernet0/0.{vlan}\n description Gateway of VLAN {vlan}\n"
                f" encapsulation dot1Q {vlan}\n ip address {topology.gateway(vlan)} {topology.NETMASK}" in router,
                f"R1: сабинтерфейс VLAN {vlan} расходится с планом")
    for switch in topology.SWITCHES:
        config = (root / f"{switch}.cfg").read_text()
        for vlan, name in topology.VLANS.items():
            require(f"vlan {vlan}\n name {name}\n" in config, f"{switch}: нет VLAN {vlan} {name}")
        for port in range(4):
            peer = topology.peer(switch, port)
            if peer is None:
                continue
            section = re.search(rf"^interface Ethernet0/{port}\n((?: .+\n)+)", config, re.M)
            if peer[0] in topology.PCS:
                expected = {"switchport mode access", f"switchport access vlan {topology.PC_VLAN[peer[0]]}"}
            else:
                allowed = ",".join(map(str, topology.TRUNK_VLANS))
                expected = {"switchport mode trunk", "switchport trunk encapsulation dot1q",
                            f"switchport trunk allowed vlan {allowed}"}
            require(section and expected <= {line.strip() for line in section.group(1).splitlines()},
                    f"{switch}: Ethernet0/{port} расходится с планом")


def frames(tshark, path):
    """Поля кадров pcap, прочитанные TShark."""
    cmd = [str(tshark), "-n", "-r", str(path), "-T", "fields", "-E", "separator=,"]
    for field in FIELDS:
        cmd.extend(("-e", field))
    table = subprocess.check_output(cmd, text=True)
    return list(csv.DictReader(io.StringIO(table), fieldnames=FIELDS))


def verify_captures(root, tshark):
    """Теги 802.1Q на транке, их отсутствие на порте доступа и маршрутизация ICMP."""
    trunk = frames(tshark, root / "captures" / "trunk-r1-iou1.pcap")
    access = frames(tshark, root / "captures" / "access-iou3-pc4.pcap")
    for row in access:
        require(row["vlan.id"] == "", "захват IOU3–PC4: на порте доступа есть тег 802.1Q")
    pairs = {}
    for source, dest in ROUTED_REQUESTS:
        src, dst = topology.static(source), topology.static(dest)
        ingress, egress = (str(topology.PC_VLAN[pc]) for pc in (source, dest))
        incoming, matches = {}, []
        for row in trunk:
            if (row["ip.src"], row["ip.dst"], row["icmp.type"]) != (src, dst, "8"):
                continue
            probe = (row["icmp.ident"], row["icmp.seq"])
            if row["vlan.id"] == ingress:
                incoming[probe] = row
            elif row["vlan.id"] == egress and probe in incoming:
                original = incoming.pop(probe)
                if int(original["ip.ttl"]) - int(row["ip.ttl"]) == 1:
                    matches.append({"frames": [int(original["frame.number"]), int(row["frame.number"])],
                                    "ttl": [int(original["ip.ttl"]), int(row["ip.ttl"])]})
        require(len(matches) >= 3, f"R1–IOU1: для {source} → {dest} нужно три пары кадров с TTL − 1")
        pairs[f"{source}->{dest}"] = {"vlans": [int(ingress), int(egress)], "samples": matches}
    tags = sorted({int(row["vlan.id"]) for row in trunk if row["vlan.id"]})
    require(tags == list(topology.TRUNK_VLANS), f"захват R1–IOU1: теги VLAN {tags}")
    access_icmp = [row for row in access if row["icmp.type"] == "8"]
    require(access_icmp and all(row["ip.src"] == "10.100.0.200" for row in access_icmp),
            "захват IOU3–PC4: нет запросов ICMP от PC4 без тега")
    return {"trunk_tags": tags, "trunk_pairs": pairs,
            "trunk_frames": len(trunk), "access_frames": len(access)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?",
                        default=Path(__file__).resolve().parent / "verification")
    parser.add_argument("--tshark", default=shutil.which("tshark") or MACOS_TSHARK)
    parser.add_argument("--configs", type=Path, help="проверить конфигурации без запуска стенда")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", type=Path)
    output.add_argument("--compare", type=Path)
    args = parser.parse_args()
    try:
        if args.configs:
            verify_configs(args.configs)
            print("Конфигурации портов, сабинтерфейсов и пулов DHCP сверены с планом варианта 2.")
            return
        results = {
            "switches": verify_switches(args.root),
            "pings": verify_pings(args.root),
            "router": verify_router(args.root),
            "captures": verify_captures(args.root, args.tshark),
        }
        recorded = json.loads((args.root / "results.json").read_text())["checks"]
        failed = [check["id"] for check in recorded if not check["passed"]]
        require(not failed, f"в результатах запуска есть непройденные проверки: {failed}")
        if args.compare:
            require(json.loads(args.compare.read_text()) == results,
                    f"данные {args.compare} расходятся с сохранённым запуском")
    except (OSError, ValueError, StopIteration, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Проверка не пройдена: {error}\n")
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print(f"Подтверждены: VLAN и режимы портов на {len(topology.SWITCHES)} коммутаторах, "
          f"{len(results['pings'])} проб ping, три шлюза 802.1Q, "
          f"{len(results['router']['leases'])} аренды DHCP, "
          f"теги 802.1Q {results['captures']['trunk_tags']} на транке.")


if __name__ == "__main__":
    main()
