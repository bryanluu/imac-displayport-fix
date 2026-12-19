# iMac9,1 Mini DisplayPort on Linux (nouveau)

On a 2009 iMac (iMac9,1, GeForce 9400M / MCP79), nouveau never creates a connector for the
external Mini DisplayPort port. `xrandr` shows only `LVDS-1`: there is no `DP-1`, not even
"disconnected", and nothing in the kernel log says why.

This repo has a small nouveau patch that brings `DP-1` back.

## Status

| | |
|---|---|
| `DP-1` appears with the patch | Yes, tested on one iMac9,1 |
| Built-in display still works | Yes |
| Output can be switched on (1080p) | Yes, when forced, with no kernel errors |
| Picture on an external display | **Not yet** |

The only adapter tried so far is an old, unbranded Mini DisplayPort to HDMI one. The iMac sees the
adapter, but no hotplug signal arrives from the TV, and the TV stayed blank when the output was
forced on. The adapter is the main suspect. A new one is on order.

Tested with Linux Mint 22.3 and Ubuntu kernel 7.0.0-44-generic.

## Cause

The iMac's video BIOS lists two outputs on the external connector: TMDS (HDMI/DVI) first, then
DisplayPort.

1. `nouveau_connector_create()` registers a DP IRQ event for every DisplayPort connector. If that
   fails, it deletes the connector without logging anything.
2. `nvkm_uconn_uevent()` handles that request using the first output it finds on the connector. Here
   that is the TMDS one, which has no AUX channel, so it returns `-EINVAL`.

Mainline commit [`2b5d1c29f6c4`](https://github.com/torvalds/linux/commit/2b5d1c29f6c4) (v6.5)
introduced this. The code before it skipped outputs without an AUX channel. From reading the source,
mainline v6.8, v6.14 and v7.0 have the same check. Other machines whose video BIOS lists TMDS before
DisplayPort on one connector may be affected too, but that is untested.

## Fix

[`patches/0001-nouveau-prefer-DP-outp-for-connector-events.patch`](patches/0001-nouveau-prefer-DP-outp-for-connector-events.patch)
makes `nvkm_uconn_uevent()` prefer the DisplayPort output when several share a connector.

It has not been submitted upstream or reviewed by the nouveau developers.

## Build

Needs `podman`. Builds a stock and a patched module in an Ubuntu 24.04 container:

```
./build-module.sh [kernel-release] [package-version]
```

The defaults are `7.0.0-44-generic` and `7.0.0-44.44~24.04.1`. The kernel must match yours exactly,
and the script only handles the `linux-hwe-7.0` source package.

## Install

**At your own risk.** Keep a second kernel installed that you can boot if the screen stays black.
The module is unsigned, so it will not load with Secure Boot enforced.

```
sudo install -m 644 build/nouveau-patched.ko /lib/modules/$(uname -r)/updates/nouveau.ko
sudo depmod -a
modinfo -n nouveau    # should print .../updates/nouveau.ko
sudo reboot
```

If your initramfs contains nouveau, it must be rebuilt too. The original module is left in place.
A kernel update brings back the unpatched driver.

To undo:

```
sudo rm /lib/modules/$(uname -r)/updates/nouveau.ko
sudo depmod -a
sudo reboot
```

## Tools

Both are specific to this iMac.

- `tools/pins.py`: reads the port's detect pins straight from the GPU. Read-only, needs root.
- `tools/tv-test.sh`: forces `DP-1` on for 90 seconds, then restores the display.

Connect and disconnect adapters with the iMac shut down. Ours cut out once while an adapter was
being plugged in.
