#!/usr/bin/env bash
# Repackage an already built Linux x64 tarball as a .deb. Nothing is compiled here.
# Usage: make-deb.sh <Brave-Origin-*-linux-x64.tar.zst> <version, e.g. v1.101.67> <output.deb>
# Needs: zstd, binutils (strip), dpkg-deb, curl (larger icons, optional).
#
# The package is named brave-origin-unofficial and shares no path with Brave's own
# brave-origin package, so both can be installed side by side.
set -euo pipefail

tarball=$1
version=${2#v}
out=$3
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "bad version: $version"; exit 1; }

name=brave-origin-unofficial
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
chmod 755 "$work"
root="$work/root"
app="$root/opt/$name"
mkdir -p "$work/src" "$root/opt" "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/applications"

tar --zstd -xf "$tarball" -C "$work/src"
bin=$(find "$work/src" -maxdepth 2 -type f -name brave)
[ -n "$bin" ] && [ "$(wc -l <<<"$bin")" = 1 ] || { echo "expected exactly one brave binary, got: $bin"; exit 1; }
mv "$(dirname "$bin")" "$app"

# Vulkan debugging layers; the browser does not use them.
rm -f "$app/libVkICD_mock_icd.so" "$app/libVkLayer_khronos_validation.so"
# Only the symbol table goes away (about a third of the binary).
strip --strip-unneeded "$app/brave" "$app/chrome_crashpad_handler" "$app"/*.so "$app"/*.so.*

# Icons: 48px ships with the build, larger ones come from the same brave-core tag.
icon() { echo "$root/usr/share/icons/hicolor/$1x$1/apps/$name.png"; }
install -Dm644 "$app/product_logo_48.png" "$(icon 48)"
for s in 128 256; do
  if curl -fsSL --retry 3 -m 60 -o "$work/icon.png" \
      "https://raw.githubusercontent.com/brave/brave-core/v$version/app/theme/brave_origin/linux/product_logo_$s.png"; then
    install -Dm644 "$work/icon.png" "$(icon $s)"
  else
    echo "::warning::no ${s}px icon, continuing without it"
  fi
done

cat > "$root/usr/bin/$name" <<SH
#!/bin/sh
export CHROME_WRAPPER=/usr/bin/$name
export CHROME_DESKTOP=$name.desktop
exec /opt/$name/brave "\$@"
SH

cat > "$root/usr/share/applications/$name.desktop" <<DESKTOP
[Desktop Entry]
Version=1.0
Type=Application
Name=Brave Origin (Unofficial)
GenericName=Web Browser
Comment=Access the Internet
Exec=/usr/bin/$name %U
Icon=$name
Terminal=false
StartupNotify=true
StartupWMClass=@WMCLASS@
Categories=Network;WebBrowser;
MimeType=text/html;application/xhtml+xml;x-scheme-handler/http;x-scheme-handler/https;
Actions=new-window;new-private-window;

[Desktop Action new-window]
Name=New Window
Exec=/usr/bin/$name

[Desktop Action new-private-window]
Name=New Private Window
Exec=/usr/bin/$name --incognito
DESKTOP
sed -i "s/@WMCLASS@/$name/" "$root/usr/share/applications/$name.desktop"

# Ubuntu 23.10+ blocks unprivileged user namespaces, which the Chromium sandbox needs, unless
# an AppArmor profile allows them. postinst installs this only where AppArmor can parse it.
cat > "$app/apparmor-profile" <<AA
abi <abi/4.0>,
include <tunables/global>

profile $name /opt/$name/brave flags=(unconfined) {
  userns,
  include if exists <local/$name>
}
AA

cat > "$root/DEBIAN/postinst" <<'SH'
#!/bin/sh
set -e
name=brave-origin-unofficial
if [ "$1" = configure ]; then
  if [ -e /etc/apparmor.d/abi/4.0 ] && command -v apparmor_parser >/dev/null 2>&1 &&
     apparmor_parser -Q -K "/opt/$name/apparmor-profile" >/dev/null 2>&1; then
    cp "/opt/$name/apparmor-profile" "/etc/apparmor.d/$name"
    if [ -d /sys/kernel/security/apparmor ]; then
      apparmor_parser -r "/etc/apparmor.d/$name" || true
    fi
  fi
  update-alternatives --install /usr/bin/x-www-browser x-www-browser "/usr/bin/$name" 40
fi
SH

cat > "$root/DEBIAN/prerm" <<'SH'
#!/bin/sh
set -e
name=brave-origin-unofficial
if [ "$1" = remove ]; then
  update-alternatives --remove x-www-browser "/usr/bin/$name"
  if [ -e "/etc/apparmor.d/$name" ]; then
    if [ -d /sys/kernel/security/apparmor ]; then
      apparmor_parser -R "/etc/apparmor.d/$name" >/dev/null 2>&1 || true
    fi
    rm -f "/etc/apparmor.d/$name"
  fi
fi
SH

find "$root" -type d -exec chmod 755 {} +
find "$root" -type f -exec chmod 644 {} +
chmod 755 "$root/usr/bin/$name" "$root/DEBIAN/postinst" "$root/DEBIAN/prerm" \
  "$app/brave" "$app/chrome_crashpad_handler"

# Dependencies are written by hand: dpkg-shlibdeps on the runner would emit Ubuntu 24.04-only
# "t64" names. Those packages still provide the old names, so the old names work everywhere.
cat > "$root/DEBIAN/control" <<CTRL
Package: $name
Version: $version
Architecture: amd64
Maintainer: AcideFluorhydrique <139669368+AcideFluorhydrique@users.noreply.github.com>
Installed-Size: $(du -sk --exclude=DEBIAN "$root" | cut -f1)
Section: web
Priority: optional
Homepage: https://github.com/AcideFluorhydrique/brave
Provides: www-browser
Depends: ca-certificates, fonts-liberation, libasound2, libatk-bridge2.0-0, libatk1.0-0, libatspi2.0-0, libc6 (>= 2.25), libcairo2, libcups2, libdbus-1-3, libexpat1, libgbm1, libgcc-s1, libglib2.0-0, libgtk-3-0 | libgtk-4-1, libnspr4, libnss3 (>= 2:3.35), libpango-1.0-0, libudev1, libx11-6, libxcb1, libxcomposite1, libxdamage1, libxext6, libxfixes3, libxkbcommon0, libxrandr2, xdg-utils
Description: Unofficial build of the Brave Origin web browser
 Built from unmodified brave/brave-core source. Not made, signed or supported
 by Brave Software. There is no automatic update: install newer packages by hand.
CTRL

mkdir -p "$(dirname "$out")"
# xz, not zstd: Debian 11's dpkg cannot read zstd packages.
dpkg-deb --root-owner-group -Zxz -z6 --threads-max="$(nproc)" --build "$root" "$out" 2>/dev/null \
  || dpkg-deb --root-owner-group -Zxz -z6 --build "$root" "$out"
dpkg-deb -I "$out"
ls -lh "$out"
