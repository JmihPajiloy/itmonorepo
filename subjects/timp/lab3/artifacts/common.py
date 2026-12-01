"""Сбор сведений, файловые операции и хранилище подписи учебного стенда."""
from __future__ import annotations

import base64
from contextlib import contextmanager
import ctypes
import getpass
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import socket
import subprocess


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def b64(value):
    return base64.b64encode(value).decode("ascii")


def unb64(value):
    return base64.b64decode(value, validate=True)


def private_dir(path):
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)


def write_private(path, data):
    # Создание без перезаписи уже существующих пользовательских файлов.
    fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
    except BaseException:
        path.unlink()
        raise


def state_root():
    if os.environ.get("TIMP_SYS_HOME"):
        return Path(os.environ["TIMP_SYS_HOME"]).expanduser().resolve()
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "ITMO-TIMP-Lab3"
    if platform.system() == "Darwin":
        return Path.home() / "Library/Application Support/itmo-timp-lab3"
    return Path.home() / ".local/share/itmo-timp-lab3"


def valid_section(section):
    if not re.fullmatch(r"[\w-]{1,64}", section, re.UNICODE):
        raise ValueError("Раздел должен содержать 1–64 буквы, цифры, _ или -.")
    return section


def signature_path(section):
    return state_root() / "signatures" / (valid_section(section) + ".plist")


@contextmanager
def reserve_section(section):
    lock = state_root() / "locks" / (valid_section(section) + ".lock")
    private_dir(lock.parent)
    try:
        write_private(lock, b"")
    except FileExistsError as exc:
        raise ValueError("Установка с этим разделом уже выполняется") from exc
    try:
        if signature_exists(section):
            raise ValueError("Раздел уже занят. Выберите другое имя")
        yield
    finally:
        lock.unlink()


def save_signature(section, record):
    valid_section(section)
    if os.name == "nt" and not os.environ.get("TIMP_SYS_HOME"):
        import winreg
        if signature_exists(section):
            raise FileExistsError("Раздел подписи уже существует")
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Software\\" + section)
        try:
            with key:
                for name, value in record.items():
                    winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        except BaseException:
            remove_signature(section)
            raise
    else:
        path = signature_path(section)
        private_dir(path.parent)
        write_private(path, plistlib.dumps(record))


def remove_signature(section):
    valid_section(section)
    if os.name == "nt" and not os.environ.get("TIMP_SYS_HOME"):
        import winreg
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, "Software\\" + section)
    else:
        signature_path(section).unlink()


def load_signature(section):
    valid_section(section)
    if os.name == "nt" and not os.environ.get("TIMP_SYS_HOME"):
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\" + section) as key:
            return {name: winreg.QueryValueEx(key, name)[0]
                    for name in ("Signature", "PublicKey", "ProtectedPath")}
    return plistlib.loads(signature_path(section).read_bytes())


def signature_exists(section):
    valid_section(section)
    if os.name != "nt" or os.environ.get("TIMP_SYS_HOME"):
        path = signature_path(section)
        return path.exists() or path.is_symlink()
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Software\\" + section):
            return True
    except FileNotFoundError:
        return False


def run_text(args):
    return subprocess.check_output(args, text=True, timeout=10).strip()


def system_info():
    cpu = platform.processor() or platform.machine()
    memory = None
    if platform.system() == "Darwin":
        cpu = run_text(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"])
        memory = int(run_text(["/usr/sbin/sysctl", "-n", "hw.memsize"]))
    elif os.name == "nt":
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in
                ("total", "available", "page_total", "page_available",
                 "virtual_total", "virtual_available", "extended")]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("GlobalMemoryStatusEx завершилась с ошибкой")
        memory = status.total
        cpu = os.environ.get("PROCESSOR_IDENTIFIER", cpu)
    else:
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.exists():
            for line in cpuinfo.read_text().splitlines():
                if line.startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
    return {"username": getpass.getuser(), "hostname": socket.gethostname(),
            "cpu": cpu, "logical_cpus": os.cpu_count(), "memory_bytes": memory,
            "os": platform.system(), "os_version": platform.platform(),
            "architecture": platform.machine()}


def protect(path):
    path.chmod(0o400)
    if platform.system() == "Darwin":
        import stat
        os.chflags(path, stat.UF_IMMUTABLE)


def unprotect(path):
    if platform.system() == "Darwin":
        os.chflags(path, 0)
    path.chmod(0o600)
