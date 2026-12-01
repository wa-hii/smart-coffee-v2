#!/usr/bin/env python3
"""Train SVM10 on latest relabeled 228-sample cohort dataset, no USB/flash.

All model choices are made by origin-disjoint CV using a+b ONLY.
Evaluate cohort c ONCE after selection; never tune based on the result.
The 23 M-TEM -> D-TEM label changes are user-directed and still need
independent ground-truth confirmation before any real-world release.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.metrics import balanced_accuracy_score, accuracy_score, confusion_matrix
from sklearn.metrics import f1_score, recall_score, precision_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from export_svm30_for_avr import as_c_float, format_array
from svm30_embedded_features import FEATURE_ORDER

LABELS = ("dark", "light", "medium")
# Fixed candidate grid BEFORE held-out cohort c is inspected. No test tuning.
# Training-only origin-disjoint CV chooses a single kernel scale / C.
GRID = tuple((c, gamma) for gamma in (0.03, 0.1)
             for c in (0.3, 1.0, 3.0, 10.0))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(truth, predicted) -> dict:
    conf = confusion_matrix(truth, predicted, labels=LABELS)
    return {
        "n": len(truth),
        "accuracy": float(accuracy_score(truth, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(truth, predicted)),
        "macro_f1": float(f1_score(truth, predicted, labels=LABELS,
                                   average="macro", zero_division=0)),
        "recall_by_class": dict(zip(LABELS, (
            float(x) for x in recall_score(truth, predicted, labels=LABELS,
                                           average=None, zero_division=0)))),
        "confusion_order": LABELS,
        "confusion": conf.tolist(),
        "prediction_counts": dict(Counter(predicted)),
    }


def fit(x, y, c, gamma):
    scaler = StandardScaler().fit(x)
    svm = SVC(kernel="rbf", C=c, gamma=gamma, class_weight="balanced",
              probability=False, decision_function_shape="ovo").fit(
                  scaler.transform(x), y)
    return scaler, svm


def features(rows):
    x = np.asarray([r["features10"] for r in rows], dtype=np.float64)
    y = np.asarray([r["roast"] for r in rows], dtype=object)
    if x.shape != (len(rows), len(FEATURE_ORDER)) or not np.isfinite(x).all():
        raise RuntimeError("BAD_NATIVE_FEATURE_DIMENSIONS")
    return x, y


def run(input_json: Path, output: Path):
    if output.exists():
        raise FileExistsError(f"REFUSE_OVERWRITE_EXISTING_MODEL:{output}")
    data = json.loads(input_json.read_text(encoding="utf-8"))
    if data["status"] != "SHA_PINNED_228_UPDATED_SVM10_FEATURES":
        raise ValueError("FEATURE_TABLE_AUDIT_STATUS_NOT_READY")
    rows = data["rows"]
    if len(rows) != 228 or len({r["relative_path"] for r in rows}) != 228:
        raise RuntimeError("EXPECTED_228_UNIQUE_SOURCES")
    train = [r for r in rows if r["cohort"] in ("a", "b")]
    test = [r for r in rows if r["cohort"] == "c"]
    if (len(train), len(test)) != (156, 72):
        raise RuntimeError("TRAIN_OR_TEST_COHORT_CHANGED")
    if not {(r["origin"], r["batch"]) for r in train}.isdisjoint(
            {(r["origin"], r["batch"]) for r in test}):
        raise RuntimeError("ORIGIN_BATCH_LEAKAGE")
    x_train, y_train = features(train)
    x_test, y_test = features(test)
    groups = np.asarray([r["origin"] for r in train])
    print("TRAIN_CV_PRESET_GRID", GRID, "CV_GROUPS", Counter(groups),
          "HOLDOUT_NOT_FITTED", len(test), flush=True)
    cv_results = []
    folds = list(LeaveOneGroupOut().split(x_train, y_train, groups=groups))
    if len(folds) != len(set(groups)) or len(folds) < 7:
        raise RuntimeError("INSUFFICIENT_TRAIN_ORIGIN_CV_GROUPS")
    for c, gamma in GRID:
        p = np.empty(len(train), dtype=object)
        fold_results = []
        for tr, val in folds:
            if not set(groups[tr]).isdisjoint(groups[val]):
                raise RuntimeError("ORIGIN_LEAKAGE_INSIDE_CV")
            scaler, model = fit(x_train[tr], y_train[tr], c, gamma)
            p[val] = model.predict(scaler.transform(x_train[val]))
            fold_results.append({
                "heldout_origin": str(groups[val][0]),
                "support_vectors": int(len(model.support_vectors_)),
                "metrics": score(y_train[val], p[val]),
            })
        cv_results.append({
            "C": c, "gamma": gamma,
            "cv_origin_disjoint": score(y_train, p),
            "origin_fold_metrics": fold_results,
        })
        print("SVM10_GRID_TRAIN_ONLY", c, gamma,
              "cv_balanced_accuracy",
              cv_results[-1]["cv_origin_disjoint"]["balanced_accuracy"],
              "macro_f1",
              cv_results[-1]["cv_origin_disjoint"]["macro_f1"], flush=True)
    chosen = max(cv_results, key=lambda r: (
        r["cv_origin_disjoint"]["macro_f1"],
        r["cv_origin_disjoint"]["balanced_accuracy"],
        -r["C"], -r["gamma"]))
    scaler, model = fit(x_train, y_train, chosen["C"], chosen["gamma"])
    classes = tuple(map(str, model.classes_))
    ns = len(model.support_vectors_)
    if (classes != LABELS or ns > 250 or model.n_support_.sum() != ns
            or model.support_vectors_.shape != (ns, 30)
            or model.dual_coef_.shape != (2, ns)
            or model.intercept_.shape != (3,)
            or not np.isfinite(model.support_vectors_).all()):
        raise RuntimeError("SVM_OUTPUT_NOT_COMPATIBLE_WITH_AVR")

    # Strictly once, AFTER selection. Do not revise GRID or choice using this.
    pred_test = model.predict(scaler.transform(x_test))
    result = score(y_test, pred_test)
    output.mkdir(parents=True)
    job = output / "svm10_20261201_trainAB156.joblib"
    joblib.dump({
        "scaler": scaler, "model": model, "feature_names": FEATURE_ORDER,
        "training_cohorts": ("a", "b"), "eval_cohort": "c",
    }, job, compress=3)
    header = output / "embedded_svm10_retrained_model.h"
    body = [
        "// PRIVATE: retrained for 10 cycles, SHA-pinned user relabel dataset.",
        "// Not production approved. Do not commit support vectors.",
        "#pragma once", "#include <stdint.h>",
        "#ifdef __AVR__", "#include <avr/pgmspace.h>",
        "#else", "#ifndef PROGMEM", "#define PROGMEM", "#endif", "#endif",
        "namespace EmbeddedSvm10Parameters {",
        "static constexpr uint8_t kFeatures = 30;",
        f"static constexpr uint8_t kSV = {ns};",
        f"static constexpr float kGamma = {as_c_float(model._gamma)};",
        format_array("kNSupport", model.n_support_, ctype="uint8_t"),
        format_array("kMean", scaler.mean_),
        format_array("kScale", scaler.scale_),
        format_array("kSVectors", model.support_vectors_.ravel()),
        format_array("kDualCoef", model.dual_coef_.ravel()),
        format_array("kIntercept", model.intercept_),
        "}",
    ]
    header.write_text("\n".join(body) + "\n", encoding="utf-8")
    summary = {
        "status": "SVM10_RETRAINED_EVALUATED_NOT_FLASHED",
        "model_fitted_on": "156 files cohorts a+b updated label; first ten cycles",
        "model_evaluated_on": "72 files cohort c; held out for model selection",
        "csv_count": 228, "train_count": 156, "test_count": 72,
        "feature_count": len(FEATURE_ORDER), "classes": LABELS,
        "features_sha256": sha(input_json), "source_relabel_ground_truth_verified": False,
        "training_cv": "LeaveOneGroupOut(origin) on A+B only",
        "candidate_grid": [{"C": c, "gamma": g} for c, g in GRID],
        "all_cv_results": cv_results,
        "selection_metric": "max train origin-CV macro-F1, tie balanced accuracy",
        "selected_C": chosen["C"], "selected_gamma": chosen["gamma"],
        "selected_cv_metrics": chosen["cv_origin_disjoint"],
        "holdout_c_evaluated_once": result,
        "support_vectors": ns,
        "support_vectors_by_class": list(map(int, model.n_support_)),
        "scaler_fit_on_train_only": True,
        "holdout_used_for_hyperparameters": False,
        "class_probability_calibrated": False,
        "physical_trial_10cycle_completed": False,
        "flash_or_hmi_changed": False,
        "sklearn_version": sklearn_version,
        "model_joblib_sha256": sha(job),
        "private_header_sha256": sha(header),
        "limitations": [
            "Label changes M-TEM->D-TEM have no independent roast evidence",
            "Cohort c different batch but device/coffee specimen independence unverified",
            "Origin and roast coverage is uneven",
            "AVR numerical parity and physical performance require separate tests",
        ],
    }
    (output / "evaluation_manifest.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    with (output / "holdout_c_predictions.csv").open("w", newline="", encoding="utf-8") as outcsv:
        wr = csv_writer = __import__("csv").writer(outcsv)
        wr.writerow(("relative_path", "origin", "actual", "predicted", "match"))
        for entry, p in zip(test, pred_test):
            wr.writerow((entry["relative_path"], entry["origin"],
                         entry["roast"], p, int(p == entry["roast"])))
    print("SVM10_UPDATED_LABEL_RETRAIN_EVAL_COMPLETE", json.dumps({
        "selected_C": chosen["C"], "selected_gamma": chosen["gamma"],
        "cv_macro_f1": chosen["cv_origin_disjoint"]["macro_f1"],
        "cv_balanced_accuracy": chosen["cv_origin_disjoint"]["balanced_accuracy"],
        "holdout_c": result, "support_vectors": ns,
        "joblib_sha256": sha(job), "header_sha256": sha(header),
        "not_uploaded": True}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--features", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    run(args.features, args.output)
