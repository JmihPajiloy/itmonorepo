"""План адресации и маршруты вариантов 1 и 6."""

from ipaddress import IPv4Address, IPv6Address
from itertools import combinations

NODES = (1, 2, 3, 4)
V1_LINKS = ((1, 3), (2, 3), (3, 4))
V2_LINKS = tuple(combinations(NODES, 2))
V2_PATHS = (
    (3, 4, 2, 1),
    (3, 4, 1, 2),
    (3, 2, 1, 4),
    (1, 3, 4, 2),
    (1, 2, 3, 4),
    (2, 1, 3, 4),
)
V1_PEERS = {1: 3, 2: 3, 3: 4, 4: 3}
ULA = "fd78:60a5:5b2e"
PORT = 5000
ALT_A, ALT_B = "4.6.200.4", "4.6.200.2"


def ipv6(ipv4, variant):
    base = int(IPv6Address(f"{ULA}:{variant}::"))
    return str(IPv6Address(base | int(IPv4Address(ipv4))))


def address(node, peer, version=4, variant=1):
    left, right = sorted((node, peer))
    ipv4 = f"4.6.{10 * left + right}.{int(node == right)}"
    return ipv4 if version == 4 else ipv6(ipv4, variant)


def loopback(node, version):
    ipv4 = f"4.6.250.{node}"
    return ipv4 if version == 4 else ipv6(ipv4, 6)


def host_prefix(version):
    return 32 if version == 4 else 128


def primary(node, version=4):
    return address(node, V1_PEERS[node], version)
