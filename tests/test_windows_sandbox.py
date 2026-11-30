from __future__ import annotations

import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from agentdu.windows_sandbox import run_appcontainer_command


@unittest.skipUnless(os.name == "nt", "Windows AppContainer integration test")
class WindowsSandboxTests(unittest.TestCase):
    def _configured_runtime_directory(self) -> Path | None:
        runtime_value = os.environ.get("AGENTDU_TEST_PYTHON_RUNTIME")
        return Path(runtime_value).resolve() if runtime_value else None

    def test_bundled_python_runtime_is_readable_inside_appcontainer(self) -> None:
        runtime_value = os.environ.get("AGENTDU_TEST_PYTHON_RUNTIME")
        runtime_directory = (
            Path(runtime_value).resolve() if runtime_value else Path(sys.prefix).resolve()
        )
        executable = runtime_directory / "python.exe" if runtime_value else Path(sys.executable).resolve()
        self.assertTrue(executable.is_file(), f"Python executable was not found: {executable}")

        with tempfile.TemporaryDirectory(prefix="agentdu-appcontainer-python-") as temporary:
            workspace = Path(temporary) / "project"
            workspace.mkdir()
            probe = workspace / "runtime_probe.py"
            probe.write_text(
                "import sys\n"
                "print('appcontainer-python-runtime-ready')\n"
                "print('appcontainer-python-executable=' + sys.executable)\n",
                encoding="utf-8",
            )

            command = f'python.exe -B "{probe.name}"'
            result = run_appcontainer_command({"command": command}, workspace, (), runtime_directory)

            if "bundled Python runtime; Python commands may not start" in result.text:
                self.skipTest("The current Python runtime directory does not allow temporary ACL updates")
            self.assertFalse(result.is_error, result.text)
            self.assertIn("appcontainer-python-runtime-ready", result.text)
            executable_line = next(
                line for line in result.text.splitlines() if line.startswith("appcontainer-python-executable=")
            )
            self.assertEqual(
                Path(executable_line.partition("=")[2]).resolve().parent,
                runtime_directory,
            )

    def test_appcontainer_temporary_directory_supports_file_io_and_cleanup(self) -> None:
        runtime_value = os.environ.get("AGENTDU_TEST_PYTHON_RUNTIME")
        runtime_directory = Path(runtime_value).resolve() if runtime_value else Path(sys.prefix).resolve()
        executable = runtime_directory / "python.exe" if runtime_value else Path(sys.executable).resolve()
        self.assertTrue(executable.is_file(), f"Python executable was not found: {executable}")

        with tempfile.TemporaryDirectory(prefix="agentdu-appcontainer-tempdir-") as temporary:
            workspace = Path(temporary) / "project"
            workspace.mkdir()
            private_session_directory = workspace / ".agentdu" / "sessions"
            private_session_directory.mkdir(parents=True)
            private_session = private_session_directory / "private.jsonl"
            private_session.write_text("private-session-data", encoding="utf-8")
            probe = workspace / "tempdir_probe.py"
            probe.write_text(
                "import tempfile\n"
                "import os\n"
                "from pathlib import Path\n"
                "workspace = Path.cwd()\n"
                "temporary_root = Path(os.environ['AGENTDU_APP_CONTAINER_TEMP_ROOT'])\n"
                "assert Path(os.environ['TEMP']) == temporary_root, (repr(os.environ['TEMP']), repr(os.environ['AGENTDU_APP_CONTAINER_TEMP_ROOT']))\n"
                "assert Path(os.environ['TMP']) == temporary_root, (repr(os.environ['TMP']), repr(os.environ['AGENTDU_APP_CONTAINER_TEMP_ROOT']))\n"
                "temporary_path = None\n"
                "with tempfile.TemporaryDirectory(prefix='agentdu-mva-') as directory:\n"
                "    temporary_path = Path(directory)\n"
                "    sample = temporary_path / 'sample.mva'\n"
                "    sample.write_bytes(b'agentdu-tempdir-file-io')\n"
                "    assert sample.read_bytes() == b'agentdu-tempdir-file-io'\n"
                "assert temporary_path is not None and not temporary_path.exists()\n"
                "try:\n"
                "    (workspace / '.agentdu' / 'sessions' / 'private.jsonl').read_text()\n"
                "except PermissionError:\n"
                "    print('appcontainer-private-session-read-denied')\n"
                "else:\n"
                "    raise AssertionError('AppContainer read a private session')\n"
                "print('appcontainer-tempdir-write-read-cleanup-ready')\n",
                encoding="utf-8",
            )

            command = f'"{executable}" -B "{probe.name}"'
            result = run_appcontainer_command({"command": command}, workspace, (), runtime_directory)

            if "bundled Python runtime; Python commands may not start" in result.text:
                self.skipTest("The current Python runtime directory does not allow temporary ACL updates")
            self.assertFalse(result.is_error, result.text)
            self.assertIn("appcontainer-private-session-read-denied", result.text)
            self.assertIn("appcontainer-tempdir-write-read-cleanup-ready", result.text)
            self.assertEqual(private_session.read_text(encoding="utf-8"), "private-session-data")

    def test_command_runs_in_appcontainer_with_project_access_and_private_runtime_data(self) -> None:
        with tempfile.TemporaryDirectory(prefix="agentdu-appcontainer-") as temporary:
            root = Path(temporary)
            workspace = root / "project"
            workspace.mkdir()
            (workspace / ".agentdu" / "sessions").mkdir(parents=True)
            private_session = workspace / ".agentdu" / "sessions" / "private.jsonl"
            private_session.write_text("session-private-data", encoding="utf-8")
            protected_file = root / "outside.txt"
            protected_file.write_text("outside-private-data", encoding="utf-8")

            command = "echo appcontainer-output > result.txt & type result.txt & echo outside-write > ..\\outside.txt"
            result = run_appcontainer_command(
                {"command": command},
                workspace,
                (),
                self._configured_runtime_directory(),
            )

            self.assertFalse(result.is_error, result.text)
            self.assertIn("appcontainer-output", result.text)
            self.assertEqual((workspace / "result.txt").read_text(encoding="utf-8").strip(), "appcontainer-output")
            self.assertEqual(private_session.read_text(encoding="utf-8"), "session-private-data")
            self.assertEqual(protected_file.read_text(encoding="utf-8"), "outside-private-data")
            command_runs = workspace / ".agentdu" / "command-runs"
            self.assertFalse(command_runs.exists() and any(command_runs.iterdir()))

    def test_embedded_python_can_import_modules_from_the_project(self) -> None:
        runtime_value = os.environ.get("AGENTDU_TEST_PYTHON_RUNTIME")
        runtime_directory = Path(runtime_value).resolve() if runtime_value else Path(sys.prefix).resolve()
        executable = runtime_directory / "python.exe" if runtime_value else Path(sys.executable).resolve()

        with tempfile.TemporaryDirectory(prefix="agentdu-appcontainer-import-") as temporary:
            workspace = Path(temporary) / "project"
            workspace.mkdir()
            (workspace / "project_probe.py").write_text(
                "VALUE = 'project-import-ready'\n",
                encoding="utf-8",
            )
            command = f'"{executable}" -c "import project_probe; print(project_probe.VALUE)"'

            result = run_appcontainer_command(
                {"command": command},
                workspace,
                (),
                runtime_directory,
            )

            if "bundled Python runtime; Python commands may not start" in result.text:
                self.skipTest("The current Python runtime directory does not allow temporary ACL updates")
            self.assertFalse(result.is_error, result.text)
            self.assertIn("project-import-ready", result.text)

    def test_nested_process_cannot_reach_loopback_network(self) -> None:
        with tempfile.TemporaryDirectory(prefix="agentdu-appcontainer-network-") as temporary:
            workspace = Path(temporary) / "project"
            workspace.mkdir()
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            probe = workspace / "network_probe.ps1"
            probe.write_text(
                "$client = New-Object System.Net.Sockets.TcpClient\n"
                f"try {{ $client.Connect('127.0.0.1', {port}); Write-Output 'NETWORK_CONNECTED'; exit 9 }} "
                "catch { Write-Output 'NETWORK_BLOCKED'; exit 0 }\n",
                encoding="utf-8",
            )
            try:
                result = run_appcontainer_command(
                    {"command": "powershell.exe -NoProfile -NonInteractive -File network_probe.ps1"},
                    workspace,
                    (),
                    self._configured_runtime_directory(),
                )
                self.assertFalse(result.is_error, result.text)
                self.assertIn("NETWORK_BLOCKED", result.text)
            finally:
                listener.close()


if __name__ == "__main__":
    unittest.main()
