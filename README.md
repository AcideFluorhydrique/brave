# Brave Origin CI

This branch only contains GitHub Actions workflows. Source is fetched from [brave/brave-core](https://github.com/brave/brave-core) at runtime. Desktop builds set `is_brave_origin_branded=true`. Android does not: `components/brave_origin/buildflags/buildflags.gni` asserts that flag off on Android and iOS. Origin on Android is a mode inside regular Brave, so the Android build (Timid) patches that mode on and replaces the name and icons.

Follows the Brave handbook:

- [Linux](https://github.com/brave/brave-browser/wiki/Linux-Development-Environment)
- [Windows](https://github.com/brave/brave-browser/wiki/Windows-Development-Environment)
- [Android](https://github.com/brave/brave-browser/wiki/Android-Development-Environment) (`install-build-deps.sh --android`, then `pnpm run init/build --target_os=android --target_android_output_format=apk`)
- [macOS cross-compile from Linux](https://github.com/brave/brave-core/blob/master/build/mac/cross_compile/README.md) (`pnpm run init/build --target_os=mac`). Blocked: Brave's hermetic Xcode download returns 403, so `build-macos.yml` fails before init. `build-macos-native.yml` uses a `macos-26` runner instead.

Free runners cap a job at 6 hours, so each platform is split into up to 6 relay stages (same idea as the Chromium Android workflow in [AcideFluorhydrique/chromium](https://github.com/AcideFluorhydrique/chromium)). Each stage passes `src/` and `out/` through artifacts; the stage that finishes uploads the package.

| Workflow | Where it runs | Result |
|---|---|---|
| Build Brave Origin Linux | `ubuntu-latest` | runnable `out/Static` tarball (no `obj/`) |
| Build Brave Origin Windows | `windows-latest` | runnable `out/Static` tarball. Native, because Brave does not document a Linux-to-Windows cross build |
| Build Brave Android | `ubuntu-latest` | `origin` off (default): regular Brave, `BraveMono<arch>.apk`, package `com.brave.browser_default`. `origin` on: Timid, `Timid-android-<arch>.apk`, package `io.github.acidefluorhydrique.timid`. Single-ABI, Chromium debug signature. The weekly Release attaches Timid arm64 only |
| Build Brave Origin macOS | `ubuntu-latest`, cross-compile | fails immediately: hermetic Xcode is not public |
| Build Brave Origin macOS (native runner) | `macos-26` | unsigned `.app` zip if the native runner finishes. Not a signed DMG/PKG |

`workflow_dispatch` only reads workflows from the default branch. Set this branch as the default.

These builds are not `is_official_build` (that flag needs Brave's private API keys and PGO). Symbols are off (`symbol_level=0`) so the tree fits on a hosted runner. macOS Release builds also pass `--gn enable_dsyms:false --gn enable_stripping:false`, which the cross-compile README requires.

Node is pinned to 26 and pnpm to 11. brave-core master rejects anything else (`devEngines`: Node `>=26.13.1 <27`, pnpm `>=11.28.11`).

---

這個分支只放 GitHub Actions workflow。執行時才去抓 [brave/brave-core](https://github.com/brave/brave-core)。桌面版才設 `is_brave_origin_branded=true`。Android 不設：`buildflags.gni` 規定 Android 和 iOS 不能開這個旗標。手機上的 Origin 是一般 Brave 裡的一個模式，所以 Android 版（Timid）用補丁讓它永遠開啟，並換掉名稱和圖示。

做法對照 Brave 開發者手冊，另外：

- Android 照手冊在 Linux 上編（`install-build-deps.sh --android`，`pnpm run build --target_os=android --target_android_output_format=apk`）。預設 `arm64`，單一架構，不編 32 位元次 ABI。`origin` 關閉（預設）是一般 Brave，套件名 `com.brave.browser_default`；開啟是 Timid，套件名 `io.github.acidefluorhydrique.timid`。都用 Chromium 的 debug 簽名，可以跟 Play 商店的 Brave 並存。每週 Release 附 Timid arm64；其他架構用 `Build Brave Android` 手動跑。
- macOS 交叉編譯需要的 hermetic Xcode 對外是 403，`build-macos.yml` 會在 init 之前失敗。另外有 `build-macos-native.yml` 用 `macos-26`。沒有簽名過的 DMG/PKG。
- Windows 沒有公開的 Linux 交叉編譯流程，所以用免費的 `windows-latest` 原生編。開編前清掉映像裡用不到的 SDK，把磁碟讓給原始碼和 `out/`。沒有 larger runner，也沒有 self-hosted。
- 免費 runner 單 job 6 小時，所以沿用 Chromium Android 的接力：最多 6 棒，用 artifact 傳遞 `src/` 和 `out/`，編完的那一棒才上傳成品。

**用法：** 把這個分支設成 repo 的預設分支（`workflow_dispatch` 只讀預設分支）。