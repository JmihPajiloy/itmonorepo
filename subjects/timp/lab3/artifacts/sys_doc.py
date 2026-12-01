"""Открытый учебный установщик защищённого документа sys.tat."""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import getpass
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from cryptography.hazmat.primitives import serialization
from common import (b64, protect, remove_signature, reserve_section, save_signature,
                    system_info, unprotect, valid_section, write_private)
from document_crypto import encrypt_info, signing_key
from open_binding import make_mac_app, register_open

VIEWER_SOURCES = ("common.py", "document_crypto.py", "secur.py", "requirements.txt")
INSTALLATION_NAMES = (*VIEWER_SOURCES, "sys.tat", "public.pem", "SystemInfoViewer.app",
                      "secur.exe", "open-registration.json")


def progress(percent, message):
    print("[" + "#" * (percent // 5) + " " * (20 - percent // 5) +
          "] " + str(percent) + "% " + message, flush=True)


def prepare_destination(destination, create, rollback):
    if not destination.is_dir():
        if destination.exists():
            raise ValueError("Путь не является папкой")
        if not create:
            raise ValueError("Папка не существует. Разрешите её создание параметром --create")
        destination.mkdir(parents=True, mode=0o700)
        rollback.callback(destination.rmdir)
    if any(path.exists() or path.is_symlink() for path in
           (destination / name for name in INSTALLATION_NAMES)):
        raise ValueError("В папке уже есть файлы стенда. Перезапись запрещена")


def install_document(destination, section, password, rollback):
    source = Path(__file__).resolve().parent
    frozen = getattr(sys, "frozen", False)
    sources = {name: source / name for name in VIEWER_SOURCES}
    if frozen:
        executable = Path(sys.executable).resolve().with_name("secur.exe")
        if not executable.is_file():
            raise ValueError("Рядом с sys_doc.exe должен находиться secur.exe")
        sources["secur.exe"] = executable

    progress(10, "Подготовка обновления учебного просмотрщика")
    encrypted = encrypt_info(system_info(), password)
    key = signing_key(section, password, rollback)
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    progress(40, "Системная информация собрана и зашифрована")
    for name, source_path in sources.items():
        target = destination / name
        write_private(target, source_path.read_bytes())
        rollback.callback(target.unlink)

    document = destination / "sys.tat"
    public_key = destination / "public.pem"
    for path, data in ((document, encrypted), (public_key, public)):
        write_private(path, data)
        rollback.callback(path.unlink)
        rollback.callback(unprotect, path)
        protect(path)
    save_signature(section, {
        "Signature": b64(key.sign(encrypted)),
        "PublicKey": b64(public),
        "ProtectedPath": str(document),
    })
    rollback.callback(remove_signature, section)
    progress(70, "Подпись сохранена отдельно от документа")
    if platform.system() == "Darwin":
        make_mac_app(destination, rollback)
    progress(90, "Защита включена, выполняется контроль подписи")
    command = ([str(destination / "secur.exe")] if frozen
               else [sys.executable, "-B", str(destination / "secur.py")])
    subprocess.run(command + [str(document), "--section", section, "--verify-only"], check=True)


def install(destination, section, password, create=False, bind=True):
    valid_section(section)
    if len(password) < 10:
        raise ValueError("Пароль должен содержать не менее 10 символов")
    destination = destination.expanduser().resolve()
    with reserve_section(section), ExitStack() as rollback:
        prepare_destination(destination, create, rollback)
        install_document(destination, section, password, rollback)
        rollback.pop_all()

    if bind:
        try:
            registration = register_open(destination)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"Не удалось зарегистрировать Open: {exc}. Откройте просмотрщик вручную.",
                  file=sys.stderr)
        else:
            try:
                write_private(destination / "open-registration.json",
                              json.dumps(registration, ensure_ascii=False, indent=2).encode("utf-8"))
            except OSError as exc:
                print(f"Обработчик Open зарегистрирован, запись о регистрации не сохранена: {exc}",
                      file=sys.stderr)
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
    print("Учебное обновление просмотрщика собирает имя пользователя и компьютера, CPU, RAM и ОС.\n"
          "Данные останутся в выбранной папке в зашифрованном виде.")
    if not args.no_register_open:
        print("Установщик попробует зарегистрировать обработчик открытия .tat.")
    try:
        destination = args.destination
        if destination is None:
            answer = input("Папка для sys.tat: ").strip()
            if not answer:
                raise ValueError("Укажите папку установки")
            destination = Path(answer)
        destination = destination.expanduser()
        create = args.create
        if not destination.exists() and not create:
            create = input("Создать новую папку? [д/Н]: ").strip().lower() == "д"
        section = args.section or input("Фамилия — имя раздела подписи: ").strip()
        password = os.environ.get("TIMP_SYS_PASSWORD")
        if not password:
            password = getpass.getpass("Новый пароль (от 10 символов): ")
            if password != getpass.getpass("Повтор пароля: "):
                raise ValueError("Пароли не совпадают")
        install(destination, section, password, create, not args.no_register_open)
    except (Exception, KeyboardInterrupt) as exc:
        parser.exit(1, "Установка не завершена: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
