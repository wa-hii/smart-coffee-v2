#!/usr/bin/env python3
"""No-hardware integrity gate for latest SVM10 retraining / evaluation."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score

from train_evaluate_svm10_relabel_20261201 import GRID, LABELS, features, score

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private/svm10_relabel_20261201"
MODEL = PRIVATE / "retrained_cv_selected_v1"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    feature_file = PRIVATE / "svm10_updated_228_sha_locked_features.json"
    src = json.loads(feature_file.read_text(encoding="utf-8"))
    m = json.loads((MODEL / "evaluation_manifest.json").read_text(encoding="utf-8"))
    diag = json.loads((MODEL / "diagnostics_after_evaluation.json").read_text(encoding="utf-8"))
    assert src["status"] == "SHA_PINNED_228_UPDATED_SVM10_FEATURES"
    assert len(src["rows"]) == 228 and len(src["rejected"]) == 4
    assert m["status"] == "SVM10_RETRAINED_EVALUATED_NOT_FLASHED"
    assert m["features_sha256"] == sha(feature_file)
    assert m["train_count"] == 156 and m["test_count"] == 72
    assert m["model_joblib_sha256"] == sha(MODEL/"svm10_20261201_trainAB156.joblib")
    assert m["private_header_sha256"] == sha(MODEL/"embedded_svm10_retrained_model.h")
    assert len(m["all_cv_results"]) == len(GRID) == 8
    assert len(m["candidate_grid"]) == 8
    selected = max(m["all_cv_results"], key=lambda r: (
        r["cv_origin_disjoint"]["macro_f1"],
        r["cv_origin_disjoint"]["balanced_accuracy"],
        -r["C"], -r["gamma"]))
    assert (m["selected_C"], m["selected_gamma"]) == (
        selected["C"], selected["gamma"])
    assert not m["holdout_used_for_hyperparameters"]
    assert m["flash_or_hmi_changed"] is False
    assert m["source_relabel_ground_truth_verified"] is False
    bundle = joblib.load(MODEL/"svm10_20261201_trainAB156.joblib")
    assert tuple(bundle["model"].classes_) == LABELS
    assert len(bundle["model"].support_vectors_) == m["support_vectors"] == 108
    test = [r for r in src["rows"] if r["cohort"] == "c"]
    assert len(test) == 72
    x, truth = features(test)
    pred = bundle["model"].predict(bundle["scaler"].transform(x))
    eval_ = score(truth, pred)
    expected = m["holdout_c_evaluated_once"]
    assert eval_["n"] == expected["n"]
    assert eval_["confusion"] == expected["confusion"]
    assert abs(eval_["balanced_accuracy"] - expected["balanced_accuracy"]) < 1e-12
    assert eval_["confusion"] == [[10, 16, 3], [0, 14, 0], [2, 25, 2]]
    assert diag["updated_model"]["confusion"] == expected["confusion"]
    with (MODEL/"holdout_c_predictions.csv").open(
            encoding="utf-8", newline="") as file:
        saved = list(csv.DictReader(file))
    assert len(saved) == 72
    for rec, entry, p in zip(saved, test, pred):
        assert rec["relative_path"] == entry["relative_path"]
        assert rec["actual"] == entry["roast"]
        assert rec["predicted"] == p
    print("SVM10_RELABELED_RETRAIN_INTEGRITY_PASS", {
        "valid_file_count": 228,
        "train": 156,
        "holdout": 72,
        "n_cv_models": 8,
        "selected": (m["selected_C"], m["selected_gamma"]),
        "holdout_accuracy": expected["accuracy"],
        "holdout_balanced_accuracy": expected["balanced_accuracy"],
        "holdout_medium_recall": expected["recall_by_class"]["medium"],
        "model_not_deployed": True,
    })


if __name__ == "__main__":
    run()
