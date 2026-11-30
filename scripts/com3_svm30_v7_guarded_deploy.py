#!/usr/bin/env python3
"""Guarded COM3 A10KN6X9A V7-SVM30 deployment, never COM11.

Only the SHA-pinned, offline-tested 2026-11-30 firmware image is accepted.
Backup is isolated from COM3 historic/COM11 backup locations.
No sensor actuation, calibration, EEPROM/fuse/bootloader or Nextion TFT write.
"""
from __future__ import annotations

import json
import sys

import com11_svm30_guarded_deploy as verified

RELEASE = verified.ROOT / "private/nextion_v7_svm30_release_20261130"
IMAGE_FILENAME = "svm30_v7_integrated_atmega2560.hex"
IMAGE_SHA = "73bc806f416e8902bb4e7f91a5f60b8ef44b295f5668f0e9566aa3e4d07c47d5"
BUILD_ID = "standalone-svm30-v7-20261130"

verified.PORT = "COM3"
verified.SERIAL = "A10KN6X9A"
verified.PRIVATE = verified.ROOT / "private/com3_svm30_v7_deployment"
verified.HEX = RELEASE / IMAGE_FILENAME
verified.HEX_SHA = IMAGE_SHA
verified.IMAGE_BYTES = 50500
verified.APPROVAL = "I_APPROVE_COM3_A10KN6X9A_EMBEDDED_SVM30_V7_FLASH"


def check_release() -> None:
    file = RELEASE / "manifest.json"
    if not file.is_file():
        raise RuntimeError("V7_SVM30_RELEASE_MANIFEST_MISSING")
    m = json.loads(file.read_text(encoding="utf-8"))
    if (
        m.get("status") != "V7_EMBEDDED_SVM30_COMPILE_AND_SIMULATION_VERIFIED_NO_FLASH"
        or m.get("firmware_build_id") != BUILD_ID
        or m.get("mcu") != "ATmega2560"
        or m.get("lcd_model") != "NX4827T043_011"
        or m.get("flash_or_lcd_upload_performed") is not False
        or m.get("files_sha256", {}).get(IMAGE_FILENAME) != IMAGE_SHA
        or m.get("private_model_header_sha256") != verified.HEADER_SHA
        or not verified.HEX.is_file()
        or verified.sha(verified.HEX) != IMAGE_SHA
    ):
        raise RuntimeError("V7_SVM30_RELEASE_MANIFEST_MISMATCH")
    print("V7_SVM30_RELEASE_PINNED_PASS COM3 A10KN6X9A", flush=True)


if __name__ == "__main__":
    try:
        check_release()
        verified.main()
    except Exception as exc:
        print(f"STOP: {exc}", file=sys.stderr, flush=True)
        sys.exit(2)
