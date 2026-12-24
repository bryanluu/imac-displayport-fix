#!/bin/bash
# Make a DKMS source package of the patched nouveau in build/dkms. Test it with dkms/test.sh.
# Usage: dkms/make-source.sh [source-version]
set -euo pipefail
SRC=${1:-7.0.0-56.56~24.04.1}
HERE=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$HERE/build/dkms"
podman run --rm -i --security-opt label=disable -e SRC="$SRC" \
  -v "$HERE/build/dkms:/out" -v "$HERE/patches:/patches:ro" -v "$HERE/dkms:/dkms:ro" \
  docker.io/library/ubuntu:24.04 bash -s <<'IN'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
sed -i 's/^Types: deb$/Types: deb deb-src/' /etc/apt/sources.list.d/ubuntu.sources
apt-get -qq update
apt-get -qq install -y --no-install-recommends dpkg-dev patch >/dev/null 2>&1
V=${SRC%%[-~]24*}; V=$(echo "$V" | tr '-' '.'); N=nouveau-imac91-$V
mkdir /src; cd /src
apt-get -qq source --download-only "linux-hwe-7.0=$SRC"
dpkg-source --no-check -x ./*.dsc tree >/dev/null 2>&1
cp -r tree/drivers/gpu/drm/nouveau "/usr/src/$N"
for p in /patches/*.patch; do patch -d "/usr/src/$N" -p5 --fuzz=0 < "$p"; done
sed "s/@VERSION@/$V/" /dkms/dkms.conf > "/usr/src/$N/dkms.conf"
tar -C /usr/src --owner=0 --group=0 -czf "/out/$N.tar.gz" "$N"
IN
