# Read-only view of the GeForce 9400M's port-detect state. Never writes to the chip.
import mmap,os,struct
f=os.open('/sys/bus/pci/devices/0000:03:00.0/resource0',os.O_RDONLY|os.O_SYNC)
m=mmap.mmap(f,0x10000,mmap.MAP_SHARED,mmap.PROT_READ)
rd=lambda a: struct.unpack_from('<I',m,a)[0]
g=rd(0xe104)
print("chip id %08x  gpio e104=%08x"%(rd(0),g))
print("hotplug pin (GPIO1)      =",int(bool(g&(4<<4))))
print("adapter-type pin (GPIO7) =",int(bool(g&(4<<28))))
for c in range(4):
    s=rd(0xe4e8+c*0x50); print("AUX ch%d stat=%08x sink-detect=%d"%(c,s,bool(s&0x10000000)))
