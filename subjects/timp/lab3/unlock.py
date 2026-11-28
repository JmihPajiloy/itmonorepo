"""Снять атрибуты защиты после проверки подписи и пароля; не удалять данные."""
import argparse
import getpass
import os
from pathlib import Path

from common import unprotect
from secur import view

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("file", type=Path)
parser.add_argument("--section", required=True)
args = parser.parse_args()
password = os.environ.get("TIMP_SYS_PASSWORD") or getpass.getpass("Пароль: ")
try:
    view(args.file.resolve(), args.section, password)
    unprotect(args.file)
    unprotect(args.file.parent / "public.pem")
except Exception:
    parser.exit(1, "Доступ запрещён. Защита не снята.\n")
print("Атрибуты защиты сняты. Файлы остаются на месте в зашифрованном виде.")
