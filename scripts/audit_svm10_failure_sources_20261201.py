#!/usr/bin/env python3
"""Read-only investigation of SVM10 updated-label failures.

Distinguishes files *misclassified on cohort c* from potentially
harmful *training records*. Leave-one-type-out influence is estimated
on training-group CV only, not tuned against cohort c.
No source CSV mutation, firmware writing, or hardware access.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import argparse

import joblib
import numpy as np
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut

from train_evaluate_svm10_relabel_20261201 import fit, score

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private/svm10_relabel_20261201"
DATA = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/data/dataset sorting")
RELABEL = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/private/m_tem_to_d_tem_relabel_backups/backup_20261201_213055_013892/manifest.json")
MODEL = PRIVATE / "retrained_cv_selected_v1"


def records():
    data = json.loads((PRIVATE / "svm10_updated_228_sha_locked_features.json").read_text(encoding="utf-8"))
    if data["status"] != "SHA_PINNED_228_UPDATED_SVM10_FEATURES" or len(data["rows"]) != 228:
        raise RuntimeError("UNEXPECTED_FEATURE_EXPORT")
    manifest = json.loads(RELABEL.read_text(encoding="utf-8"))
    if manifest["status"] != "RELABELED_AND_VERIFIED" or len(manifest["entries"]) != 23:
        raise RuntimeError("INVALID_RELABEL_MANIFEST")
    updated = set(e["destination"].replace("\\", "/") for e in manifest["entries"])
    paths = set()
    for r in data["rows"]:
        if r["relative_path"] in paths:
            raise RuntimeError("DUPLICATE_FILES")
        paths.add(r["relative_path"])
    found = [r for r in data["rows"] if r["relative_path"] in updated]
    if len(found) != 22:
        raise RuntimeError(f"EXPECTED_22_VALID_RELABEL_FILES_FOUND_{len(found)}")
    return data, updated


def run(output: Path):
    if output.exists():
        raise FileExistsError(f"REFUSE_EXISTING_AUDIT:{output}")
    data, relabeled_paths = records()
    manifest = json.loads((MODEL / "evaluation_manifest.json").read_text(encoding="utf-8"))
    if manifest["status"] != "SVM10_RETRAINED_EVALUATED_NOT_FLASHED":
        raise RuntimeError("MODEL_NOT_LOCKED")
    train = [r for r in data["rows"] if r["cohort"] in ("a", "b")]
    hold = [r for r in data["rows"] if r["cohort"] == "c"]
    x_train = np.asarray([r["features10"] for r in train], dtype=np.float64)
    y_train = np.asarray([r["roast"] for r in train])
    groups = np.asarray([r["origin"] for r in train])
    x_hold = np.asarray([r["features10"] for r in hold], dtype=np.float64)
    y_hold = np.asarray([r["roast"] for r in hold])
    bundle = joblib.load(MODEL / "svm10_20261201_trainAB156.joblib")
    model, scaler = bundle["model"], bundle["scaler"]
    pred_hold = model.predict(scaler.transform(x_hold))
    if confusion_matrix(y_hold, pred_hold, labels=("dark", "light", "medium")).tolist() != manifest["holdout_c_evaluated_once"]["confusion"]:
        raise RuntimeError("PREDICTION_PARITY_FAIL")

    by_type = defaultdict(lambda: {"n": 0, "wrong": 0, "wrong_files": []})
    by_origin = defaultdict(lambda: {"n": 0, "wrong": 0})
    by_cohort = Counter()
    flagged = []
    z = np.abs(scaler.transform(x_hold))
    feature_names = data["feature_names"]
    for i, (r, p) in enumerate(zip(hold, pred_hold)):
        typ = r["sample_id"]
        entry = by_type[typ]
        entry["n"] += 1
        by_origin[r["origin"]]["n"] += 1
        if p != y_hold[i]:
            entry["wrong"] += 1
            entry["wrong_files"].append({
                "relative_path": r["relative_path"],
                "actual": str(y_hold[i]), "predicted": str(p),
                "previously_M_TEM": r["relative_path"] in relabeled_paths,
            })
            by_origin[r["origin"]]["wrong"] += 1
        k = int(np.argmax(z[i]))
        score_z = float(z[i, k])
        if score_z > 3.0:
            flagged.append({
                "relative_path": r["relative_path"],
                "actual": str(y_hold[i]), "predicted": str(p),
                "error": bool(p != y_hold[i]),
                "z_max": round(score_z, 4), "z_max_feature": feature_names[k],
                "previously_M_TEM": r["relative_path"] in relabeled_paths,
            })
    by_type = dict(sorted(by_type.items(), key=lambda pair: (
        -pair[1]["wrong"], pair[0])))
    by_origin = dict(sorted(by_origin.items(), key=lambda pair: (
        -pair[1]["wrong"], pair[0])))

    # The following analysis is performed on A+B only.
    # All evaluations use the same 156 OOF records; no hyperparameter tuning
    # and NO inspections of test-C score are used for model choices.
    c = float(manifest["selected_C"])
    gamma = float(manifest["selected_gamma"])
    folds = list(LeaveOneGroupOut().split(x_train, y_train, groups))

    def predictions_without(remove=None):
        pred = np.empty(len(train), dtype=object)
        for training, validation in folds:
            if remove is not None:
                training = np.asarray([
                    j for j in training
                    if train[j]["relative_path"] not in remove], dtype=int)
            if (len(set(y_train[training])) != 3 or
                    len(training) < 30):
                raise RuntimeError("ABLATION_FOLD_NO_THREE_CLASSES")
            s, svm = fit(x_train[training], y_train[training], c, gamma)
            pred[validation] = svm.predict(s.transform(x_train[validation]))
        return pred

    base_cv_pred = predictions_without()
    base_cv = score(y_train, base_cv_pred)
    if abs(base_cv["macro_f1"] - manifest["selected_cv_metrics"]["macro_f1"]) > 1e-12:
        raise RuntimeError("CV_GOLDEN_METRICS_MISMATCH")

    source_flags = set(r["relative_path"] for r in train if r["relative_path"] in relabeled_paths)
    candidates = {
        "ALL_RELABELLED_M_TEM_TO_D_TEM": source_flags,
        "RELABELED_A_ONLY": {r["relative_path"] for r in train
                             if r["cohort"] == "a" and r["relative_path"] in source_flags},
        "RELABELED_B_ONLY": {r["relative_path"] for r in train
                             if r["cohort"] == "b" and r["relative_path"] in source_flags},
        "ORIGINAL_D_TEM": {r["relative_path"] for r in train
                           if r["sample_id"] == "D-TEM" and r["relative_path"] not in source_flags},
    }
    for typ in sorted({r["sample_id"] for r in train}):
        candidates["ALL_TRAIN_TYPE_" + typ] = {
            r["relative_path"] for r in train if r["sample_id"] == typ}
    ablations = []
    for label, exclude in candidates.items():
        if not exclude:
            continue
        try:
            pred_cv = predictions_without(exclude)
            metrics = score(y_train, pred_cv)
            ablations.append({
                "training_subset_removed": label,
                "n_removed": len(exclude),
                "changed_predictions": int(np.sum(pred_cv != base_cv_pred)),
                "new_oof_cv_accuracy": metrics["accuracy"],
                "new_oof_cv_balanced_accuracy": metrics["balanced_accuracy"],
                "new_oof_cv_macro_f1": metrics["macro_f1"],
                "delta_macro_f1": metrics["macro_f1"] - base_cv["macro_f1"],
                "delta_balanced_accuracy": metrics["balanced_accuracy"] - base_cv["balanced_accuracy"],
                "NOT_OUT_OF_SAMPLE_CAUSAL_CONCLUSION": True,
            })
        except RuntimeError as exc:
            ablations.append({"training_subset_removed": label,
                              "n_removed": len(exclude), "not_comparable": str(exc)})
    ablations.sort(key=lambda a: -a.get("delta_macro_f1", -999))

    # Training-file errors are out-of-fold, NOT self-fit predictions.
    cv_errors_by_type = defaultdict(lambda: {"n": 0, "wrong": 0, "wrong_files": []})
    for i, (r, p) in enumerate(zip(train, base_cv_pred)):
        v = cv_errors_by_type[r["sample_id"]]
        v["n"] += 1
        if p != y_train[i]:
            v["wrong"] += 1
            v["wrong_files"].append({
                "path": r["relative_path"], "actual": str(y_train[i]),
                "predicted": str(p),
                "previously_M_TEM": r["relative_path"] in relabeled_paths,
            })
    relabeled_train = [
        {"relative_path": r["relative_path"], "cohort": r["cohort"],
         "out_of_origin_prediction": str(base_cv_pred[i]),
         "error": bool(base_cv_pred[i] != y_train[i])}
        for i, r in enumerate(train) if r["relative_path"] in relabeled_paths
    ]

    out = {
        "status": "READ_ONLY_FAILURE_TRIAGE_NO_CAUSAL_FILE_BLAME",
        "updated_data": "228 valid after user-directed relabel; 156 train A+B, 72 test C",
        "holdout_misclassification_count": int(np.sum(pred_hold != y_hold)),
        "holdout_wrong_by_type": by_type,
        "holdout_wrong_by_origin": by_origin,
        "holdout_z_outlier_gt3": sorted(flagged, key=lambda v: -v["z_max"]),
        "outlier_count": len(flagged),
        "outlier_wrong_count": sum(r["error"] for r in flagged),
        "training_origin_cv": {
            "score": base_cv,
            "misclassification_by_type": cv_errors_by_type,
            "relabeled_M_TEM_training_cases": relabeled_train,
            "relabeled_M_TEM_training_count": len(source_flags),
            "all_ablation_diagnostics": ablations,
            "posthoc_interventions_are_not_model_selection": True,
        },
        "limits": [
            "Incorrect model prediction is not evidence of corrupted sample",
            "M-TEM->D-TEM labels have not been verified against roast ground truth",
            "Ablation can indicate model sensitivity but cannot prove which file is wrong",
            "Evaluation C has already been examined; never use it for tuning and claim independent test",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("TRIAGE_TOTAL_ERRORS",out["holdout_misclassification_count"])
    print("TRIAGE_HOLDOUT_TYPES")
    for typ, entry in by_type.items():
        print(typ, entry["wrong"], "/", entry["n"])
    print("TRIAGE_HOLDOUT_DRIFT_GT3",len(flagged),"wrong",out["outlier_wrong_count"])
    for v in sorted(flagged, key=lambda v:-v["z_max"])[:14]:
        print("DRIFT",v["relative_path"],v["actual"],v["predicted"],
              "max|z|",v["z_max"],v["z_max_feature"])
    print("TRAINING_CV_BASELINE",
          base_cv["accuracy"],base_cv["balanced_accuracy"],base_cv["macro_f1"])
    print("TRAINING_CV_RELABELLED",len(source_flags),"wrong",
          sum(r["error"] for r in relabeled_train))
    print("TRAINING_SUBSET_REMOVAL_RANKING")
    for a in ablations[:30]:
        print(a["training_subset_removed"],a["n_removed"],
              "macro_F1_change",round(a.get("delta_macro_f1",float("nan")),4),
              "bal_change",round(a.get("delta_balanced_accuracy",float("nan")),4),
              "changed",a.get("changed_predictions"))
    print("TRIAGE_OUTPUT",output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    run(parser.parse_args().out)
