"""Открытый учебный установщик защищённого документа sys.tat."""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from cryptography.hazmat.primitives import serialization
from common import (b64, encrypt_info, protect, save_signature, signature_exists,
                    signing_key, system_info, valid_section, write_private)
from open_binding import make_mac_app, register_open


def progress(percent, message):
    print("[" + "#" * (percent // 5) + " " * (20 - percent // 5) +
          "] " + str(percent) + "% " + message, flush=True)


def install(destination, section, password, create=False, bind=True):
    valid_section(section)
    if len(password) < 10:
        raise ValueError("Пароль должен содержать не менее 10 символов")
    if signature_exists(section):
        raise ValueError("Раздел уже занят. Выберите новое имя раздела; запись не перезаписана")
    destination = destination.expanduser().resolve()
    if not destination.exists():
        if not create:
            raise ValueError("Папка не существует. Разрешите её создание параметром --create")
        destination.mkdir(parents=True, mode=0o700)
    if not destination.is_dir():
        raise ValueError("Путь не является папкой")
    names = ["sys.tat", "public.pem", "common.py", "secur.py", "requirements.txt",
             "SystemInfoViewer.app", "secur.exe", "open-registration.json"]
    if any((destination / name).exists() for name in names):
        raise ValueError("В папке уже есть файлы стенда. Перезапись запрещена")
    progress(10, "Подготовка обновления учебного просмотрщика")
    info = system_info()
    encrypted = encrypt_info(info, password)
    key = signing_key(section, password)
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                          serialization.PublicFormat.SubjectPublicKeyInfo)
    progress(40, "Системная информация собрана и зашифрована")
    source = Path(__file__).resolve().parent
    for name in ("common.py", "secur.py", "requirements.txt"):
        write_private(destination / name, (source / name).read_bytes())
    if getattr(sys, "frozen", False):
        executable = Path(sys.executable).resolve().parent / "secur.exe"
        if not executable.is_file():
            raise ValueError("Рядом с sys_doc.exe должен находиться secur.exe")
        shutil.copyfile(executable, destination / "secur.exe")
    write_private(destination / "sys.tat", encrypted)
    write_private(destination / "public.pem", public)
    save_signature(section, {"Signature": b64(key.sign(encrypted)), "PublicKey": b64(public),
                             "ProtectedPath": str(destination / "sys.tat")})
    progress(70, "Подпись сохранена отдельно от документа")
    protect(destination / "sys.tat")
    protect(destination / "public.pem")
    if platform.system() == "Darwin":
        make_mac_app(destination)
    if bind:
        registration = register_open(destination)
        write_private(destination / "open-registration.json",
                      json.dumps(registration, ensure_ascii=False, indent=2).encode())
    progress(90, "Защита включена; выполняется контроль подписи")
    command = ([str(destination / "secur.exe")] if getattr(sys, "frozen", False) else
               [sys.executable, str(destination / "secur.py")])
    subprocess.run(command + [str(destination / "sys.tat"), "--section", section,
                              "--verify-only"], check=True)
    progress(100, "Установка завершена: " + str(destination / "sys.tat"))
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--section")
    parser.add_argument("--create", action="store_true")
    parser.add_argument("--no-register-open", action="store_true",
                        help="изолированная проверка без изменения ассоциаций ОС")
    args = parser.parse_args()
    print("Учебное обновление просмотрщика: сбор имени пользователя и компьютера, CPU, RAM и ОС.\n"
          "Данные останутся в выбранной папке в зашифрованном виде.\n"
          "Устанавливается обработчик открытия .tat; для теста есть --no-register-open.")
    destination = args.destination or Path(input("Папка для sys.tat: ").strip())
    create = args.create
    if not destination.exists() and not create:
        create = input("Создать новую папку? [д/Н]: ").strip().lower() == "д"
    section = args.section or input("Фамилия — имя раздела подписи: ").strip()
    password = os.environ.get("TIMP_SYS_PASSWORD")
    if not password:
        password = getpass.getpass("Новый пароль (от 10 символов): ")
        if password != getpass.getpass("Повтор пароля: "):
            parser.exit(1, "Пароли не совпадают\n")
    try:
        install(destination, section, password, create, not args.no_register_open)
    except (Exception, KeyboardInterrupt) as exc:
        parser.exit(1, "Установка не завершена: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
