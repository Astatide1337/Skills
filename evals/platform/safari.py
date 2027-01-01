"""Exercise the shipping fixture in actual Safari via its built-in WebDriver."""
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen
from urllib.error import URLError


def request(route, data=None, method=None):
    body = json.dumps(data).encode() if data is not None else None
    req = Request("http://127.0.0.1:4444" + route, body,
                  {"Content-Type": "application/json"}, method=method)
    with urlopen(req, timeout=45) as response:
        return json.load(response)["value"]


case = Path(__file__).resolve().parents[1] / "cases/modal-keyboard-trap"
with tempfile.TemporaryDirectory() as tmp:
    page = Path(tmp) / "index.html"
    page.write_bytes((case / "repo/index.html").read_bytes())
    subprocess.run(["patch", "-s", "-p1", "-i", case / "reference.patch"], cwd=tmp, check=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=tmp))
    Thread(target=server.serve_forever, daemon=True).start()
    driver = subprocess.Popen(["safaridriver", "-p", "4444"])
    try:
        for attempt in range(50):
            if driver.poll() is not None:
                raise RuntimeError("Safari driver exited")
            try:
                request("/status")
                break
            except URLError:
                time.sleep(.2)
        session = request("/session", {"capabilities": {"alwaysMatch": {"browserName": "safari"}}})
        route = "/session/" + session["sessionId"]
        try:
            request(route + "/url", {"url": f"http://127.0.0.1:{server.server_port}/index.html"})
            result = request(route + "/execute/sync", {"script": """
                const el = id => document.getElementById(id);
                el('open').click();
                const focused = document.activeElement.id;
                el('city').value = 'Newark';
                el('close').click();
                return [focused, document.activeElement.id, el('editor').hidden, el('city').value];
            """, "args": []})
            if result != ["city", "open", True, "Newark"]:
                raise RuntimeError(result)
            print(session["capabilities"]["browserVersion"], result)
        finally:
            request(route, method="DELETE")
    finally:
        server.shutdown()
        server.server_close()
        driver.terminate()
        driver.wait(timeout=10)
