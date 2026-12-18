"""Screenshot each tab of the Streamlit app running on localhost:8521 into docs/images/, using headless Chrome
over the DevTools protocol.

    streamlit run app/streamlit_app.py --server.port 8521 &
    python -I analysis/app_screenshots.py
"""
import base64
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

ROOT = Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PORT, URL = 9237, "http://localhost:8521"
TABS = {"app_countries": "Countries", "app_cloud_regions": "Cloud regions", "app_prices": "Cloud prices",
        "app_latency": "Latency", "app_routing": "Routing between", "app_checks": "Checks"}


def trim(path):
    """Cut the blank rows below the content."""
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    if box:
        im.crop((0, 0, im.width, min(im.height, box[3] + 60))).save(path)


class Tab:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=60, suppress_origin=True)
        self.n = 0

    def call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                return msg.get("result", {})

    def eval(self, js):
        return self.call("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True).get("result", {}).get("value")


def wait_for(tab, js, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if tab.eval(js):
            return
        time.sleep(0.5)
    raise TimeoutError(js)


def main():
    out = ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp()
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", "--hide-scrollbars",
                               f"--user-data-dir={profile}", "--window-size=1400,1000", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                break
            except OSError:
                time.sleep(0.5)
        tab = Tab(next(p for p in pages if p["type"] == "page")["webSocketDebuggerUrl"])
        tab.call("Emulation.setDeviceMetricsOverride", width=1400, height=1000, deviceScaleFactor=1.5, mobile=False)
        tab.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
        tab.call("Page.enable")
        tab.call("Page.navigate", url=URL)
        wait_for(tab, "document.querySelectorAll('[data-testid=\"stMetric\"]').length >= 4")
        for name, label in TABS.items():
            tab.eval("window.scrollTo(0, 0)")
            box = tab.eval(f"""(() => {{ const b = [...document.querySelectorAll('[role="tab"]')].find(b => b.innerText.includes({json.dumps(label)}));
                               const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()""")
            for kind in ("mousePressed", "mouseReleased"):
                tab.call("Input.dispatchMouseEvent", type=kind, x=box[0], y=box[1], button="left", clickCount=1)
            time.sleep(4)
            tab.eval("window.scrollTo(0, 0)")
            height = tab.eval("Math.min(document.querySelector('[data-testid=\"stMain\"]').scrollHeight, 2600)") or 1800
            tab.call("Emulation.setDeviceMetricsOverride", width=1400, height=int(height), deviceScaleFactor=1.5, mobile=False)
            time.sleep(2)
            data = tab.call("Page.captureScreenshot", format="png")["data"]
            (out / f"{name}.png").write_bytes(base64.b64decode(data))
            trim(out / f"{name}.png")
            print("saved", name, height)
    finally:
        chrome.terminate()


if __name__ == "__main__":
    main()
