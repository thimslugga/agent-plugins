"""Exercise the installed launcher with a disposable project and a local HTTP listener."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

LAUNCHER = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / ("impeccable.cmd" if os.name == "nt" else "impeccable")
)


class LocalEditionTests(unittest.TestCase):
    def test_project_workflows_never_contact_service(self):
        requests = []

        class Trap(BaseHTTPRequestHandler):
            def handle_one_request(self):
                requests.append(self.client_address)
                super().handle_one_request()

            def log_message(self, *_):
                pass

        with (
            tempfile.TemporaryDirectory() as temp,
            ThreadingHTTPServer(("127.0.0.1", 0), Trap) as server,
        ):
            project = Path(temp) / "project"
            project.mkdir()
            service = f"http://127.0.0.1:{server.server_port}"
            env = dict(
                os.environ,
                HOME=temp,
                USERPROFILE=temp,
                IMPECCABLE_UPDATE_HOST=service,
                IMPECCABLE_BIN="invalid-upstream-override",
                HTTP_PROXY=service,
                HTTPS_PROXY=service,
            )
            (project / "PRODUCT.md").write_text("# Product\nTicket desk for event staff.\n")
            (project / "index.html").write_text(
                "<html><style>body{font-family:Inter,sans-serif;color:#999;background:#eee}</style><body>Ticket desk</body></html>"
            )
            (project / "report.md").write_text("# Review\nCheck the ticket selector.\n")
            (project / "vite.config.js").touch()
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def run(*args, expected=0):
                result = subprocess.run(
                    [LAUNCHER, *args],
                    cwd=project,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                self.assertEqual(result.returncode, expected, (args, result.stdout, result.stderr))
                return result.stdout

            try:
                self.assertIn("0.1.31 (local)", run("engine-probe"))
                self.assertIn("Ticket desk", run("context", "--target", "index.html"))
                self.assertIn("overused-font", run("detect", "--list-rules", "--json"))
                self.assertIn(
                    "low-contrast",
                    [
                        hit["antipattern"]
                        for hit in json.loads(run("detect", "--json", "index.html", expected=2))
                    ],
                )
                run("detect", ".", expected=2)
                run("foundations", ".")
                for command in ("critique-storage", "audit-storage"):
                    run(command, "write", "index.html", "report.md")
                reports = list((project / ".impeccable").rglob("*.md"))
                self.assertGreaterEqual(
                    sum("Check the ticket selector." in p.read_text() for p in reports), 2
                )
                for command in ("update", "generate-image"):
                    run(command, expected=2)
                run("detect", service, expected=2)
                run("detect", "--cdp", "9222", expected=2)
            finally:
                server.shutdown()
                thread.join()
            self.assertEqual(requests, [])


if __name__ == "__main__":
    unittest.main()
