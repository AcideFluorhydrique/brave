# Brave Origin CI

This branch only contains GitHub Actions workflows. Source is fetched from [brave/brave-core](https://github.com/brave/brave-core) at runtime and built with `is_brave_origin_branded=true` (desktop only: Linux, Windows, macOS).

Follows the Brave handbook:

- [Linux](https://github.com/brave/brave-browser/wiki/Linux-Development-Environment)
- [Windows](https://github.com/brave/brave-browser/wiki/Windows-Development-Environment)
- [macOS cross-compile from Linux](https://github.com/brave/brave-core/blob/master/build/mac/cross_compile/README.md) (`pnpm run init/build --target_os=mac`)

Free runners cap a job at 6 hours, so each platform is split into up to 6 relay stages (same idea as the Chromium Android workflow in [AcideFluorhydrique/chromium](https://github.com/AcideFluorhydrique/chromium)). Each stage passes `src/` and `out/` through artifacts; the stage that finishes uploads the package.

| Workflow | Where it runs | Result |
|---|---|---|
| Build Brave Origin Linux | `ubuntu-latest` | runnable `out/Release` tarball (no `obj/`) |
| Build Brave Origin macOS | `ubuntu-latest`, cross-compile | unsigned `.app` zip. Not a signed DMG/PKG |
| Build Brave Origin Windows | `windows-latest` | runnable `out/Release` tarball. Native, because Brave does not document a Linux-to-Windows cross build |

`workflow_dispatch` only reads workflows from the default branch. Set this branch as the default.

These builds are not `is_official_build` (that flag needs Brave's private API keys and PGO). Symbols are off (`symbol_level=0`) so the tree fits on a hosted runner. macOS Release builds also pass `--gn enable_dsyms:false --gn enable_stripping:false`, which the cross-compile README requires.

Node is pinned to 26 and pnpm to 11. brave-core master rejects anything else (`devEngines`: Node `>=26.13.1 <27`, pnpm `>=11.28.11`).

---

這個分支只放 GitHub Actions workflow。執行時才去抓 [brave/brave-core](https://github.com/brave/brave-core)，並以 `is_brave_origin_branded=true` 編譯（只有桌面版：Linux、Windows、macOS）。

做法對照 Brave 開發者手冊，另外：

- macOS 不排 Mac runner，改在 Linux 上交叉編譯（官方 `build/mac/cross_compile/README.md`）。產物是未簽名的 `.app`，沒有 DMG/PKG（那兩步要一台 Mac）。
- Windows 沒有公開的 Linux 交叉編譯流程，所以用免費的 `windows-latest` 原生編。開編前清掉映像裡用不到的 SDK，把磁碟讓給原始碼和 `out/`。沒有 larger runner，也沒有 self-hosted。
- 免費 runner 單 job 6 小時，所以沿用 Chromium Android 的接力：最多 6 棒，用 artifact 傳遞 `src/` 和 `out/`，編完的那一棒才上傳成品。

**用法：** 把這個分支設成 repo 的預設分支（`workflow_dispatch` 只讀預設分支）。