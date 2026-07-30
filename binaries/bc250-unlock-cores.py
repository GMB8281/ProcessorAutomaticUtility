#!/usr/bin/env python3
"""Silent BC-250 core unlock helper.

Enables the BC-250's two disabled CPU cores by writing the core presence
mask (SMN 0x0115A870) from 0x77 to 0xFF using queue 3 message 0x98.
Takes effect on the next reboot.

This version intentionally produces no stdout output and does not wait
for user interaction. It is meant to be called from systemd or run.sh.

Exit codes:
0  success or mask already 0xFF
1  not root
2  unexpected core presence mask
3  SMU message did not return success
4  mask did not read back as 0xFF
5  SMU mailbox timeout
6  cannot open PCI config space
7  unexpected I/O or Python error
"""

import os
import struct
import time

MASK_REG = 0x0115A870
MSG_WRITE_FF = 0x98
Q3_CMD, Q3_RSP, Q3_ARG = 0x03B10A20, 0x03B10A80, 0x03B10A88
DONE = {0x01, 0xFF, 0xFE, 0xFD, 0xFC}

if os.geteuid() != 0:
    raise SystemExit(1)

fd = None
try:
    try:
        fd = os.open("/sys/bus/pci/devices/0000:00:00.0/config", os.O_RDWR)
    except OSError:
        raise SystemExit(6)

    def smn_rd(reg):
        os.pwrite(fd, struct.pack("<I", reg), 0xB8)
        return struct.unpack("<I", os.pread(fd, 4, 0xBC))[0]

    def smu_rd(reg):
        os.pwrite(fd, struct.pack("<I", reg), 0xB8)
        return struct.unpack("<I", os.pread(fd, 4, 0xBC))[0]

    def smu_wr(reg, val):
        os.pwrite(fd, struct.pack("<I", reg), 0xB8)
        os.pwrite(fd, struct.pack("<I", val), 0xBC)

    def send(msg, arg, budget=5.0):
        end = time.monotonic() + budget
        while smu_rd(Q3_RSP) not in DONE and time.monotonic() < end:
            time.sleep(0.002)

        smu_wr(Q3_RSP, 0)
        smu_wr(Q3_ARG, arg)
        smu_wr(Q3_ARG + 4, 0)
        smu_wr(Q3_CMD, msg)

        end = time.monotonic() + budget
        while time.monotonic() < end:
            st = smu_rd(Q3_RSP)
            if st in DONE:
                return st
            time.sleep(0.002)

        raise SystemExit(5)

    before = smn_rd(MASK_REG)

    if before & 0xFF == 0xFF:
        raise SystemExit(0)

    if before & 0xFF != 0x77:
        raise SystemExit(2)

    st = send(MSG_WRITE_FF, MASK_REG)
    if st != 0x01:
        raise SystemExit(3)

    time.sleep(0.2)
    after = smn_rd(MASK_REG)
    if after & 0xFF != 0xFF:
        raise SystemExit(4)

    raise SystemExit(0)

except SystemExit:
    raise
except Exception:
    raise SystemExit(7)
finally:
    if fd is not None:
        try:
            os.close(fd)
        except OSError:
            pass