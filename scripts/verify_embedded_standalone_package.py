#!/usr/bin/env python3
"""Read-only checksum/gating for a private AVR SVM30 release package.

Never deserializes a joblib file, opens a serial port, or uploads firmware.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private"
HEADER_SHA256 = "3c4589bb6d5b95b8eb20892adfebc45728d28f7abe00041a90baf0893851426b"
FIRMWARE_SHA256 = "6d6b45f0bfcfda0c14b9cd6de1e9a32479e92ab3ee1cccd8e69dce3d530eeba2"
SOURCE_MODEL_SHA256 = "d71e74a037860b0c7d7da241c448dcda65a2b736c343577a62307baed3cb1e33"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify() -> None:
    required = {
        "embedded_svm30_model.h": HEADER_SHA256,
        "svm30_standalone_firmware.hex": FIRMWARE_SHA256,
    }
    for filename, expected in required.items():
        path = PRIVATE / filename
        if not path.is_file():
            raise RuntimeError(f"MISSING_PRIVATE_ARTIFACT: {filename}")
        if sha256(path) != expected:
            raise RuntimeError(f"PRIVATE_ARTIFACT_HASH_MISMATCH: {filename}")

    manifest_path = PRIVATE / "embedded_svm30_manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError("MISSING_MODEL_MANIFEST")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (
        manifest.get("generated_header_sha256") != HEADER_SHA256
        or manifest.get("model_source_sha256") != SOURCE_MODEL_SHA256
        or manifest.get("n_features") != 30
        or manifest.get("n_support_vectors") != 125
        or manifest.get("no_external_pi_required_for_inference") is not True
    ):
        raise RuntimeError("MODEL_MANIFEST_MISMATCH")
    profile = (ROOT / "scripts/platformio_svm30_standalone.ini").read_text(
        encoding="utf-8"
    )
    for flag in (
        "-DENABLE_AVR_SVM30=1",
        "-DSMART_COFFEE_STANDALONE_SVM30=1",
        "-DENABLE_PI_RF30_RETURN=0",
    ):
        if flag not in profile:
            raise RuntimeError("STANDALONE_BUILD_FLAGS_MISMATCH")
    print("STANDALONE_SVM30_PRIVATE_PACKAGE_PASS", flush=True)
    print("inference=ATmega2560 features=30 support_vectors=125 external_pi=false")
    print("firmware_and_model_pinned=true serial_opened=false flash_written=false")


if __name__ == "__main__":
    verify()
