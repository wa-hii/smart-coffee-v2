#!/usr/bin/env python3
"""Pin the audited SVM30 backup/upload procedure to COM3 FT232RL A10KN6X9A.

This does not select any other FT232RL devices, Raspberry Pi, or COM11.
The protected bootloader, EEPROM, fuse and lock bits are never written.
"""

from __future__ import annotations

import sys

import com11_svm30_guarded_deploy as verified

# These values must remain independent for the two physical PCB devices.
verified.PORT = "COM3"
verified.SERIAL = "A10KN6X9A"
verified.PRIVATE = verified.ROOT / "private/com3_svm30_deployment"
verified.APPROVAL = "I_APPROVE_COM3_A10KN6X9A_EMBEDDED_SVM30_FLASH"


if __name__ == "__main__":
    try:
        verified.main()
    except Exception as exc:
        print(f"STOP: {exc}", file=sys.stderr, flush=True)
        sys.exit(2)
