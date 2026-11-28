"""Явный экспорт сведений клиента для передачи через страницу учебного стенда."""
import argparse
import json
from pathlib import Path

from common import system_info, write_private


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("client-info.json"))
    parser.add_argument("--consent", action="store_true", help="согласие на локальный экспорт")
    args = parser.parse_args()
    if not args.consent:
        parser.exit(1, "Нужно явное согласие --consent. Будут записаны имя пользователя, "
                    "компьютера, процессор, память и ОС.\n")
    write_private(args.output, json.dumps(system_info(), ensure_ascii=False, indent=2).encode())
    print("Сведения сохранены локально: " + str(args.output.resolve()))
    print("Откройте страницу стенда, выберите этот файл и подтвердите передачу.")


if __name__ == "__main__":
    main()
