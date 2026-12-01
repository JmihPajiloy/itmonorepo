"""Проверка внешней подписи до запроса пароля и расшифрования sys.tat."""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from cryptography.hazmat.primitives import serialization
from common import load_signature, unb64
from document_crypto import decrypt_info


def verify(path, section):
    record = load_signature(section)
    if Path(record["ProtectedPath"]).resolve() != path.resolve():
        raise ValueError("Раздел подписи относится к другому файлу")
    public_data = (path.parent / "public.pem").read_bytes()
    if public_data != unb64(record["PublicKey"]):
        raise ValueError("Открытый ключ не соответствует регистрации")
    data = path.read_bytes()
    serialization.load_pem_public_key(public_data).verify(unb64(record["Signature"]), data)
    return data


def view(path, section, password):
    return decrypt_info(verify(path, section), password)


def gui_prompt(label, secret=False):
    if platform.system() == "Darwin":
        script = ('on run argv\nset a to display dialog (item 1 of argv) '
                  'default answer "" with title "Защита sys.tat"' +
                  (' with hidden answer' if secret else '') +
                  '\nreturn text returned of a\nend run')
        result = subprocess.check_output(["/usr/bin/osascript", "-e", script, label], text=True)
        return result.removesuffix("\n")
    from tkinter import Tk, simpledialog
    root = Tk()
    root.withdraw()
    try:
        value = simpledialog.askstring("Защита sys.tat", label,
                                       show="*" if secret else None, parent=root)
        if value is None:
            raise ValueError("Ввод отменён")
        return value
    finally:
        root.destroy()


def gui_message(message):
    if platform.system() == "Darwin":
        subprocess.run(["/usr/bin/osascript", "-e",
            'on run argv\ndisplay dialog (item 1 of argv) with title '
            '"Защита sys.tat" buttons {"OK"} default button "OK"\nend run', message], check=True)
    else:
        from tkinter import Tk, messagebox
        root = Tk()
        root.withdraw()
        messagebox.showinfo("Защита sys.tat", message, parent=root)
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--section")
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    base = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    path = (args.file or base / "sys.tat").resolve()
    try:
        prompt = "Фамилия — имя раздела подписи: "
        section = args.section or (gui_prompt(prompt) if args.gui else input(prompt)).strip()
        data = verify(path, section)
        if args.verify_only:
            print("Подпись верна. Файл защищён; открытый текст не выводился.")
            return 0
        password = (gui_prompt("Пароль для просмотра:", True) if args.gui else
                    os.environ.get("TIMP_SYS_PASSWORD") or getpass.getpass("Пароль для просмотра: "))
        info = decrypt_info(data, password)
        message = "Системная информация\n" + json.dumps(info, ensure_ascii=False, indent=2)
        if args.gui:
            gui_message(message)
        else:
            print(message)
        return 0
    except (Exception, KeyboardInterrupt):
        # Не выводим содержимое файла или секреты даже при ошибке парсинга.
        message = "Доступ запрещён: раздел, подпись, файл или пароль неверны."
        if args.gui:
            gui_message(message)
        else:
            print(message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
