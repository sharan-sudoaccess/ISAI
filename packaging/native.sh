#!/usr/bin/env bash
# Build on the destination distribution. The bundled extension modules use its Python ABI.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
. /etc/os-release
version=$(/usr/bin/python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml","rb"))["project"]["version"])')
abi=$(/usr/bin/python3 -c 'import sys; print("%s.%s" % sys.version_info[:2])')
next="${abi%.*}.$((${abi#*.}+1))"
out="$root/dist/native"
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
bash packaging/stage.sh "$work/tree/usr"
cd "$work"
case "$ID" in
  ubuntu)
    mkdir tree/DEBIAN
    cat > tree/DEBIAN/control <<CONTROL
Package: isai
Version: $version-1ubuntu$VERSION_ID
Architecture: $(dpkg --print-architecture)
Maintainer: ISAI contributors <sharan-sudoaccess@users.noreply.github.com>
Depends: python3 (>= $abi), python3 (<< $next), kitty, playerctl, fontconfig, libpangocairo-1.0-0, libfribidi0, fonts-noto-core
Recommends: fonts-noto-cjk
Description: Synchronized lyrics for MPRIS players in Kitty
CONTROL
    dpkg-deb --root-owner-group --build tree "$out/"
    ;;
  fedora)
    cat > isai.spec <<SPEC
Name: isai
Version: $version
Release: 1%{?dist}
Summary: Synchronized lyrics for MPRIS players in Kitty
License: MIT
Requires: python(abi) = $abi, kitty, playerctl, fontconfig, cairo, pango, harfbuzz, google-noto-sans-fonts
AutoReqProv: no
%global debug_package %{nil}
%global __brp_python_bytecompile %{nil}
%description
A terminal lyrics viewer with an optional floating widget.
%install
mkdir -p %{buildroot}
cp -a $work/tree/usr %{buildroot}/
%files
/usr/bin/isai
/usr/lib/isai
SPEC
    rpmbuild --define "_topdir $work/rpm" -bb isai.spec
    cp rpm/RPMS/*/isai-*.rpm "$out/"
    ;;
  arch)
    cat > PKGBUILD <<PKG
pkgname=isai
pkgver=$version
pkgrel=1
pkgdesc='Synchronized lyrics for MPRIS players in Kitty'
arch=('x86_64')
url='https://github.com/sharan-sudoaccess/ISAI'
license=('MIT')
depends=('python>=$abi' 'python<$next' 'kitty' 'playerctl' 'fontconfig' 'cairo' 'pango' 'harfbuzz' 'noto-fonts')
options=('!strip' '!debug')
package() {
  cp -a "\$startdir/tree/usr" "\$pkgdir/"
}
PKG
    if (( EUID == 0 )); then
      chown -R nobody "$work"
      runuser -u nobody -- makepkg --nodeps
    else
      makepkg --nodeps
    fi
    cp isai-*.pkg.tar.zst "$out/"
    ;;
  *) echo "Use an Ubuntu, Fedora or Arch build environment." >&2; exit 1 ;;
esac
