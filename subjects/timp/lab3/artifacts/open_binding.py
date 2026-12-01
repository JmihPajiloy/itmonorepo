"""Обработчик Open: приложение-droplet macOS или ProgID текущего пользователя Windows."""
from __future__ import annotations

import ctypes
import json
from pathlib import Path
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile

UTI = "ru.itmo.timp.lab3.system-info"
APP_ID = "ru.itmo.timp.lab3.viewer"
PROG_ID = "ITMO.TIMP.SystemInfo.1"


def make_mac_app(destination, rollback):
    app = destination / "SystemInfoViewer.app"
    command = shlex.join([sys.executable, str(destination / "secur.py"), "--gui"])
    script = ('on run\ndo shell script ' + json.dumps(command + " " + shlex.quote(str(destination / "sys.tat")), ensure_ascii=False) +
              '\nend run\non open documentList\nrepeat with aFile in documentList\n'
              'do shell script ' + json.dumps(command + " ", ensure_ascii=False) +
              ' & quoted form of (POSIX path of aFile)\nend repeat\nend open\n')
    with tempfile.TemporaryDirectory(prefix="viewer-", dir=destination) as folder:
        compiled = Path(folder) / app.name
        subprocess.run(["/usr/bin/osacompile", "-o", str(compiled), "-"],
                       input=script, text=True, check=True, capture_output=True)
        app.mkdir()
        rollback.callback(shutil.rmtree, app)
        shutil.copytree(compiled, app, dirs_exist_ok=True, symlinks=True)
    path = app / "Contents/Info.plist"
    info = plistlib.loads(path.read_bytes())
    info.update(CFBundleIdentifier=APP_ID, CFBundleName="SystemInfoViewer",
        CFBundleDocumentTypes=[{"CFBundleTypeName": "Защищённая системная информация",
            "CFBundleTypeRole": "Viewer", "LSHandlerRank": "Owner", "LSItemContentTypes": [UTI]}],
        UTExportedTypeDeclarations=[{"UTTypeIdentifier": UTI,
            "UTTypeConformsTo": ["public.data"], "UTTypeDescription": "Защищённая системная информация",
            "UTTypeTagSpecification": {"public.filename-extension": ["tat"]}}])
    path.write_bytes(plistlib.dumps(info))
    return app


def mac_handler(new_handler=None):
    cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    ls = ctypes.CDLL("/System/Library/Frameworks/CoreServices.framework/CoreServices")
    cf.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
    cf.CFStringCreateWithCString.restype = ctypes.c_void_p
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    cf.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
    ls.LSCopyDefaultRoleHandlerForContentType.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    ls.LSCopyDefaultRoleHandlerForContentType.restype = ctypes.c_void_p
    ls.LSSetDefaultRoleHandlerForContentType.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    content_type = cf.CFStringCreateWithCString(None, UTI.encode(), 0x08000100)
    try:
        if new_handler is None:
            value = ls.LSCopyDefaultRoleHandlerForContentType(content_type, 2)
            if not value:
                return ""
            try:
                buffer = ctypes.create_string_buffer(1024)
                if not cf.CFStringGetCString(value, buffer, len(buffer), 0x08000100):
                    raise OSError("Не удалось прочитать обработчик Open")
                return buffer.value.decode()
            finally:
                cf.CFRelease(value)
        handler = cf.CFStringCreateWithCString(None, new_handler.encode(), 0x08000100)
        try:
            status = ls.LSSetDefaultRoleHandlerForContentType(content_type, 2, handler)
            if status:
                raise OSError("LaunchServices: " + str(status))
        finally:
            cf.CFRelease(handler)
    finally:
        cf.CFRelease(content_type)


def register_open(destination):
    if platform.system() == "Darwin":
        previous = mac_handler()
        app = destination / "SystemInfoViewer.app"
        subprocess.run(["/System/Library/Frameworks/CoreServices.framework/Frameworks/"
                        "LaunchServices.framework/Support/lsregister", "-f", str(app)], check=True)
        mac_handler(APP_ID)
        return {"platform": "macOS", "previous": previous, "handler": APP_ID}
    if sys.platform == "win32":
        import winreg
        executable = destination / "secur.exe"
        command = ('"' + str(executable) + '" --gui "%1"') if executable.exists() else (
            subprocess.list2cmdline([sys.executable, str(destination / "secur.py"), "--gui"]) + ' "%1"')
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\" + PROG_ID + "\\shell\\open\\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\.tat\\OpenWithProgids") as key:
            winreg.SetValueEx(key, PROG_ID, 0, winreg.REG_NONE, b"")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Software\\Classes\\.tat") as key:
            try:
                previous = winreg.QueryValueEx(key, "")[0]
            except FileNotFoundError:
                previous = ""
            if not previous:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, PROG_ID)
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
        return {"platform": "Windows", "previous": previous, "handler": PROG_ID}
    raise ValueError("Автоматическая регистрация Open поддерживается на macOS и Windows")
