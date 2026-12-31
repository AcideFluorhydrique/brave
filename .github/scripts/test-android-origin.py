#!/usr/bin/env python3
"""在已開機、可 adb root 的模擬器上，檢查 APK 實際生效的設定。

用法：test-android-origin.py <apk> <套件名> <origin|regular> <輸出資料夾>
origin：Origin policy 必須全部生效；regular：對照組，必須全部沒生效（確認測試分得出兩者）。
"""
import json
import re
import subprocess
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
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
# 不是 policy，只是補丁改了預設值，所以不會標成 managed。
NOT_POLICY = {"brave.brave_ads.sponsored.enabled"}
# 一般版的預設值本來就跟 Origin 一樣，對照組只檢查它不是 managed。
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
    """prefs-internals 和 local-state 的每個設定都是 {"value": ..., "metadata": [...]}。"""
    for part in dotted.split("."):
        if not isinstance(tree, dict) or part not in tree:
            return None
        tree = tree[part]
    return tree if isinstance(tree, dict) and "value" in tree and "metadata" in tree else None


def load(url, name):
    text = page_text(url)
    (out / name).write_text(text)
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def ui_dump():
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml", check=False)
    xml = adb("exec-out", "cat", "/sdcard/ui.xml", check=False).decode(errors="replace")
    try:
        return [n.attrib for n in ET.fromstring(xml).iter("node")]
    except ET.ParseError:
        return []


def menu():
    """打開主選單，記下看得到的項目。只供參考，不影響結果。"""
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "https://example.com", pkg)
    time.sleep(12)
    btn = [n for n in ui_dump() if n.get("resource-id", "").endswith("menu_button")]
    if not btn:
        print("找不到選單按鈕")
        shot("menu")
        return
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", btn[-1]["bounds"]))
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
    seen = []
    for i in range(3):
        time.sleep(3)
        shot(f"menu{i}")
        for n in ui_dump():
            if n.get("text") and n["text"] not in seen:
                seen.append(n["text"])
        adb("shell", "input", "swipe", "800", "1900", "800", "900", "400")
    print("menu:", seen)
    # 給人看的截圖：確認圖示和名稱（設定頁、版本頁、桌面）
    item = [n for n in ui_dump() if n.get("text") == "Settings"]
    if item:
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", item[0]["bounds"]))
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
        time.sleep(5)
    else:
        print("選單裡找不到 Settings")
    for i in range(4):
        shot(f"settings{i}")
        print(f"settings{i}:", [n["text"] for n in ui_dump() if n.get("text")])
        adb("shell", "input", "swipe", "500", "1900", "500", "500", "500")
        time.sleep(1)
    adb("shell", "input", "keyevent", "BACK")
    page_text("chrome://version")
    shot("version")
    adb("shell", "input", "keyevent", "HOME")
    adb("shell", "input", "swipe", "500", "1900", "500", "300", "300")
    time.sleep(3)
    shot("launcher")


adb("root", check=False)
adb("wait-for-device")
print("ABI:", adb("shell", "getprop", "ro.product.cpu.abilist").decode().strip())
# 模擬器自己的桌面程式偶爾沒回應，對話框會蓋住畫面。瀏覽器當掉由最後的 pidof 檢查。
adb("shell", "settings", "put", "global", "hide_error_dialogs", "1")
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
prefs = [load("chrome://prefs-internals", "prefs.json"), load("chrome://local-state", "local-state.json")]
menu()
(out / "logcat.txt").write_bytes(adb("logcat", "-d", check=False))

bad = 0
# 全新安裝第一次啟動時的競爭問題是偶發的，一次抓不到，所以清掉資料多開幾次。
crashes = 0
for i in range(10):
    adb("logcat", "-c", check=False)
    adb("shell", "pm", "clear", pkg)
    time.sleep(2)
    adb("shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(8)
    log = adb("logcat", "-d", "-b", "all", check=False).decode(errors="replace")
    fatal = "FATAL EXCEPTION" in log or "Fatal signal" in log
    if fatal or not adb("shell", "pidof", pkg, check=False).strip():
        crashes += 1
        (out / f"crash{i}.txt").write_text(log)
        why = [x for x in log.splitlines() if re.search(r"Caused by: java|Fatal signal|am_proc_died|am_kill|am_crash", x)
               and (pkg in x or "Caused by" in x or "Fatal" in x) and "sandboxed" not in x]
        print("cold start crash:", "fatal" if fatal else "程序不在", why[:3])
print("ok  " if not crashes else "FAIL", f"cold start: {crashes}/10 crashed")
bad += bool(crashes)
for name, want in ORIGIN.items():
    hits = [h for h in (find(p, name) for p in prefs) if h]
    if len(hits) != 1:
        bad += 1
        print("FAIL", name, "找到", len(hits), "個")
        continue
    value, managed = hits[0]["value"], "managed" in hits[0]["metadata"]
    if mode == "origin":
        ok = value == want and managed == (name not in NOT_POLICY)
    else:
        ok = not managed and (value != want or name in SAME_IN_REGULAR)
    bad += not ok
    print("ok  " if ok else "FAIL", name, value, hits[0]["metadata"])
if not adb("shell", "pidof", pkg, check=False).strip():
    bad += 1
    print("FAIL 瀏覽器已經不在執行")
raise SystemExit(f"{bad} 項不符" if bad else 0)
