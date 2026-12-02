"""Проверить происхождение материалов и ссылки; не запускать эксперименты KSOS."""
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "report/assets/screenshots"
SECTIONS = (
    "Исследование антивирусной защиты", "Контроль программ", "Сетевой экран",
    "Защита пользовательских данных", "Восстановление данных и проверка их целостности",
    "Веб-защита",
)

def require(condition, message):
    if not condition:
        raise SystemExit(message)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    manifest = json.loads((ASSETS / "sources.json").read_text())
    sources = {x["key"]: x for x in manifest["sources"]}
    for source in sources.values():
        path = ROOT / source["path"]
        require(path.is_file(), f"Нет исходного PDF: {path}")
        require(digest(path) == source["sha256"], f"Изменён исходный PDF: {path}")
    images = {x["file"]: x for x in manifest["images"]}
    for name, item in images.items():
        path = ASSETS / name
        require(path.is_file(), f"Нет изображения: {name}")
        require(digest(path) == item["sha256"], f"Изменено изображение: {name}")
        require(item["source"] in sources, f"Неизвестный источник: {name}")
    report = (ROOT / "report/report.typ").read_text()
    used = re.findall(r'#shot\("([^"]+)"', report)
    require(set(used) == set(images), "Набор иллюстраций не совпадает с манифестом")
    labels = re.findall(r'<((?:fig|tab|lst):[\w-]+)>', report)
    require(len(labels) == len(set(labels)), "Метки рисунков, таблиц или листингов повторяются")
    for label in labels:
        require('@' + label in report, f"Нет ссылки на {label}")
    for label in re.findall(r'@((?:fig|tab|lst):[\w-]+)', report):
        require(label in labels, f"Не определена метка {label}")
    bibliography = (ROOT / "report/references.bib").read_text()
    for key in re.findall(r'@\w+\{([^,]+),', bibliography):
        require('@' + key in report, f"Нет содержательной ссылки на источник {key}")
    positions = [report.find('= ' + name + '\n') for name in SECTIONS]
    require(all(x >= 0 for x in positions) and positions == sorted(positions),
            "Нарушена последовательность шести разделов задания")
    require('https://' not in report, "URL должны находиться в списке источников")
    require('#include "title.typ"' in report, "Не подключён исходник титульного листа")
    title = (ROOT / "report/title.typ").read_text()
    require('#import "../../title-page.typ": paszi-title-page' in title,
            "Не используется общий титульный лист ПАСЗИ по образцу ЛР2")
    require('Чешев Никита Игоревич, преподаватель' in title,
            "Не указан преподаватель из титульного листа ЛР2")
    print(f"Проверены {len(sources)} исходных отчёта, {len(images)} изображений, "
          f"{len(labels)} меток и последовательность шести разделов.")
    print("Проверка подтверждает целостность материалов; эксперименты KSOS не запускаются.")

if __name__ == "__main__":
    main()
