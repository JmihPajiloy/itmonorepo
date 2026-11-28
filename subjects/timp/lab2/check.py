#!/usr/bin/env python3
"""Trial regression checks in disposable installation directories."""

from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import plistlib
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import trial


ROOT = Path(__file__).resolve().parent
PROMPT = "Введите ФИО: "


class TrialChecks(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="timp-trial-")
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        self.env = {**os.environ, "TIMP_TRIAL_HOME": directory.name}
        self.installed = self.base / "bin" / "itmo-timp-trial"
        self.registry = self.base / "Library" / "Preferences" / "ru.itmo.timp.trial.plist"
        self.names = self.base / "Library" / "Application Support" / "itmo-timp-trial" / "names.txt"
        installation = self.call(ROOT / "install.py")
        self.assertIn("Первая установка", installation)
        self.assertIn("Осталось запусков: 5 из 5", installation)
        self.assertTrue(self.installed.exists() and self.registry.exists())

    def call(self, script, *arguments, expected=0, input=None):
        result = subprocess.run(
            [sys.executable, str(script), *arguments], env=self.env, input=input,
            text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, expected, (arguments, result.stdout, result.stderr))
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def state(self):
        with self.registry.open("rb") as file:
            return plistlib.load(file)

    def save_state(self, state):
        with self.registry.open("wb") as file:
            plistlib.dump(state, file)

    def time_left(self, seconds):
        # Only the disposable test registration is changed; production stays at 90 s.
        state = self.state()
        now = time.time()
        state["first_installed"] = now - trial.MAX_SECONDS + seconds
        state["last_seen"] = now
        self.save_state(state)

    def interactive(self):
        process = subprocess.Popen(
            [sys.executable, "-u", str(self.installed)], env=self.env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

        def cleanup():
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            for stream in (process.stdin, process.stdout, process.stderr):
                stream.close()

        self.addCleanup(cleanup)
        ready, _, _ = select.select([process.stdout], [], [], 5)
        self.assertTrue(ready, "Программа не показала запрос ФИО")
        self.assertEqual(process.stdout.read(len(PROMPT)), PROMPT)
        return process

    def run_with_delayed_input(self, finish_time):
        state = self.state()
        clock = [state["first_installed"] + 1]

        def read_name(_deadline):
            clock[0] = finish_time
            return "Шибаев Иван Дмитриевич"

        output = io.StringIO()
        with patch.dict(os.environ, {"TIMP_TRIAL_HOME": str(self.base)}), \
                patch.object(trial, "read_name", side_effect=read_name), \
                patch.object(trial.time, "time", side_effect=lambda: clock[0]), \
                redirect_stdout(output):
            result = trial.run()
        return result, output.getvalue()

    def test_names_and_start_limit_survive_reinstall(self):
        for index in range(5):
            output = self.call(self.installed, "--name", "  Шибаев  Иван Дмитриевич  ")
            self.assertIn("ФИО записано" if index == 0 else "ФИО уже есть", output)
            self.assertIn(f"Осталось запусков: {4 - index} из 5", output)
        self.assertEqual(self.names.read_text(encoding="utf-8").splitlines(), ["Шибаев Иван Дмитриевич"])
        self.assertIn("Пробный период окончен", self.call(self.installed, "--name", "Анна Иванова", expected=2))
        self.call(ROOT / "uninstall.py")
        self.assertFalse(self.installed.exists())
        self.assertFalse(self.state()["installed"])
        self.assertTrue(self.names.exists())
        self.assertIn("Программа удалена", subprocess.run(
            [sys.executable, str(ROOT / "trial.py"), "--name", "Анна Иванова"],
            env=self.env, text=True, capture_output=True, timeout=10,
        ).stderr)
        reinstallation = self.call(ROOT / "install.py")
        self.assertIn("предыдущая установка", reinstallation)
        self.assertIn("Осталось запусков: 0 из 5", reinstallation)
        self.call(self.installed, "--name", "Анна Иванова", expected=2)
        self.assertEqual(self.state()["starts"], 5)
        self.assertEqual(len(self.names.read_text(encoding="utf-8").splitlines()), 1)

    def test_invalid_input_and_eof_consume_starts(self):
        for index, value in enumerate(("", "Однослово", "Иван " * 40, "Иван\nИванов"), 1):
            output = self.call(self.installed, "--name", value, expected=1)
            self.assertIn(f"Осталось запусков: {5 - index} из 5", output)
            self.assertEqual(self.state()["starts"], index)
        output = self.call(self.installed, expected=1, input="")
        self.assertIn("Осталось запусков: 0 из 5", output)
        self.assertEqual(self.state()["starts"], 5)
        self.call(self.installed, "--name", "Шибаев Иван Дмитриевич", expected=2)
        self.assertFalse(self.names.exists())

    def test_interrupt_consumes_start(self):
        process = self.interactive()
        self.assertEqual(self.state()["starts"], 1)
        process.send_signal(signal.SIGINT)
        process.wait(timeout=5)
        self.assertEqual(process.returncode, 130)
        self.assertIn("Осталось запусков: 4 из 5", process.stdout.read())
        self.assertIn("Ввод отменён", process.stderr.read())
        self.assertEqual(self.state()["starts"], 1)
        self.assertFalse(self.names.exists())

    def test_deadline_ends_pending_input_and_survives_reinstall(self):
        self.time_left(3)
        first_installed = self.state()["first_installed"]
        process = self.interactive()
        # A partial line must not keep input() alive past the deadline.
        process.stdin.write("Незавершённое ФИО")
        process.stdin.flush()
        process.wait(timeout=6)
        output = process.stdout.read()
        self.assertEqual(process.returncode, 2, process.stderr.read())
        self.assertIn("Время пробного периода истекло", output)
        self.assertIn("времени: 0 с", output)
        self.assertGreaterEqual(self.state()["last_seen"], first_installed + trial.MAX_SECONDS)
        self.assertEqual(self.state()["starts"], 1)
        self.assertFalse(self.names.exists())
        self.call(ROOT / "uninstall.py")
        self.call(ROOT / "install.py")
        self.assertEqual(self.state()["first_installed"], first_installed)
        self.call(self.installed, "--name", "Шибаев Иван Дмитриевич", expected=2)
        self.assertEqual(self.state()["starts"], 1)

    def test_expired_trial_does_not_offer_input(self):
        self.time_left(-1)
        output = self.call(self.installed, expected=2, input="Шибаев Иван Дмитриевич\n")
        self.assertNotIn(PROMPT, output)
        self.assertIn("времени: 0 с", output)
        self.assertEqual(self.state()["starts"], 0)
        self.assertFalse(self.names.exists())

    def test_deadline_is_rechecked_before_saving(self):
        result, output = self.run_with_delayed_input(self.state()["first_installed"] + 91)
        self.assertEqual(result, 2)
        self.assertIn("времени: 0 с", output)
        self.assertEqual(self.state()["starts"], 1)
        self.assertFalse(self.names.exists())

    def test_remaining_time_is_current_and_last_fraction_is_allowed(self):
        first_installed = self.state()["first_installed"]
        result, output = self.run_with_delayed_input(first_installed + 89.75)
        self.assertEqual(result, 0)
        self.assertIn("времени: 1 с", output)
        self.assertEqual(self.state()["last_seen"], first_installed + 89.75)
        self.assertEqual(self.names.read_text(encoding="utf-8"), "Шибаев Иван Дмитриевич\n")
        self.assertEqual(trial.limits(self.state(), first_installed + 90)[1], 0)

    def test_clock_rollback_during_input_prevents_saving(self):
        result, output = self.run_with_delayed_input(self.state()["first_installed"] - 2)
        self.assertEqual(result, 2)
        self.assertIn("Обнаружен перевод системных часов назад", output)
        self.assertEqual(self.state()["starts"], 1)
        self.assertFalse(self.names.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
