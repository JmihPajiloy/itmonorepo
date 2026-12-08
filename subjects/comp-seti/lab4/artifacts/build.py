"""Сборка стенда в GNS3: вычислительный сервер, образы, лицензия и проект варианта 2."""

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

import topology
from gns3 import Controller, ensure_controller

HERE = Path(__file__).resolve().parent
PROJECT = "comp-seti-lab4"
PROJECT_ID = "6f1c2b7e-4d1a-4c2f-9a6e-0b3d5c7e9a11"
# Идентификаторы стабильны, чтобы шаблоны не дублировались при повторной сборке
TEMPLATE_ID = {
    "switch": str(uuid.uuid5(uuid.NAMESPACE_URL, "comp-seti/lab4/iou-l2")),
    "router": str(uuid.uuid5(uuid.NAMESPACE_URL, "comp-seti/lab4/iou-l3")),
}
COMPUTE = {"compute_id": "gns3-docker", "name": "gns3-docker",
           "host": "127.0.0.1", "port": 3081, "protocol": "http"}
# Прямой API вычислительного сервера (в GNS3 2.2 он доступен по префиксу /v2/compute)
COMPUTE_API = "http://127.0.0.1:3081/v2/compute"
IMAGE_PREFIX = {"switch": "x86_64_crb_linux_l2-adventerprisek9", "router": "x86_64_crb_linux-adventerprisek9"}
LEGACY_PREFIX = {"switch": "i86bi_linux_l2-adventerprisek9", "router": "i86bi_linux_l3-adventerprisek9"}
BASE_CONFIG = {"switch": "iou_l2_base_startup-config.txt", "router": "iou_l3_base_startup-config.txt"}
SYMBOL = {"switch": ":/symbols/classic/layer2_switch.svg", "router": ":/symbols/classic/router.svg"}


def find_image(directory, role):
    """Найти образ IOL нужной роли (коммутатор или маршрутизатор) в каталоге."""
    if not directory.is_dir():
        raise FileNotFoundError(f"Каталог с образами IOL не найден: {directory}")
    for prefix in (IMAGE_PREFIX[role], LEGACY_PREFIX[role]):
        found = sorted(path for path in directory.iterdir() if path.is_file() and path.name.startswith(prefix))
        if found:
            return found[0]
    raise FileNotFoundError(
        f"В каталоге {directory} нет образа для роли «{role}»: ожидается файл, "
        f"начинающийся с {IMAGE_PREFIX[role]}")


def ensure_compute(controller):
    """Зарегистрировать контейнер как «виртуальную машину GNS3» и дождаться соединения."""
    computes = {compute["compute_id"]: compute for compute in controller.get("/computes")}
    if COMPUTE["compute_id"] not in computes:
        controller.post("/computes", COMPUTE)
    settings = controller.get("/gns3vm")
    settings.update({"enable": True, "engine": "remote", "vmname": COMPUTE["name"]})
    controller.put("/gns3vm", settings)
    for _ in range(30):
        computes = {compute["compute_id"]: compute for compute in controller.get("/computes")}
        virtual = computes.get("vm")
        if virtual and virtual["connected"]:
            return virtual
        time.sleep(1)
    raise RuntimeError("Контроллер не подключился к вычислительному серверу в контейнере")


def install_images(compute, directory):
    """Загрузить образы на вычислительный сервер и лицензию на контроллер; вернуть пути образов."""
    paths = {}
    for role in ("switch", "router"):
        image = find_image(directory, role)
        if image.name not in {item["filename"] for item in compute.get("/iou/images")}:
            print(f"Загрузка образа {image.name} ({image.stat().st_size // 1048576} МБ)")
            compute.post(f"/iou/images/{image.name}", image.read_bytes(), timeout=1800)
        paths[role] = next(item["path"] for item in compute.get("/iou/images", timeout=600)
                           if item["filename"] == image.name)
    license_file = directory / "iourc.txt"
    if not license_file.is_file():
        raise FileNotFoundError(f"Не найдена лицензия IOL: {license_file}")
    Controller().put("/iou_license", {"iourc_content": license_file.read_text().strip(),
                                      "license_check": True})
    return paths


def ensure_templates(controller, paths):
    """Шаблоны IOU для палитры устройств в GUI."""
    existing = {template["template_id"]: template for template in controller.get("/templates")}
    for role, name, category in (("switch", "Cisco IOU L2 (lab)", "switch"),
                                 ("router", "Cisco IOU L3 (lab)", "router")):
        # Схема шаблона IOU плоская: параметры образа задаются на верхнем уровне
        template = {
            "template_id": TEMPLATE_ID[role],
            "template_type": "iou",
            "name": name,
            "category": category,
            "compute_id": "vm",
            "builtin": False,
            "default_name_format": "IOU{0}" if role == "switch" else "R{0}",
            "symbol": SYMBOL[role],
            "path": paths[role],
            "ethernet_adapters": 1,
            "serial_adapters": 0,
            "ram": topology.IOL_RAM[role],
            "nvram": topology.IOL_NVRAM,
            "use_default_iou_values": False,
            "startup_config": BASE_CONFIG[role],
        }
        if TEMPLATE_ID[role] in existing:
            controller.put(f"/templates/{TEMPLATE_ID[role]}", template)
        else:
            controller.post("/templates", template)


def remove_project(controller):
    """Удалить прежний проект стенда: остановить узлы, закрыть и стереть каталог."""
    base = f"/projects/{PROJECT_ID}"
    project = next((p for p in controller.get("/projects") if p["project_id"] == PROJECT_ID), None)
    if not project:
        return
    if project["status"] == "opened":
        for node in controller.get(f"{base}/nodes"):
            if node.get("status") == "started":
                controller.post(f"{base}/nodes/{node['node_id']}/stop")
        controller.post(f"{base}/close")
    controller.delete(base)


def create_project(controller, paths):
    """Создать проект, узлы, каналы и подписи по плану topology.py."""
    project = controller.post("/projects", {"name": PROJECT, "project_id": PROJECT_ID})
    base = f"/projects/{PROJECT_ID}"
    nodes = {}
    for name in (topology.R1,) + topology.SWITCHES:
        role = "router" if name == topology.R1 else "switch"
        nodes[name] = controller.post(f"{base}/nodes", {
            "name": name, "node_type": "iou", "compute_id": "vm",
            "x": topology.POSITION[name][0], "y": topology.POSITION[name][1],
            "symbol": SYMBOL[role],
            "properties": {
                "path": paths[role],
                "ethernet_adapters": 1,
                "serial_adapters": 0,
                "ram": topology.IOL_RAM[role],
                "nvram": topology.IOL_NVRAM,
                "use_default_iou_values": False,
                "startup_config": BASE_CONFIG[role],
            },
        })
    for name in topology.PCS:
        nodes[name] = controller.post(f"{base}/nodes", {
            "name": name, "node_type": "vpcs", "compute_id": "vm",
            "x": topology.POSITION[name][0], "y": topology.POSITION[name][1],
            "properties": {"base_script_file": "vpcs_base_config.txt"},
        })
    links = []
    for a, port_a, b, port_b, _, _ in topology.LINKS:
        links.append(controller.post(f"{base}/links", {"nodes": [
            {"node_id": nodes[a]["node_id"], "adapter_number": 0, "port_number": port_a},
            {"node_id": nodes[b]["node_id"], "adapter_number": 0, "port_number": port_b},
        ]}))
    for text, x, y in topology.LABELS:
        controller.post(f"{base}/drawings", {
            "x": x, "y": y,
            "svg": f'<svg height="30" width="300"><text font-family="TypeWriter" font-size="13" '
                   f'fill="#006699">{text}</text></svg>',
        })
    return project, nodes, links


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=Path("~/Downloads/iol").expanduser(),
                        help="каталог с образами IOL и файлом iourc.txt")
    parser.add_argument("--skip-images", action="store_true",
                        help="не загружать образы (они уже установлены)")
    parser.add_argument("--plan", type=Path, default=HERE / "generated" / "plan.json")
    parser.add_argument("--delete", action="store_true", help="удалить проект стенда и выйти")
    parser.add_argument("--replace", action="store_true", help="заменить существующий проект стенда")
    args = parser.parse_args()

    if not args.delete and not args.skip_images:
        try:
            for role in ("switch", "router"):
                find_image(args.images, role)
        except FileNotFoundError as error:
            parser.exit(1, f"{error}\n")
        if not (args.images / "iourc.txt").is_file():
            parser.exit(1, f"В каталоге {args.images} нет файла iourc.txt\n")
    controller = ensure_controller()
    if args.delete:
        remove_project(controller)
        print(f"Проект {PROJECT} удалён")
        return
    if not args.replace and any(p["project_id"] == PROJECT_ID for p in controller.get("/projects")):
        parser.exit(1, f"Проект {PROJECT} уже создан. Откройте его или явно укажите --replace.\n")
    compute_api = Controller(COMPUTE_API)
    if not compute_api.running():
        sys.exit("Вычислительный сервер недоступен на 127.0.0.1:3081. Выполните: make setup")
    virtual = ensure_compute(controller)
    paths = None
    if not args.skip_images:
        paths = install_images(compute_api, args.images)
        ensure_templates(controller, paths)
    else:
        templates = {t["template_id"]: t for t in controller.get("/templates")}
        paths = {role: templates[TEMPLATE_ID[role]]["path"] for role in TEMPLATE_ID}
    if args.replace:
        remove_project(controller)
    project, nodes, links = create_project(controller, paths)

    args.plan.parent.mkdir(parents=True, exist_ok=True)
    args.plan.write_text(json.dumps(topology.plan(), ensure_ascii=False, indent=2) + "\n")
    print(f"Проект {project['name']} собран на сервере «{virtual['name']}»")
    for name, node in nodes.items():
        print(f"  {name:5} {node['node_type']:5} {node['properties'].get('path', '')}")
    print(f"Каналов: {len(links)}. Файл проекта: {project['path']}/{PROJECT}.gns3")


if __name__ == "__main__":
    main()
