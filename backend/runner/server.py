"""Private HTTP execution broker, intended to run under Docker's runsc runtime."""
import hmac
import json
import logging
import os
import selectors
import signal
import socketserver
import subprocess
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "0.0.0.0"
PORT = 8765
# Docker Compose mounts /tmp as a bounded writable tmpfs. Each execution gets
# its own mode-0700 directory there; the read-only image needs no startup writes.
WORK_ROOT = "/tmp"
RUNNER_TOKEN = os.environ.get("PYTHON_RUNNER_TOKEN", "")
MAX_CODE_CHARS = 50_000
MAX_STDIN_CHARS = 10_000
MAX_OUTPUT_BYTES = 64 * 1024
MAX_REQUEST_BYTES = 256 * 1024
MAX_RUNTIME_SECONDS = 5.0
UID_MIN, UID_MAX = 20_000, 60_000
_uid_lock = threading.Lock()
_active_uids: set[int] = set()

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("python-runner")


def _signal_user_processes(uid: int) -> None:
    """Kill every process under the per-run uid, including children that called setsid()."""
    for entry in os.scandir("/proc"):
        if not entry.name.isdigit():
            continue
        try:
            with open(f"/proc/{entry.name}/status", encoding="ascii") as status_file:
                for line in status_file:
                    if line.startswith("Uid:"):
                        if int(line.split()[1]) == uid:
                            os.kill(int(entry.name), signal.SIGKILL)
                        break
        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError):
            continue


def _allocate_uid() -> int:
    with _uid_lock:
        while True:
            uid = UID_MIN + (uuid.uuid4().int % (UID_MAX - UID_MIN))
            if uid not in _active_uids:
                _active_uids.add(uid)
                return uid


def _release_uid(uid: int) -> None:
    with _uid_lock:
        _active_uids.discard(uid)


def _collect(proc: subprocess.Popen, uid: int, stdin: bytes) -> tuple[bytes, bytes, str, int | None]:
    if proc.stdin is not None:
        try:
            proc.stdin.write(stdin)
            proc.stdin.close()
        except BrokenPipeError:
            pass

    selector = selectors.DefaultSelector()
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    for name, stream in (("stdout", proc.stdout), ("stderr", proc.stderr)):
        if stream is not None:
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, name)

    deadline = time.monotonic() + MAX_RUNTIME_SECONDS
    status = "success"
    while selector.get_map():
        if time.monotonic() >= deadline:
            status = "timed_out"
            _signal_user_processes(uid)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        events = selector.select(0.05)
        for key, _ in events:
            name = key.data
            try:
                chunk = os.read(key.fileobj.fileno(), 8192)
            except BlockingIOError:
                continue
            if not chunk:
                selector.unregister(key.fileobj)
                key.fileobj.close()
                continue
            used = sum(len(value) for value in buffers.values())
            keep = max(0, MAX_OUTPUT_BYTES - used)
            if keep:
                buffers[name].extend(chunk[:keep])
            if len(chunk) > keep and status == "success":
                status = "output_limit"
                _signal_user_processes(uid)
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    try:
        exit_code = proc.wait(timeout=1)
    except subprocess.TimeoutExpired:
        _signal_user_processes(uid)
        proc.kill()
        exit_code = proc.wait()
        status = "timed_out"
    _signal_user_processes(uid)
    return bytes(buffers["stdout"]), bytes(buffers["stderr"]), status, exit_code



def execute(code: str, supplied_stdin: str) -> dict:
    if not code.strip():
        return {"status": "rejected", "error": "Python code cannot be empty."}

    if len(code) > MAX_CODE_CHARS or len(supplied_stdin) > MAX_STDIN_CHARS:
        return {"status": "rejected", "error": "The execution request exceeds its size limit."}

    uid = _allocate_uid()
    started = time.monotonic()
    workdir = None
    proc = None

    try:
        workdir = tempfile.mkdtemp(prefix="run-", dir=WORK_ROOT)
        script_path = os.path.join(workdir, "main.py")

        # Create and prepare the script while the directory is still root-owned.
        with open(script_path, "w", encoding="utf-8", newline="") as source:
            source.write(code)

        os.chmod(script_path, 0o600)
        os.chown(script_path, uid, uid)

        # Transfer directory ownership only after all root filesystem operations.
        os.chmod(workdir, 0o700)
        os.chown(workdir, uid, uid)

        proc = subprocess.Popen(
            [
                "/usr/local/bin/python",
                "-I",
                "-S",
                "/runner/launcher.py",
                script_path,
                str(uid),
                workdir,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            close_fds=True,
            start_new_session=True,
            cwd=WORK_ROOT,
            env={"PATH": "/usr/local/bin:/usr/bin:/bin"},
        )

        stdout, stderr, status, exit_code = _collect(
            proc, uid, supplied_stdin.encode("utf-8")
        )

        if status == "success" and exit_code != 0:
            status = "failed"

        error = None
        if status == "timed_out":
            error = f"Execution exceeded the {MAX_RUNTIME_SECONDS:g}-second time limit."
        elif status == "output_limit":
            error = "Output exceeded the 64 KiB limit; the process was stopped."
        elif status == "failed":
            error = f"Program exited with status {exit_code}. See stderr for details."

        return {
            "status": status,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
            "error": error,
            "exit_code": exit_code,
            "execution_time_ms": round((time.monotonic() - started) * 1000),
        }

    except Exception:
        if proc is not None:
            _signal_user_processes(uid)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()

        log.exception("Python runner execution failed")

        return {
            "status": "failed",
            "stdout": "",
            "stderr": "",
            "error": "The isolated execution could not be completed.",
            "exit_code": None,
            "execution_time_ms": round((time.monotonic() - started) * 1000),
        }

    finally:
        _signal_user_processes(uid)

        if workdir is not None:
            try:
                import shutil
                shutil.rmtree(workdir, ignore_errors=True)
            except OSError:
                pass

        _release_uid(uid)


class BoundedHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    """Serve a few executions concurrently and reject excess work without unbounded threads."""

    allow_reuse_address = True
    request_queue_size = 8
    daemon_threads = True
    _slots = threading.BoundedSemaphore(4)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            response = (b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\n"
                        b"Connection: close\r\n\r\n")
            try:
                request.sendall(response)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, _format, *_args):
        return  # Never log request content or paths.

    def _reply(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/health":
            self._reply(404, {"error": "not_found"})
            return
        self._reply(200, {"status": "ready"})

    def do_POST(self):
        if self.path != "/run":
            self._reply(404, {"error": "not_found"})
            return
        try:
            authorization = self.headers.get("Authorization", "")
            if not RUNNER_TOKEN or not hmac.compare_digest(authorization, f"Bearer {RUNNER_TOKEN}"):
                self._reply(401, {"error": "unauthorized"})
                return
            if self.headers.get_content_type() != "application/json":
                self._reply(415, {"error": "json_required"})
                return
            size = int(self.headers.get("Content-Length", "-1"))
            if size < 0 or size > MAX_REQUEST_BYTES:
                self._reply(413, {"error": "request_too_large"})
                return
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or set(body) - {"code", "stdin"}:
                self._reply(422, {"error": "invalid_request"})
                return
            if not isinstance(body.get("code"), str) or not isinstance(body.get("stdin", ""), str):
                self._reply(422, {"error": "invalid_request"})
                return
            result = execute(body["code"], body.get("stdin", ""))
            self._reply(200, result)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
            self._reply(422, {"error": "invalid_request"})
        except Exception as exc:
            log.exception("Python runner execution failed")
            self._reply(500, {"error": "runner_failure"})


def main() -> None:
    if len(RUNNER_TOKEN) < 32:
        raise RuntimeError("PYTHON_RUNNER_TOKEN must contain at least 32 characters.")
    with BoundedHTTPServer((HOST, PORT), Handler) as server:
        log.info("isolated runner listening on private HTTP port %d", PORT)
        server.serve_forever(poll_interval=0.2)


if __name__ == "__main__":
    main()
