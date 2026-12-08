"""Схема стенда варианта 2 и план адресации для отчёта."""

import argparse
import json
from pathlib import Path

import topology

ASSETS = Path(__file__).resolve().parent / "generated"

# Положение условного обозначения и подписи каждого сетевого устройства.
DEVICES = {
    "R1": (344, 48, 381, 54, "start"),
    "IOU1": (344, 147, 300, 169, "end"),
    "IOU2": (215, 236, 171, 260, "end"),
    "IOU3": (85, 314, 130, 320, "start"),
}
CLIENT_X = {"PC1": 589, "PC2": 464, "PC3": 215, "PC4": 85}
CLIENT_TOP = 391

# Маршрут линии и положения подписей на её концах.
ROUTES = {
    ("R1", "IOU1"): ("M344 72V130", (356, 88, "start"), (356, 122, "start")),
    ("IOU1", "IOU2"): ("M309 147H215V219", (296, 137, "end"), (226, 209, "start")),
    ("IOU2", "IOU3"): ("M180 236H85V297", (170, 226, "end"), (96, 287, "start")),
    ("IOU1", "PC1"): (f"M379 147H589V{CLIENT_TOP}", (391, 137, "start"), (601, 370, "start")),
    ("IOU2", "PC2"): (f"M250 236H464V{CLIENT_TOP}", (262, 226, "start"), (476, 370, "start")),
    ("IOU2", "PC3"): (f"M215 253V{CLIENT_TOP}", (226, 275, "start"), (226, 370, "start")),
    ("IOU3", "PC4"): (f"M85 331V{CLIENT_TOP}", (75, 348, "end"), (96, 370, "start")),
}


def diagram():
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 660 504" role="img">
  <title>Топология VLAN варианта 2</title>
  <desc>R1, IOU1, IOU2 и IOU3 образуют каскад. PC1 на IOU1 и PC2 на IOU2 входят в VLAN 90.
    PC3 на IOU2 входит в VLAN 110, PC4 на IOU3 входит в VLAN 100.</desc>
  <defs>
    <g id="router" stroke="#22394c" stroke-width="2" fill="none">
      <circle r="24" fill="white"/>
      <path d="M-15 0h30m-5-5 5 5-5 5m-20-10-5 5 5 5M0-15v30m-5-5 5 5 5-5m-10-20 5-5 5 5"/>
    </g>
    <g id="switch" stroke="#22394c" stroke-width="2" fill="none">
      <rect x="-35" y="-17" width="70" height="34" fill="white"/>
      <path d="M-23-6h46m-5-4 5 4-5 4M23 6h-46m5-4-5 4 5 4"/>
    </g>
    <g id="pc" stroke="#262626" stroke-width="1.7" fill="none">
      <rect x="-21" width="42" height="26" fill="white"/>
      <path d="M0 26v8m-13 0h26"/>
    </g>
  </defs>
  <g font-family="Arial, sans-serif" font-size="17" fill="#262626">
    <path d="M462 41h31" stroke="#22394c" stroke-width="2.6"/>
    <text x="504" y="47">Транк 802.1Q</text>
    <text x="504" y="68">VLAN 90, 100, 110</text>
    <path d="M462 90h31" stroke="#262626" stroke-width="1.35"/>
    <text x="504" y="96">Порт доступа</text>''']
    for vlan in topology.VLANS:
        members = [CLIENT_X[pc] for pc in topology.PCS if topology.PC_VLAN[pc] == vlan]
        left, right = min(members) - 48, max(members) + 48
        center = (left + right) / 2
        parts.append(f'''    <rect x="{left}" y="382" width="{right - left}" height="70" fill="none"
      stroke="#555" stroke-width="1" stroke-dasharray="5 4"/>
    <text x="{center:g}" y="474" text-anchor="middle">VLAN {vlan}</text>
    <text x="{center:g}" y="496" text-anchor="middle">{topology.network(vlan)}/{topology.PREFIX}</text>''')
    for a, pa, b, pb, mode, _ in topology.LINKS:
        route, pos_a, pos_b = ROUTES[a, b]
        color, weight = ("#22394c", 2.6) if mode == "trunk" else ("#262626", 1.35)
        parts.append(f'    <path d="{route}" fill="none" stroke="{color}" stroke-width="{weight}"/>')
        for (x, y, anchor), node, port in ((pos_a, a, pa), (pos_b, b, pb)):
            name = topology.port(node, port).replace("Ethernet", "Et")
            parts.append(f'    <text x="{x}" y="{y}" text-anchor="{anchor}">{name}</text>')
    for name, (x, y, label_x, label_y, anchor) in DEVICES.items():
        symbol = "router" if name == topology.R1 else "switch"
        parts.append(f'''    <use href="#{symbol}" x="{x}" y="{y}"/>
    <text x="{label_x}" y="{label_y}" text-anchor="{anchor}" font-weight="bold">{name}</text>''')
    for name, x in CLIENT_X.items():
        parts.append(f'''    <use href="#pc" x="{x}" y="{CLIENT_TOP}"/>
    <text x="{x}" y="444" text-anchor="middle" font-weight="bold">{name}</text>''')
    parts.append('  </g>\n</svg>')
    return "\n".join(parts) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "topology.svg").write_text(diagram())
    (ASSETS / "plan.json").write_text(json.dumps(topology.plan(), ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
