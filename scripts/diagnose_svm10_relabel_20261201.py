#!/usr/bin/env python3
"""Post-selection diagnostics: no retraining, no hyperparameter adjustment.

Compare updated model with the old 30-cycle-trained SVM on exactly the
same 10-cycle 72-file cohort-c evaluation set (descriptive only, because
the original pretrained model's training provenance is not fully known).
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess

import joblib
import numpy as np

from svm10_relabel_export_20261201 import DATA, ADC_COLUMNS
from train_evaluate_svm10_relabel_20261201 import score


def run(features: Path, model_dir: Path):
    data = json.loads(features.read_text(encoding="utf-8"))
    manifest = json.loads((model_dir/"evaluation_manifest.json").read_text(encoding="utf-8"))
    model_package = joblib.load(model_dir/"svm10_20261201_trainAB156.joblib")
    train = [r for r in data["rows"] if r["cohort"] in ("a", "b")]
    cases = [r for r in data["rows"] if r["cohort"] == "c"]
    X = np.asarray([r["features10"] for r in cases], dtype=float)
    true = np.asarray([r["roast"] for r in cases])
    model = model_package["model"]
    scaler = model_package["scaler"]
    predicted = model.predict(scaler.transform(X))
    s = score(true, predicted)
    recorded = manifest["holdout_c_evaluated_once"]
    if (s["confusion"] != recorded["confusion"] or
            s["n"] != recorded["n"] or
            abs(s["balanced_accuracy"] - recorded["balanced_accuracy"]) > 1e-12):
        raise RuntimeError("EVALUATION_MANIFEST_PREDICTIONS_CHANGED")

    origin_stats = []
    for origin in sorted({r["origin"] for r in cases}):
        idx = np.asarray([i for i,r in enumerate(cases) if r["origin"] == origin], dtype=int)
        origin_stats.append({
            "origin": origin, "n": int(len(idx)),
            "actual": dict(Counter(true[idx])),
            "predicted": dict(Counter(predicted[idx])),
            "accuracy": float(np.mean(true[idx] == predicted[idx])),
        })
    # Scale drift for the locked selected TRAIN-only scaler, not recalibrated on c.
    z = scaler.transform(X)
    drift = {
        "any_abs_z_gt_3": int(np.sum(np.any(np.abs(z) > 3, axis=1))),
        "any_abs_z_gt_5": int(np.sum(np.any(np.abs(z) > 5, axis=1))),
        "max_abs_z": float(np.max(np.abs(z))),
    }
    source = DATA
    native_exe = features.parent / "svm10_native_feature_extractor.exe"
    if not native_exe.is_file():
        raise FileNotFoundError(native_exe)
    original_predictions = []
    for r in cases:
        path = source / r["relative_path"]
        with path.open(encoding="utf-8-sig", newline="") as h:
            reader = __import__("csv").DictReader(h)
            rows = [next(reader) for _ in range(300)]
        lines = []
        for j, row in enumerate(rows):
            cy, k = divmod(j, 30)
            lines.append(" ".join([
                str(cy+1), str(0 if k < 25 else 1),
                str(k+1 if k < 25 else k-24),
                *[str(int(float(row[n]))) for n in ADC_COLUMNS],
            ]))
        old = subprocess.run([str(native_exe)], input="\n".join(lines)+"\n",
                             capture_output=True, text=True, timeout=12)
        if old.returncode:
            raise RuntimeError(f"LEGACY_NATIVE_REPLAY_FAILED:{r['relative_path']}")
        obj = json.loads(old.stdout)
        if (not np.allclose(obj["features"], r["features10"], rtol=0, atol=1e-4)):
            raise RuntimeError("LEGACY_NATIVE_FEATURE_DRIFT")
        original_predictions.append(obj["roast"])
    original_score = score(true, original_predictions)
    diag = {
        "status": "AFTER_EVALUATION_READ_ONLY_DIAGNOSTICS",
        "cohort": "c", "n": len(cases),
        "updated_model": s,
        "legacy_30trained_model_on_10cycle_truncated": original_score,
        "legacy_model_test_set_independence_unknown": True,
        "per_origin": origin_stats,
        "train_scaler_cohort_c_drift": drift,
        "no_optimization_on_cohort_c": True,
        "new_model_retraining_during_diagnostics": False,
        "no_device_access": True,
    }
    (model_dir / "diagnostics_after_evaluation.json").write_text(
        json.dumps(diag, indent=2, ensure_ascii=False)+"\n", encoding="utf-8"
    )
    print("UPDATED_SVM10_DIAGNOSTICS_PASS",json.dumps({
        "updated_test": s,
        "old_model_test_diagnostic_only": original_score,
        "train_scaler_drift": drift, "per_origin": origin_stats,
    }), flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True, type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    a = parser.parse_args()
    run(a.features, a.model_dir)
