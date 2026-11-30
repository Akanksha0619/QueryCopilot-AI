"""Dependency-free checks for the runner protocol; these never execute submitted source."""
import json
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

RUNNER_DIR = Path(__file__).resolve().parents[2] / "runner"
sys.path.insert(0, str(RUNNER_DIR))
import server as runner_server  # noqa: E402


class RunnerTransportTests(unittest.TestCase):
    def setUp(self):
        self.server = runner_server.BoundedHTTPServer(("127.0.0.1", 0), runner_server.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_health_and_authentication(self):
        with urllib.request.urlopen(f"{self.base_url}/health", timeout=2) as response:
            self.assertEqual(json.loads(response.read()), {"status": "ready"})
        request = urllib.request.Request(
            f"{self.base_url}/run", data=b'{"code":"not executed"}',
            headers={"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request, timeout=2)
        self.assertEqual(error.exception.code, 401)

    def test_authenticated_request_is_forwarded_without_running_source(self):
        token = "t" * 40
        with patch.object(runner_server, "RUNNER_TOKEN", token), patch.object(
            runner_server, "execute", return_value={
                "status": "success", "stdout": "stubbed", "stderr": "", "exit_code": 0,
                "execution_time_ms": 1,
            }) as execute:
            request = urllib.request.Request(
                f"{self.base_url}/run", data=b'{"code":"print(1)","stdin":""}',
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(request, timeout=2) as response:
                self.assertEqual(json.loads(response.read())["stdout"], "stubbed")
            execute.assert_called_once_with("print(1)", "")

    def test_launcher_filter_denies_socket_creation(self):
        child_code = "\n".join([
            "import sys",
            "sys.path.insert(0, sys.argv[1])",
            "from launcher import _install_no_network_filter",
            "_install_no_network_filter()",
            "import socket",
            "try:",
            "    socket.socket(socket.AF_INET, socket.SOCK_STREAM)",
            "except PermissionError:",
            "    print('blocked')",
            "else:",
            "    raise SystemExit('network socket was allowed')",
        ])
        result = subprocess.run(
            [sys.executable, "-c", child_code, str(RUNNER_DIR)],
            capture_output=True, text=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("blocked", result.stdout)


if __name__ == "__main__":
    unittest.main()
