#!/usr/bin/env python3
"""Логические проверки без sudo; --system — реальная проверка root/обычный пользователь."""

import argparse
from contextlib import contextmanager, ExitStack, redirect_stdout
import io
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import guard


PASSWORD = "test-secret"


class GuardTests(unittest.TestCase):
    """Модель администратора: UID/GID заменены, чтение root — через сохранённые fd.

    chmod, immutable-флаги и отказы обычных файловых операций настоящие.
    Это не проверка изоляции между root и пользователем; для неё нужен --system.
    """

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="timp-guard-unit-")
        self.root = Path(self.directory.name)
        self.stack = ExitStack()
        for name, value in (("ROOT", self.root), ("TABLE", self.root / "template.tbl"),
                            ("STATE", self.root / ".guard-state.json"),
                            ("ADMIN_UID", os.getuid()), ("ADMIN_GID", os.getgid())):
            self.stack.enter_context(patch.object(guard, name, value))
        self.output = self.stack.enter_context(redirect_stdout(io.StringIO()))
        self.handles = {}
        original_secure = guard.secure_file
        original_opened = guard.opened

        def secure(fd, mode):
            info = os.fstat(fd)
            key = (info.st_dev, info.st_ino)
            if key not in self.handles:
                self.handles[key] = os.dup(fd)
            original_secure(fd, mode)

        @contextmanager
        def opened(path, create=False):
            if not create and path.exists() and stat.S_IMODE(path.stat().st_mode) == 0:
                info = path.stat()
                fd = os.dup(self.handles[(info.st_dev, info.st_ino)])
                try:
                    yield fd
                finally:
                    os.close(fd)
            else:
                with original_opened(path, create=create) as fd:
                    yield fd

        self.stack.enter_context(patch.object(guard, "secure_file", side_effect=secure))
        self.stack.enter_context(patch.object(guard, "opened", side_effect=opened))

    def tearDown(self):
        # Only synthetic files in this test's temporary directory are unlocked.
        for path in self.root.iterdir():
            if path.is_file() and not path.is_symlink():
                os.chflags(path, 0)
                path.chmod(0o600)
        for fd in self.handles.values():
            os.close(fd)
        self.stack.close()
        self.directory.cleanup()

    def install(self, *names):
        guard.init(SimpleNamespace(names=list(names), password=PASSWORD))

    def command(self, action, password=PASSWORD):
        with guard.authenticated(SimpleNamespace(password=password)) as protected:
            action(protected)

    def test_hash_and_malformed_records(self):
        first = guard.password_hash(PASSWORD)
        self.assertNotEqual(first, guard.password_hash(PASSWORD))
        self.assertTrue(guard.verify(PASSWORD, first))
        self.assertFalse(guard.verify("wrong", first))
        for value in ("", "sha256:200000:00:00", "pbkdf2-sha256:-1:00:00",
                      first.replace(":200000:", ":999999999999:"), "pbkdf2-sha256:x:zz:00"):
            self.assertFalse(guard.verify(PASSWORD, value))

    def test_invalid_names_leave_no_table(self):
        for names in ([], ["../outside"], ["."], ["template.tbl"], ["GUARD.PY"],
                      [".guard-state.json"], ["*.txt"], ["bad\nline"], ["a", "A"],
                      ["é", "e\u0301"]):
            with self.assertRaises(ValueError):
                self.install(*names)
            self.assertFalse(guard.TABLE.exists())

    def test_table_format_and_permanent_protection(self):
        self.install("protected.txt", "archive.txt")
        lines = guard.TABLE.read_text().splitlines()
        self.assertTrue(guard.verify(PASSWORD, lines[0]))
        self.assertEqual(lines[1:], ["protected.txt", "archive.txt"])
        self.assertNotIn(PASSWORD, guard.TABLE.read_text())
        self.assertEqual(stat.S_IMODE(guard.TABLE.stat().st_mode), 0o600)
        for action in (lambda: guard.TABLE.write_text("replacement"), guard.TABLE.unlink,
                       lambda: guard.TABLE.rename(self.root / "other.tbl")):
            with self.assertRaises(PermissionError):
                action()
        self.command(guard.disable)
        self.assertTrue(guard.TABLE.stat().st_flags & guard.IMMUTABLE)
        with self.assertRaises(FileExistsError):
            self.install("other.txt")

    def test_wrong_password_cannot_change_state_or_list_names(self):
        self.install("secret-name.txt")
        self.output.truncate(0)
        self.output.seek(0)
        for action in (guard.enable, guard.disable, guard.status):
            with self.assertRaisesRegex(ValueError, "Неверный пароль"):
                self.command(action, "wrong")
        self.assertNotIn("secret-name.txt", self.output.getvalue())
        self.assertFalse(guard.STATE.exists())
        self.assertFalse((self.root / "secret-name.txt").exists())

    def test_operations_and_restore(self):
        target = self.root / "protected.txt"
        target.write_text("original")
        target.chmod(0o640)
        before = target.stat()
        self.install(target.name, "reserved.txt")
        self.command(guard.enable)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0)
        self.command(guard.status)
        self.assertIn("ВКЛЮЧЕНА", self.output.getvalue())
        for action in (target.read_text, lambda: target.write_text("changed"), target.unlink,
                       lambda: target.rename(self.root / "renamed.txt"),
                       lambda: shutil.copyfile(target, self.root / "copy.txt"),
                       lambda: shutil.copyfile(guard.TABLE, target),
                       lambda: (self.root / "reserved.txt").write_text("new")):
            with self.assertRaises(PermissionError):
                action()
        with self.assertRaises(FileExistsError):
            (self.root / "reserved.txt").open("x")
        ordinary = self.root / "ordinary.txt"
        ordinary.write_text("allowed")
        ordinary.rename(self.root / "renamed-ordinary.txt").unlink()
        with self.assertRaises(ValueError):
            self.command(guard.enable)
        with self.assertRaises(ValueError):
            self.command(guard.disable, "wrong")
        self.command(guard.disable)
        self.assertEqual(target.read_text(), "original")
        after = target.stat()
        self.assertEqual((after.st_uid, after.st_gid, after.st_mode, after.st_flags),
                         (before.st_uid, before.st_gid, before.st_mode, before.st_flags))
        self.assertFalse((self.root / "reserved.txt").exists())
        self.assertFalse(guard.STATE.exists())
        (self.root / "reserved.txt").write_text("after")
        target.write_text("after")
        target.rename(self.root / "renamed.txt").unlink()
        self.command(guard.disable)

    def test_links_directories_and_fifo_are_rejected_without_changes(self):
        original = self.root / "original.txt"
        original.write_text("keep")
        alias = self.root / "alias.txt"
        self.install("reserved.txt", alias.name)
        creators = [lambda: alias.symlink_to(original), lambda: os.link(original, alias),
                    alias.mkdir, lambda: os.mkfifo(alias)]
        for create in creators:
            create()
            with self.assertRaises((ValueError, OSError)):
                self.command(guard.enable)
            self.assertEqual(original.read_text(), "keep")
            self.assertFalse((self.root / "reserved.txt").exists())
            self.assertFalse(guard.STATE.exists())
            alias.rmdir() if alias.is_dir() else alias.unlink()

    def test_acl_is_rejected(self):
        target = self.root / "with-acl.txt"
        target.write_text("keep")
        subprocess.run(["/bin/chmod", "+a", "everyone allow read", str(target)], check=True)
        self.install(target.name)
        with self.assertRaisesRegex(ValueError, "ACL"):
            self.command(guard.enable)
        self.assertEqual(target.read_text(), "keep")
        self.assertFalse(guard.STATE.exists())

    def test_existing_foreign_flag_is_preserved(self):
        target = self.root / "already-locked.txt"
        target.write_text("keep")
        os.chflags(target, guard.IMMUTABLE)
        self.install("reserved.txt", target.name)
        with self.assertRaisesRegex(ValueError, "флаг блокировки"):
            self.command(guard.enable)
        self.assertTrue(target.stat().st_flags & guard.IMMUTABLE)
        self.assertFalse((self.root / "reserved.txt").exists())

    def test_failed_enable_rolls_back(self):
        target = self.root / "existing.txt"
        target.write_text("keep")
        target.chmod(0o640)
        before = target.stat()
        self.install(target.name, "reserved.txt")
        original_secure = guard.secure_file
        count = 0

        def fail(fd, mode):
            nonlocal count
            count += 1
            if count == 3:
                raise OSError("injected failure")
            original_secure(fd, mode)

        with patch.object(guard, "secure_file", side_effect=fail):
            with self.assertRaisesRegex(OSError, "injected failure"):
                self.command(guard.enable)
        self.assertEqual(target.read_text(), "keep")
        self.assertEqual(target.stat().st_mode, before.st_mode)
        self.assertEqual(target.stat().st_flags, before.st_flags)
        self.assertFalse((self.root / "reserved.txt").exists())
        self.assertFalse(guard.STATE.exists())
        self.assertTrue(guard.TABLE.stat().st_flags & guard.IMMUTABLE)

    def test_interrupted_disable_can_be_repeated(self):
        target = self.root / "existing.txt"
        target.write_text("keep")
        self.install(target.name, "reserved.txt")
        self.command(guard.enable)
        restore = guard.restore
        count = 0

        def fail(fd, entry):
            nonlocal count
            count += 1
            if count == 2:
                raise OSError("interrupted")
            restore(fd, entry)

        with patch.object(guard, "restore", side_effect=fail):
            with self.assertRaisesRegex(OSError, "interrupted"):
                self.command(guard.disable)
        self.assertTrue(guard.STATE.exists())
        self.command(guard.status)
        self.assertIn("НЕПОЛНАЯ", self.output.getvalue())
        self.command(guard.disable)
        self.assertEqual(target.read_text(), "keep")
        self.assertFalse((self.root / "reserved.txt").exists())

    def test_substitution_on_disable_does_not_modify_replacement(self):
        target = self.root / "existing.txt"
        target.write_text("keep")
        self.install(target.name)
        self.command(guard.enable)
        # Simulate administrator substitution; an ordinary user cannot clear this in --system.
        os.chflags(target, 0)
        target.rename(self.root / "saved.txt")
        target.write_text("replacement")
        with self.assertRaisesRegex(ValueError, "подменён"):
            self.command(guard.disable)
        self.assertEqual(target.read_text(), "replacement")
        target.unlink()
        (self.root / "saved.txt").rename(target)
        self.command(guard.disable)
        self.assertEqual(target.read_text(), "keep")

    def test_invocation_without_sudo_is_rejected(self):
        if os.geteuid() == 0:
            self.skipTest("requires ordinary user")
        result = subprocess.run([sys.executable, str(Path(guard.__file__)), "status"],
                                capture_output=True, text=True, cwd="/")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sudo", result.stderr)


def system_check():
    if os.geteuid() != 0 or not os.environ.get("SUDO_UID"):
        raise SystemExit("Системная проверка: sudo make -C subjects/timp/lab1 check-system")
    uid, gid = int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"])
    if uid == 0:
        raise SystemExit("Для проверки отказов нужен обычный пользователь, вызвавший sudo")
    with tempfile.TemporaryDirectory(prefix="timp-guard-system-", dir="/private/tmp") as directory:
        root = Path(directory)
        os.chown(root, uid, gid)
        root.chmod(0o700)
        script = root / "guard.py"
        shutil.copyfile(guard.__file__, script)
        target, source, table = root / "protected.txt", root / "ordinary.txt", root / "template.tbl"

        def user(code, *paths, denied=False):
            result = subprocess.run([sys.executable, "-c", code, *map(str, paths)],
                                    user=uid, group=gid, extra_groups=[], capture_output=True, text=True)
            if denied:
                assert result.returncode != 0 and ("PermissionError" in result.stderr
                       or "FileExistsError" in result.stderr), (code, result.stdout, result.stderr)
            else:
                assert result.returncode == 0, (code, result.stdout, result.stderr)
            return result

        def admin(command, password=PASSWORD, denied=False):
            result = subprocess.run([sys.executable, str(script), command, "--password", password],
                                    cwd="/", capture_output=True, text=True)
            assert (result.returncode != 0) == denied, (command, result.stdout, result.stderr)
            return result

        write = 'from pathlib import Path; import sys; Path(sys.argv[1]).write_text("data")'
        read = 'from pathlib import Path; import sys; print(Path(sys.argv[1]).read_text())'
        copy = 'import shutil, sys; shutil.copyfile(sys.argv[1], sys.argv[2])'
        rename = 'import os, sys; os.rename(sys.argv[1], sys.argv[2])'
        remove = 'import os, sys; os.unlink(sys.argv[1])'
        unflag = 'import os, sys; os.chflags(sys.argv[1], 0)'
        chmod = 'import os, sys; os.chmod(sys.argv[1], 0o600)'
        user(write, target)
        user(write, source)
        user(copy, target, root / "before-copy.txt")
        user(rename, target, root / "before-rename.txt")
        user(rename, root / "before-rename.txt", target)
        user(remove, target)
        user(write, target)
        before = target.stat()
        result = subprocess.run([sys.executable, str(script), "init", target.name, "reserved.txt",
                                 "--password", PASSWORD], cwd="/", capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        try:
            assert table.stat().st_uid == 0
            lines = table.read_text().splitlines()
            assert guard.verify(PASSWORD, lines[0]) and lines[1:] == [target.name, "reserved.txt"]
            for code, paths in ((read, [table]), (write, [table]), (remove, [table]),
                                (rename, [table, root / "other.tbl"]), (unflag, [table]), (chmod, [table])):
                user(code, *paths, denied=True)
            for command in ("on", "off", "status"):
                assert "Неверный пароль" in admin(command, "wrong", denied=True).stderr
            admin("on")
            assert "ВКЛЮЧЕНА" in admin("status").stdout
            assert target.stat().st_uid == 0 and stat.S_IMODE(target.stat().st_mode) == 0
            for code, paths in ((read, [table]), (write, [table]), (remove, [table]),
                                (rename, [table, root / "other.tbl"]),
                                (read, [target]), (write, [target]), (remove, [target]),
                                (rename, [target, root / "renamed.txt"]),
                                (rename, [source, target]), (copy, [source, target]),
                                (copy, [target, root / "copy.txt"]),
                                (write, [root / "reserved.txt"]),
                                (copy, [source, root / "reserved.txt"]),
                                (rename, [source, root / "reserved.txt"]),
                                (unflag, [target]), (chmod, [target]),
                                (read, [root / ".guard-state.json"])):
                user(code, *paths, denied=True)
            assert target.read_text() == "data"
            user(copy, source, root / "allowed.txt")
            user(rename, root / "allowed.txt", root / "allowed-rename.txt")
            user(remove, root / "allowed-rename.txt")
            admin("off", "wrong", denied=True)
            assert "ВКЛЮЧЕНА" in admin("status").stdout
            admin("off")
            assert "ВЫКЛЮЧЕНА" in admin("status").stdout
            after = target.stat()
            assert (after.st_uid, after.st_gid, after.st_mode, after.st_flags) == (
                before.st_uid, before.st_gid, before.st_mode, before.st_flags)
            assert target.read_text() == "data" and not (root / "reserved.txt").exists()
            user(write, root / "reserved.txt")
            user(copy, source, target)
            user(copy, target, root / "after-copy.txt")
            user(rename, target, root / "after-rename.txt")
            user(remove, root / "after-rename.txt")
            for code in (read, write, remove, unflag):
                user(code, table, denied=True)
        finally:
            admin("off")
            os.chflags(table, 0)
    print("Системная проверка пройдена: реальные отказы обычному пользователю, root-владение и восстановление.")


if __name__ == "__main__":
    if sys.platform != "darwin":
        raise SystemExit("Проверка файловой части требует macOS")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", action="store_true")
    args = parser.parse_args()
    if args.system:
        system_check()
    else:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GuardTests))
        if not result.wasSuccessful():
            raise SystemExit(1)
        print("Проверки логики пройдены. Изоляция root/пользователь здесь НЕ проверена; используйте check-system.")
