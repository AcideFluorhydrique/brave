#!/usr/bin/env python3
"""把 brave-core 原始碼改成「Android 版 Brave Origin」（自行編譯用）。

用法：patch-android-origin.py <brave-core 目錄>

桌面版 Origin 靠 is_brave_origin_branded 在編譯期拿掉功能；Android 開這個旗標會被
buildflags.gni 的 assert 擋下，Java 端也直接依賴那些模組。但 Android 版 Brave 本來就內建
Origin 模式：BraveOriginPolicyManager::IsPurchased() 成立時，Brave 的 policy provider 會用
強制 policy 關掉 Rewards、Wallet、VPN、Leo、News、Talk、Playlist、P3A、統計回報、Web Discovery。
這裡讓那個模式一直開著，再換成 Origin 的圖示和名稱。

每個替換都要求剛好命中一次；上游改了就直接失敗，不要編出一個其實沒生效的 APK。
"""
import re
import struct
import sys
from pathlib import Path

root = Path(sys.argv[1])


def patch(path, *subs):
    p = root / path
    text = p.read_text(encoding="utf-8")
    for pattern, repl in subs:
        text, n = re.subn(pattern, lambda _m, r=repl: r, text, flags=re.S | re.M)
        if n != 1:
            raise SystemExit(f"{path}: 預期剛好 1 處，找到 {n} 處，上游改了，要重看：\n{pattern}")
    p.write_text(text, encoding="utf-8")
    print("patched", path)


# 1. 核心：Origin 模式永遠開啟。整個函式換掉，不留到不了的程式碼（-Wunreachable-code 是錯誤）。
patch(
    "components/brave_origin/brave_origin_policy_manager.cc",
    (
        r"^bool BraveOriginPolicyManager::IsPurchased\(\) const \{\n.*?^\}\n",
        "bool BraveOriginPolicyManager::IsPurchased() const {\n"
        "  return true;  // self-build: Origin mode is always on\n"
        "}\n",
    ),
)

# 2. policy 從第一次啟動就生效，不需要「首次購買後請重新啟動」的提示。
patch(
    "components/brave_origin/brave_origin_service.cc",
    (
        r"startup_was_enforcing_ =\s*local_state_->GetBoolean\(kOriginPoliciesWereEnforced\);",
        "startup_was_enforcing_ = true;",
    ),
)

# 3. 桌面 Origin 不編廣告；Android 的 policy 沒管新分頁的贊助圖片，所以把預設改成關（設定裡仍可打開）。
patch(
    "components/brave_ads/core/internal/prefs/pref_registry.cc",
    (
        r"RegisterBooleanPref\(prefs::kSponsoredEnabled, true\)",
        "RegisterBooleanPref(prefs::kSponsoredEnabled, false)",
    ),
)

# 4. Java 端自己另外查購買憑證（設定入口、促銷彈窗、Google Play 購買還原）。一律當成有效。
patch(
    "android/java/org/chromium/chrome/browser/brave_origin/BraveOriginSubscriptionPrefs.java",
    (
        r"^    public static void requestCredentialSummary\(\n.*?^    \}\n",
        "    public static void requestCredentialSummary(\n"
        "            @Nullable Profile profile, @Nullable Callback<Boolean> callback) {\n"
        "        // Self-build: Origin mode is always on.\n"
        "        setIsCredentialSummaryActiveCached(true);\n"
        "        if (callback != null) {\n"
        "            callback.onResult(true);\n"
        "        }\n"
        "    }\n",
    ),
    (
        r"^    public static boolean getIsCredentialSummaryActiveCached\(\) \{\n.*?^    \}\n",
        "    public static boolean getIsCredentialSummaryActiveCached() {\n"
        "        return true; // Self-build: Origin mode is always on.\n"
        "    }\n",
    ),
)

# 5. 圖示：上游已經有 app/theme/brave_origin/android，只是 branding.js 寫死用 brave。
patch(
    "build/commands/lib/branding.js",
    (
        r"'theme',\n\s*'brave',\n\s*'android',\n\s*androidIconSet,\n",
        "'theme',\n      'brave_origin',\n      'android',\n      androidIconSet,\n",
    ),
    (
        r"'theme',\n\s*'brave',\n\s*'android',\n\s*androidIconSet \+ '_base',\n",
        "'theme',\n      'brave_origin',\n      'android',\n      androidIconSet + '_base',\n",
    ),
)

# 6. 桌面上顯示的名稱。default = 非 Release 編譯，沒加 --channel 用；有加 --channel=release 用 res_brave_base。
for name in ("res_brave_base", "res_brave_default_base"):
    patch(
        f"app/theme/brave_origin/android/{name}/values/channel_constants.xml",
        (
            r'(?<=<string name="app_name" translatable="false">)[^<]*(?=</string>)',
            "Brave Origin",
        ),
    )

# 7. 上游把 Origin 的 mdpi / hdpi app_icon.png 放反了（mdpi 是 72px、hdpi 是 48px），
#    Android lint 會當成錯誤，整個編譯停在 chrome_public_apk__lint。對調回來；上游修好了就不動。
def png_width(p):
    return struct.unpack(">I", p.read_bytes()[16:20])[0]


for name in ("res_brave_base", "res_brave_default_base"):
    base = root / "app/theme/brave_origin/android" / name
    mdpi, hdpi = (base / f"mipmap-{d}/app_icon.png" for d in ("mdpi", "hdpi"))
    if (png_width(mdpi), png_width(hdpi)) == (72, 48):
        m, h = mdpi.read_bytes(), hdpi.read_bytes()
        mdpi.write_bytes(h)
        hdpi.write_bytes(m)
        print("swapped mdpi/hdpi app_icon.png in", name)
    if (png_width(mdpi), png_width(hdpi)) != (48, 72):
        raise SystemExit(f"{name}: app_icon.png 尺寸跟預期不同，上游改了，要重看")
