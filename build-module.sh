#!/bin/bash
# Build stock and patched nouveau modules for an Ubuntu 24.04 HWE kernel in a container.
# Usage: ./build-module.sh [kernel-release] [package-version]
set -euo pipefail
KREL=${1:-7.0.0-44-generic}
PKGVER=${2:-7.0.0-44.44~24.04.1}
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$HERE/build"
podman run --rm -i --security-opt label=disable \
  -e KREL="$KREL" -e PKGVER="$PKGVER" \
  -v "$HERE/build:/out" -v "$HERE/patches:/patches:ro" \
  docker.io/library/ubuntu:24.04 bash -s <<'IN'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/ubuntu.sources
apt-get -qq update
apt-get -qq install -y --no-install-recommends build-essential gcc-13 dpkg-dev patch zstd kmod \
  libelf-dev "linux-headers-$KREL=$PKGVER" >/dev/null
mkdir /src && cd /src
apt-get -qq source --download-only "linux-hwe-7.0=$PKGVER"
dpkg-source --no-check -x ./*.dsc tree >/dev/null
for kind in stock patched; do
  mkdir -p "/src/$kind"
  cp -r tree/drivers/gpu/drm/nouveau "/src/$kind/"
  if [ "$kind" = patched ]; then
    for p in /patches/*.patch; do patch -d "/src/$kind/nouveau" -p5 --fuzz=0 < "$p"; done
  fi
  make -s -C "/lib/modules/$KREL/build" M="/src/$kind/nouveau" CONFIG_DRM_NOUVEAU=m -j"$(nproc)" modules \
    > "/out/$kind.log" 2>&1 || { tail -40 "/out/$kind.log"; exit 1; }
  cp "/src/$kind/nouveau/nouveau.ko" "/out/nouveau-$kind.ko"
  strip --strip-debug "/out/nouveau-$kind.ko"
  echo "== $kind"; modinfo "/out/nouveau-$kind.ko" | grep -E '^(srcversion|vermagic|depends)'
done
gcc --version | head -1
cp tree/drivers/gpu/drm/nouveau/nvkm/engine/disp/{uconn.c,outp.h} /out/
IN
