# Report what is on the iMac's Mini DisplayPort. Needs root and the patched nouveau.
# Only reads: detect pins, connector state, and the display's EDID over each GPU I2C bus.
# The EDID read goes straight to the bus, so it works even if nouveau says "disconnected".
import fcntl, glob, os, subprocess, sys

I2C_SLAVE = 0x0703


def read(path, mode="r"):
    try:
        with open(path, mode) as f:
            return f.read()
    except OSError as e:
        return f"<{e.strerror}>" if mode == "r" else b""


def edid_over_i2c(dev):
    fd = os.open(dev, os.O_RDWR)
    try:
        fcntl.ioctl(fd, I2C_SLAVE, 0x50)
        os.write(fd, b"\0")
        return os.read(fd, 128)
    finally:
        os.close(fd)


def describe(edid):
    if edid[:8] != b"\x00\xff\xff\xff\xff\xff\xff\x00":
        return f"no EDID header, first bytes {edid[:8].hex()}"
    ok = "good" if sum(edid[:128]) % 256 == 0 else "BAD"
    names = [edid[o + 5:o + 18].split(b"\n")[0].decode("ascii", "replace")
             for o in (54, 72, 90, 108) if edid[o:o + 4] == b"\0\0\0\xfc"]
    return f"EDID found, checksum {ok}, name {names}"


print("kernel", os.uname().release)
print("nouveau", subprocess.run(["modinfo", "-n", "nouveau"], capture_output=True, text=True).stdout.strip(),
      "loaded srcversion", read("/sys/module/nouveau/srcversion").strip())

print("\n== pins")
pins = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pins.py")
subprocess.run([sys.executable, "-I", pins])

print("\n== connectors")
for c in sorted(glob.glob("/sys/class/drm/card*-*")):
    print(os.path.basename(c), read(c + "/status").strip(), "enabled=" + read(c + "/enabled").strip(),
          f"edid={len(read(c + '/edid', 'rb'))}B", "modes=" + ",".join(read(c + "/modes").split()[:4]))

print("\n== EDID on each nouveau I2C bus")
for d in sorted(glob.glob("/sys/bus/i2c/devices/i2c-*"), key=lambda p: int(p.rsplit("-", 1)[1])):
    name = read(d + "/name").strip()
    if not name.startswith("nvkm"):
        continue
    dev = "/dev/" + os.path.basename(d)
    try:
        print(dev, name, describe(edid_over_i2c(dev)))
    except OSError as e:
        print(dev, name, "no answer:", e.strerror)

print("\n== DisplayPort AUX (an active adapter answers here, a passive one can't)")
for dev in glob.glob("/dev/drm_dp_aux*"):
    try:
        fd = os.open(dev, os.O_RDONLY)
        print(dev, "DPCD", os.read(fd, 16).hex(" "))
        os.close(fd)
    except OSError as e:
        print(dev, "no answer:", e.strerror)
