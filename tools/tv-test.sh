#!/bin/bash
# Force DP-1 on without a hotplug signal, mirror the screen to it at 1080p for
# 90 seconds, then restore. Run in a terminal on the iMac's own X11 desktop.
export DISPLAY=${DISPLAY:-:0}
HERE=$(cd "$(dirname "$0")" && pwd)
C=/sys/class/drm/card1-DP-1
[ -e "$C/status" ] || { echo "No DP-1 connector: is the patched nouveau loaded?"; exit 1; }
sudo -v || exit 1
restore() {
  xrandr --output DP-1 --off
  sudo sh -c "echo detect > $C/status"
  xrandr --delmode DP-1 tv1080 2>/dev/null
  xrandr --rmmode tv1080 2>/dev/null
  xrandr --output LVDS-1 --mode 1920x1200 --primary --pos 0x0
}
trap restore EXIT
trap 'exit 130' INT TERM HUP
sudo sh -c "echo on > $C/status"; sleep 2
xrandr --newmode tv1080 148.50 1920 2008 2052 2200 1080 1084 1089 1125 +hsync +vsync
xrandr --addmode DP-1 tv1080
xrandr --output DP-1 --mode tv1080 --same-as LVDS-1
echo ">>> Look at the TV now: the test runs for 90 seconds <<<"
sudo python3 -I "$HERE/pins.py" | head -4
sleep 90
