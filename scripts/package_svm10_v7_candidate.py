#!/usr/bin/env python3
"""Create an unflashable-by-default SVM10 candidate package, with evidence.

Packaging never contacts COM, Nextion, Pi, or actuators, and refuses overwrite.
SVM coefficients are the *original* 30-cycle model, evaluated using 10 cycles.
The genuinely retrained 10-cycle model scored poorly, so is NOT installed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

from intelhex import IntelHex

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private/svm10_candidate"
TARGET = PRIVATE / "release_20261130"
BUILD = ROOT / ".pio/build/svm10_v7_candidate/firmware.hex"
MODEL = ROOT / "private/embedded_svm30_model.h"
V7 = ROOT / "private/nextion_v7_svm30_release_20261130"
TFT = V7 / "RoastSense_NX4827T043_011_V7_SVM30.tft"
AUDIT = PRIVATE / "audit_199_original_svm30_truncated10.json"
RETRAIN = PRIVATE / "retrained_a_b/manifest.json"
EXPECTED_HEADER_SHA = "3c4589bb6d5b95b8eb20892adfebc45728d28f7abe00041a90baf0893851426b"
EXPECTED_TFT_SHA = "75589f599893c5300fbedcd1e6f9e2395d004934d846d54c5bd4efb2b4b2e64e"


def sha(file: Path):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def main():
    if TARGET.exists():
        raise FileExistsError("CANDIDATE_ALREADY_PACKAGED_REFUSE_OVERWRITE")
    if (sha(MODEL) != EXPECTED_HEADER_SHA or sha(TFT) != EXPECTED_TFT_SHA
            or not BUILD.is_file()):
        raise RuntimeError("SVM10_PINNED_MODEL_TFT_OR_HEX_MISSING")
    exe = bytes(IntelHex(str(BUILD)).tobinarray())
    if b"standalone-svm10-v7-candidate-20261130" not in exe:
        raise RuntimeError("HEX_NOT_THE_10CYCLE_BUILD")
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    retrain = json.loads(RETRAIN.read_text(encoding="utf-8"))
    if (audit["golden_30cycle_parity_pass_count"] != 199
            or audit["new_inference_cycles"] != 10
            or audit["samples_used_per_test"] != 300
            or retrain["n_training"] != 133
            or retrain["n_holdout"] != 66):
        raise RuntimeError("SVM10_AUDIT_EVIDENCE_INVALID")
    TARGET.mkdir(parents=True)
    files = {
        "svm10_v7_candidate_atmega2560.hex": BUILD,
        "RoastSense_NX4827T043_011_V7.tft": TFT,
    }
    for name, src in files.items():
        dst = TARGET / name
        shutil.copy2(src, dst)
        if sha(dst) != sha(src):
            raise RuntimeError(f"PACKAGE_COPY_MISMATCH:{name}")
    manifest = {
        "status": "SVM10_300_SAMPLE_RESEARCH_CANDIDATE_NOT_APPROVED_FOR_FLASH",
        "mcu": "ATmega2560", "nextion": "NX4827T043_011",
        "build_id": "standalone-svm10-v7-candidate-20261130",
        "take_data_cycles": 30, "ai_cycles": 10,
        "purging_seconds": 25, "collecting_seconds": 5,
        "ai_samples": 300, "ai_duration_seconds": 300,
        "model_features": 30,
        "model_coefficients": "unchanged pretrained 30-cycle SVM",
        "model_original_sha256": EXPECTED_HEADER_SHA,
        "model_retrained_for_10_cycles": False,
        "cohort_c_is_not_a_validated_holdout_for_original_user_supplied_model": True,
        "research_predictions_changed": audit["prediction_flip_count"],
        "research_samples": 199,
        "research_all_balanced_accuracy": audit["all"]["svm10_truncated"]["balanced_accuracy"],
        "research_medium_recall_group_c": audit["by_cohort"]["c"]["svm10_truncated"]["recall"]["medium"],
        "retrained_10cycle_model_rejected": True,
        "retrained_10cycle_balanced_accuracy_group_c": retrain["heldout_c_once"]["balanced_accuracy"],
        "data_source": "pinned historical 30-cycle recordings, first 300 rows per sample",
        "physical_testing_completed": False,
        "firmware_uploaded_to_com3_or_com11": False,
        "tft_uploaded": False,
        "pending": ["retrain/validate on representative 10-cycle samples",
                    "check device power/valve and LCD model",
                    "supervised prospective test before promotion"],
        "files_sha256": {name: sha(TARGET / name) for name in files},
    }
    (TARGET / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print("SVM10_RESEARCH_PACKAGE_COMPILE_ONLY_PASS")
    print(f"FOLDER={TARGET}")
    print(f"IMAGE_SHA256={manifest['files_sha256']['svm10_v7_candidate_atmega2560.hex']}")


if __name__ == "__main__":
    main()
