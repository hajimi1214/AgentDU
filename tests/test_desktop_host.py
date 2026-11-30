from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))


class RuntimeHostProcess:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.data_dir = root / "runtime-data"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (root / "appdata").mkdir(parents=True, exist_ok=True)
        local_app_data = root / "local-appdata"
        local_app_data.mkdir(parents=True, exist_ok=True)
        self.config_path = root / "missing-config.toml"
        self.messages: queue.Queue[dict[str, Any] | None] = queue.Queue()
        self.backlog: list[dict[str, Any]] = []
        self.stderr_output = bytearray()
        python_executable = os.environ.get("AGENTDU_TEST_PYTHON")
        runtime_directory = os.environ.get("AGENTDU_TEST_PYTHON_RUNTIME")
        if not python_executable and runtime_directory:
            bundled_python = Path(runtime_directory) / (
                "python.exe" if os.name == "nt" else "python"
            )
            if bundled_python.is_file():
                python_executable = str(bundled_python)
        environment = {
            "PATH": os.environ.get("PATH", ""),
            "APPDATA": str(root / "appdata"),
            "LOCALAPPDATA": str(root / "local-appdata"),
            "USERPROFILE": str(root),
            "HOMEDRIVE": os.environ.get("HOMEDRIVE", "C:"),
            "HOMEPATH": os.environ.get("HOMEPATH", "\\Users\\AgentDU-Test"),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "WINDIR": os.environ.get("WINDIR", r"C:\Windows"),
            "PATHEXT": os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD"),
            "COMSPEC": os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe"),
            "TEMP": os.environ.get("TEMP", str(root)),
            "TMP": os.environ.get("TMP", str(root)),
            "PYTHONPATH": str(REPOSITORY_ROOT / "src"),
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "AGENTDU_CONFIG": str(self.config_path),
        }
        self.process = subprocess.Popen(
            [
                python_executable or sys.executable,
                "-X",
                "utf8",
                "-m",
                "agentdu.desktop_host",
                "--data-dir",
                str(self.data_dir),
            ],
            cwd=REPOSITORY_ROOT,
            env=environment,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        self.reader = threading.Thread(target=self._read_stdout, daemon=True)
        self.reader.start()
        self.stderr_reader = threading.Thread(target=self._drain_stderr, daemon=True)
        self.stderr_reader.start()
        self._request_id = 0
        self.send("host.initialize", {})
        response = self.wait_for(
            lambda item: item.get("type") == "response" and item.get("requestId") == "1"
        )
        self.initial_response = response
        if "error" in response:
            raise AssertionError(f"Host initialization failed: {response}")

    def _read_stdout(self) -> None:
        assert self.process.stdout is not None
        while line := self.process.stdout.readline():
            try:
                message = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self.messages.put({"type": "invalid-json", "line": line})
            else:
                self.messages.put(message)
        self.messages.put(None)

    def _drain_stderr(self) -> None:
        assert self.process.stderr is not None
        while chunk := self.process.stderr.read(4096):
            self.stderr_output.extend(chunk)

    def send(
        self,
        method: str,
        params: dict[str, Any],
        *,
        version: int = 1,
        request_id: str | None = None,
    ) -> str:
        self._request_id += 1
        identifier = request_id or str(self._request_id)
        message = {
            "type": "request",
            "protocolVersion": version,
            "requestId": identifier,
            "method": method,
            "params": params,
        }
        assert self.process.stdin is not None
        self.process.stdin.write(
            json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            + b"\n"
        )
        self.process.stdin.flush()
        return identifier

    def send_raw(self, line: bytes) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(line)
        self.process.stdin.flush()

    def wait_for(self, predicate: Any, timeout: float = 5.0) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        for index, message in enumerate(self.backlog):
            if predicate(message):
                return self.backlog.pop(index)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError(f"Timed out waiting for Host message. Backlog: {self.backlog[-5:]}")
            try:
                message = self.messages.get(timeout=remaining)
            except queue.Empty as error:
                raise TimeoutError("Timed out waiting for Host message.") from error
            if message is None:
                raise EOFError(f"Runtime Host exited with code {self.process.poll()}.")
            if predicate(message):
                return message
            self.backlog.append(message)

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        identifier = self.send(method, params or {})
        return self.wait_for(
            lambda item: item.get("type") == "response" and item.get("requestId") == identifier
        )

    def wait_event(self, event: str, timeout: float = 5.0) -> dict[str, Any]:
        return self.wait_for(lambda item: item.get("type") == "event" and item.get("event") == event, timeout)

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None:
                stream.close()


class DesktopHostTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory(prefix="agentdu-host-test-")
        self.root = Path(self.temporary_directory.name)
        self.host = RuntimeHostProcess(self.root)

    def tearDown(self) -> None:
        self.host.close()
        self.temporary_directory.cleanup()

    def test_initialize_and_health_report_provider_and_protocol_state(self) -> None:
        initial = self.host.initial_response
        self.assertEqual(initial["result"]["protocolVersion"], 1)
        self.assertEqual(initial["result"]["runtimeVersion"], "0.6.0")
        self.assertFalse(initial["result"]["providerConfigured"])
        self.assertEqual(initial["result"]["providerProfiles"], [])

        health = self.host.request("host.health")
        self.assertEqual(health["result"]["activeTasks"], 0)

    def test_model_task_reports_missing_provider_configuration(self) -> None:
        workspace = self.root / "provider workspace"
        workspace.mkdir()
        self.host.request("workspace.open", {"path": str(workspace)})

        response = self.host.request("turn.start", {"prompt": "Check the missing provider configuration."})

        self.assertEqual(response["error"]["code"], "PROVIDER_NOT_CONFIGURED")

    def test_git_diff_includes_untracked_files_and_keeps_staged_view_separate(self) -> None:
        workspace = self.root / "diff workspace"
        workspace.mkdir()
        subprocess.run(["git", "init", str(workspace)], check=True, capture_output=True, timeout=10)
        subprocess.run(
            ["git", "-C", str(workspace), "config", "user.name", "AgentDU Test"],
            check=True,
            capture_output=True,
            timeout=10,
        )
        subprocess.run(
            ["git", "-C", str(workspace), "config", "user.email", "agentdu-test@example.invalid"],
            check=True,
            capture_output=True,
            timeout=10,
        )
        tracked_file = workspace / "tracked.py"
        tracked_file.write_text("value = 'base'\n", encoding="utf-8")
        (workspace / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(workspace), "add", "tracked.py", ".gitignore"],
            check=True,
            capture_output=True,
            timeout=10,
        )
        subprocess.run(
            ["git", "-C", str(workspace), "commit", "-m", "baseline"],
            check=True,
            capture_output=True,
            timeout=10,
        )

        tracked_file.write_text("value = 'working tree'\n", encoding="utf-8")
        untracked_file = workspace / "new_module.py"
        untracked_file.write_text("def calculate():\n    return 42\n", encoding="utf-8")
        staged_file = workspace / "staged_module.py"
        staged_file.write_text("value = 'staged'\n", encoding="utf-8")
        subprocess.run(
            ["git", "-C", str(workspace), "add", "staged_module.py"],
            check=True,
            capture_output=True,
            timeout=10,
        )
        (workspace / "ignored.py").write_text("secret = True\n", encoding="utf-8")
        agentdu_lock = workspace / ".agentdu" / "sessions" / ".locks" / "held.lock"
        agentdu_lock.parent.mkdir(parents=True)
        agentdu_lock.write_text("runtime lock", encoding="utf-8")

        self.host.request("workspace.open", {"path": str(workspace)})
        unstaged = self.host.request("git.diff", {})["result"]["diff"]
        staged = self.host.request("git.diff", {"staged": True})["result"]["diff"]
        one_untracked_file = self.host.request("git.diff", {"path": "new_module.py"})["result"]["diff"]

        self.assertIn("tracked.py", unstaged)
        self.assertIn("new_module.py", unstaged)
        self.assertIn("return 42", unstaged)
        self.assertNotIn("staged_module.py", unstaged)
        self.assertNotIn("ignored.py", unstaged)
        self.assertNotIn(".agentdu", unstaged)
        self.assertIn("staged_module.py", staged)
        self.assertNotIn("new_module.py", staged)
        self.assertIn("new_module.py", one_untracked_file)
        self.assertNotIn("tracked.py", one_untracked_file)

    def test_desktop_host_installs_coordinator_and_persists_worker_events(self) -> None:
        state = {
            "main_requests": 0,
            "worker_requests": 0,
            "worker_started": threading.Event(),
            "worker_release": threading.Event(),
        }

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if str(body["model"]).startswith("worker-model"):
                    state["worker_requests"] += 1
                    state["worker_started"].set()
                    state["worker_release"].wait(timeout=10)
                    message = {"role": "assistant", "content": "Independent analysis completed."}
                    finish = "stop"
                else:
                    state["main_requests"] += 1
                    if state["main_requests"] in {1, 3}:
                        message = {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "consult-1",
                                    "type": "function",
                                    "function": {
                                        "name": "consult_model",
                                        "arguments": json.dumps(
                                            {
                                                "profile": "worker",
                                                "question": "Review the supplied approach.",
                                                "context": "The implementation uses one shared state store.",
                                            }
                                        ),
                                    },
                                }
                            ],
                        }
                        finish = "tool_calls"
                    else:
                        message = {"role": "assistant", "content": "I completed the main task."}
                        finish = "stop"
                response = json.dumps(
                    {"choices": [{"message": message, "finish_reason": finish}]}
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

            def log_message(self, format: str, *args: object) -> None:
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}/v1"
            self.host.config_path.write_text(
                'default_profile = "main"\n\n'
                '[profiles.main]\n'
                'model = "main-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n\n'
                '[profiles.worker]\n'
                'model = "worker-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n',
                encoding="utf-8",
            )
            workspace = self.root / "collaboration-workspace"
            workspace.mkdir()
            self.host.request("workspace.open", {"path": str(workspace)})

            request_id = self.host.send("turn.start", {"prompt": "Consult another model."})
            try:
                started = self.host.wait_for(
                    lambda item: item.get("type") == "response" and item.get("requestId") == request_id,
                    timeout=10,
                )
            except TimeoutError as error:
                raise AssertionError(
                    f"Host did not answer turn.start. stderr={self.host.stderr_output.decode(errors='replace')}"
                ) from error
            self.assertNotIn("error", started)
            session_id = started["result"]["sessionId"]
            permission = self.host.wait_event("permission.requested", timeout=10)
            self.assertEqual(permission["payload"]["toolName"], "consult_model")
            self.host.request(
                "permission.respond",
                {"approvalId": permission["payload"]["approvalId"], "decision": "allow"},
            )

            self.assertTrue(state["worker_started"].wait(timeout=5))
            parent_completed = self.host.wait_event("task.completed", timeout=5)
            self.assertEqual(parent_completed["payload"]["sessionId"], session_id)
            tasks_while_worker_waits = self.host.request(
                "agentTasks.list",
                {"sessionId": session_id},
            )["result"]["tasks"]
            self.assertEqual(tasks_while_worker_waits[0]["status"], "running")
            state["worker_release"].set()

            progress = self.host.wait_event("agent.task.completed", timeout=10)
            self.assertEqual(progress["payload"]["parentSessionId"], session_id)
            self.assertEqual(progress["payload"]["profile"], "worker")
            tasks = self.host.request("agentTasks.list", {"sessionId": session_id})["result"]["tasks"]
            self.assertEqual(len(tasks), 1)
            self.assertEqual(tasks[0]["status"], "completed")
            self.assertNotIn("prompt", tasks[0])
            self.assertEqual(tasks[0]["parent_task_id"], started["result"]["taskId"])
            self.assertNotEqual(tasks[0]["worker_session_id"], session_id)
            self.assertEqual(state["main_requests"], 2)
            self.assertEqual(state["worker_requests"], 1)
            task_id = tasks[0]["task_id"]
            self.host.config_path.write_text(
                'default_profile = "main"\n\n'
                '[profiles.main]\n'
                'model = "main-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n\n'
                '[profiles.worker]\n'
                'model = "worker-model-v2"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n',
                encoding="utf-8",
            )

            state["worker_started"].clear()
            state["worker_release"].clear()
            second_request_id = self.host.send(
                "turn.start",
                {"prompt": "Start another independent consultation.", "sessionId": session_id},
            )
            second_started = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == second_request_id,
                timeout=10,
            )
            self.assertNotIn("error", second_started)
            second_permission = self.host.wait_event("permission.requested", timeout=10)
            self.host.request(
                "permission.respond",
                {"approvalId": second_permission["payload"]["approvalId"], "decision": "allow"},
            )
            self.assertTrue(state["worker_started"].wait(timeout=5))
            self.host.wait_event("task.completed", timeout=5)
            second_tasks = self.host.request(
                "agentTasks.list",
                {"sessionId": session_id},
            )["result"]["tasks"]
            running_task = next(task for task in second_tasks if task["task_id"] != task_id)
            self.assertEqual(running_task["status"], "running")
            self.assertEqual(running_task["model_identity"]["model"], "worker-model-v2")

            self.host.config_path.write_text(
                'default_profile = "main"\n\n'
                '[profiles.main]\n'
                'model = "main-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n\n'
                '[profiles.worker]\n'
                'model = "worker-model-v3"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n',
                encoding="utf-8",
            )
            blocked_turn = self.host.request(
                "turn.start",
                {"prompt": "Do not change models while a worker is active.", "sessionId": session_id},
            )
            self.assertEqual(blocked_turn["error"]["code"], "COLLABORATION_PROFILE_BUSY")

            cancel_request_id = self.host.send(
                "agentTasks.cancel",
                {"sessionId": session_id, "taskId": running_task["task_id"]},
            )
            cancelled = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == cancel_request_id,
                timeout=15,
            )
            self.assertEqual(cancelled["result"]["status"], "cancelled")
            self.host.wait_event("agent.task.cancelled", timeout=5)
            state["worker_release"].set()
            second_record = self.host.request(
                "agentTasks.read",
                {"sessionId": session_id, "taskId": running_task["task_id"]},
            )["result"]["task"]
            self.assertEqual(second_record["status"], "cancelled")

            self.host.request("host.shutdown", {})
            assert self.host.process.stdin is not None
            self.host.process.stdin.close()
            self.assertEqual(self.host.process.wait(timeout=5), 0)
            self.host.close()
            self.host = RuntimeHostProcess(self.root)
            self.host.request("workspace.open", {"path": str(workspace)})
            recovered = self.host.request("agentTasks.read", {"sessionId": session_id, "taskId": task_id})
            recovered_cancelled = self.host.request(
                "agentTasks.read",
                {"sessionId": session_id, "taskId": running_task["task_id"]},
            )
            self.assertEqual(recovered["result"]["task"]["status"], "completed")
            self.assertEqual(recovered_cancelled["result"]["task"]["status"], "cancelled")
        finally:
            state["worker_release"].set()
            if self.host.process.poll() is None:
                try:
                    self.host.request("host.shutdown", {})
                except (EOFError, TimeoutError):
                    pass
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=2)

    def test_desktop_host_runs_implementation_worker_and_integrates_verified_result(self) -> None:
        git_executable = REPOSITORY_ROOT / ".tools" / "mingit" / "cmd" / "git.exe"
        if not git_executable.is_file():
            self.skipTest("Bundled Git is unavailable")

        state: dict[str, Any] = {
            "main_requests": 0,
            "worker_requests": 0,
            "task_id": None,
            "main_saw_worker_diff": False,
        }

        def tool_call(call_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
            return {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                model = request["model"]
                if model == "worker-model":
                    state["worker_requests"] += 1
                    if state["worker_requests"] == 1:
                        message = {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                tool_call(
                                    "worker-write-result",
                                    "write_file",
                                    {
                                        "path": "worker-result.txt",
                                        "content": "written by the worker\n",
                                    },
                                )
                            ],
                        }
                        finish = "tool_calls"
                    else:
                        message = {
                            "role": "assistant",
                            "content": "Created worker-result.txt with the requested content.",
                        }
                        finish = "stop"
                else:
                    state["main_requests"] += 1
                    request_number = state["main_requests"]
                    if request_number == 1:
                        message = {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                tool_call(
                                    "delegate-implementation",
                                    "delegate_agent_task",
                                    {
                                        "profile": "worker",
                                        "task": "Create worker-result.txt containing the exact requested line.",
                                        "acceptance_criteria": "The file contains the exact requested line.",
                                    },
                                )
                            ],
                        }
                        finish = "tool_calls"
                    elif request_number == 2:
                        message = {
                            "role": "assistant",
                            "content": "I delegated the implementation and will verify its result.",
                        }
                        finish = "stop"
                    elif request_number == 3:
                        message = {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                tool_call(
                                    "read-worker-result",
                                    "get_agent_task_result",
                                    {"task_id": state["task_id"], "include_diff": True},
                                )
                            ],
                        }
                        finish = "tool_calls"
                    elif request_number == 4:
                        result_messages = [
                            item
                            for item in request["messages"]
                            if item.get("role") == "tool"
                            and item.get("name") == "get_agent_task_result"
                        ]
                        if result_messages:
                            result = json.loads(result_messages[-1]["content"])
                            state["main_saw_worker_diff"] = (
                                "worker-result.txt" in result.get("changed_files", [])
                                and "written by the worker" in result.get("diff", "")
                            )
                        message = {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                tool_call(
                                    "integrate-worker-result",
                                    "integrate_agent_task",
                                    {
                                        "task_id": state["task_id"],
                                        "checks": ["echo g2-worker-acceptance"],
                                    },
                                )
                            ],
                        }
                        finish = "tool_calls"
                    else:
                        message = {
                            "role": "assistant",
                            "content": "The worker diff passed acceptance and was integrated.",
                        }
                        finish = "stop"

                response = json.dumps(
                    {"choices": [{"message": message, "finish_reason": finish}]}
                ).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)

            def log_message(self, format: str, *args: object) -> None:
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        workspace = self.root / "implementation-workspace"
        workspace.mkdir()
        (workspace / "README.md").write_text("G2 worker acceptance fixture\n", encoding="utf-8")
        subprocess.run(
            [str(git_executable), "-C", str(workspace), "init", "--quiet"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [str(git_executable), "-C", str(workspace), "config", "--local", "user.name", "AgentDU Test"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                str(git_executable),
                "-C",
                str(workspace),
                "config",
                "--local",
                "user.email",
                "agentdu-test@example.invalid",
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [str(git_executable), "-C", str(workspace), "add", "README.md"],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                str(git_executable),
                "-C",
                str(workspace),
                "-c",
                "user.name=AgentDU Test",
                "-c",
                "user.email=agentdu-test@example.invalid",
                "commit",
                "--quiet",
                "-m",
                "baseline",
            ],
            check=True,
            capture_output=True,
        )

        try:
            base_url = f"http://127.0.0.1:{server.server_port}/v1"
            self.host.config_path.write_text(
                'default_profile = "main"\n\n'
                '[profiles.main]\n'
                'model = "main-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n\n'
                '[profiles.worker]\n'
                'model = "worker-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n',
                encoding="utf-8",
            )
            self.host.request("workspace.open", {"path": str(workspace)})

            start_id = self.host.send("turn.start", {"prompt": "Create and verify a small text file."})
            started = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == start_id,
                timeout=10,
            )
            self.assertNotIn("error", started)
            session_id = started["result"]["sessionId"]

            delegation_approval = self.host.wait_event("permission.requested", timeout=10)
            self.assertEqual(delegation_approval["payload"]["toolName"], "delegate_agent_task")
            self.host.request(
                "permission.respond",
                {"approvalId": delegation_approval["payload"]["approvalId"], "decision": "allow"},
            )

            worker_approval = self.host.wait_event("permission.requested", timeout=10)
            self.assertEqual(worker_approval["payload"]["toolName"], "write_file")
            self.assertTrue(worker_approval["payload"]["taskId"].startswith("worker:"))
            self.assertEqual(worker_approval["payload"]["permission"], "write")
            self.host.request(
                "permission.respond",
                {"approvalId": worker_approval["payload"]["approvalId"], "decision": "allow"},
            )

            self.host.wait_event("agent.task.completed", timeout=15)
            task = self.host.request("agentTasks.list", {"sessionId": session_id})["result"]["tasks"][0]
            state["task_id"] = task["task_id"]
            self.assertEqual(task["kind"], "implementation")
            self.assertEqual(task["profile"], "worker")
            self.assertEqual(task["status"], "completed")
            self.assertEqual(task["changed_files"], ["worker-result.txt"])
            self.assertFalse((workspace / "worker-result.txt").exists())
            self.assertTrue((Path(task["workspace"]) / "worker-result.txt").is_file())

            verify_id = self.host.send(
                "turn.start",
                {
                    "prompt": "Inspect the Worker diff and integrate it after the acceptance check passes.",
                    "sessionId": session_id,
                },
            )
            verify_started = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == verify_id,
                timeout=10,
            )
            self.assertNotIn("error", verify_started)

            integration_approval = self.host.wait_event("permission.requested", timeout=10)
            self.assertEqual(integration_approval["payload"]["toolName"], "integrate_agent_task")
            self.host.request(
                "permission.respond",
                {"approvalId": integration_approval["payload"]["approvalId"], "decision": "allow"},
            )

            check_approval = self.host.wait_event("permission.requested", timeout=10)
            self.assertEqual(check_approval["payload"]["toolName"], "agentdu_acceptance_check")
            self.assertEqual(check_approval["payload"]["command"], "echo g2-worker-acceptance")
            self.host.request(
                "permission.respond",
                {"approvalId": check_approval["payload"]["approvalId"], "decision": "allow"},
            )

            completed = self.host.wait_for(
                lambda item: item.get("type") == "event"
                and item.get("event") == "task.completed"
                and item.get("payload", {}).get("taskId") == verify_started["result"]["taskId"],
                timeout=60,
            )
            self.assertTrue(state["main_saw_worker_diff"])
            task = self.host.request("agentTasks.read", {"sessionId": session_id, "taskId": state["task_id"]})["result"]["task"]
            self.assertEqual(task["status"], "integrated", json.dumps(task, ensure_ascii=False, indent=2))
            self.assertTrue((workspace / "worker-result.txt").is_file())
            self.assertEqual(
                (workspace / "worker-result.txt").read_text(encoding="utf-8"),
                "written by the worker\n",
            )
            self.assertTrue(task["integration_commit"])
            self.assertEqual(task["acceptance_checks"][0]["command"], "echo g2-worker-acceptance")
            self.assertTrue(task["acceptance_checks"][0]["passed"])
            self.assertEqual(state["worker_requests"], 2)
            self.assertEqual(state["main_requests"], 5)
            self.assertEqual(completed["payload"]["sessionId"], session_id)
        finally:
            if self.host.process.poll() is None:
                try:
                    self.host.request("host.shutdown", {})
                except (EOFError, TimeoutError):
                    pass
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=2)

    def test_host_crash_marks_active_worker_interrupted_without_replaying_provider_call(self) -> None:
        state = {
            "main_requests": 0,
            "worker_requests": 0,
            "worker_started": threading.Event(),
            "worker_release": threading.Event(),
        }

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if body["model"] == "worker-model":
                    state["worker_requests"] += 1
                    state["worker_started"].set()
                    state["worker_release"].wait(timeout=30)
                    message = {"role": "assistant", "content": "Worker response after host crash."}
                    finish = "stop"
                else:
                    state["main_requests"] += 1
                    if state["main_requests"] == 1:
                        message = {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "consult-crash-test",
                                    "type": "function",
                                    "function": {
                                        "name": "consult_model",
                                        "arguments": json.dumps(
                                            {
                                                "profile": "worker",
                                                "question": "Inspect this isolated test change.",
                                                "context": "The Runtime Host may stop while a Worker request is pending.",
                                            }
                                        ),
                                    },
                                }
                            ],
                        }
                        finish = "tool_calls"
                    else:
                        message = {"role": "assistant", "content": "The consultation was started."}
                        finish = "stop"
                response = json.dumps(
                    {"choices": [{"message": message, "finish_reason": finish}]}
                ).encode()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(response)))
                    self.end_headers()
                    self.wfile.write(response)
                except (BrokenPipeError, ConnectionResetError):
                    return

            def log_message(self, format: str, *args: object) -> None:
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}/v1"
            self.host.config_path.write_text(
                'default_profile = "main"\n\n'
                '[profiles.main]\n'
                'model = "main-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n\n'
                '[profiles.worker]\n'
                'model = "worker-model"\n'
                f'base_url = "{base_url}"\n'
                'streaming = false\n',
                encoding="utf-8",
            )
            workspace = self.root / "worker crash recovery workspace"
            workspace.mkdir()
            self.host.request("workspace.open", {"path": str(workspace)})
            request_id = self.host.send("turn.start", {"prompt": "Consult a Worker."})
            started = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == request_id,
                timeout=10,
            )
            self.assertNotIn("error", started)
            session_id = started["result"]["sessionId"]

            approval = self.host.wait_event("permission.requested", timeout=10)
            self.assertEqual(approval["payload"]["toolName"], "consult_model")
            self.host.request(
                "permission.respond",
                {"approvalId": approval["payload"]["approvalId"], "decision": "allow"},
            )
            self.assertTrue(state["worker_started"].wait(timeout=5))
            parent_completed = self.host.wait_event("task.completed", timeout=5)
            self.assertEqual(parent_completed["payload"]["sessionId"], session_id)

            tasks = self.host.request("agentTasks.list", {"sessionId": session_id})["result"]["tasks"]
            self.assertEqual(len(tasks), 1)
            worker_task_id = tasks[0]["task_id"]
            self.assertEqual(tasks[0]["status"], "running")
            self.assertEqual(state["worker_requests"], 1)

            crashed_host = self.host
            crashed_host.process.kill()
            crashed_host.process.wait(timeout=5)
            crashed_host.close()
            state["worker_release"].set()
            self.host = RuntimeHostProcess(self.root)
            self.assertNotIn("error", self.host.request("workspace.open", {"path": str(workspace)}))

            recovered_session = self.host.request(
                "session.read", {"sessionId": session_id}
            )["result"]
            interrupted_events = [
                event
                for event in recovered_session["events"]
                if event["kind"] == "agent.task.interrupted"
                and event["payload"].get("taskId") == worker_task_id
            ]
            self.assertEqual(len(interrupted_events), 1)
            self.assertEqual(interrupted_events[0]["payload"]["profile"], "worker")
            self.assertEqual(interrupted_events[0]["payload"]["role"], "consultation")
            self.assertTrue(interrupted_events[0]["payload"]["recovered"])

            self.assertNotIn("error", self.host.request("workspace.open", {"path": str(workspace)}))
            repeated_session = self.host.request(
                "session.read", {"sessionId": session_id}
            )["result"]
            repeated_interrupted_events = [
                event
                for event in repeated_session["events"]
                if event["kind"] == "agent.task.interrupted"
                and event["payload"].get("taskId") == worker_task_id
            ]
            self.assertEqual(len(repeated_interrupted_events), 1)

            recovered = self.host.request(
                "agentTasks.read",
                {"sessionId": session_id, "taskId": worker_task_id},
            )["result"]["task"]
            self.assertEqual(recovered["status"], "interrupted")
            self.assertGreaterEqual(recovered["model_calls"], 1)
            version = recovered["version"]
            repeated = self.host.request(
                "agentTasks.read",
                {"sessionId": session_id, "taskId": worker_task_id},
            )["result"]["task"]
            self.assertEqual(repeated["status"], "interrupted")
            self.assertEqual(repeated["version"], version)
            self.assertEqual(state["worker_requests"], 1)
            self.assertEqual(state["main_requests"], 2)
        finally:
            state["worker_release"].set()
            if self.host.process.poll() is None:
                try:
                    self.host.request("host.shutdown", {})
                except (EOFError, TimeoutError):
                    pass
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=2)

    def test_profile_without_provider_credentials_is_reported_and_rejected(self) -> None:
        self.host.config_path.write_text(
            'default_profile = "remote"\n\n'
            '[profiles.remote]\n'
            'model = "d1-test-model"\n'
            'base_url = "https://api.example.test/v1"\n'
            'api_key_env = "OPENAI_API_KEY"\n',
            encoding="utf-8",
        )
        health = self.host.request("host.health")
        profile = health["result"]["providerProfiles"][0]
        self.assertTrue(profile["credentialAvailable"] is False)

        workspace = self.root / "credential workspace"
        workspace.mkdir()
        self.host.request("workspace.open", {"path": str(workspace)})
        response = self.host.request("turn.start", {"prompt": "Check the missing provider credential."})

        self.assertEqual(response["error"]["code"], "PROVIDER_CREDENTIAL_MISSING")

    def test_host_shutdown_method_and_stdin_eof_exit_cleanly(self) -> None:
        response = self.host.request("host.shutdown")
        self.assertEqual(response["result"]["status"], "stopped")
        event = self.host.wait_event("host.shutdown")
        self.assertEqual(event["payload"]["status"], "stopped")

        assert self.host.process.stdin is not None
        self.host.process.stdin.close()
        self.assertEqual(self.host.process.wait(timeout=3), 0)

    def test_desktop_command_permission_requires_explicit_approval(self) -> None:
        from agentdu.desktop_host import DesktopPermissionPolicy, RuntimeHost
        from agentdu.permissions import PermissionRequest

        permission_host = RuntimeHost(self.root / "permission-runtime")
        permission_events: list[tuple[str, dict[str, Any]]] = []

        def approve_denial_for_test(event: str, payload: dict[str, Any]) -> None:
            permission_events.append((event, payload))
            if event == "permission.requested":
                pending = permission_host._pending_approvals[payload["approvalId"]]
                pending.decision = False
                pending.event.set()

        permission_host.publish_from_worker = approve_denial_for_test  # type: ignore[method-assign]
        marker = self.root / "must-not-be-created.txt"
        policy = DesktopPermissionPolicy(permission_host, "task-shell-test")

        authorized = policy.authorize(
            PermissionRequest(
                permission="execute",
                tool_name="run_command",
                arguments={"command": f"echo blocked > {marker}"},
                workspace=self.root,
            )
        )

        self.assertFalse(authorized)
        self.assertFalse(marker.exists())
        self.assertEqual(permission_events[0][0], "permission.requested")
        self.assertEqual(permission_events[0][1]["taskId"], "task-shell-test")
        self.assertEqual(permission_events[0][1]["operation"], "运行 AppContainer 隔离命令")
        self.assertEqual(permission_events[0][1]["command"], f"echo blocked > {marker}")
        self.assertFalse(permission_events[0][1]["networkRequired"])

    def test_workspace_inspection_skips_git_for_non_repository_directory(self) -> None:
        app_data = Path(os.environ.get("APPDATA") or tempfile.gettempdir())
        with tempfile.TemporaryDirectory(prefix="agentdu-plain-workspace-", dir=app_data) as directory:
            workspace = Path(directory)
            (workspace / "main.py").write_text("print('ready')", encoding="utf-8")
            self.host.request("workspace.open", {"path": str(workspace)})

            request_id = self.host.send("workspace.inspect", {})
            response = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == request_id,
                timeout=4,
            )

        self.assertNotIn("error", response)
        result = response["result"]
        self.assertEqual([item["path"] for item in result["files"]], ["main.py"])
        self.assertEqual(result["gitStatus"], "")
        self.assertEqual(result["gitError"], "当前工作区不在 Git 仓库中。")

    def test_workspace_inspection_scopes_git_status_to_selected_directory(self) -> None:
        import shutil

        git_executable = shutil.which("git")
        if git_executable is None:
            self.skipTest("Git is unavailable")

        app_data = Path(os.environ.get("APPDATA") or tempfile.gettempdir())
        with tempfile.TemporaryDirectory(prefix="agentdu-git-workspace-", dir=app_data) as directory:
            repository = Path(directory)
            subprocess.run(
                [git_executable, "init", "--quiet", str(repository)],
                capture_output=True,
                timeout=10,
                check=True,
            )
            (repository / "outside-workspace.txt").write_text("outside", encoding="utf-8")
            workspace = repository / "selected"
            workspace.mkdir()
            main_file = workspace / "main.py"
            main_file.write_text("print('ready')", encoding="utf-8")
            git_identity = (("user.name", "AgentDU Test"), ("user.email", "agentdu-test@example.invalid"))
            for key, value in git_identity:
                subprocess.run(
                    [git_executable, "-C", str(repository), "config", key, value],
                    capture_output=True,
                    timeout=10,
                    check=True,
                )
            subprocess.run(
                [
                    git_executable,
                    "-C",
                    str(repository),
                    "add",
                    "outside-workspace.txt",
                    "selected/main.py",
                ],
                capture_output=True,
                timeout=10,
                check=True,
            )
            subprocess.run(
                [
                    git_executable,
                    "-C",
                    str(repository),
                    "commit",
                    "--quiet",
                    "-m",
                    "workspace scope baseline",
                ],
                capture_output=True,
                timeout=10,
                check=True,
            )
            (repository / "outside-workspace.txt").write_text("updated outside", encoding="utf-8")
            main_file.write_text("print('updated')", encoding="utf-8")
            (workspace / "new.py").write_text("print('new')", encoding="utf-8")
            self.host.request("workspace.open", {"path": str(workspace)})

            request_id = self.host.send("workspace.inspect", {})
            response = self.host.wait_for(
                lambda item: item.get("type") == "response" and item.get("requestId") == request_id,
                timeout=8,
            )

        self.assertNotIn("error", response)
        result = response["result"]
        self.assertRegex(result["gitStatus"], r"(?m)^ M main\.py$")
        self.assertRegex(result["gitStatus"], r"(?m)^\?\? new\.py$")
        self.assertNotIn("outside-workspace.txt", result["gitStatus"])
        self.assertIsNone(result["gitError"])

    def test_workspace_inspection_keeps_files_when_git_status_times_out(self) -> None:
        from unittest.mock import patch

        from agentdu.desktop_host import RuntimeHost

        workspace = self.root / "slow git workspace"
        workspace.mkdir()
        (workspace / ".git").mkdir()
        (workspace / "main.py").write_text("print('ready')", encoding="utf-8")
        inspector = RuntimeHost(self.root / "inspector-runtime")

        with patch(
            "agentdu.desktop_host._git_command",
            side_effect=subprocess.TimeoutExpired(["git", "status"], timeout=5),
        ):
            result = inspector._inspect_workspace(workspace)

        self.assertEqual([item["path"] for item in result["files"]], ["main.py"])
        self.assertEqual(result["gitStatus"], "")
        self.assertIn("timed out", result["gitError"] or "")

    def test_runtime_executes_controlled_stream_and_cancels_the_real_agent_task(self) -> None:
        started = self.host.request("test.start")
        task_id = started["result"]["taskId"]
        self.assertTrue(task_id)
        self.host.wait_event("task.accepted")

        first_delta = self.host.wait_event("assistant_delta", timeout=8.0)
        second_delta = self.host.wait_event("assistant_delta", timeout=8.0)
        self.assertIn("stdio JSONL", first_delta["payload"]["text"])
        self.assertIn("受控 Runtime", second_delta["payload"]["text"])

        cancelled = self.host.request("turn.cancel", {"taskId": task_id})
        self.assertEqual(cancelled["result"]["status"], "cancelled")
        cancelled_event = self.host.wait_event("task.cancelled")
        self.assertEqual(cancelled_event["payload"]["taskId"], task_id)
        self.assertFalse(
            any(
                item.get("type") == "event" and item.get("event") == "task.completed"
                for item in self.host.backlog
            )
        )

        session_files = list(self.host.data_dir.rglob(f"{started['result']['sessionId']}.jsonl"))
        self.assertEqual(len(session_files), 1)
        persisted_events = [
            json.loads(line)
            for line in session_files[0].read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        event_kinds = [event["kind"] for event in persisted_events]
        self.assertIn("task.accepted", event_kinds)
        self.assertIn("task.cancel_requested", event_kinds)
        self.assertIn("task.cancelled", event_kinds)
        self.assertNotIn("task.completed", event_kinds)

        completed_task = self.host.request("test.start")
        completed_task_id = completed_task["result"]["taskId"]
        self.host.wait_event("task.accepted")
        completion_event = self.host.wait_event("task.completed", timeout=30.0)
        self.assertEqual(completion_event["payload"]["taskId"], completed_task_id)

        completed_session = completed_task["result"]["sessionId"]
        completed_session_file = next(
            self.host.data_dir.rglob(f"{completed_session}.jsonl")
        )
        completed_events = [
            json.loads(line)
            for line in completed_session_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        completed_record = next(
            event for event in completed_events if event["kind"] == "task.completed"
        )
        self.assertGreaterEqual(completed_record["payload"]["modelCalls"], 1)
        self.assertNotIn("response", completed_record["payload"])

    def test_stalled_provider_stream_can_be_cancelled_through_host_protocol(self) -> None:
        embedded_python = os.environ.get("AGENTDU_TEST_PYTHON")
        if embedded_python:
            self.assertEqual(
                Path(self.host.process.args[0]).resolve(), Path(embedded_python).resolve()
            )
            self.assertEqual(self.host.initial_response["result"]["pythonVersion"], "3.14.10")

        release_response = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                self.rfile.read(int(self.headers.get("Content-Length", "0")))
                body = (
                    b'data: {"choices":[{"index":0,"delta":{"content":"ready"},'
                    b'"finish_reason":null}]}\n\n'
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                split_at = len(body) // 2
                for part in (body[:split_at], body[split_at:]):
                    frame = f"{len(part):X}\r\n".encode("ascii") + part + b"\r\n"
                    self.wfile.write(frame)
                    self.wfile.flush()
                    time.sleep(0.02)
                release_response.wait(timeout=10)

            def log_message(self, format: str, *args: object) -> None:
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_worker = threading.Thread(target=server.serve_forever, daemon=True)
        server_worker.start()
        self.host.config_path.write_text(
            'default_profile = "synthetic"\n\n'
            '[profiles.synthetic]\n'
            'model = "cancel-test-model"\n'
            f'base_url = "http://127.0.0.1:{server.server_port}/v1"\n'
            'timeout = 30\n',
            encoding="utf-8",
        )

        workspace = self.root / "stalled provider workspace"
        workspace.mkdir()
        try:
            self.host.request("workspace.open", {"path": str(workspace)})
            session_id = self.host.request("session.create")["result"]["sessionId"]
            started = self.host.request(
                "turn.start",
                {"prompt": "Inspect the workspace and report its state.", "sessionId": session_id},
            )["result"]
            task_id = started["taskId"]
            self.host.wait_event("task.accepted")
            self.host.wait_event("model_request")
            self.host.wait_event("assistant_delta")

            cancel_request_id = self.host.send("turn.cancel", {"taskId": task_id})
            started_at = time.monotonic()
            cancel_response = self.host.wait_for(
                lambda item: item.get("type") == "response"
                and item.get("requestId") == cancel_request_id,
                timeout=2,
            )
            cancel_elapsed = time.monotonic() - started_at
            self.assertEqual(cancel_response["result"]["status"], "cancelled")
            self.assertLess(cancel_elapsed, 2)
            cancelled_event = self.host.wait_event("task.cancelled")
            self.assertEqual(cancelled_event["payload"]["taskId"], task_id)
            self.assertFalse(release_response.is_set())

            session_file = next(workspace.rglob(f"{session_id}.jsonl"))
            persisted_kinds = [
                json.loads(line)["kind"]
                for line in session_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertIn("task.accepted", persisted_kinds)
            self.assertIn("model_request", persisted_kinds)
            self.assertIn("task.cancel_requested", persisted_kinds)
            self.assertEqual(persisted_kinds.count("task.cancelled"), 1)
        finally:
            release_response.set()
            server.shutdown()
            server.server_close()
            server_worker.join(timeout=2)

    def test_cancelled_provider_turn_can_be_followed_by_a_turn_in_the_same_session(self) -> None:
        release_first_response = threading.Event()
        first_delta_sent = threading.Event()
        request_count = 0
        request_count_lock = threading.Lock()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self) -> None:
                nonlocal request_count
                self.rfile.read(int(self.headers.get("Content-Length", "0")))
                with request_count_lock:
                    request_count += 1
                    request_number = request_count

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()

                if request_number == 1:
                    frame = (
                        b'data: {"choices":[{"index":0,"delta":{"content":"partial first turn"},'
                        b'"finish_reason":null}]}\n\n'
                    )
                    self.wfile.write(f"{len(frame):X}\r\n".encode("ascii") + frame + b"\r\n")
                    self.wfile.flush()
                    first_delta_sent.set()
                    release_first_response.wait(timeout=10)
                    return

                frames = (
                    b'data: {"choices":[{"index":0,"delta":{"content":"second turn completed"},'
                    b'"finish_reason":"stop"}]}\n\n',
                    b"data: [DONE]\n\n",
                )
                try:
                    for frame in frames:
                        self.wfile.write(
                            f"{len(frame):X}\r\n".encode("ascii") + frame + b"\r\n"
                        )
                        self.wfile.flush()
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                except OSError:
                    return

            def log_message(self, format: str, *args: object) -> None:
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_worker = threading.Thread(target=server.serve_forever, daemon=True)
        server_worker.start()
        self.host.config_path.write_text(
            'default_profile = "synthetic"\n\n'
            '[profiles.synthetic]\n'
            'model = "cancel-recovery-test-model"\n'
            f'base_url = "http://127.0.0.1:{server.server_port}/v1"\n'
            'timeout = 30\n',
            encoding="utf-8",
        )

        workspace = self.root / "same session cancel recovery workspace"
        workspace.mkdir()
        try:
            self.host.request("workspace.open", {"path": str(workspace)})
            session_id = self.host.request("session.create")["result"]["sessionId"]

            first_task = self.host.request(
                "turn.start",
                {"prompt": "First turn that will be cancelled.", "sessionId": session_id},
            )["result"]
            first_task_id = first_task["taskId"]
            self.assertEqual(first_task["sessionId"], session_id)
            self.host.wait_event("task.accepted")
            self.host.wait_event("model_request")
            self.host.wait_event("assistant_delta")
            self.assertTrue(first_delta_sent.wait(timeout=2))

            cancelled = self.host.request("turn.cancel", {"taskId": first_task_id})
            self.assertEqual(cancelled["result"]["status"], "cancelled")
            first_terminal = self.host.wait_event("task.cancelled")
            self.assertEqual(first_terminal["payload"]["taskId"], first_task_id)

            second_task = self.host.request(
                "turn.start",
                {"prompt": "Continue with a second turn.", "sessionId": session_id},
            )["result"]
            second_task_id = second_task["taskId"]
            self.assertEqual(second_task["sessionId"], session_id)
            self.host.wait_event("task.accepted")
            completion = self.host.wait_event("task.completed", timeout=8)
            self.assertEqual(completion["payload"]["taskId"], second_task_id)
            self.assertEqual(request_count, 2)

            restored = self.host.request("session.read", {"sessionId": session_id})["result"]
            self.assertEqual(restored["sessionId"], session_id)
            self.assertEqual(
                [message["content"] for message in restored["messages"] if message["role"] == "user"],
                ["First turn that will be cancelled.", "Continue with a second turn."],
            )
            self.assertIn(
                "second turn completed",
                [
                    message["content"]
                    for message in restored["messages"]
                    if message["role"] == "assistant"
                ],
            )
            terminal_events = [
                event
                for event in restored["events"]
                if event["kind"] in {"task.cancelled", "task.completed"}
            ]
            self.assertEqual(
                [(event["kind"], event["payload"]["taskId"]) for event in terminal_events],
                [("task.cancelled", first_task_id), ("task.completed", second_task_id)],
            )
        finally:
            release_first_response.set()
            server.shutdown()
            server.server_close()
            server_worker.join(timeout=2)

    def test_runtime_host_restart_recovers_task_when_workspace_is_reopened(self) -> None:
        started = self.host.request("test.start")["result"]
        task_id = started["taskId"]
        session_id = started["sessionId"]
        accepted = self.host.wait_event("task.accepted")
        workspace_path = accepted["payload"]["workspacePath"]
        self.host.wait_event("assistant_delta", timeout=8.0)

        crashed_host = self.host
        crashed_host.process.kill()
        crashed_host.process.wait(timeout=5)
        crashed_host.close()
        self.host = RuntimeHostProcess(self.root)

        # A fresh Electron Main process has no in-memory interruptedTaskCandidates.
        # Opening the persisted project must discover and reconcile the task itself.
        reopened = self.host.request("workspace.open", {"path": workspace_path})
        self.assertNotIn("error", reopened)
        interrupted_event = self.host.wait_event("task.interrupted")
        self.assertEqual(interrupted_event["payload"]["taskId"], task_id)
        self.assertTrue(interrupted_event["payload"]["recovered"])
        self.assertEqual(
            interrupted_event["payload"]["message"],
            "Runtime stopped before this task recorded a result. Review the workspace before retrying it.",
        )

        recovered = self.host.request(
            "task.recoverInterrupted",
            {
                "taskId": task_id,
                "sessionId": session_id,
                "workspacePath": workspace_path,
            },
        )
        self.assertEqual(recovered["result"]["status"], "already_terminal")
        repeated = self.host.request(
            "task.recoverInterrupted",
            {
                "taskId": task_id,
                "sessionId": session_id,
                "workspacePath": workspace_path,
            },
        )
        self.assertEqual(repeated["result"]["status"], "already_terminal")

        session = self.host.request("session.read", {"sessionId": session_id})
        self.assertNotIn("error", session)
        terminal_events = [
            event for event in session["result"]["events"]
            if event["payload"].get("taskId") == task_id
            and event["kind"] in {
                "task.completed", "task.failed", "task.cancelled", "task.interrupted"
            }
        ]
        self.assertEqual([event["kind"] for event in terminal_events], ["task.interrupted"])

    def test_corrupt_session_restore_returns_a_visible_reason(self) -> None:
        workspace = self.root / "corrupt session workspace"
        workspace.mkdir()
        self.host.request("workspace.open", {"path": str(workspace)})
        session_id = self.host.request("session.create")["result"]["sessionId"]
        session_file = workspace / ".agentdu" / "sessions" / f"{session_id}.jsonl"
        session_file.write_text("not-json\n", encoding="utf-8")

        restored = self.host.request("session.read", {"sessionId": session_id})

        self.assertEqual(restored["error"]["code"], "SESSION_READ_FAILED")
        self.assertIn("Invalid event 1", restored["error"]["message"])

    def test_unavailable_workspace_recovery_reports_reason_without_mutation(self) -> None:
        from agentdu.sessions import SessionStore

        workspace = self.root / "workspace removed during recovery"
        workspace.mkdir()
        self.host.request("workspace.open", {"path": str(workspace)})
        session_id = self.host.request("session.create")["result"]["sessionId"]
        task_id = "unavailable-workspace-task"
        store = SessionStore(workspace / ".agentdu")
        store.append(
            session_id,
            "task.accepted",
            {"taskId": task_id, "sessionId": session_id, "source": "provider"},
        )
        unavailable_workspace = self.root / "workspace temporarily unavailable"
        workspace.rename(unavailable_workspace)

        recovery = self.host.request(
            "task.recoverInterrupted",
            {
                "taskId": task_id,
                "sessionId": session_id,
                "workspacePath": str(workspace),
            },
        )

        self.assertEqual(recovery["error"]["code"], "INVALID_WORKSPACE")
        self.assertIn("workspace is unavailable", recovery["error"]["message"])
        events = SessionStore(unavailable_workspace / ".agentdu").read_events(session_id)
        self.assertNotIn(
            "task.interrupted",
            [event["kind"] for event in events if event["payload"].get("taskId") == task_id],
        )

    def test_repeated_request_id_does_not_start_a_second_test_task(self) -> None:
        first_id = self.host.send("test.start", {}, request_id="stable-test")
        first = self.host.wait_for(
            lambda item: item.get("type") == "response" and item.get("requestId") == first_id
        )
        duplicate_id = self.host.send("test.start", {}, request_id="stable-test")
        duplicate = self.host.wait_for(
            lambda item: item.get("type") == "response" and item.get("requestId") == duplicate_id
        )
        self.assertEqual(first["result"]["taskId"], duplicate["result"]["taskId"])
        self.host.wait_event("task.accepted")
        self.assertFalse(
            any(
                item.get("type") == "event"
                and item.get("event") == "task.accepted"
                and item.get("payload", {}).get("taskId") != first["result"]["taskId"]
                for item in self.host.backlog
            )
        )

    def test_unsupported_version_and_unknown_method_return_structured_errors(self) -> None:
        wrong_version = self.host.send("host.health", {}, version=99)
        error = self.host.wait_for(
            lambda item: item.get("type") == "response" and item.get("requestId") == wrong_version
        )
        self.assertEqual(error["error"]["code"], "UNSUPPORTED_PROTOCOL")

        unknown_method = self.host.request("shell.execute", {"command": "whoami"})
        self.assertEqual(unknown_method["error"]["code"], "METHOD_NOT_FOUND")

    def test_workspace_path_is_required_to_be_absolute_and_a_directory(self) -> None:
        relative = self.host.request("workspace.open", {"path": "."})
        self.assertEqual(relative["error"]["code"], "INVALID_WORKSPACE")

        workspace = self.root / "project with spaces"
        workspace.mkdir()
        opened = self.host.request("workspace.open", {"path": str(workspace)})
        self.assertEqual(Path(opened["result"]["path"]), workspace.resolve())

    def test_project_files_and_session_can_be_listed_and_restored(self) -> None:
        workspace = self.root / "project with spaces"
        workspace.mkdir()
        source = workspace / "src" / "sample.py"
        source.parent.mkdir()
        source.write_text("def answer():\n    return 42\n", encoding="utf-8")
        opened = self.host.request("workspace.open", {"path": str(workspace)})
        self.assertEqual(opened["result"]["name"], workspace.name)

        recent = self.host.request("workspace.list")
        self.assertEqual(recent["result"]["workspaces"][0]["path"], str(workspace.resolve()))
        listing = self.host.request("workspace.files", {"query": "sample"})
        self.assertEqual([item["path"] for item in listing["result"]["files"]], ["src/sample.py"])
        content = self.host.request("file.read", {"path": "src/sample.py"})
        self.assertIn("return 42", content["result"]["content"])
        self.assertEqual(self.host.request("file.read", {"path": "../outside.txt"})["error"]["code"], "FILE_READ_FAILED")

        created = self.host.request("session.create")
        session_id = created["result"]["sessionId"]
        listed = self.host.request("sessions.list")
        self.assertEqual(listed["result"]["sessions"][0]["session_id"], session_id)
        restored = self.host.request("session.read", {"sessionId": session_id})
        self.assertEqual(restored["result"]["sessionId"], session_id)
        self.assertEqual(restored["result"]["events"][0]["kind"], "session_created")

    def test_desktop_editor_write_requires_approval_and_persists_decision_and_result(self) -> None:
        workspace = self.root / "editor project"
        workspace.mkdir()
        file_path = workspace / "notes.txt"
        file_path.write_text("before", encoding="utf-8")
        self.host.request("workspace.open", {"path": str(workspace)})
        session_id = self.host.request("session.create")["result"]["sessionId"]

        request_id = self.host.send("file.write", {"path": "notes.txt", "content": "after", "sessionId": session_id})
        accepted = self.host.wait_for(lambda item: item.get("type") == "response" and item.get("requestId") == request_id)
        self.assertEqual(accepted["result"]["status"], "pending")
        operation_id = accepted["result"]["operationId"]
        approval = self.host.wait_event("permission.requested")
        self.assertEqual(approval["payload"]["targetFiles"], ["notes.txt"])
        self.assertEqual(approval["payload"]["operationId"], operation_id)
        self.assertFalse(approval["payload"]["networkRequired"])
        response = self.host.request("permission.respond", {"approvalId": approval["payload"]["approvalId"], "decision": "allow"})
        self.assertEqual(response["result"]["status"], "allow")
        result = self.host.wait_event("workspace.write.finished")
        self.assertEqual(result["payload"]["operationId"], operation_id)
        self.assertEqual(result["payload"]["status"], "completed", result["payload"])
        self.assertEqual(file_path.read_text(encoding="utf-8"), "after")

        records = self.host.request("session.read", {"sessionId": session_id})["result"]["events"]
        write_events = [item["kind"] for item in records if item["kind"].startswith("desktop_file_write.")]
        self.assertEqual(write_events, ["desktop_file_write.requested", "desktop_file_write.approval", "desktop_file_write.result"])
        self.assertEqual(records[-1]["payload"]["status"], "completed")

    def test_desktop_file_write_rejects_git_metadata_and_escape_paths(self) -> None:
        workspace = self.root / "bounded project"
        workspace.mkdir()
        self.host.request("workspace.open", {"path": str(workspace)})
        session_id = self.host.request("session.create")["result"]["sessionId"]
        for relative_path in (".git/config", "../outside.txt"):
            result = self.host.request("file.write", {"path": relative_path, "content": "blocked", "sessionId": session_id})
            self.assertEqual(result["error"]["code"], "INVALID_FILE_PATH")

    def test_desktop_file_write_is_rejected_while_agent_task_is_active(self) -> None:
        workspace = self.root / "serialized project"
        workspace.mkdir()
        source = workspace / "source.txt"
        source.write_text("original", encoding="utf-8")
        self.host.request("workspace.open", {"path": str(workspace)})
        session_id = self.host.request("session.create")["result"]["sessionId"]
        started = self.host.request("test.start")
        self.host.wait_event("task.accepted")

        result = self.host.request(
            "file.write",
            {"path": "source.txt", "content": "overwritten", "sessionId": session_id},
        )

        self.assertEqual(result["error"]["code"], "TASK_ALREADY_RUNNING")
        self.assertEqual(source.read_text(encoding="utf-8"), "original")
        self.assertFalse(any(item.get("type") == "event" and item.get("event") == "permission.requested" for item in self.host.backlog))
        cancelled = self.host.request("turn.cancel", {"taskId": started["result"]["taskId"]})
        self.assertEqual(cancelled["result"]["status"], "cancelled")

    @unittest.skipUnless(os.name == "nt", "Windows AppContainer integration test")
    def test_terminal_command_is_approved_executed_and_persisted(self) -> None:
        workspace = self.root / "terminal project"
        workspace.mkdir()
        self.host.request("workspace.open", {"path": str(workspace)})
        session_id = self.host.request("session.create")["result"]["sessionId"]
        command = "echo AgentDU-terminal-verified"

        accepted = self.host.request("terminal.run", {"command": command, "sessionId": session_id})
        operation_id = accepted["result"]["operationId"]
        self.assertEqual(accepted["result"]["status"], "pending")
        approval = self.host.wait_event("permission.requested")
        self.assertEqual(approval["payload"]["command"], command)
        self.assertEqual(approval["payload"]["operationId"], operation_id)
        self.assertEqual(approval["payload"]["workspace"], str(workspace.resolve()))
        self.assertFalse(approval["payload"]["networkRequired"])
        self.host.request(
            "permission.respond",
            {"approvalId": approval["payload"]["approvalId"], "decision": "allow"},
        )

        result = self.host.wait_event("terminal.command.finished", timeout=120)
        self.assertEqual(result["payload"]["operationId"], operation_id)
        self.assertEqual(result["payload"]["status"], "completed", result["payload"])
        self.assertEqual(result["payload"]["exitCode"], 0)
        self.assertIn("AgentDU-terminal-verified", result["payload"]["output"])

        events = self.host.request("session.read", {"sessionId": session_id})["result"]["events"]
        terminal_events = [item for item in events if item["kind"].startswith("terminal.command.")]
        self.assertEqual(
            [item["kind"] for item in terminal_events],
            ["terminal.command.requested", "terminal.command.approval", "terminal.command.result"],
        )
        self.assertEqual(terminal_events[-1]["payload"]["exitCode"], 0)

    def test_invalid_json_frame_is_reported_then_host_exits(self) -> None:
        self.host.send_raw(b"{this is not json}\n")
        error = self.host.wait_event("protocol.error")
        self.assertIn("UTF-8 JSON", error["payload"]["message"])
        self.assertEqual(self.host.process.wait(timeout=3), 2)

    def test_nonstandard_json_numbers_are_protocol_errors(self) -> None:
        self.host.send_raw(
            b'{"type":"request","protocolVersion":1,"requestId":"bad-number",'
            b'"method":"host.health","params":{"value":NaN}}\n'
        )
        error = self.host.wait_event("protocol.error")
        self.assertIn("UTF-8 JSON", error["payload"]["message"])
        self.assertEqual(self.host.process.wait(timeout=3), 2)


if __name__ == "__main__":
    unittest.main()
