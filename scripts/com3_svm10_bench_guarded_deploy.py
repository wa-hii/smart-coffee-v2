#!/usr/bin/env python3
"""Explicit user-requested, EXPERIMENTAL 10-cycle firmware deploy to COM3 only.

Target: FT232RL COM3 / A10KN6X9A / ATmega2560 m2560 wiring bootloader.
This is not model release approval. Does not run the valve or Nextion upload.
Never erase EEPROM/fuses/bootloader; immutable SVM30 backup retained.
"""
from __future__ import annotations

import json
import sys

import com11_svm30_guarded_deploy as verified

RELEASE = verified.ROOT / "private/svm10_candidate/release_20261130"
FILENAME = "svm10_v7_candidate_atmega2560.hex"
SHA256 = "ae1b9652e3bb75813b36b29416f0deb60e4905b78996a5751914fa6500be57c4"
BUILD_ID = "standalone-svm10-v7-candidate-20261130"

# Isolated hardware, backup, and permission gates. COM11 is never selected.
verified.PORT = "COM3"
verified.SERIAL = "A10KN6X9A"
verified.PRIVATE = verified.ROOT / "private/com3_svm10_bench_deployment"
verified.HEX = RELEASE / FILENAME
verified.HEX_SHA = SHA256
verified.IMAGE_BYTES = 50618
verified.APPROVAL = "USER_REQUESTED_COM3_A10KN6X9A_SVM10_EXPERIMENTAL_FLASH_20261130"


def verify_experimental_release() -> None:
    manifest_path = RELEASE / "manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError("SVM10_PRIVATE_CANDIDATE_MANIFEST_MISSING")
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Explicit experimental flash is authorized by user's current request,
    # not by model validation. Never silently treat the candidate as approved.
    checks = [
        m.get("status") ==
        "SVM10_300_SAMPLE_RESEARCH_CANDIDATE_NOT_APPROVED_FOR_FLASH",
        m.get("build_id") == BUILD_ID,
        m.get("mcu") == "ATmega2560",
        m.get("nextion") == "NX4827T043_011",
        m.get("ai_cycles") == 10,
        m.get("ai_samples") == 300,
        m.get("ai_duration_seconds") == 300,
        m.get("model_features") == 30,
        m.get("model_retrained_for_10_cycles") is False,
        m.get("firmware_uploaded_to_com3_or_com11") is False,
        m.get("model_original_sha256") == verified.HEADER_SHA,
        m.get("files_sha256", {}).get(FILENAME) == SHA256,
        verified.HEX.is_file() and verified.sha(verified.HEX) == SHA256,
    ]
    if not all(checks):
        raise RuntimeError("SVM10_CANDIDATE_IMAGE_MANIFEST_MISMATCH")
    print("RESEARCH_CANDIDATE_NOT_PRODUCTION_APPROVED", flush=True)
    print("COM3_EXPERIMENTAL_SVM10_EXACT_IMAGE_PASS", flush=True)


if __name__ == "__main__":
    try:
        verify_experimental_release()
        verified.main()
    except Exception as exc:
        print(f"STOP: {exc}", file=sys.stderr, flush=True)
        sys.exit(2)
