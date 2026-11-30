#!/usr/bin/env python3
"""Package a SHA-pinned, compile-only V7 TFT + embedded SVM30 release.

The original V7 editor assets are read-only. The package is PRIVATE,
never flashed/uploaded to an LCD or MCU, and cannot overwrite existing
backup/firmware files. UI/transport simulations run before packaging.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil

from intelhex import IntelHex
from test_nextion_v7_integration import verify


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "private/nextion_v7_svm30_release_20261130"
EXPECTED_HMI = "709cde6dce86b0d425c0072490d66abe29b8c61e3270bc522f7d81ab7b687e7e"
EXPECTED_TFT = "75589f599893c5300fbedcd1e6f9e2395d004934d846d54c5bd4efb2b4b2e64e"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hmi", required=True, type=Path)
    parser.add_argument("--tft", required=True, type=Path)
    parser.add_argument("--sim-qa", type=Path)
    parser.add_argument("--cancel-qa", type=Path)
    args = parser.parse_args()
    firmware = ROOT / ".pio/build/svm30_standalone/firmware.hex"
    model = ROOT / "private/embedded_svm30_model.h"
    if not firmware.is_file() or not model.is_file():
        raise RuntimeError("BUILD_AND_PRIVATE_MODEL_REQUIRED")
    build_id = b"standalone-svm30-v7-20261130"
    image_bytes = bytes(IntelHex(str(firmware)).tobinarray())
    if build_id not in image_bytes:
        raise RuntimeError("REBUILT_FIRMWARE_LACKS_V7_BUILD_ID")
    if sha(args.hmi) != EXPECTED_HMI or sha(args.tft) != EXPECTED_TFT:
        raise RuntimeError("V7_HMI_TFT_DIGEST_DRIFT")
    verify(args.hmi, args.tft, args.sim_qa, args.cancel_qa)
    if OUTPUT.exists():
        raise RuntimeError("RELEASE_ALREADY_EXISTS_NO_OVERWRITE")
    OUTPUT.mkdir(parents=True)
    files = {
        "RoastSense_NX4827T043_011_V7_SVM30.HMI": args.hmi,
        "RoastSense_NX4827T043_011_V7_SVM30.tft": args.tft,
        "svm30_v7_integrated_atmega2560.hex": firmware,
    }
    for filename, source in files.items():
        dest = OUTPUT / filename
        shutil.copyfile(source, dest)
        if sha(dest) != sha(source):
            raise RuntimeError(f"RELEASE_COPY_CHECKSUM_MISMATCH: {filename}")
    manifest = {
        "status": "V7_EMBEDDED_SVM30_COMPILE_AND_SIMULATION_VERIFIED_NO_FLASH",
        "lcd_model": "NX4827T043_011",
        "mcu": "ATmega2560",
        "profile": "firmware/atmega2560-svm30",
        "firmware_build_id": "standalone-svm30-v7-20261130",
        "ai_test_seconds": 900,
        "sensors": {
            "waveform_s0": {
                "page": "pTestRun",
                "component_id": 10,
                "channels": ["TGS822", "TGS2602", "TGS816", "MQ8"],
                "refresh_limit_hz": 1,
            },
        },
        "uses_raspberry_pi_for_inference": False,
        "includes_csv_storage": False,
        "flash_or_lcd_upload_performed": False,
        "files_sha256": {name: sha(OUTPUT / name) for name in files},
        "private_model_header_sha256": sha(model),
        "test_type": "offline AVR build + native UART simulation + saved Nextion Editor V7 replay",
        "physical_test_pending": True,
    }
    (OUTPUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print("PRIVATE_V7_SVM30_RELEASE_PACKAGE_PASS", OUTPUT)
    print(json.dumps(manifest["files_sha256"], sort_keys=True))


if __name__ == "__main__":
    main()
