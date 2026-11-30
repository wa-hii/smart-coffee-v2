#!/usr/bin/env python3
"""Train a *new* 10-cycle SVM model using only 133 cohort-a/b recordings.

Fixed settings BEFORE evaluating held-out cohort c:
StandardScaler -> SVC(RBF, C=1, gamma=0.1, class_weight='balanced').
Source samples were independently hash-checked and truncated at 300 rows;
feature extraction uses the exact native streaming AVR implementation.
No hyperparameter search or fitting on holdout c. Header is private, not Git.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn import __version__ as SKLEARN_VERSION
from sklearn.metrics import balanced_accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from export_svm30_for_avr import as_c_float, format_array
from svm30_embedded_features import FEATURE_ORDER

CLASSES = ("dark", "light", "medium")
MODEL_SHA_PIN = "d71e74a037860b0c7d7da241c448dcda65a2b736c343577a62307baed3cb1e33"


def sha(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def fit(x, y):
    scaler = StandardScaler().fit(x)
    model = SVC(
        kernel="rbf", C=1.0, gamma=0.1, class_weight="balanced",
        decision_function_shape="ovo", probability=False,
        random_state=0,
    ).fit(scaler.transform(x), y)
    return scaler, model


def stats(truth, prediction):
    return {
        "n": len(truth),
        "accuracy": float(np.mean(truth == prediction)),
        "balanced_accuracy": float(balanced_accuracy_score(truth, prediction)),
        "macro_f1": float(f1_score(truth, prediction, labels=CLASSES,
                                   average="macro", zero_division=0)),
        "matrix_labels": CLASSES,
        "confusion": confusion_matrix(truth, prediction, labels=CLASSES).tolist(),
    }


def run(audit: Path, output: Path):
    if output.exists():
        raise FileExistsError("CANNOT_OVERWRITE_EXISTING_10CYCLE_MODEL")
    data = json.loads(audit.read_text(encoding="utf-8"))
    if (data.get("type") != "observational_truncated_30cycle_model_no_retraining"
            or data.get("golden_30cycle_parity_pass_count") != 199):
        raise RuntimeError("INVALID_PINNED_DATASET_AUDIT")
    rows = data["cases"]
    if len(rows) != 199 or len({r["filename"] for r in rows}) != 199:
        raise RuntimeError("EXPECTED_199_UNIQUE_RECORDINGS")
    train = [r for r in rows if r["cohort"] in ("a", "b")]
    holdout = [r for r in rows if r["cohort"] == "c"]
    if len(train) != 133 or len(holdout) != 66:
        raise RuntimeError("TRAIN_HOLDOUT_COHORT_SIZE_CHANGED")
    if set(r["filename"] for r in train) & set(r["filename"] for r in holdout):
        raise RuntimeError("TRAIN_HOLDOUT_LEAKAGE")
    def matrix(rows):
        x = np.asarray([r["features10"] for r in rows], dtype=np.float64)
        y = np.asarray([r["label"] for r in rows])
        if x.shape != (len(rows), 30) or not np.isfinite(x).all():
            raise RuntimeError("INVALID_AVR_EXTRACTED_FEATURES")
        return x, y
    xt, yt = matrix(train)
    xu, yu = matrix(holdout)
    # Group by origin; identical roast/origin/batch never crosses cohort split.
    # The origin is encoded in the SHA-pinned filename "<D/L/M>-<ORIGIN>_Bxx.csv".
    origins = np.asarray([r["filename"].split("_B")[0].split("-", 1)[1]
                          for r in train])
    if set(origins) != {"CAT", "GAW", "GRB", "MING", "TEM", "TOR"}:
        raise RuntimeError("UNEXPECTED_TRAIN_ORIGIN")
    predicted_cv = np.empty(133, dtype=object)
    for tr, va in LeaveOneGroupOut().split(xt, yt, groups=origins):
        scaler, clf = fit(xt[tr], yt[tr])
        predicted_cv[va] = clf.predict(scaler.transform(xt[va]))
    cv = stats(yt, predicted_cv)
    scaler, clf = fit(xt, yt)
    if (tuple(clf.classes_) != CLASSES or clf.support_vectors_.shape[1] != 30
            or clf.support_vectors_.shape[0] > 250):
        raise RuntimeError("UNSUPPORTED_SVM_AVR_SHAPE")
    pred_holdout = clf.predict(scaler.transform(xu))
    held = stats(yu, pred_holdout)
    if not np.isfinite(clf.support_vectors_).all():
        raise RuntimeError("INVALID_SVM_COEFFICIENTS")

    header_lines = [
        "// PRIVATE SVM10: retrained on first 10 cycles from 133 pinned records.",
        "// Fixed C=1 gamma=0.1 and class_weight=balanced. NOT PRODUCTION VALIDATED.",
        "#pragma once", "#include <stdint.h>",
        "#ifdef __AVR__", "#include <avr/pgmspace.h>",
        "#else", "#ifndef PROGMEM", "#define PROGMEM", "#endif", "#endif",
        "namespace EmbeddedSvm10Parameters {",
        "static constexpr uint8_t kFeatures = 30;",
        f"static constexpr uint8_t kSV = {len(clf.support_vectors_)};",
        "static constexpr float kGamma = 0.1f;",
        format_array("kNSupport", clf.n_support_, ctype="uint8_t"),
        format_array("kMean", scaler.mean_),
        format_array("kScale", scaler.scale_),
        format_array("kSVectors", clf.support_vectors_.ravel()),
        format_array("kDualCoef", clf.dual_coef_.ravel()),
        format_array("kIntercept", clf.intercept_),
        "}",
    ]
    output.mkdir(parents=True)
    header = output / "embedded_svm10_model.h"
    header.write_text("\n".join(header_lines) + "\n", encoding="utf-8")
    model_path = output / "svm10_model.joblib"
    joblib.dump({"scaler": scaler, "model": clf,
                 "feature_names": FEATURE_ORDER}, model_path, compress=3)
    manifest = {
        "status": "NEW_SVM10_RETRAINED_FROM_SHA_PINNED_133_RECORDINGS",
        "feature_count": 30, "feature_names": FEATURE_ORDER,
        "training_input_cycles": 10, "training_input_samples": 300,
        "model_source_30cycle_sha256": MODEL_SHA_PIN,
        "source_audit_sha256": sha(audit),
        "n_training": len(train), "n_holdout": len(holdout),
        "training_cohorts": ["a", "b"], "holdout_cohort": "c",
        "training_origin_counts": dict(Counter(origins)),
        "hyperparameters": {"kernel": "rbf", "C": 1, "gamma": 0.1,
                            "class_weight": "balanced"},
        "class_order": list(CLASSES),
        "support_vectors_per_class": clf.n_support_.tolist(),
        "n_support_vectors": len(clf.support_vectors_),
        "cross_validation": "LeaveOneGroupOut(origin), TRAIN ONLY",
        "train_cv": cv,
        "heldout_c_once": held,
        "sklearn_version": SKLEARN_VERSION,
        "private_model_header_sha256": sha(header),
        "private_joblib_sha256": sha(model_path),
        "not_production_validated": True,
        "physical_flash_performed": False,
        "heldout_c_excluded_from_fit": True,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("SVM10_ACTUALLY_RETRAINED_COHORT_A_B", json.dumps({
        "train": len(train), "holdout": len(holdout),
        "n_sv": len(clf.support_vectors_),
        "cv_balanced_accuracy": cv["balanced_accuracy"],
        "holdout_balanced_accuracy": held["balanced_accuracy"],
        "holdout_macro_f1": held["macro_f1"],
        "holdout_confusion": held["confusion"],
        "header_sha": sha(header),
    }))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    run(args.audit, args.out)
