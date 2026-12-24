#!/bin/bash
# Run on the iMac, as root: install.sh PACKAGE.tar.gz   or   install.sh --undo
# Sets up the automatic rebuild, and builds the patched driver for the running kernel now.
# Other kernels, and drivers installed by hand for them, are left alone.
set -euo pipefail
K=$(uname -r); HERE=$(cd "$(dirname "$0")" && pwd); HAND=/lib/modules/$K/updates/nouveau.ko; KEEP=/var/backups/nouveau-$K.ko
if [ "${1:-}" = --undo ]; then
  rm -f /etc/kernel/{postinst.d,header_postinst.d}/nouveau-imac91
  for d in /usr/src/nouveau-imac91-*; do [ -d "$d" ] || continue; dkms remove "nouveau-imac91/${d##*imac91-}" --all || true; rm -r "$d"; done
  [ ! -e "$KEEP" ] || install -D -m 644 "$KEEP" "$HAND"
  depmod -a "$K"; modinfo -k "$K" -n nouveau; exit 0
fi
N=$(basename "$1" .tar.gz); V=${N##*imac91-}
[ ! -e "/usr/src/$N" ] || { echo "$N is already installed"; exit 1; }
tar -C /usr/src --no-same-owner -xzf "$1"
dkms add "nouveau-imac91/$V"
for d in postinst.d header_postinst.d; do install -m 755 "$HERE/kernel-hook" /etc/kernel/$d/nouveau-imac91; done
/etc/kernel/postinst.d/nouveau-imac91 "$K"
ls "/lib/modules/$K/updates/dkms/"nouveau.ko* >/dev/null 2>&1 || { echo "Build failed. The driver in use is unchanged"; exit 1; }
# Two copies in updates/ would compete, so set the one installed by hand aside
[ ! -e "$HAND" ] || { cp "$HAND" "$KEEP"; rm "$HAND"; }
depmod -a "$K"; dkms status; modinfo -k "$K" nouveau | grep -E '^(filename|srcversion)'
