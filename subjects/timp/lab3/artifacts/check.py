"""Содержательная проверка в изолированном каталоге без регистрации Open в ОС."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import platform
import plistlib
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch
import uuid

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from collector import CollectorServer
from common import (b64, canonical, load_signature, protect, signature_path,
                    system_info, unprotect)
from secur import verify, view
from sys_doc import install

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "verification" / "current"
PASSWORD = "test-only-password-2026"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    checks = []

    def checked(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append({"name": name, "passed": True})
        print("OK: " + name)

    def denied(name, action):
        try:
            action()
        except Exception:
            checked(name, True)
        else:
            raise AssertionError("Доступ не запрещён: " + name)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="timp-lab3-") as temp:
        root = Path(temp)
        previous = os.environ.get("TIMP_SYS_HOME")
        os.environ["TIMP_SYS_HOME"] = str(root / "state")
        protected = []
        try:
            with redirect_stdout(io.StringIO()):
                destination = install(root / "Новая папка", "Шибаев", PASSWORD, create=True, bind=False)
            protected.extend([destination / "sys.tat", destination / "public.pem"])
            info = system_info()
            checked("new_directory_and_signed_encrypted_file", view(destination / "sys.tat", "Шибаев", PASSWORD) == info)
            checked("no_plaintext_system_fields_in_sys_tat", info["hostname"].encode() not in (destination / "sys.tat").read_bytes())
            private_key = root / "state/keys/Шибаев.pem"
            checked("encrypted_private_key_outside_installation", b"ENCRYPTED PRIVATE KEY" in private_key.read_bytes()
                    and not list(destination.glob("*private*")))
            with redirect_stdout(io.StringIO()):
                existing = root / "existing"
                existing.mkdir()
                (existing / "user.txt").write_text("keep")
                install(existing, "Existing", PASSWORD, bind=False)
            protected.extend([existing / "sys.tat", existing / "public.pem"])
            checked("existing_directory_preserves_user_files", (existing / "user.txt").read_text() == "keep")
            retry = root / "retry"
            retry.mkdir()
            keep = retry / "user.txt"
            keep.write_text("keep")
            run = subprocess.run

            def fail_viewer(command, *args, **kwargs):
                if "--verify-only" in command:
                    raise subprocess.CalledProcessError(1, command)
                return run(command, *args, **kwargs)

            with redirect_stdout(io.StringIO()), patch("sys_doc.subprocess.run", side_effect=fail_viewer):
                try:
                    install(retry, "Retry", PASSWORD, bind=False)
                except subprocess.CalledProcessError:
                    pass
                else:
                    raise AssertionError("Ожидался сбой контроля установленного просмотрщика")
            checked("failed_install_rolls_back_only_its_files", list(retry.iterdir()) == [keep]
                    and keep.read_text() == "keep" and not signature_path("Retry").exists()
                    and not (root / "state/keys/Retry.pem").exists())
            with redirect_stdout(io.StringIO()):
                install(retry, "Retry", PASSWORD, bind=False)
            protected.extend([retry / "sys.tat", retry / "public.pem"])
            checked("same_directory_and_section_usable_after_failure", view(retry / "sys.tat", "Retry", PASSWORD) == info)
            denied("reinstallation_does_not_overwrite", lambda: install(destination, "Other", PASSWORD, bind=False))
            denied("wrong_section_rejected", lambda: view(destination / "sys.tat", "Wrong", PASSWORD))
            denied("wrong_password_rejected", lambda: view(destination / "sys.tat", "Шибаев", "wrong-password"))
            denied("other_file_path_rejected", lambda: verify(existing / "sys.tat", "Шибаев"))
            file = destination / "sys.tat"
            original = file.read_bytes()
            if platform.system() == "Darwin":
                denied("macos_immutable_blocks_write", lambda: file.write_bytes(b"tampered"))
                denied("macos_immutable_blocks_delete", file.unlink)
                denied("macos_immutable_blocks_rename", lambda: file.rename(destination / "renamed.tat"))
            unprotect(file)
            file.write_bytes(original + b" ")
            denied("changed_document_rejected", lambda: view(file, "Шибаев", PASSWORD))
            file.write_bytes(original)
            protect(file)
            reg = signature_path("Шибаев")
            saved_record = reg.read_bytes()
            obj = load_signature("Шибаев")
            obj["Signature"] = b64(bytes(64))
            reg.write_bytes(plistlib.dumps(obj))
            denied("changed_signature_rejected", lambda: view(file, "Шибаев", PASSWORD))
            reg.write_bytes(saved_record)
            public = destination / "public.pem"
            saved_public = public.read_bytes()
            unprotect(public)
            public.write_bytes(Ed25519PrivateKey.generate().public_key().public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
            denied("substituted_public_key_rejected", lambda: view(file, "Шибаев", PASSWORD))
            public.write_bytes(saved_public)
            protect(public)
            env = dict(os.environ, TIMP_SYS_PASSWORD=PASSWORD)
            command = [sys.executable, str(destination / "secur.py"), str(file)]
            ok = subprocess.run(command + ["--section", "Шибаев"], env=env, text=True, capture_output=True)
            bad = subprocess.run(command + ["--section", "Wrong"], env=env, text=True, capture_output=True)
            checked("installed_viewer_cli_and_fail_closed", ok.returncode == 0 and info["hostname"] in ok.stdout
                    and bad.returncode == 1 and info["hostname"] not in bad.stdout + bad.stderr)
            if platform.system() == "Darwin":
                app = destination / "SystemInfoViewer.app"
                app_info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
                source = subprocess.check_output(["/usr/bin/osadecompile", str(app)], text=True)
                checked("macos_open_application_built", app_info["CFBundleIdentifier"] == "ru.itmo.timp.lab3.viewer"
                        and "on open documentList" in source)
            checked("test_did_not_register_open", not (destination / "open-registration.json").exists())
            denied("native_export_requires_consent", lambda: subprocess.run(
                [sys.executable, str(ROOT / "client.py"), "--output", str(root / "no-consent.json")],
                check=True, capture_output=True))
            checked("no_export_before_consent", not (root / "no-consent.json").exists())
            native = root / "client-info.json"
            subprocess.run([sys.executable, str(ROOT / "client.py"), "--output", str(native), "--consent"],
                           check=True, capture_output=True)
            checked("native_export_contains_required_real_fields", json.loads(native.read_text()) == info)
            admin_token = "a" * 40
            server = CollectorServer(("127.0.0.1", 0), root / "network-share", admin_token)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def request(method, route, payload=None, token=None, extra=None):
                    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
                    headers = {"Content-Type": "application/json"}
                    if token:
                        headers["Authorization"] = "Bearer " + token
                    headers.update(extra or {})
                    body = canonical(payload) if payload is not None else None
                    connection.request(method, route, body, headers)
                    response = connection.getresponse()
                    status, data = response.status, response.read()
                    connection.close()
                    return status, data

                payload = {"client_id": str(uuid.uuid4()), "consent": True, "native": info,
                           "browser": {"user_agent": "HTTP API test", "platform": platform.system(),
                                       "language": "ru", "timezone": "Europe/Moscow"}}
                checked("consent_required_on_server", request("POST", "/api/collect", dict(payload, consent=False))[0] == 400)
                checked("statistics_requires_admin_token", request("GET", "/api/stats")[0] == 401
                        and request("GET", "/api/stats", token="wrong")[0] == 401)
                checked("uuid_path_traversal_rejected", request("POST", "/api/collect", dict(payload, client_id="../../bad"))[0] == 400)
                checked("non_string_client_id_rejected", request("POST", "/api/collect", dict(payload, client_id=123))[0] == 400)
                checked("body_size_limit", request("POST", "/api/collect", {"padding": "x" * 70000})[0] == 413)
                checked("rejected_submissions_not_saved", not list((root / "network-share").iterdir()))
                status, data = request("POST", "/api/collect", payload, extra={"X-Forwarded-For": "198.51.100.20"})
                checked("collection_without_token", status == 201 and json.loads(data)["complete"])
                checked("real_peer_ip_used", status == 201 and json.loads(data)["peer_ip"] == "127.0.0.1")
                status, data = request("GET", "/api/stats", token=admin_token)
                checked("admin_can_read_statistics", status == 200 and json.loads(data)["clients"] == 1)
                checked("raw_records_not_exposed_over_http", request("GET", "/network-share/127.0.0.1")[0] == 404)
                # API-проверка удаляется до браузерного опыта: в статистике будут ровно его клиенты.
                import shutil
                shutil.rmtree(root / "network-share/127.0.0.1")
                if args.browser:
                    browser_env = dict(os.environ, TIMP_TEST_URL=f"http://127.0.0.1:{server.server_port}/",
                        TIMP_TEST_OUTPUT=str(OUTPUT))
                    subprocess.run([os.environ.get("NODE", "node"), str(ROOT / "check_browser.cjs")],
                                   env=browser_env, check=True, timeout=120)
                    stats = server.statistics()
                    checked("four_clients_sent_browser_fields_only", stats["clients"] == 4 and stats["complete_clients"] == 0)
                    checked("repeat_submission_deduplicated", len(list((root / "network-share").glob("*/*/*.json"))) == 5)
                    checked("network_records_grouped_by_real_ip", stats["peer_ips"] == ["127.0.0.1"])
                    (OUTPUT / "network-statistics.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n")
                else:
                    stats = None
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)
            result = {"executed_at": datetime.now(timezone.utc).isoformat(), "platform": platform.platform(),
                      "python": platform.python_version(), "checks": checks, "passed": len(checks),
                      "browser_executed": args.browser, "windows_executed": os.name == "nt",
                      "os_open_registration_executed": False, "reboot_executed": False,
                      "network_statistics": stats,
                      "task_sha256": hashlib.sha256((ROOT.parent / "task" / "task.docx").read_bytes()).hexdigest()}
            result_file = "checks.json" if args.browser else "core-checks.json"
            (OUTPUT / result_file).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        finally:
            for path in protected:
                if path.exists():
                    unprotect(path)
            if previous is None:
                os.environ.pop("TIMP_SYS_HOME", None)
            else:
                os.environ["TIMP_SYS_HOME"] = previous
    print(f"Пройдено {len(checks)} проверок. Результат: {(OUTPUT / result_file).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
