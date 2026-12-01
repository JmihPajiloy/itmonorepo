#!/usr/bin/env python3
"""Защита точных имён файлов в каталоге программы (macOS, запуск через sudo)."""

import argparse
from contextlib import ExitStack, contextmanager
import ctypes
import errno
import fcntl
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import stat
import sys
import unicodedata


ROOT = Path(__file__).resolve().parent
TABLE = ROOT / "template.tbl"
STATE = ROOT / ".guard-state.json"
ITERATIONS = 200_000
ADMIN_UID = 0
ADMIN_GID = 0
IMMUTABLE = stat.UF_IMMUTABLE
BLOCKING_FLAGS = stat.UF_IMMUTABLE | stat.UF_APPEND | stat.SF_IMMUTABLE | stat.SF_APPEND


def password_hash(password, salt=None):
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2-sha256:{ITERATIONS}:{salt.hex()}:{digest.hex()}"


def verify(password, encoded):
    try:
        algorithm, count, salt, expected = encoded.split(":")
        if algorithm != "pbkdf2-sha256" or int(count) != ITERATIONS:
            return False
        salt, expected = bytes.fromhex(salt), bytes.fromhex(expected)
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def libc():
    return ctypes.CDLL(None, use_errno=True)


def flag(fd, flags):
    # Use the already opened inode, never follow a substituted pathname.
    function = libc().fchflags
    function.argtypes = [ctypes.c_int, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(fd, flags) == -1:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def has_acl(fd):
    library = libc()
    library.acl_get_fd.argtypes = [ctypes.c_int]
    library.acl_get_fd.restype = ctypes.c_void_p
    library.acl_get_entry.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)]
    library.acl_free.argtypes = [ctypes.c_void_p]
    acl = library.acl_get_fd(fd)
    if not acl:
        error = ctypes.get_errno()
        if error == errno.ENOENT:  # Darwin: the file has no extended ACL.
            return False
        raise OSError(error, os.strerror(error))
    try:
        entry = ctypes.c_void_p()
        result = library.acl_get_entry(acl, 0, ctypes.byref(entry))
        if result == -1:
            error = ctypes.get_errno()
            if error == errno.EINVAL:  # No first entry in an empty Darwin ACL.
                return False
            raise OSError(error, os.strerror(error))
        return True
    finally:
        library.acl_free(acl)


def validate_names(values):
    reserved = {TABLE.name, STATE.name, Path(__file__).name}
    normal = lambda name: unicodedata.normalize("NFD", name).casefold()
    seen = {normal(name) for name in reserved}
    if not values:
        raise ValueError("Укажите хотя бы одно имя")
    for name in values:
        if (not name or not name.isprintable() or name in {".", ".."}
                or "/" in name or any(char in name for char in "*?[]")):
            raise ValueError(f"Требуется точное имя обычного файла без пути и маски: {name!r}")
        key = normal(name)
        if key in seen:
            raise ValueError(f"Повтор или служебное имя: {name!r}")
        seen.add(key)
    return list(values)


@contextmanager
def opened(path, create=False):
    flags = os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    if create:
        flags |= os.O_RDWR | os.O_CREAT | os.O_EXCL
    else:
        flags |= os.O_RDONLY
    fd = os.open(path, flags, 0o600)
    validated = False
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError(f"Нужен обычный файл без жёстких ссылок: {path.name}")
        if has_acl(fd):
            raise ValueError(f"Файлы с ACL не поддерживаются; права не изменены: {path.name}")
        validated = True
        yield fd
    finally:
        if create and not validated and same_file(path, os.fstat(fd)):
            path.unlink()
        os.close(fd)


def same_file(path, info):
    try:
        actual = path.lstat()
    except FileNotFoundError:
        return False
    return (actual.st_dev, actual.st_ino) == (info.st_dev, info.st_ino)


def secure_file(fd, mode):
    os.fchown(fd, ADMIN_UID, ADMIN_GID)
    os.fchmod(fd, mode)
    flag(fd, os.fstat(fd).st_flags | IMMUTABLE)


def check_control(fd, path):
    info = os.fstat(fd)
    if (info.st_uid != ADMIN_UID or stat.S_IMODE(info.st_mode) != 0o600
            or not info.st_flags & IMMUTABLE):
        raise ValueError(f"{path.name} должен принадлежать root и иметь права 0600 и uchg. "
                         "Старую демонстрацию используйте со старой копией guard.py; "
                         "новую установку создайте в отдельном каталоге.")


def read_text(fd):
    os.lseek(fd, 0, os.SEEK_SET)
    with os.fdopen(os.dup(fd), "r", encoding="utf-8") as file:
        return file.read()


def write_text(fd, value):
    with os.fdopen(os.dup(fd), "w", encoding="utf-8") as file:
        file.write(value)
        file.flush()
        os.fsync(file.fileno())


def secret(args):
    return args.password if args.password is not None else getpass.getpass("Пароль программы: ")


def init(args):
    protected = validate_names(args.names)
    password = secret(args)
    if not password:
        raise ValueError("Пустой пароль не допускается")
    if args.password is None and password != getpass.getpass("Повторите пароль программы: "):
        raise ValueError("Пароли не совпадают")
    with opened(TABLE, create=True) as fd:
        try:
            write_text(fd, password_hash(password) + "\n" + "\n".join(protected) + "\n")
            secure_file(fd, 0o600)
            if not same_file(TABLE, os.fstat(fd)):
                raise ValueError("Таблица подменена во время установки")
        except BaseException:
            flag(fd, os.fstat(fd).st_flags & ~IMMUTABLE)
            if same_file(TABLE, os.fstat(fd)):
                TABLE.unlink()
            raise
    print("Список создан. Защита файлов выключена; template.tbl защищён постоянно.")


@contextmanager
def authenticated(args):
    with opened(TABLE) as fd:
        fcntl.flock(fd, fcntl.LOCK_EX)
        check_control(fd, TABLE)
        lines = read_text(fd).splitlines()
        if not lines or not verify(secret(args), lines[0]):
            raise ValueError("Неверный пароль")
        yield validate_names(lines[1:])


def read_state(protected):
    with opened(STATE) as fd:
        check_control(fd, STATE)
        entries = json.loads(read_text(fd))
    if not isinstance(entries, list) or [entry["name"] for entry in entries] != protected:
        raise ValueError("Журнал состояния не соответствует template.tbl")
    return entries


def restore(fd, entry):
    flag(fd, os.fstat(fd).st_flags & ~IMMUTABLE)
    os.fchown(fd, entry["uid"], entry["gid"])
    os.fchmod(fd, entry["mode"])
    flag(fd, entry["flags"])


def remove_state():
    with opened(STATE) as fd:
        flag(fd, os.fstat(fd).st_flags & ~IMMUTABLE)
        STATE.unlink()


def enable(protected):
    if STATE.exists() or STATE.is_symlink():
        raise ValueError("Есть журнал включения. Проверьте status; для повторного включения выполните off.")
    entries = []
    journal = False
    with ExitStack() as stack:
        try:
            # Validate every target before changing any existing file.
            for name in protected:
                path = ROOT / name
                created = not path.exists() and not path.is_symlink()
                fd = stack.enter_context(opened(path, create=created))
                info = os.fstat(fd)
                entry = {"name": name, "created": created, "dev": info.st_dev, "ino": info.st_ino,
                         "uid": info.st_uid, "gid": info.st_gid,
                         "mode": stat.S_IMODE(info.st_mode), "flags": info.st_flags}
                entries.append((fd, entry))
                if info.st_flags & BLOCKING_FLAGS:
                    raise ValueError(f"У файла уже установлен флаг блокировки: {name}")
            # Persist recovery data before changing ownership or permissions.
            with opened(STATE, create=True) as fd:
                journal = True
                write_text(fd, json.dumps([entry for _, entry in entries], ensure_ascii=False) + "\n")
                secure_file(fd, 0o600)
            for fd, entry in entries:
                secure_file(fd, 0)
                if not same_file(ROOT / entry["name"], os.fstat(fd)):
                    raise ValueError(f"Имя подменено при включении: {entry['name']}")
        except BaseException:
            # Keep the journal if recovery itself fails: off can resume it.
            for fd, entry in reversed(entries):
                info = os.fstat(fd)
                # A pre-existing foreign lock must never be removed.
                if not entry["flags"] & BLOCKING_FLAGS:
                    restore(fd, entry)
                if entry["created"] and same_file(ROOT / entry["name"], info):
                    (ROOT / entry["name"]).unlink()
            if journal:
                remove_state()
            raise
    print("Защита включена:", ", ".join(protected))


def disable(protected):
    if not STATE.exists() and not STATE.is_symlink():
        print("Защита файлов уже выключена. template.tbl остаётся защищённым.")
        return
    entries = read_state(protected)
    with ExitStack() as stack:
        targets = []
        for entry in entries:
            path = ROOT / entry["name"]
            if entry["created"] and not path.exists() and not path.is_symlink():
                continue  # Recovery after interruption while removing placeholders.
            fd = stack.enter_context(opened(path))
            info = os.fstat(fd)
            if (info.st_dev, info.st_ino) != (entry["dev"], entry["ino"]):
                raise ValueError(f"Файл подменён; восстановление остановлено: {entry['name']}")
            targets.append((fd, entry))
        for fd, entry in targets:
            restore(fd, entry)
            if entry["created"]:
                (ROOT / entry["name"]).unlink()
    remove_state()
    print("Защита выключена. Владельцы и права восстановлены, пустые заглушки удалены.")


def status(protected):
    if not STATE.exists() and not STATE.is_symlink():
        print("Защита файлов: ВЫКЛЮЧЕНА")
    else:
        active = True
        for entry in read_state(protected):
            path = ROOT / entry["name"]
            if not path.exists() and not path.is_symlink():
                active = False
                continue
            with opened(path) as fd:
                info = os.fstat(fd)
                active &= ((info.st_dev, info.st_ino) == (entry["dev"], entry["ino"])
                           and info.st_uid == ADMIN_UID and stat.S_IMODE(info.st_mode) == 0
                           and bool(info.st_flags & IMMUTABLE))
        print("Защита файлов:", "ВКЛЮЧЕНА" if active else "НЕПОЛНАЯ; выполните off")
    print("Имена:", ", ".join(protected))
    print("template.tbl: root, 0600, uchg (защищён и при выключенном режиме)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "on", "off", "status"):
        action = sub.add_parser(command)
        if command == "init":
            action.add_argument("names", nargs="+", help="точные имена в каталоге программы, без масок")
        action.add_argument("--password", help="только для автоматических проверок")
    args = parser.parse_args()
    try:
        if sys.platform != "darwin":
            raise ValueError("Эта реализация требует macOS")
        if os.geteuid() != 0:
            raise ValueError("Запустите управляющую команду через sudo; пароль программы вводится отдельно")
        if args.command == "init":
            init(args)
        else:
            with authenticated(args) as protected:
                {"on": enable, "off": disable, "status": status}[args.command](protected)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
