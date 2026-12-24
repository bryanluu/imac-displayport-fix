#!/bin/bash
# Test the DKMS package in an Ubuntu 24.04 container, by installing a kernel as an update would.
# Usage: dkms/test.sh good|broken [kernel-release] [package-version]
#   good: the patched driver must be built and picked. broken: what a failed build does to the update.
set -euo pipefail
MODE=${1:?good or broken}; REL=${2:-7.0.0-56-generic}; PKG=${3:-7.0.0-56.56~24.04.1}
HERE=$(cd "$(dirname "$0")/.." && pwd)
podman run --rm -i --security-opt label=disable -e MODE="$MODE" -e REL="$REL" -e PKG="$PKG" \
  -v "$HERE/build/dkms:/in:ro" -v "$HERE/dkms:/dkms:ro" docker.io/library/ubuntu:24.04 bash -s <<'IN'
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get -qq update
apt-get -qq install -y --no-install-recommends build-essential zstd kmod libelf-dev dkms >/dev/null 2>&1 || exit 1
tar -C /usr/src -xzf /in/nouveau-imac91-*.tar.gz
cp /dkms/dkms.conf /tmp/new.conf; D=$(echo /usr/src/nouveau-imac91-*); sed "s/@VERSION@/${D##*imac91-}/" /tmp/new.conf > "$D/dkms.conf"
for d in postinst.d header_postinst.d; do install -D -m 755 /dkms/kernel-hook /etc/kernel/$d/nouveau-imac91; done
V=$(sed -n 's/^PACKAGE_VERSION="\(.*\)"/\1/p' /usr/src/nouveau-imac91-*/dkms.conf)
[ "$MODE" = good ] || echo '#error deliberately broken' >> "/usr/src/nouveau-imac91-$V/nouveau_drm.c"
dkms add "nouveau-imac91/$V" >/dev/null
s=$(date +%s)
apt-get install -y --no-install-recommends "linux-headers-$REL=$PKG" "linux-modules-$REL=$PKG" > /tmp/apt.log 2>&1
echo "$MODE $REL: apt exit $? in $(( $(date +%s) - s )) s"
grep -iE "dkms|nouveau|error|fail" /tmp/apt.log | tail -9
dpkg --audit
depmod -a "$REL"; dkms status
modinfo -k "$REL" nouveau | grep -E '^(filename|srcversion|vermagic)'
IN
