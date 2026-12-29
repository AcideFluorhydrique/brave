#!/usr/bin/env python3
"""在已開機、可 adb root 的模擬器上，檢查 APK 實際生效的設定。

用法：test-android-origin.py <apk> <套件名> <origin|regular> <輸出資料夾>
origin：Origin policy 必須全部生效；regular：對照組，必須全部沒生效（確認測試分得出兩者）。
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websocket  # pip install websocket-client

apk, pkg, mode, out = sys.argv[1:5]
out = Path(out)
out.mkdir(parents=True, exist_ok=True)
PORT = 9222

# 設定名稱 -> Origin 模式下的值（components/brave_origin 的預設）。
ORIGIN = {
    "brave.rewards.disabled_by_policy": True,
    "brave.wallet.disabled_by_policy": True,
    "brave.brave_vpn.disabled_by_policy": True,
    "brave.news.disabled_by_policy": True,
    "brave.talk.disabled_by_policy": True,
    "brave.ai_chat.enabled_by_policy": False,
    "brave.playlist.enabled": False,
    "brave.web_discovery_enabled": False,
    "brave.p3a.enabled": False,
    "brave.stats.reporting_enabled": False,
    "brave.brave_ads.sponsored.enabled": False,
}
# 這幾個在一般版的預設值本來就跟 Origin 一樣，不能用來分辨。
SAME_IN_REGULAR = {"brave.web_discovery_enabled"}


def adb(*args, check=True, timeout=300):
    r = subprocess.run(["adb", *args], capture_output=True, timeout=timeout)
    if check and r.returncode:
        raise SystemExit(f"adb {' '.join(args)} 失敗：{(r.stdout + r.stderr).decode(errors='replace')}")
    return r.stdout


def shot(name):
    (out / f"{name}.png").write_bytes(adb("exec-out", "screencap", "-p", check=False))


def http(path):
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=15))


def page_text(url):
    # Android 不支援 /json/new（回 500），所以拿現有分頁導覽過去。
    pages = [p for p in http("/json/list") if p["type"] == "page"]
    print("pages:", [p["url"] for p in pages])
    ws = websocket.create_connection(pages[0]["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
    ws.send(json.dumps({"id": 1000, "method": "Page.navigate", "params": {"url": url}}))
    # chrome://policy 用 shadow DOM，要自己往裡面走。
    js = """(() => { const w = n => n.nodeType === 3 ? n.data :
      ['SCRIPT','STYLE'].includes(n.nodeName) ? '' :
      [...(n.shadowRoot ? n.shadowRoot.childNodes : []), ...n.childNodes].map(w).join(' ');
      return w(document.body); })()"""
    text = ""
    for i in range(20):
        time.sleep(2)
        ws.send(json.dumps({"id": i, "method": "Runtime.evaluate",
                            "params": {"expression": js, "returnByValue": True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == i:
                break
        text = m.get("result", {}).get("result", {}).get("value") or ""
        if i >= 2 and len(text.strip()) > 200:
            break
    ws.close()
    return text


def find(tree, dotted):
    """prefs-internals 可能把 local state 和 profile 分層放，所以在整棵樹裡找。"""
    hits = []

    def walk(node):
        if not isinstance(node, dict):
            return
        cur = node
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                break
            cur = cur[part]
        else:
            hits.append(cur)
        if dotted in node:
            hits.append(node[dotted])
        for v in node.values():
            walk(v)

    walk(tree)
    return hits


adb("root", check=False)
adb("wait-for-device")
print("ABI:", adb("shell", "getprop", "ro.product.cpu.abilist").decode().strip())
adb("install", "-r", "-g", apk, timeout=600)
# 跳過首次執行畫面。userdebug 系統映像上 Chromium 會讀這個檔。
adb("shell", "echo 'chrome --disable-fre --no-first-run' > /data/local/tmp/chrome-command-line; "
             "chmod 644 /data/local/tmp/chrome-command-line")
adb("logcat", "-c", check=False)
adb("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
adb("forward", f"tcp:{PORT}", "localabstract:chrome_devtools_remote")
for _ in range(60):
    time.sleep(3)
    try:
        print("browser:", http("/json/version"))
        break
    except Exception:
        pass
else:
    shot("no-devtools")
    (out / "logcat.txt").write_bytes(adb("logcat", "-d", check=False))
    raise SystemExit("瀏覽器 DevTools 沒有起來")
time.sleep(15)
shot("start")
# 沒有分頁時（停在首次執行或分頁總覽）先開一個。
if not any(p["type"] == "page" for p in http("/json/list")):
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "about:blank", pkg)
    time.sleep(10)
    shot("tab")

policy = page_text("chrome://policy")
(out / "policy.txt").write_text(policy)
shot("policy")
prefs_text = page_text("chrome://prefs-internals")
(out / "prefs.json").write_text(prefs_text)
(out / "logcat.txt").write_bytes(adb("logcat", "-d", check=False))
prefs = json.loads(prefs_text[prefs_text.index("{"):prefs_text.rindex("}") + 1])

bad = 0
for name, want in ORIGIN.items():
    if mode == "regular" and name in SAME_IN_REGULAR:
        continue
    got = find(prefs, name)
    ok = bool(got) and all((g == want) == (mode == "origin") for g in got)
    bad += not ok
    print("ok  " if ok else "FAIL", name, got)
if not adb("shell", "pidof", pkg, check=False).strip():
    bad += 1
    print("FAIL 瀏覽器已經不在執行")
raise SystemExit(f"{bad} 項不符" if bad else 0)
