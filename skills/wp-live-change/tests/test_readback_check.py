import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod



import http.server
import threading


@pytest.fixture
def site():
    pages = {"/": ("text/html", "<html><head><link rel=\"stylesheet\" href=\"/missing.css\"></head><body>acme-snippet v1</body></html>"),
             "/wp-json/": ("application/json", json.dumps({"namespaces": ["wp/v2", "litespeed/v1"]}))}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            if path in pages:
                ctype, body = pages[path]
                self.send_response(200); self.send_header("Content-Type", ctype); self.end_headers()
                self.wfile.write(body.encode())
            else:
                self.send_response(404); self.end_headers()
        do_HEAD = do_GET

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()



def test_selftest():
    code, res = run("readback_check.py", "--selftest", "--json")
    assert code == 0 and res["status"] == "ok"


def test_missing_url_is_error():
    code, res = run("readback_check.py", "--json")
    assert code == 1 and res["status"] == "error"


def test_expected_mark_passes(site):
    mod = load("readback_check")
    res = mod.check([site + "/"], mod.parse_expect(["acme-snippet"]), [], False, False, 5, 0, 10)
    assert res["status"] == "pass"


def test_broken_asset_fails(site):
    mod = load("readback_check")
    res = mod.check([site + "/"], mod.parse_expect(["acme-snippet"]), [], True, False, 5, 0, 10)
    assert res["status"] == "fail"
