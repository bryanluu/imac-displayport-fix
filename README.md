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
| Picture on an external display | **Yes**, on a TV through a passive HDMI adapter |
| Stable at 1280x720, 60 Hz | Yes, with Xfce's desktop effects off ([why](#desktop-effects-make-the-picture-glitch)) |
| Stable at 1920x1080, 60 Hz | No, the picture flickers, even with the effects off |
| Stable at 1920x1080, 30 Hz | Probably: no glitches in 20 seconds, but not tested with the iMac busy |
| Sound over HDMI | No, see below |

The adapter that works is a UGREEN Mini DisplayPort to HDMI one, model MD112. It's passive: the TV's
EDID is read over plain I2C, nothing answers on the AUX channel, and nouveau drives the port's TMDS
output. An older, unbranded adapter never passed on the TV's hotplug signal, and gave no picture.

At 60 Hz, 1080p sends data twice as fast as 720p (148.5 against 74.25 MHz). In 20 seconds it glitched about
10 times with Xfce's desktop effects off, and 45 with them on (and a page loading). Whether the GPU, the
adapter or the cable is the limit is untested. At 30 Hz it's no faster than 720p, but movement is choppier.

The iMac has no HDMI sound device: when all four codec addresses are asked directly, only its Realtek
chip answers.

Tested with Linux Mint 22.3 and Ubuntu kernels 7.0.0-44-generic and
7.0.0-56-generic.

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

This only decides which output provides the connector's events. Both stay available for the picture, so
passive adapters work. From reading the source, an active adapter may not: nouveau checks TMDS first,
and stops there once it sees a hotplug signal. That is untested.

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

## Rebuild for new kernels

A kernel update brings back the unpatched driver. `dkms/` rebuilds the patched one for each new
**7.0.0** kernel. Other series are skipped, as the driver's source has to match, and use the stock driver.

```
dkms/make-source.sh     # makes the package in build/dkms, with podman
dkms/test.sh good       # installs a kernel in a container, and checks the driver is built
dkms/test.sh broken     # checks that a failed build doesn't break the kernel update
```

Copy `dkms/install.sh`, `dkms/kernel-hook` and the package to the iMac, then:

```
sudo ./install.sh nouveau-imac91-7.0.0.56.56.tar.gz
```

To undo:

```
sudo ./install.sh --undo
```

It uses its own kernel hook, not DKMS's `AUTOINSTALL`. With that, a failed build made the whole kernel
update fail in our test.

## Tools

All are specific to this iMac.

- `tools/probe.py`: shows what is on the port: pins, connector state, EDID and AUX. Only reads, needs root.
- `tools/pins.py`: reads the port's detect pins straight from the GPU. Read-only, needs root.
- `tools/tv-test.sh`: forces `DP-1` on for 90 seconds, then restores the display.

Connect and disconnect adapters with the iMac shut down. Ours cut out once while an adapter was
being plugged in.

## Desktop effects make the picture glitch

With Xfce's desktop effects (compositing) on, part of the TV's picture lost a colour for about a frame, up to twice a
second while a heavy web page loaded. The iMac's own screen was fine.

| Loading the same page, 20 seconds each | Glitches seen on video |
|---|---|
| Effects on | about 25, then 6 |
| Effects off | 0, then 0 |

The camera wasn't on the TV for all of each part. A slower 720p mode didn't help, and neither the processor's sleep
and speed changes nor Brave's graphics acceleration was the cause. It may be how nouveau switches between finished
pictures, but that isn't proven. To turn the effects off by hand:

```bash
xfconf-query -c xfwm4 -p /general/use_compositing -s false
```

## Turn the display on and off with the TV

A TV can look connected over HDMI even when it's off, so the desktop stays extended onto it. For a Samsung
smart TV on the same network, `tv/tv-display.py` asks the TV itself, and turns the display on and off with it.
It also keeps the display at 1280x720, which Xfce doesn't do by itself. Tested with one
TV, a QA55Q60B from 2022.

```
tv/install.sh AA:BB:CC:DD:EE:FF    # the TV's Wi-Fi address
```

It starts at login, and needs `xrandr`, `wmctrl` and Python 3. To see what it's doing:

```
journalctl --user -t tv-display
```

- If the TV drops off the network, its display still comes on when the TV does, but doesn't go off with it. Check the
  TV's Wi-Fi if that happens.
- It can't tell which input the TV is on, so the display is on whenever the TV is.
- Jump Desktop puts the displays back as they were when it disconnects, which can turn the TV's display off. The
  script notices, as the main screen's size changes too, and corrects it.
- Xfce's pop-up for new displays can save 1080p again, so the installer turns that off.
- It turns the desktop effects off for good, as [they make the picture glitch](#desktop-effects-make-the-picture-glitch).
  Turning them back on whenever the TV was off wasn't worth it: under the screensaver, it hid the lock screen.
- To undo: `tv/install.sh --undo`

## Licence

[MIT](LICENSE). The patch changes `uconn.c` in the Linux kernel, which is also under the MIT licence,
copyright 2021 Red Hat Inc.
