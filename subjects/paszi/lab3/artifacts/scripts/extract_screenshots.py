"""Извлечь выбранные иллюстрации коллег без ретуши и изменения пикселей."""
from pathlib import Path
import hashlib
import json
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "a": ("task/peer-reports/N3345/Канте Дико/ЛР3_ПАСЗИ_КантеД.pdf", "ksos-a"),
    "b": ("task/peer-reports/N3345/Нечаев Даниил/ПАСЗИ_ЛР3_Нечаев_Щигельская.pdf", "ksos-b"),
}
# Номер страницы и порядковый номер встроенного изображения на ней (с единицы).
SELECTION = (
    ("av-settings", "b", 4, 1), ("av-methods", "b", 5, 1),
    ("eicar-block", "a", 7, 2), ("eicar-log", "a", 8, 1),
    ("app-settings", "b", 9, 1), ("app-groups", "b", 9, 2),
    ("app-rule", "b", 10, 1), ("app-blocked", "b", 10, 2),
    ("app-error", "b", 10, 3),
    ("net-before", "a", 14, 1), ("net-rule", "a", 15, 1),
    ("net-after", "a", 16, 1), ("net-log", "a", 17, 1),
    ("vault-add", "a", 19, 2), ("vault-open", "a", 20, 1),
    ("vault-password", "a", 20, 2), ("vault-files", "a", 21, 1),
    ("backup-initial-1", "b", 17, 1), ("backup-initial-2", "b", 17, 2),
    ("backup-csv", "b", 17, 3),
    ("backup-files", "b", 18, 1), ("backup-drive", "b", 18, 2),
    ("backup-manual", "b", 19, 1), ("backup-storage", "b", 19, 2),
    ("backup-created", "b", 20, 1), ("backup-damaged", "b", 21, 1),
    ("restore-files", "b", 22, 1), ("restore-folder", "b", 22, 2),
    ("restore-hashes", "b", 23, 2),
    ("web-settings", "a", 28, 1), ("web-phishing", "a", 31, 1),
    ("web-download", "a", 33, 1), ("web-log", "a", 33, 2),
)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    output = ROOT / "report/assets/screenshots"
    output.mkdir(parents=True, exist_ok=True)
    downloaded = json.loads((ROOT / "task/peer-reports/index.json").read_text())
    by_path = {"task/peer-reports/" + x["local_path"]: x for x in downloaded["reports"]}
    documents = {key: PdfReader(ROOT / item[0]) for key, item in SOURCES.items()}
    sources = []
    for key, (path, citation) in SOURCES.items():
        data = (ROOT / path).read_bytes()
        assert digest(data) == by_path[path]["sha256"], path
        sources.append({"key": key, "citation": citation, "path": path,
                        "sha256": digest(data), "url": by_path[path]["source_url"]})
    images = []
    for name, key, page, index in SELECTION:
        item = documents[key].pages[page - 1].images[index - 1]
        suffix = Path(item.name).suffix
        filename = name + suffix
        (output / filename).write_bytes(item.data)
        images.append({"file": filename, "source": key, "page": page, "image": index,
                       "sha256": digest(item.data)})
    manifest = {"method": "Исходные встроенные изображения PDF; пиксели не изменялись.",
                "sources": sources, "images": images}
    (output / "sources.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(f"Извлечено {len(images)} изображений из {len(sources)} отчётов.")

if __name__ == "__main__":
    main()
