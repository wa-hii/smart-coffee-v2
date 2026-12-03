#!/usr/bin/env python3
"""Evaluate pinned, retrained SVM10 3-sensor model on all verified TOR rows.

Read-only model/dataset, no retraining, no MCU/COM access.
Group A+B is in-sample, C is historically exposed holdout (not new independent).
Results are written under ignored private/ only.
"""
from __future__ import annotations

import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "private/svm10_relabel_20261201/svm10_updated_228_sha_locked_features.json"
MODEL = ROOT / "private/svm10_relabel_20261201/new_ming_20261127_training_3s/SVM_10cycles_3s.joblib"
CONTRACT = ROOT / "private/svm10_3sensor_20261201/model_manifest.json"
DEST = ROOT / "private/svm10_3sensor_20261201/toraja_eval"
CLASSES = ("dark", "light", "medium")


def file_sha256(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def metrics(rows):
    out = {}
    for name, subset in [
        ("train_A_B", [r for r in rows if r["cohort"] in ("a", "b")]),
        ("historical_C", [r for r in rows if r["cohort"] == "c"]),
        ("all", rows),
    ]:
        correct = sum(r["correct"] for r in subset)
        actual_counts = Counter(r["ground_truth"] for r in subset)
        class_rows = {}
        for klass in CLASSES:
            sample_rows = [r for r in subset if r["ground_truth"] == klass]
            count = len(sample_rows)
            successes = sum(r["correct"] for r in sample_rows)
            class_rows[klass] = {
                "n": count,
                "correct": successes,
                "accuracy_pct": round(successes * 100 / count, 4) if count else None,
                "predictions": dict(Counter(r["prediction"] for r in sample_rows)),
            }
        out[name] = {
            "n": len(subset),
            "correct": correct,
            "wrong": len(subset) - correct,
            "accuracy_pct": round(100 * correct / len(subset), 4) if subset else None,
            "by_ground_truth": class_rows,
            "confusion_labels": list(CLASSES),
            "confusion": [
                [sum(r["ground_truth"] == truth and r["prediction"] == pred for r in subset)
                 for pred in CLASSES]
                for truth in CLASSES
            ],
        }
    return out


def main():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    model_hash = file_sha256(MODEL)
    if contract["source_joblib_sha256"] != model_hash:
        raise RuntimeError("MODEL_SHA_DOES_NOT_MATCH_ATMEGA_CANDIDATE")
    dataset = json.loads(SOURCE.read_text(encoding="utf-8"))
    bundle = joblib.load(MODEL)
    indices = contract["raw_extractor_indices"]
    if (len(dataset["rows"]) != 228 or
            dataset["train_cohorts"] != ["a", "b"] or
            dataset["locked_test_cohort"] != "c" or
            dataset["ground_truth_relabel_physically_unverified"] is not True or
            bundle["n_cycles"] != 10 or
            contract["model_features"] != 24 or
            contract["mq8_is_ai_feature"] is not False or
            [dataset["feature_names"][index] for index in indices] !=
            bundle["feature_names"] or
            any(dataset["feature_names"][index].startswith("mq8_") for index in indices) or
            tuple(map(str, bundle["model"].classes_)) != CLASSES):
        raise RuntimeError("DATASET_MODEL_CONTRACT_MISMATCH")
    samples = sorted(
        (row for row in dataset["rows"] if row["origin"].upper() == "TOR"),
        key=lambda r: (r["cohort"], r["roast"], r["filename"]),
    )
    if not samples or len(samples) != 34:
        raise RuntimeError(f"TOR_COUNT_MISMATCH: {len(samples)}")
    if len({r["sha256"] for r in samples}) != len(samples):
        raise RuntimeError("DUPLICATE_TOR_RAW_CSV")
    X = np.asarray([[r["features10"][i] for i in indices] for r in samples], dtype=float)
    if X.shape != (34, 24) or not np.isfinite(X).all():
        raise RuntimeError("TOR_INVALID_FEATURE_SHAPE")
    prediction = bundle["model"].predict(bundle["scaler"].transform(X))
    rows = [
        {
            "cohort": item["cohort"],
            "filename": item["filename"],
            "batch": item["batch"],
            "ground_truth": item["roast"],
            "prediction": str(label),
            "correct": bool(label == item["roast"]),
            "source_csv_sha256": item["sha256"],
        }
        for item, label in zip(samples, prediction)
    ]
    report = {
        "status": "TOR_SVM10_3S_NO_MQ8_EVALUATED",
        "model_source_sha256": model_hash,
        "dataset_sha256": file_sha256(SOURCE),
        "model_is_avr_candidate": True,
        "n_10_cycle_features": 24,
        "training_data_warning": "A+B (26 TOR) is in-sample and optimistic",
        "historical_C_warning": "C was previously exposed in diagnostics, NOT independent new holdout",
        "label_warning": "Physical relabeling of original data not verified",
        "counts": metrics(rows),
    }
    DEST.mkdir(parents=True, exist_ok=True)
    csv_out = DEST / "toraja_predictions_34.csv"
    json_out = DEST / "toraja_results_34.json"
    with csv_out.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False), flush=True)
    print("CSV_PATH", csv_out, flush=True)
    print("JSON_PATH", json_out, flush=True)
    print("RECORDS_START", flush=True)
    for row in rows:
        print(row["cohort"], row["filename"], row["ground_truth"],
              "->", row["prediction"], "OK" if row["correct"] else "WRONG", flush=True)


if __name__ == "__main__":
    main()
