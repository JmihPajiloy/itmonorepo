"""Экспорт схем, адресации и экранных снимков просмотрщика трасс."""

import argparse
import html
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from topology import NODES, V1_LINKS, V2_LINKS, V2_PATHS, address, loopback, primary

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "generated"
POSITIONS = {
    1: {1: (64, 43), 2: (64, 175), 3: (248, 109), 4: (451, 109)},
    6: {1: (83, 38), 2: (83, 200), 3: (433, 200), 4: (433, 38)},
}
LABELS = {
    1: {(1, 3): (141, 63), (2, 3): (141, 161), (3, 4): (349, 96)},
    6: {(1, 2): (59, 125), (1, 3): (153, 105), (1, 4): (258, 25),
        (2, 3): (258, 219), (2, 4): (153, 143), (3, 4): (457, 125)},
}


def diagram(variant, links):
    points = POSITIONS[variant]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 516 232">',
             '<g fill="#111" font-family="Arial, sans-serif" text-anchor="middle" font-size="18">']
    for left, right in links:
        x1, y1 = points[left]
        x2, y2 = points[right]
        parts.append(f'<path d="M{x1} {y1} {x2} {y2}" stroke="#303030" stroke-width="2"/>')
    for (left, right), (x, y) in LABELS[variant].items():
        parts.append(f'<text x="{x}" y="{y}">К{left}{right}</text>')
    for node, (x, y) in points.items():
        parts.append(f'<rect x="{x-35}" y="{y-17}" width="70" height="34" rx="4" '
                     'fill="#fff" stroke="#111" stroke-width="2"/>')
        parts.append(f'<text x="{x}" y="{y+6}">ПК{node}</text>')
        if variant == 6:
            parts.append(f'<text x="{x}" y="{y+33 if y < 100 else y-25}" '
                         f'font-size="15">lo{node}</text>')
    parts.append('</g></svg>')
    return "\n".join(parts) + "\n"


def plan():
    data = {}
    for variant, links in ((1, V1_LINKS), (6, V2_LINKS)):
        (ASSETS / f"topology-{variant}.svg").write_text(diagram(variant, links))
        data[f"links{variant}"] = [
            [f"К{left}{right}", f"ПК{left} / to{right}", f"ПК{right} / to{left}",
             *[address(node, peer, version, variant)
               for version in (4, 6) for node, peer in ((left, right), (right, left))]]
            for left, right in links
        ]
    data["loopback"] = [[f"ПК{node}", loopback(node, 4), loopback(node, 6)] for node in NODES]
    data["matrix"] = []
    for forward in V2_PATHS:
        for path in (forward, forward[::-1]):
            gateways = dict(zip(path, path[1:]))
            data["matrix"].append([str(path[0]), str(path[-1]),
                                   *[str(gateways[node]) if node in gateways else "лок."
                                     for node in NODES]])
    (ASSETS / "plan.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def rows_html(rows):
    return "".join("<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row)
                   + "</tr>" for row in rows)


def viewer(title, subheading, rows, columns):
    return f"""<!doctype html>
<html lang="ru"><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 18px; color: #151d2b; background: #f2f5f8;
       font: 27px Arial, sans-serif; }}
h1 {{ margin: 0 0 12px; font-size: 30px; }}
p {{ margin: 0 0 16px; font-size: 20px; }}
table {{ border-collapse: collapse; width: 100%; background: white; }}
th, td {{ border: 1px solid #a8b4c4; text-align: left; padding: 7px 10px; }}
th {{ background: #e1e9f0; font-size: 24px; }}
td {{ font-family: ui-monospace, monospace; }}
</style>
<h1>{html.escape(title)}</h1><p>{html.escape(subheading)}</p>
<table><thead><tr>{''.join(f'<th>{html.escape(column)}</th>' for column in columns)}</tr></thead>
<tbody>{rows_html(rows)}</tbody></table></html>"""


def screenshots(chrome):
    results = json.loads((HERE / "verification" / "results.json").read_text())
    with tempfile.TemporaryDirectory(prefix="itmo-net3-chrome-") as work:
        work = Path(work)
        for version in (4, 6):
            limit = "TTL" if version == 4 else "Hop Limit"
            v1 = f"v1-ipv{version}"
            src, dst = primary(4, version), primary(2, version)
            rows = [
                (kind, f"К{item['link']}", item["frame"], item["limit"])
                for field, kind in (("request", "Echo Request"), ("reply", "Echo Reply"))
                for item in results[v1][field]
            ]
            v2 = f"v2-ipv{version}"
            rows2 = []
            for path in V2_PATHS[:3]:
                key = f"{path[0]}-{path[-1]}"
                for field, kind in (("request", "Request"), ("reply", "Reply")):
                    traversal = path if field == "request" else path[::-1]
                    hops = "→".join(map(str, traversal))
                    frames = " ".join(f"К{x['link']}:{x['frame']}" for x in results[v2][key][field])
                    limits = "→".join(str(x["limit"]) for x in results[v2][key][field])
                    rows2.append((kind, hops, frames, limits))
            documents = {
                v1: viewer(f"Вариант 1 · IPv{version} · {v1}-*.pcap", f"{src} → {dst}",
                           rows, ("Тип ICMP", "Канал", "Кадр в pcap", limit)),
                v2: viewer(f"Вариант 6 · IPv{version} · {v2}-*.pcap",
                           "Проверка трёх маршрутов от ПК3 и ответов на них",
                           rows2, ("Echo", "Путь по ПК", "Канал и кадр", limit)),
            }
            for name, document in documents.items():
                page = work / f"{name}.html"
                page.write_text(document)
                subprocess.run(
                    [chrome, "--headless", "--disable-gpu", "--no-first-run",
                     "--disable-background-networking", "--no-default-browser-check",
                     f"--user-data-dir={work / 'profile'}", "--hide-scrollbars",
                     "--window-size=900,460",
                     f"--screenshot={ASSETS / (name + '.png')}", page.as_uri()],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--chrome", default=shutil.which("chromium") or shutil.which("google-chrome") or
                        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    args = parser.parse_args()
    ASSETS.mkdir(exist_ok=True)
    plan()
    if args.screenshots:
        screenshots(args.chrome)


if __name__ == "__main__":
    main()
