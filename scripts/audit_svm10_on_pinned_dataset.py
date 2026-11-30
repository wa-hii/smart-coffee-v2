#!/usr/bin/env python3
"""Read-only, SHA-pinned 10-cycle evaluation against historical 30-cycle SVM.

199 full 900-row recordings must match the previously validated gold SHA256.
Use the first 300 valid rows without retraining the original 30-cycle model;
this audit measures distribution shift, NOT a prospective accuracy guarantee.
No COM port, valve, EEPROM, uploading, nor original-file modifications.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("dark", "light", "medium")
ADC = ("adc_tgs822", "adc_mq135", "adc_mq3", "adc_tgs2611",
       "adc_tgs2620", "adc_tgs2600", "adc_tgs2602", "adc_mq8",
       "adc_tgs813", "adc_tgs816")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_native(exe: Path, cycles: int) -> None:
    cmd = ["g++", "-std=c++11", "-O2", "-DENABLE_AVR_SVM30=1",
           f"-DEMBEDDED_SVM_CYCLES={cycles}", "-Isrc",
           "scripts/tests/svm10_native_replay.cpp",
           "src/embedded_svm30_features.cpp",
           "src/embedded_svm30_classifier.cpp",
           "-o", str(exe)]
    subprocess.run(cmd, cwd=ROOT, check=True, timeout=65)


def native(exe: Path, records: list[str], limit: int) -> dict:
    r = subprocess.run([str(exe)], input="\n".join(records[:limit]) + "\n",
                       text=True, capture_output=True, timeout=18)
    if r.returncode:
        raise RuntimeError(f"native_exit_{r.returncode}:{r.stderr[:100]}")
    return json.loads(r.stdout)


def metrics(rows: list[dict], field: str) -> dict:
    valid = [r for r in rows if r[field] in LABELS]
    mat = [[sum(r["label"] == y and r[field] == p for r in valid)
            for p in LABELS] for y in LABELS]
    recall = {label: mat[i][i] / sum(mat[i]) if sum(mat[i]) else None
              for i, label in enumerate(LABELS)}
    precision = {label: mat[i][i] / sum(row[i] for row in mat)
                 if sum(row[i] for row in mat) else 0.0
                 for i, label in enumerate(LABELS)}
    f1 = {label: 2 * (precision[label] * recall[label]) /
          (precision[label] + recall[label]) if
          (recall[label] is not None and
           precision[label] + recall[label]) else 0.0
          for label in LABELS}
    return {
        "n": len(valid),
        "accuracy": sum(r["label"] == r[field] for r in valid) / len(valid),
        "balanced_accuracy": sum(recall.values()) / 3,
        "macro_f1": sum(f1.values()) / 3,
        "recall": recall, "labels": list(LABELS), "confusion": mat,
        "predicted_counts": dict(Counter(r[field] for r in valid)),
    }


def run(source: Path, output: Path) -> None:
    gold = json.loads((ROOT / "private/svm30_golden_full199_sklearn172.json")
                      .read_text(encoding="utf-8"))
    assert gold["status"] == "B1_B2_B3_NATIVE_GOLDEN_PARITY"
    assert len(gold["cases"]) == 199
    if output.exists():
        raise FileExistsError("REVIEW_SVM10_REPORT_EXISTING_WILL_NOT_OVERWRITE")
    output.parent.mkdir(parents=True, exist_ok=True)
    ten = output.parent / "svm10_candidate_native.exe"
    thirty = output.parent / "svm30_reference_native.exe"
    build_native(ten, 10)
    build_native(thirty, 30)
    checks = []
    for i, case in enumerate(gold["cases"], 1):
        path = source / "data/dataset sorting" / case["cohort"] / "kept" / case["filename"]
        if not path.is_file() or sha(path) != case["sha256"]:
            raise RuntimeError(f"DATASET_SHA256_MISMATCH:{case['filename']}")
        with path.open(newline="", encoding="utf-8-sig") as handle:
            readings = list(csv.DictReader(handle))
        if len(readings) != 900:
            raise RuntimeError("DATASET_NOT_900_ROWS")
        lines = []
        for k, row in enumerate(readings):
            expect_cycle = k // 30 + 1
            expect_phase = "purging" if (k % 30) < 25 else "collecting"
            expect_index = k % 30 + 1 if expect_phase == "purging" else k % 30 - 24
            if (int(row["run_id"]) != expect_cycle or row["phase"] != expect_phase
                    or int(row["sample_idx"]) != expect_index):
                raise RuntimeError("INVALID_PHASE_SEQUENCE")
            fields = [str(expect_cycle), "0" if expect_phase == "purging" else "1",
                      str(expect_index)]
            values = [int(float(row[key])) for key in ADC]
            if any(v < 0 or v > 32767 for v in values):
                raise RuntimeError("ADC_VALUE_OUT_OF_RANGE")
            fields += [str(v) for v in values]
            lines.append(" ".join(fields))
        pred30 = native(thirty, lines, 900)
        if pred30["roast"] != case["avr_float32_simulation_prediction"]:
            raise AssertionError(f"30_CYCLE_GOLDEN_PARITY_FAIL:{case['filename']}")
        pred10 = native(ten, lines, 300)
        checks.append({
            "filename": case["filename"], "cohort": case["cohort"],
            "label": case["source_roast_label_not_used_as_input"],
            "pred30": pred30["roast"], "pred10": pred10["roast"],
            "changed": pred30["roast"] != pred10["roast"],
            # Kept exclusively in a Git-ignored private audit for fitting
            # a fresh 10-cycle candidate on cohort a+b (never cohort c).
            "features10": pred10["features"],
            "feature_diff_abs_max": max(abs(a-b) for a, b in zip(
                pred30["features"], pred10["features"])),
        })
        if i % 50 == 0:
            print(f"VALIDATED_{i}_OF_199", flush=True)
    summary = {
        "type": "observational_truncated_30cycle_model_no_retraining",
        "old_model_trained_cycles": 30,
        "new_inference_cycles": 10,
        "cycles_for_take_data": 30,
        "features": 30,
        "samples_used_per_test": 300,
        "same_model_coefficients": True,
        "golden_30cycle_parity_pass_count": len(checks),
        "prediction_flip_count": sum(r["changed"] for r in checks),
        "prediction_flip_rate": sum(r["changed"] for r in checks) / len(checks),
        "all": {"svm30": metrics(checks, "pred30"),
                "svm10_truncated": metrics(checks, "pred10")},
        "by_cohort": {part: {
            "svm30": metrics([c for c in checks if c["cohort"] == part], "pred30"),
            "svm10_truncated": metrics(
                [c for c in checks if c["cohort"] == part], "pred10")}
            for part in ("a", "b", "c")},
        "no_hardware_used": True, "not_prospectively_validated": True,
        "not_approved_for_flashing": True,
        "cases": checks,
    }
    output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("SVM10_TRUNCATED_MODEL_EVALUATED", json.dumps({
        "n": len(checks), "flips": summary["prediction_flip_count"],
        "balanced_accuracy_all_30": summary["all"]["svm30"]["balanced_accuracy"],
        "balanced_accuracy_all_10": summary["all"]["svm10_truncated"]["balanced_accuracy"],
        "holdout_c_10": summary["by_cohort"]["c"]["svm10_truncated"],
    }))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source-root", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    opts = ap.parse_args()
    run(opts.source_root, opts.output)
