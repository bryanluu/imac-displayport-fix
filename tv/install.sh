#!/bin/bash
# Run on the iMac, as yourself: install.sh TV_WIFI_ADDRESS   or   install.sh --undo
# Starts tv-display.py at each login to Xfce. It changes nothing outside your home folder.
set -euo pipefail
bin=~/.local/bin/tv-display; entry=~/.config/autostart/tv-display.desktop; conf=~/.config/tv-display
note=~/.cache/tv-display-effects # there if the script turned the desktop effects off
popup() { xfconf-query -c displays -p /Notify "$@"; } # 0: do nothing, 1: show the pop-up
if [ "${1:-}" = --undo ]; then
  pkill -f "^python3 -u $bin" || true
  rm -f "$bin" "$entry" "$conf"; popup -s 1
  if [ -e "$note" ]; then xfconf-query -c xfwm4 -p /general/use_compositing -s true; rm "$note"; fi
  echo "Removed. If the TV's display is off, turn it on in Xfce's Display settings"; exit 0
fi
[[ "${1:-}" =~ ^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$ ]] || { echo "Usage: $0 TV_WIFI_ADDRESS, such as AA:BB:CC:DD:EE:FF" >&2; exit 1; }
for c in python3 xrandr wmctrl xfconf-query systemd-cat; do command -v "$c" >/dev/null || { echo "Install $c first" >&2; exit 1; }; done
mkdir -p ~/.local/bin ~/.config/autostart
install -m 755 "$(dirname "$0")/tv-display.py" "$bin"
echo "$1" > "$conf"
cat > "$entry" <<D
[Desktop Entry]
Type=Application
Name=TV display
Comment=Turn the TV's display on and off with the TV
Exec=systemd-cat -t tv-display python3 -u $bin
OnlyShowIn=XFCE;
Terminal=false
D
popup -n -t int -s 0
echo "Installed. It starts at the next login"
