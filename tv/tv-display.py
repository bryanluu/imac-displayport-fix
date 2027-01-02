#!/usr/bin/env python3
"""Turn the TV's extended display on and off with the TV.

The TV looks connected over HDMI even when it's off, so this asks the TV itself, over the home network.
It only acts when the TV's state changes, so a display you switch by hand stays that way until then.
Jump Desktop changes the main screen's size, and puts all the displays back as they were when it disconnects.
So this also acts when that size changes.
While the display is on, it also keeps it at 1280x720, as 1080p flickers. It never changes the saved
display settings.

If the TV can't be reached, for example because it lost its Wi-Fi, the HDMI signal still shows when it turns on.
The display then stays on until the TV can be reached again, as nothing shows when it turns off.

Usage: tv-display.py [--mac ADDRESS] [--fake FILE]
  --mac ADDRESS: the TV's Wi-Fi address. Otherwise it's read from ~/.config/tv-display
  --fake FILE: for testing, read the TV's state (on, off, silent or unknown) from FILE
"""
import argparse, atexit, fcntl, http.client, json, os, re, signal, socket, subprocess, sys, threading, time, urllib.request

OUTPUT, MAIN, MODE, RATE = "DP-1", "LVDS-1", "1280x720", "60"
OFF_AFTER = 30     # seconds the TV has to be off for
CHECK_EVERY = 5
LOOK_AGAIN = 3     # how many checks to keep an eye on the display for, after the main screen changes
SEARCH_EVERY = 60  # look for the TV on the whole network this often, or when HDMI changes

hdmi_changed = threading.Event()  # look for the TV again
tv_woke = threading.Event()       # the HDMI signal only changes when the TV turns on


def say(*words):
    print(time.strftime("%F %T"), *words, flush=True)


def run(*cmd, timeout=20):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def watch_hdmi():
    p = subprocess.Popen(["udevadm", "monitor", "--kernel", "--subsystem-match=drm"],
                         stdout=subprocess.PIPE, text=True)
    atexit.register(p.terminate)
    for line in p.stdout:
        if " change " in line:
            say("HDMI signal changed")
            hdmi_changed.set()
            tv_woke.set()


class TV:
    def __init__(self, mac):
        self.mac, self.ip, self.searched = mac.lower(), None, 0

    def ask(self):
        """on, off, or None if it doesn't answer"""
        try:
            with urllib.request.urlopen(f"http://{self.ip}:8001/api/v2/", timeout=2) as r:
                device = json.load(r)["device"]
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            return None
        if device.get("wifiMac", self.mac).lower() != self.mac:
            return None  # another device has that address now
        return "on" if device.get("PowerState") == "on" else "off"

    def search(self):
        """Nudge every address, then see which one belongs to the TV"""
        self.searched = time.monotonic()
        m = re.search(r"src (\d+\.\d+\.\d+\.)\d+", run("ip", "-4", "route", "get", "1.1.1.1").stdout)
        if not m:
            return
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for i in range(1, 255):
                try:
                    s.sendto(b"", (m[1] + str(i), 9))
                except OSError:
                    pass
        time.sleep(2)
        for line in run("ip", "-4", "neigh").stdout.splitlines():
            if self.mac in line.lower() and "FAILED" not in line:
                self.ip = line.split()[0]

    def state(self):
        state = self.ask() if self.ip else None
        if state is None and (hdmi_changed.is_set() or time.monotonic() - self.searched > SEARCH_EVERY):
            hdmi_changed.clear()
            self.search()
            state = self.ask() if self.ip else None
        if state is None:
            # Only believe the TV is gone if the rest of the network is there
            m = re.search(r"default via (\S+)", run("ip", "-4", "route").stdout)
            up = m and run("ping", "-c3", "-i0.3", "-W2", m[1]).returncode == 0
            state = "silent" if up else "unknown"
        return state


def display_is_on():
    """True, False, or None if the output isn't there"""
    r = run("xrandr", "--current")
    m = re.search(rf"^{OUTPUT} connected( primary)?( \d+x\d+\+)?", r.stdout, re.M)
    return None if r.returncode or not m else bool(m[2])


def main_size():
    """The size of the iMac's own screen, or None if it can't tell"""
    m = re.search(rf"^{MAIN} connected(?: primary)? (\d+x\d+)\+", run("xrandr", "--current").stdout, re.M)
    return m and m[1]


def fix_mode():
    """Xfce can bring the display back at 1080p, which flickers, so go back to the mode that works"""
    m = re.search(rf"^{OUTPUT} connected(?: primary)? (\d+x\d+)\+", run("xrandr", "--current").stdout, re.M)
    if m and m[1] != MODE:
        r = run("xrandr", "--output", OUTPUT, "--mode", MODE, "--rate", RATE, "--right-of", MAIN)
        say(f"changed {m[1]} back to {MODE}" if r.returncode == 0 else f"couldn't change the mode: {r.stderr.strip()}")


def switch(on):
    if display_is_on() in (None, on):
        return say(f"display already {'on' if on else 'off, or not there'}")
    want = ["--mode", MODE, "--rate", RATE, "--right-of", MAIN] if on else ["--off"]
    r = run("xrandr", "--output", OUTPUT, *want)
    ok = r.returncode == 0 and display_is_on() == on
    say(f"display turned {'on' if on else 'off'}" if ok else f"couldn't switch the display: {r.stderr.strip()}")
    if ok and not on:
        time.sleep(2)  # let the window manager finish first
        rescue_windows()


def rescue_windows():
    """The window manager leaves windows from the TV at the screen's edge, so bring them fully into view"""
    m = re.search(rf"^{MAIN} connected.*? (\d+)x(\d+)\+0\+0", run("xrandr", "--current").stdout, re.M)
    if not m:
        return
    width, height = int(m[1]), int(m[2])
    for line in run("wmctrl", "-lG").stdout.splitlines():
        window, desktop, x, y, w, h = line.split()[:6]
        x, y, w, h = int(x), int(y), int(w), int(h)
        if desktop != "-1" and x + w > width + 10 and x + w / 2 > width - 100:
            x, y = max(0, (width - w) // 2), max(0, min(y, height - h - 60))
            run("wmctrl", "-i", "-r", window, "-e", f"0,{x},{y},-1,-1")
            say("moved a window back onto the main screen")


def look_after_mode():
    """Xfce turns the display on by itself, at 1080p, as soon as the TV appears. This runs beside the checks on the TV,
    as those can take many seconds just then."""
    while True:
        fix_mode()
        time.sleep(1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mac")
    p.add_argument("--fake")
    a = p.parse_args()
    os.environ.setdefault("DISPLAY", ":0")
    lock = open(f"{os.environ.get('XDG_RUNTIME_DIR', '/tmp')}/tv-display{os.environ['DISPLAY']}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("already running")
    if not a.mac:
        with open(os.path.expanduser("~/.config/tv-display")) as f:
            a.mac = f.read().strip()
    tv = TV(a.mac)
    say("started")
    threading.Thread(target=watch_hdmi, daemon=True).start()
    threading.Thread(target=look_after_mode, daemon=True).start()
    acted = last = off_since = None
    by_hdmi = False  # the display was turned on by the HDMI signal, and the TV hasn't answered since
    no_desktop = 0
    size, look_again = main_size(), 0
    while True:
        no_desktop = no_desktop + 1 if run("xrandr", "--current").returncode else 0
        if no_desktop == 3:
            return say("the desktop has closed, stopping")
        if a.fake:
            with open(a.fake) as f:
                state = f.read().strip()
        else:
            state = tv.state()
        woke = tv_woke.is_set()
        tv_woke.clear()
        if state == "on" and (woke or last == "off"):
            acted = None  # it may have been off too briefly for us to act
        if state != last:
            say("TV:", state)
            last = state
        if state in ("silent", "unknown") and woke:
            say("the TV turned on, but isn't answering on the network")
            switch(True)
            acted, by_hdmi = "on", True
        now = main_size()
        if now and now != size:
            say(f"the main screen changed from {size} to {now}")
            size, look_again = now, LOOK_AGAIN
        if look_again:
            look_again -= 1
            if acted and display_is_on() is (acted != "on"):
                switch(acted == "on")
        if state == "on":
            off_since, by_hdmi = None, False
            if acted != "on":
                switch(True)
                acted = "on"
        elif state == "off" or state == "silent" and not by_hdmi:
            off_since = off_since or time.monotonic()
            if acted != "off" and time.monotonic() - off_since >= OFF_AFTER:
                switch(False)
                acted = "off"
        else:
            off_since = None  # can't tell, so leave the display alone
        time.sleep(CHECK_EVERY)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # so that udevadm is stopped too
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
