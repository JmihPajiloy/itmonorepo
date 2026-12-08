"""Вариант 2: топология, VLAN и план адресации сети 10.X.0.0/16."""

NETMASK = "255.255.0.0"
PREFIX = 16

# Номер VLAN -> имя
VLANS = {
    90: "IT",
    100: "ACCOUNTING",
    110: "SALES",
}
TRUNK_VLANS = tuple(VLANS)

# Диапазон DHCP-адресов по заданию: последний октет от 10 до 100
DHCP_FIRST, DHCP_LAST = 10, 100

# Статические адреса для ручной настройки (вне пула DHCP)
STATIC_HOST = 200


def network(vlan):
    """Сеть VLAN: 10.X.0.0/16, где X — номер VLAN."""
    return f"10.{vlan}.0.0"


def gateway(vlan):
    """Адрес шлюза VLAN на маршрутизаторе."""
    return f"10.{vlan}.0.1"


def static(pc):
    """Статический адрес конечного узла для ручной настройки: 10.X.0.200, 10.X.0.201..."""
    vlan = PC_VLAN[pc]
    order = [name for name in PCS if PC_VLAN[name] == vlan].index(pc)
    return f"10.{vlan}.0.{STATIC_HOST + order}"


def management(vlan, switch):
    """Адрес управляющего интерфейса SVI коммутатора (10.X.0.2–10.X.0.4)."""
    return f"10.{vlan}.0.{2 + SWITCHES.index(switch)}"


MANAGEMENT_VLAN = 90

# Имя, роль, VLAN конечного узла, позиция на схеме GNS3
R1 = "R1"
SWITCHES = ("IOU1", "IOU2", "IOU3")
PCS = ("PC1", "PC2", "PC3", "PC4")
PC_VLAN = {"PC1": 90, "PC2": 90, "PC3": 110, "PC4": 100}
POSITION = {
    R1: (720, 110),
    "IOU1": (720, 330),
    "IOU2": (510, 550),
    "IOU3": (300, 770),
    "PC1": (960, 450),
    "PC2": (980, 620),
    "PC3": (740, 710),
    "PC4": (40, 900),
}

# (Узел A, порт A, Узел B, порт B, режим, VLAN)
# Порты: у IOU и R1 это Ethernet0/N, у VPCS — eth0.
LINKS = (
    (R1, 0, "IOU1", 0, "trunk", TRUNK_VLANS),
    ("IOU1", 1, "IOU2", 0, "trunk", TRUNK_VLANS),
    ("IOU2", 2, "IOU3", 0, "trunk", TRUNK_VLANS),
    ("IOU1", 2, "PC1", 0, "access", 90),
    ("IOU2", 3, "PC2", 0, "access", 90),
    ("IOU2", 1, "PC3", 0, "access", 110),
    ("IOU3", 1, "PC4", 0, "access", 100),
)

# Объём памяти узлов IOU в МБ
IOL_RAM = {"router": 256, "switch": 512}
IOL_NVRAM = 128

# Тексты подписей на схеме GNS3
LABELS = (
    ("trunk 802.1Q: VLAN 90, 100, 110", 750, 200),
    ("trunk", 580, 430),
    ("trunk", 370, 650),
    ("VLAN 90: 10.90.0.0/16", 1010, 520),
    ("VLAN 110: 10.110.0.0/16", 780, 790),
    ("VLAN 100: 10.100.0.0/16", 90, 960),
)


def link_name(link):
    """Имя канала по концам: R1-IOU1, IOU3-PC4."""
    return f"{link[0]}-{link[2]}"


def port(node, number):
    """Название порта для таблиц отчёта."""
    return f"eth{number}" if node in PCS else f"Ethernet0/{number}"


def peer(node, number):
    """Узел и порт на другом конце канала либо None."""
    for a, pa, b, pb, _, _ in LINKS:
        if (node, number) == (a, pa):
            return b, pb
        if (node, number) == (b, pb):
            return a, pa
    return None


def access_port(pc):
    """Коммутатор и порт доступа, к которому подключён конечный узел."""
    for a, pa, b, pb, mode, _ in LINKS:
        if mode != "access":
            continue
        if b == pc:
            return a, pa
        if a == pc:
            return b, pb
    raise KeyError(pc)


def plan():
    """План стенда для отчёта и проверки."""
    return {
        "vlans": [{"id": vlan, "name": name, "network": network(vlan),
                   "gateway": gateway(vlan),
                   "dhcp": [f"10.{vlan}.0.{DHCP_FIRST}", f"10.{vlan}.0.{DHCP_LAST}"]}
                  for vlan, name in VLANS.items()],
        "pcs": [{"name": pc, "vlan": PC_VLAN[pc],
                 "switch": access_port(pc)[0], "port": access_port(pc)[1],
                 "static": static(pc)}
                for pc in PCS],
        "links": [{"a": a, "port_a": port(a, pa), "b": b, "port_b": port(b, pb),
                   "mode": mode, "vlans": list(vlans) if isinstance(vlans, tuple) else [vlans]}
                  for a, pa, b, pb, mode, vlans in LINKS],
        "management": [{"switch": sw, "address": management(MANAGEMENT_VLAN, sw)}
                       for sw in SWITCHES],
    }
