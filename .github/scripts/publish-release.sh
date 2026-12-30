#!/usr/bin/env bash
# 把 dist/ 裡一個平台的產物放進 $VERSION 的 GitHub Release。
# 每個平台編完就各自跑一次，誰先成功誰先發；之後重跑（例如 macOS 手動 rerun）會用 --clobber 補上或覆蓋。
# 需要的環境變數：GH_TOKEN、VERSION、GITHUB_REPOSITORY、GITHUB_REF_NAME
set -euo pipefail

mkdir -p release
shopt -s nullglob
for f in dist/*; do
  base=$(basename "$f")
  if [ -d "$f" ]; then
    # Windows 的 artifact 是資料夾，Release 只能放檔案，在這裡壓成一個 zip
    (cd dist && zip -qr "../release/${base/Brave-Origin-/Brave-Origin-$VERSION-}.zip" "$base")
    continue
  fi
  case "$base" in
    *.apk) cp "$f" "release/Timid-$VERSION-android-arm64.apk" ;;
    *) cp "$f" "release/${base/Brave-Origin-/Brave-Origin-$VERSION-}" ;;
  esac
done
files=(release/*)
[ "${#files[@]}" -gt 0 ] || { echo "::error::dist 裡沒有東西可以發"; exit 1; }
ls -lh release
# GitHub Release 單一檔案上限 2GiB
for f in "${files[@]}"; do
  if [ "$(stat -c %s "$f")" -ge 2147483648 ]; then
    echo "::error::$f 超過 2GiB，Release 放不下"; exit 1
  fi
done

notes=$(printf '%s\n' \
  "Built from brave/brave-core $VERSION (Static config, not an official build). Each platform is added here as soon as its build finishes; a missing file means that build failed or is still running." \
  "" \
  "- Linux x64 (Brave Origin): unmodified source. Origin is free to use on Linux. The .deb (Debian/Ubuntu) is the same build repackaged as brave-origin-unofficial; it installs beside the official brave-origin and does not update itself." \
  "- Windows x64 and macOS arm64 (Brave Origin): modified. One change only: the Origin purchase dialog at startup is turned off (ShouldShowDialog in brave_origin_startup_view.cc returns false). No Brave server response or subscription credential is faked." \
  "- Android arm64 (Timid): modified, unofficial, not made or endorsed by Brave Software. Brave with its built-in Origin mode always on (Rewards, Wallet, Leo, VPN, News and similar are off), sponsored images off by default, and the name and icons replaced. The local purchase check always returns true; no Brave server response or credential is faked. The changes are patch-android-origin.py, brand-timid.py and timid_strings.py in this repository's .github/scripts (MPL 2.0). Package io.github.acidefluorhydrique.timid, signed with Chromium's debug key; it installs beside Brave." \
  "" \
  "Not signed for release, so Windows SmartScreen and macOS Gatekeeper will warn. On macOS, after unzipping run: xattr -dr com.apple.quarantine \"Brave Origin.app\". No Brave API keys, so services that need them (sync, safe browsing keys, etc.) may not work." \
  "" \
  "---" \
  "" \
  "用 brave/brave-core $VERSION 編譯（Static，非官方編譯）。每個平台編完就先放上來，少了哪個檔案，就是那個平台編譯失敗或還在跑。" \
  "" \
  "- Linux x64（Brave Origin）：原始碼未修改。Origin 在 Linux 上本來就免費。.deb（Debian/Ubuntu）是同一份編譯結果重新打包，套件名 brave-origin-unofficial，可以跟官方 brave-origin 並存，不會自動更新。" \
  "- Windows x64、macOS arm64（Brave Origin）：有修改。只改一處：關掉啟動時的 Origin 購買畫面（brave_origin_startup_view.cc 的 ShouldShowDialog 回傳 false），沒有偽造 Brave 伺服器回應或訂閱憑證。" \
  "- Android arm64（Timid）：有修改，非官方，與 Brave Software 無關。Brave 內建的 Origin 模式永遠開啟（Rewards、Wallet、Leo、VPN、News 等關閉），贊助圖片預設關閉，名稱和圖示換掉。本地的購買判斷固定回傳 true，沒有偽造 Brave 伺服器回應或憑證。修改內容是這個 repo 的 .github/scripts 裡的 patch-android-origin.py、brand-timid.py、timid_strings.py（MPL 2.0）。套件名 io.github.acidefluorhydrique.timid，用 Chromium 的 debug 簽名，可以跟 Brave 並存。" \
  "" \
  "沒有正式簽名，Windows 和 macOS 會跳出警告。macOS 解壓後先在終端機跑：xattr -dr com.apple.quarantine \"Brave Origin.app\"。沒有 Brave 的 API key，需要金鑰的服務可能不能用。")

if gh release view "$VERSION" -R "$GITHUB_REPOSITORY" >/dev/null 2>&1; then
  gh release upload "$VERSION" "${files[@]}" --clobber -R "$GITHUB_REPOSITORY"
elif gh release create "$VERSION" "${files[@]}" -R "$GITHUB_REPOSITORY" \
       --title "Brave Origin $VERSION" --notes "$notes" --target "$GITHUB_REF_NAME"; then
  exit 0
else
  # 兩個平台幾乎同時編完時，另一個可能剛好先建了 Release，這時改成上傳
  echo "建立 Release 失敗，改用上傳"
  gh release upload "$VERSION" "${files[@]}" --clobber -R "$GITHUB_REPOSITORY"
fi
gh release edit "$VERSION" -R "$GITHUB_REPOSITORY" --notes "$notes"
