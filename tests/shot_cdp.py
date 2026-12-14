"""Captures a MapLibre page through CDP: waits for map.loaded(), then takes the screenshot.
usage: python3 shot_cdp.py URL out.png [width height] [js_before_capture]"""
import asyncio, base64, json, subprocess, sys, time, urllib.request, os, tempfile
import websockets

url, out = sys.argv[1], sys.argv[2]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 1400
H = int(sys.argv[4]) if len(sys.argv) > 4 else 900
pre_js = sys.argv[5] if len(sys.argv) > 5 else ""
port = 9341
prof = tempfile.mkdtemp(prefix="pmchrome")
proc = subprocess.Popen(["google-chrome", "--headless=new", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                         "--hide-scrollbars", f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                         f"--window-size={W},{H}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


async def main():
    for _ in range(50):
        try:
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
            ws_url = [t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"]
            break
        except Exception:
            time.sleep(0.2)
    async with websockets.connect(ws_url, max_size=2**28) as ws:
        n = 0
        logs = []

        async def call(method, **params):
            nonlocal n
            n += 1
            mid = n
            await ws.send(json.dumps({"id": mid, "method": method, "params": params}))
            while True:
                m = json.loads(await ws.recv())
                if m.get("method") == "Runtime.consoleAPICalled":
                    logs.append(m["params"]["type"] + " " + " ".join(str(a.get("value", a.get("description", ""))) for a in m["params"]["args"]))
                if m.get("method") == "Runtime.exceptionThrown":
                    logs.append("EXC " + json.dumps(m["params"]["exceptionDetails"])[:400])
                if m.get("id") == mid:
                    return m.get("result", {})

        await call("Runtime.enable")
        await call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=W < 700)
        await call("Page.navigate", url=url)
        t0 = time.time()
        state = None
        while time.time() - t0 < 45:
            r = await call("Runtime.evaluate", expression="window.pubmap ? (pubmap.loaded() && pubmap.areTilesLoaded() && window.pubmapPret === true) : false", returnByValue=True)
            state = r.get("result", {}).get("value")
            if state:
                break
            await asyncio.sleep(0.5)
        if pre_js:
            await call("Runtime.evaluate", expression=pre_js, awaitPromise=True)
            await asyncio.sleep(2.5)
            for _ in range(40):
                r = await call("Runtime.evaluate", expression="pubmap.loaded() && pubmap.areTilesLoaded()", returnByValue=True)
                if r.get("result", {}).get("value"):
                    break
                await asyncio.sleep(0.5)
        await asyncio.sleep(1.2)
        shot = await call("Page.captureScreenshot", format="png")
        open(out, "wb").write(base64.b64decode(shot["data"]))
        print("chargée:", state, "en %.1fs" % (time.time() - t0))
        for l in logs[:15]:
            print(" ", l[:300])

try:
    asyncio.run(main())
finally:
    proc.terminate()
    proc.wait(10)
    import shutil; shutil.rmtree(prof, ignore_errors=True)
