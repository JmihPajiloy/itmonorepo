"""Настройка стенда варианта 2 и проверки VLAN, транков, межвланной маршрутизации и DHCP."""

import argparse
import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

import topology
from build import COMPUTE_API, PROJECT_ID
from gns3 import ApiError, Console, Controller, ensure_controller

HERE = Path(__file__).resolve().parent
CONFIGS = HERE / "configs"
IOS_QUESTION = r"initial configuration dialog\? \[yes/no\]: ?\Z|Press RETURN to get started! ?\Z"
IOS_PROMPT = re.compile(r"^[\w\.\-]+(\([\w\-\.]+\))?[>#]$")
REPLY = re.compile(r"^\d+ bytes from (\S+) icmp_seq=\d+", re.M)
LOST = re.compile(r"^\*(\S+) icmp_seq=\d+ timeout", re.M)
DHCP_LEASE = re.compile(r"IP (\d+\.\d+\.\d+\.\d+)/(\d+) GW (\d+\.\d+\.\d+\.\d+)")
VLAN_ROW = re.compile(r"^(\d+)[ \t]+(\S+)[ \t]+(\S+)[ \t]*([^\n]*)$", re.M)
VLAN_LIST = re.compile(r"\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class Evidence:
    """Выводы команд, журналы консолей и итоги проверок одного запуска."""

    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root / "transcripts").mkdir()
        (self.root / "captures").mkdir(parents=True)
        self.checks = []

    def text(self, name, header, output):
        """Сохранить вывод команды с заголовком, каким он показан на консоли."""
        (self.root / f"{slug(name)}.txt").write_text(f"{header}\n{output.strip()}\n")

    def read(self, name):
        return (self.root / f"{slug(name)}.txt").read_text()

    def transcript(self, node):
        return self.root / "transcripts" / f"{node}.log"

    def check(self, key, title, expected, observed, passed, **details):
        self.checks.append({"id": key, "title": title, "expected": expected,
                            "observed": observed, "passed": bool(passed), **details})
        print(f"  [{'ок' if passed else 'СБОЙ'}] {title}: {observed}")

    def save(self):
        (self.root / "results.json").write_text(
            json.dumps({"checks": self.checks}, ensure_ascii=False, indent=2) + "\n")


class Stand:
    """Проект GNS3: узлы, каналы, консоли и захват на каналах."""

    def __init__(self, evidence):
        self.evidence = evidence
        self.controller = ensure_controller()
        base = f"/projects/{PROJECT_ID}"
        try:
            if self.controller.get(base)["status"] == "closed":
                self.controller.post(f"{base}/open")
            self.nodes = {node["name"]: node for node in self.controller.get(f"{base}/nodes")}
            self.links = self.controller.get(f"{base}/links")
        except ApiError as error:
            sys.exit(f"Проект стенда не найден ({error}). Выполните: make build")
        self.consoles = {}

    def console(self, name):
        """Открытая консоль узла с журналом в каталоге запуска."""
        if name not in self.consoles:
            node = self.nodes[name]
            console = Console(node["console_host"], node["console"], self.evidence.transcript(name))
            console.connect()
            self.consoles[name] = console
        return self.consoles[name]

    def start(self):
        order = [name for name in self.nodes if name in topology.PCS]
        order += [name for name in (topology.R1,) + topology.SWITCHES]
        for name in order:
            node = self.nodes[name]
            if node["status"] != "started":
                self.controller.post(f"/projects/{PROJECT_ID}/nodes/{node['node_id']}/start", {}, timeout=300)
        print("Узлы запущены:", ", ".join(order))

    def stop(self):
        for node in self.controller.get(f"/projects/{PROJECT_ID}/nodes"):
            if node["status"] == "started":
                try:
                    self.controller.post(f"/projects/{PROJECT_ID}/nodes/{node['node_id']}/stop", {}, timeout=300)
                except ApiError as error:
                    print(f"  Не удалось остановить {node['name']}: {error}")

    def close(self):
        for console in self.consoles.values():
            console.close()
        self.consoles.clear()

    def link(self, left, right):
        ends = {self.nodes[left]["node_id"], self.nodes[right]["node_id"]}
        for link in self.links:
            if {node["node_id"] for node in link["nodes"]} == ends:
                return link
        raise KeyError((left, right))

    def capture_start(self, left, right, filename):
        link = self.link(left, right)
        self.controller.post(f"/projects/{PROJECT_ID}/links/{link['link_id']}/start_capture",
                             {"capture_file_name": filename})

    def capture_stop(self, left, right, filename):
        """Дождаться закрытия pcap и скачать его с вычислительного сервера."""
        link = self.link(left, right)
        self.controller.post(f"/projects/{PROJECT_ID}/links/{link['link_id']}/stop_capture", {})
        data = Controller(COMPUTE_API).get(
            f"/projects/{PROJECT_ID}/files/project-files/captures/{filename}", raw=True, timeout=60)
        (self.evidence.root / "captures" / filename).write_bytes(data)
        return len(data)


def environment(evidence, controller):
    """Версии стенда и контрольные суммы образов."""
    compute = Controller(COMPUTE_API)
    cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                         capture_output=True, text=True).stdout.strip()
    info = {
        "gns3": controller.get("/version")["version"],
        "compute": compute.get("/version"),
        "images": compute.get("/iou/images"),
        "host": {"system": platform.platform(), "python": platform.python_version(), "cpu": cpu},
    }
    (evidence.root / "environment.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")


def ios_ready(console, timeout):
    """Дождаться загрузки IOS, отказавшись от диалога начальной настройки.

    Перевод строки посылается в начале и затем в паузах: устройство, уже
    ожидающее ввода, само ничего не выводит.
    """
    deadline = time.monotonic() + timeout
    console.sendline()
    quiet = 0.0
    while time.monotonic() < deadline:
        try:
            text = console.read_until(IOS_QUESTION + "|" + Console.PROMPT.pattern, 5)
        except TimeoutError:
            quiet += 5
            if quiet >= 20:
                console.sendline()
                quiet = 0.0
            continue  # образ ещё загружается
        quiet = 0.0
        if "initial configuration dialog" in text:
            console.sendline("no")
        elif "Press RETURN" in text:
            console.sendline()
        else:
            try:
                if IOS_PROMPT.match(ios_prompt(console, 10)):
                    return
            except TimeoutError:
                pass  # строка вывода при загрузке похожа на приглашение
    raise TimeoutError(f"{console.host}:{console.port}: IOS не загрузился за {timeout} с")


def ios_prompt(console, timeout=60):
    """Отправить перевод строки и вернуть строку приглашения."""
    console.sendline()
    return console.read_until(Console.PROMPT, timeout).strip().splitlines()[-1].strip()


def ios_prepare(console):
    """Войти в привилегированный режим и отключить постраничный вывод."""
    if ios_prompt(console).endswith(">"):
        console.command("enable")
    console.command("terminal length 0")
    console.command("terminal width 511")


def ios_config(console, lines, save=True):
    """Пошагово ввести команды в режиме конфигурации и сохранить startup-config."""
    lines = Path(lines).read_text().splitlines() if isinstance(lines, (str, Path)) else list(lines)
    console.command("configure terminal")
    for line in lines:
        line = line.strip()
        if line and line != "!" and not line.startswith("#"):
            response = console.command(line, timeout=120)
            if re.search(r"^% (?:Invalid|Incomplete|Ambiguous|Error|Cannot|Command rejected)", response, re.M | re.I):
                raise ValueError(f"IOS отклонила команду {line!r}: {response}")
    console.command("end")
    if save:
        console.command("write memory", timeout=300)


def show(evidence, console, node, command, name=None, prompt="#"):
    """Выполнить show-команду, сохранить вывод и вернуть его."""
    output = console.command(command, timeout=300)
    evidence.text(name or f"{node}-{command}", f"{node}{prompt} {command}", output)
    return output


def vlan_ports(output, vlan):
    """Имя, состояние и порты строки VLAN таблицы show vlan brief либо None."""
    for row in VLAN_ROW.finditer(output):
        if row.group(1) == str(vlan):
            return row.group(2), row.group(3), row.group(4)
    return None


def port_row(output, port):
    """Строка таблицы show interfaces trunk, начинающаяся с порта Et0/N."""
    return next((line for line in output.splitlines() if line.split()[:1] == [f"Et0/{port}"]), "")


def trunk_vlans(output, port, heading="vlans allowed on trunk"):
    """Список VLAN порта из заданного блока show interfaces trunk."""
    lines = output.splitlines()
    start = next((index for index, line in enumerate(lines) if heading in line.lower()), None)
    if start is None:
        return set()
    for line in lines[start + 1:]:
        if not line.strip():
            break
        fields = line.split()
        if fields[:1] == [f"Et0/{port}"] and len(fields) == 2:
            return expand(fields[1]) if VLAN_LIST.fullmatch(fields[1]) else set()
    return set()


def expand(text):
    """Список VLAN вида 1-4094 в множество номеров."""
    result = set()
    for part in text.split(","):
        bounds = [int(value) for value in part.split("-")]
        result.update(range(bounds[0], bounds[-1] + 1))
    return result


def ping(evidence, stand, key, title, source, address, expected, attempts=5, pause=20):
    """Проверить достижимость адреса с узла VPCS.

    Ожидаемый успех подтверждается тремя ответами (пробы повторяются, пока
    сходится spanning tree); ожидаемый отказ — одной пробой без ответов.
    """
    console = stand.console(source)
    outputs, attempt, output = [], 0, ""
    for attempt in range(1, (attempts if expected == "success" else 1) + 1):
        output = console.command(f"ping {address} -c 3", timeout=120)
        outputs.append(f"--- попытка {attempt} ---\n{output}")
        if len(REPLY.findall(output)) == 3:
            break
        if expected == "success" and attempt < attempts:
            time.sleep(pause)
    evidence.text(f"{key}-ping", f"{source}> ping {address} -c 3", "\n\n".join(outputs))
    replies = len(REPLY.findall(output))
    evidence.check(key, title, {"success": "три ответа", "fail": "нет ответов"}[expected],
                   f"ответов: {replies}, потеряно: {len(LOST.findall(output))}, попыток: {attempt}",
                   (replies == 3) if expected == "success" else replies == 0,
                   source=source, target=address, attempts=attempt, replies=replies)


def lease_address(evidence, name):
    """Адрес, полученный узлом по DHCP, или пустая строка."""
    match = DHCP_LEASE.search(evidence.read(f"dhcp-{name}-ip-dhcp"))
    return match.group(1) if match else ""


def stage_l2(evidence, stand, ios_timeout):
    """Задачи 2–3: VLAN и режимы портов; изоляция VLAN до включения маршрутизации."""
    print("Этап 1. VLAN, порты доступа и транки")
    for name in (topology.R1,) + topology.SWITCHES:
        console = stand.console(name)
        ios_ready(console, ios_timeout)
        ios_prepare(console)
        print(f"  {name}: IOS загружен")
    ios_config(stand.console(topology.R1), ["interface Ethernet0/0", "shutdown"], save=False)
    for name in topology.SWITCHES:
        ios_config(stand.console(name), CONFIGS / f"{name}.cfg")
    for name in topology.PCS:
        console = stand.console(name)
        console.wait_prompt(120)
        command = f"ip {topology.static(name)} {topology.NETMASK} {topology.gateway(topology.PC_VLAN[name])}"
        evidence.text(f"l2-{name}-ip", f"{name}> {command}", console.command(command))

    for name in topology.SWITCHES:
        console = stand.console(name)
        vlans = show(evidence, console, name, "show vlan brief")
        trunks = show(evidence, console, name, "show interfaces trunk")
        show(evidence, console, name, "show interfaces status")
        show(evidence, console, name, "show vtp status")
        for vlan, title in topology.VLANS.items():
            row = vlan_ports(vlans, vlan)
            evidence.check(f"vlan-{name}-{vlan}", f"{name}: VLAN {vlan} создан и активен",
                           f"VLAN {vlan}, имя {title}, active", f"{row[:2] if row else 'нет строки'}",
                           bool(row) and row[1] == "active" and row[0] == title)
        for port in range(4):
            peer = topology.peer(name, port)
            if not peer:
                continue
            if peer[0] in topology.PCS:
                vlan = topology.PC_VLAN[peer[0]]
                ports = (vlan_ports(vlans, vlan) or ("", "", ""))[2]
                evidence.check(f"access-{name}-{port}", f"{name}: Ethernet0/{port} — доступ, VLAN {vlan} ({peer[0]})",
                               f"Et0/{port} в строке VLAN {vlan}", ports.strip() or "порт не найден",
                               re.search(rf"\bEt0/{port}\b", ports) is not None)
            else:
                fields = port_row(trunks, port).split()
                allowed = trunk_vlans(trunks, port)
                evidence.check(f"trunk-{name}-{port}", f"{name}: Ethernet0/{port} — транк 802.1Q к {peer[0]}",
                               "trunking, 802.1q, разрешены VLAN 90,100,110",
                               f"{' '.join(fields[1:]) or 'порт не найден'}, разрешены {sorted(allowed)}",
                               len(fields) >= 5 and fields[2].lower() == "802.1q" and fields[3] == "trunking"
                               and set(topology.TRUNK_VLANS) == allowed)

    print("  Связность без маршрутизатора")
    ping(evidence, stand, "l2-pc1-pc2", "PC1 → PC2 (один VLAN 90)", "PC1", topology.static("PC2"), "success")
    ping(evidence, stand, "l2-pc1-iou2", "PC1 → SVI IOU2 10.90.0.3 (VLAN 90 через транк)",
         "PC1", topology.management(topology.MANAGEMENT_VLAN, "IOU2"), "success")
    ping(evidence, stand, "l2-pc1-iou3", "PC1 → SVI IOU3 10.90.0.4 (VLAN 90 через два транка)",
         "PC1", topology.management(topology.MANAGEMENT_VLAN, "IOU3"), "success")
    ping(evidence, stand, "l2-pc1-gw", "PC1 → адрес шлюза 10.90.0.1 до настройки R1",
         "PC1", topology.gateway(90), "fail")
    ping(evidence, stand, "l2-pc1-pc3", "PC1 → PC3 (VLAN 90 → VLAN 110) без маршрутизатора",
         "PC1", topology.static("PC3"), "fail")
    ping(evidence, stand, "l2-pc1-pc4", "PC1 → PC4 (VLAN 90 → VLAN 100) без маршрутизатора",
         "PC1", topology.static("PC4"), "fail")


def stage_routing(evidence, stand):
    """Задачи 4–5: транк к R1, сабинтерфейсы 802.1Q и межвланная маршрутизация."""
    print("Этап 2. Межвланная маршрутизация")
    console = stand.console(topology.R1)
    ios_config(console, CONFIGS / "R1.cfg")
    brief = show(evidence, console, topology.R1, "show ip interface brief")
    show(evidence, console, topology.R1, "show ip route")
    for vlan in topology.VLANS:
        row = next((line.split() for line in brief.splitlines()
                    if line.split()[:1] == [f"Ethernet0/0.{vlan}"]), [])
        evidence.check(f"subif-{vlan}", f"R1: Ethernet0/0.{vlan} с адресом {topology.gateway(vlan)} up/up",
                       "адрес назначен, статус и протокол up", " ".join(row[1:]),
                       row[1:3] == [topology.gateway(vlan), "YES"] and row[-2:] == ["up", "up"])

    trunk_file, access_file = "trunk-r1-iou1.pcap", "access-iou3-pc4.pcap"
    stand.capture_start(topology.R1, "IOU1", trunk_file)
    stand.capture_start("IOU3", "PC4", access_file)
    ping(evidence, stand, "r3-pc1-gw", "PC1 → шлюз 10.90.0.1", "PC1", topology.gateway(90), "success")
    ping(evidence, stand, "r3-pc1-pc3", "PC1 → PC3 (VLAN 90 → VLAN 110)", "PC1", topology.static("PC3"), "success")
    ping(evidence, stand, "r3-pc1-pc4", "PC1 → PC4 (VLAN 90 → VLAN 100)", "PC1", topology.static("PC4"), "success")
    ping(evidence, stand, "r3-pc3-pc4", "PC3 → PC4 (VLAN 110 → VLAN 100)", "PC3", topology.static("PC4"), "success")
    ping(evidence, stand, "r3-pc4-pc2", "PC4 → PC2 (VLAN 100 → VLAN 90)", "PC4", topology.static("PC2"), "success")
    time.sleep(3)
    evidence.check("capture-trunk", "Захват на транке R1–IOU1 записан", "файл pcap",
                   f"{stand.capture_stop(topology.R1, 'IOU1', trunk_file)} байт", True)
    evidence.check("capture-access", "Захват на канале доступа IOU3–PC4 записан", "файл pcap",
                   f"{stand.capture_stop('IOU3', 'PC4', access_file)} байт", True)


def stage_dhcp(evidence, stand):
    """Задача 6: DHCP-сервер на R1 для каждого VLAN с диапазоном .10–.100."""
    print("Этап 3. DHCP")
    console = stand.console(topology.R1)
    ios_config(console, CONFIGS / "R1-dhcp.cfg")
    show(evidence, console, topology.R1, "show running-config | section dhcp")
    for name in topology.PCS:
        vlan = topology.PC_VLAN[name]
        pc = stand.console(name)
        evidence.text(f"dhcp-{name}-ip-dhcp", f"{name}> ip dhcp", pc.command("ip dhcp", timeout=600))
        show(evidence, pc, name, "show ip", name=f"dhcp-{name}-show-ip", prompt=">")
        address = lease_address(evidence, name)
        last = int(address.rsplit(".", 1)[1]) if address else 0
        evidence.check(f"dhcp-{name}", f"{name}: адрес по DHCP из 10.{vlan}.0.10–10.{vlan}.0.100",
                       f"шлюз {topology.gateway(vlan)}", address or "адрес не получен",
                       address.startswith(f"10.{vlan}.0.") and topology.DHCP_FIRST <= last <= topology.DHCP_LAST)
    binding = show(evidence, console, topology.R1, "show ip dhcp binding")
    show(evidence, console, topology.R1, "show ip dhcp pool")
    for name in topology.PCS:
        address = lease_address(evidence, name)
        evidence.check(f"binding-{name}", f"R1: аренда {address or '—'} для {name} в show ip dhcp binding",
                       "запись есть", "запись есть" if address and address in binding else "записи нет",
                       bool(address) and address in binding)
    for source, target, key in (("PC1", "PC4", "dhcp-pc1-pc4"), ("PC4", "PC3", "dhcp-pc4-pc3")):
        address = lease_address(evidence, target)
        if address:
            ping(evidence, stand, key, f"{source} → {target} по адресам DHCP ({address})", source, address, "success")


def stage_vtp(evidence, stand):
    """Дополнение к теории: распространение VLAN по протоколу VTP."""
    print("Этап 4. VTP: VLAN 999 создаётся на сервере и приходит на клиенты")
    for name in ("IOU2", "IOU3"):
        ios_config(stand.console(name), ["vtp domain LAB4", "vtp mode client"], save=False)
    ios_config(stand.console("IOU1"), ["vtp domain LAB4", "vtp mode server", "vlan 999", "name VTP-TEST"],
               save=False)
    for name in ("IOU2", "IOU3"):
        console = stand.console(name)
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline and not vlan_ports(console.command("show vlan brief"), 999):
            time.sleep(5)
        vlans = show(evidence, console, name, "show vlan brief", name=f"vtp-{name}-show-vlan-brief")
        show(evidence, console, name, "show vtp status", name=f"vtp-{name}-show-vtp-status")
        evidence.check(f"vtp-{name}", f"{name} (клиент): VLAN 999 получен по VTP", "VLAN 999 active",
                       f"VLAN 999 {'получен' if vlan_ports(vlans, 999) else 'не получен'}",
                       bool(vlan_ports(vlans, 999)))
    show(evidence, stand.console("IOU1"), "IOU1", "show vtp status", name="vtp-IOU1-show-vtp-status")
    ios_config(stand.console("IOU1"), ["no vlan 999", "vtp mode transparent"], save=False)
    for name in topology.SWITCHES:
        ios_config(stand.console(name), ["vtp mode transparent"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "verification")
    parser.add_argument("--ios-timeout", type=int, default=1800,
                        help="сколько секунд ждать загрузки каждого образа IOS")
    parser.add_argument("--vtp", action="store_true", help="дополнительно выполнить опыт с VTP")
    args = parser.parse_args()

    evidence = Evidence(args.output)
    stand = Stand(evidence)
    environment(evidence, stand.controller)
    failure = None
    try:
        stand.start()
        stage_l2(evidence, stand, args.ios_timeout)
        stage_routing(evidence, stand)
        stage_dhcp(evidence, stand)
        if args.vtp:
            try:
                stage_vtp(evidence, stand)
            except (TimeoutError, ConnectionError, ApiError, OSError) as error:
                print(f"  Опыт с VTP не выполнен: {error}")
    except (ApiError, OSError, ValueError) as error:
        failure = error
    finally:
        try:
            for name in (topology.R1,) + topology.SWITCHES:
                if name in stand.consoles:
                    stand.console(name).command("write memory", timeout=300)
        except (TimeoutError, ConnectionError, ApiError, OSError) as error:
            print(f"  Не удалось сохранить конфигурацию: {error}")
        stand.close()
        stand.stop()
        evidence.save()
        try:
            stand.controller.post(f"/projects/{PROJECT_ID}/close")
        except ApiError:
            pass
    failed = [check for check in evidence.checks if not check["passed"]]
    print(f"Проверок: {len(evidence.checks)}, пройдено: {len(evidence.checks) - len(failed)}, сбоев: {len(failed)}")
    if failure:
        sys.exit(f"Запуск прерван: {failure}")
    if failed:
        sys.exit("Часть проверок не пройдена, см. results.json")


if __name__ == "__main__":
    main()
