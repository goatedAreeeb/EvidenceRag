"""Run inside the isolated image. Emulate Lambda delivery to the actual Python RIC."""

import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

READY = Event()
DONE = Event()
ROOT = "/2018-06-01/runtime/invocation"
REQUEST = "8a49d2fa-43aa-4d38-af48-2404571b8162"


class Runtime(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != ROOT + "/next":
            self.send_error(404)
            return
        if DONE.is_set():
            time.sleep(2)
            return
        data = b'{"operation":"ready"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Lambda-Runtime-Aws-Request-Id", REQUEST)
        self.send_header("Lambda-Runtime-Deadline-Ms", str(int(time.time() * 1000) + 60000))
        self.send_header(
            "Lambda-Runtime-Invoked-Function-Arn",
            "arn:aws:lambda:us-east-1:000000000000:function:local",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if self.path == f"{ROOT}/{REQUEST}/response" and 0 < length <= 4096:
            payload = json.loads(self.rfile.read(length))
            if (
                payload.get("status") == "ready"
                and payload.get("documents") == 5183
                and set(payload["verifiers"]) == {"v1", "v2"}
            ):
                READY.set()
        self.send_response(202)
        self.send_header("Content-Length", "0")
        self.end_headers()
        DONE.set()


def main() -> None:
    with ThreadingHTTPServer(("127.0.0.1", 0), Runtime) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        env = {
            **os.environ,
            "AWS_LAMBDA_RUNTIME_API": f"127.0.0.1:{server.server_port}",
            "AWS_LAMBDA_FUNCTION_NAME": "local",
            "AWS_LAMBDA_FUNCTION_VERSION": "$LATEST",
            "AWS_LAMBDA_FUNCTION_MEMORY_SIZE": "4096",
            "AWS_REGION": "us-east-1",
            "LAMBDA_TASK_ROOT": os.getcwd(),
        }
        proc = subprocess.Popen(
            [sys.executable, "-m", "awslambdaric", "evidencerag.api.private.handler"], env=env
        )
        try:
            deadline = time.monotonic() + 75
            while not DONE.wait(0.2) and proc.poll() is None and time.monotonic() < deadline:
                pass
            if not READY.is_set():
                raise RuntimeError("Runtime failed to deliver readiness.")
            print("Runtime Interface Client delivered readiness through the local test server.")
        finally:
            proc.kill()
            proc.wait(timeout=5)
            server.shutdown()


if __name__ == "__main__":
    main()
