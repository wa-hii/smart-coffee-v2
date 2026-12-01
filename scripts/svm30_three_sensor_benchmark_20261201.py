#!/usr/bin/env python3
"""30-cycle vs 10-cycle roast-classification benchmark on three sensors.

Same sources (228 original full-length CSVs), same A+B training split (156),
historical C (72) including quarantined files. Read-only raw data, no flash.
Both feature matrices are calculated using the actual embedded C++ accumulator
(compile-time EMBEDDED_SVM_CYCLES=30 vs 10).

Run --extract then --train. C was previously inspected by the research
workflow: diagnostic comparison ONLY, not an independent holdout.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.model_selection import LeaveOneGroupOut

from audit_svm10_on_pinned_dataset import build_native, native
from svm10_no_mq8_ablation_20261201 import (
    FROZEN, QUARANTINE, SVM_GRID, RF_GRID, read, xy, train_svm, train_rf,
)
from svm30_roast_model import ADC_COLUMNS
from train_evaluate_svm10_relabel_20261201 import score

SOURCE = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/data/dataset sorting")
ARCHIVE = SOURCE.parent / "prediction_mismatch_quarantine_svm10_20261201"
DEFAULT_OUT = Path("private/svm10_relabel_20261201/svm30_three_sensor_20261201")


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def extract(out: Path):
    if out.exists():
        raise FileExistsError(f"REFUSE_TO_OVERWRITE_30_CYCLE_EXPORT:{out}")
    base, train, test, unused, selected, svm10, rf10 = read()
    if len(base["rows"]) != 228 or len(train) != 156 or len(test) != 72:
        raise RuntimeError("EXPECTED_228_156_72")
    quarantine = json.loads(QUARANTINE.read_text(encoding="utf8"))
    moved = {r["relative_path"] for r in quarantine["entries"]}
    if len(moved) != 46:
        raise RuntimeError("QUARANTINE_MANIFEST_CHANGED")
    out.mkdir(parents=True, exist_ok=False)
    exe = out / "native_features_30cycles.exe"
    build_native(exe, 30)
    print("NATIVE_30_CYCLES_COMPILED", str(exe), flush=True)
    extracted = []
    for i, r in enumerate(base["rows"], start=1):
        path = r["relative_path"]
        original = (ARCHIVE / path) if path in moved else (SOURCE / path)
        if not original.is_file() or digest(original) != r["sha256"]:
            raise RuntimeError(f"RAW_DATA_PROVENANCE_FAILED:{original}")
        with original.open(encoding="utf-8-sig", newline="") as h:
            reader = csv.DictReader(h)
            header = reader.fieldnames or []
            if not set(ADC_COLUMNS).issubset(header):
                raise RuntimeError(f"INCOMPLETE_ADC_COLUMNS:{path}")
            rows = list(reader)
        if len(rows) != 900 or r["n_samples_raw"] != 900:
            raise RuntimeError(f"RECORDING_NOT_900:{path}")
        lines = []
        for j, row in enumerate(rows):
            cycle = j // 30 + 1
            sub = j % 30
            phase = "purging" if sub < 25 else "collecting"
            index = sub+1 if sub < 25 else sub-24
            if (int(row["run_id"]) != cycle or row["phase"] != phase
                    or int(row["sample_idx"]) != index
                    or row["sample_id"] != r["sample_id"]
                    or row["roast_level"].lower() != r["roast"]):
                raise RuntimeError(f"INCONSISTENT_LABEL_OR_PHASE:{path}:{j}")
            adc_float = [float(row[c]) for c in ADC_COLUMNS]
            if any(not np.isfinite(v) or int(v) != v or v < 0 or v > 32767
                   for v in adc_float):
                raise RuntimeError(f"NONINTEGER_OR_MISSING_ADC:{path}:{j}")
            values = [str(int(v)) for v in adc_float]
            lines.append(" ".join([
                str(cycle), str(0 if sub < 25 else 1), str(index), *values]))
        result = native(exe, lines, 900)
        features = result["features"]
        if (result.get("cycles") != 30 or result.get("samples") != 900
                or len(features) != 30
                or not np.isfinite(np.asarray(features, float)).all()):
            raise RuntimeError(f"INVALID_NATIVE_30_CYCLE_OUTPUT:{path}")
        extracted.append({
            "relative_path": path,
            "sha256": r["sha256"],
            "cohort": r["cohort"],
            "roast": r["roast"],
            "origin": r["origin"],
            "batch": r["batch"],
            "features30": features,
            "previously_quarantined_due_to_svm10_error": path in moved,
        })
        if i % 30 == 0:
            print("EXTRACTED_Native30", i, "of", len(base["rows"]), flush=True)
    if {r["relative_path"] for r in extracted} != {
            r["relative_path"] for r in base["rows"]}:
        raise RuntimeError("DIFFERENT_CSV_FILES_VS_NATIVE10_DATASET")
    result = {
        "status": "SHA_VERIFIED_228_NATIVE_30_CYCLE_FEATURES",
        "records": extracted,
        "full_10_cycle_feature_manifest_sha256": digest(FROZEN),
        "quarantine_manifest_sha256": digest(QUARANTINE),
        "feature_names": base["feature_names"],
        "sensor_names_used": ["TGS822", "TGS2602", "TGS816"],
        "features_kept": [name for _, name in selected],
        "sample_count_per_recording": 900,
        "cohort_a_b_train": 156,
        "cohort_c_historical_diagnostic": 72,
        "raw_csv_modified": False,
        "cohort_c_previously_examined": True,
        "no_hardware_action": True,
    }
    (out / "features30_228.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    print("NATIVE_30_FEATURES_EXPORT_DONE",json.dumps({
        "total":len(extracted),
        "train":Counter(r["cohort"] for r in extracted),
        "quarantine_retained":sum(r["previously_quarantined_due_to_svm10_error"] for r in extracted),
        "feature_count":len(selected),
        "feature_checksum":digest(out / "features30_228.json"),
    }),flush=True)


def train(out: Path):
    exported = out / "features30_228.json"
    if not exported.is_file():
        raise FileNotFoundError("EXTRACT_WITH_--extract_FIRST")
    if (out/"svm30_3s.joblib").exists() or (out/"rf30_3s.joblib").exists():
        raise FileExistsError("OUTPUT_MODELS_ALREADY_EXIST")
    old_data, tr10, te10, unused, kept, old_svm, old_rf = read()
    base10 = json.loads((FROZEN.parent / "no_mq8_ablation_20261201" /
                         "ablation_manifest.json").read_text(encoding="utf8"))
    if (base10.get("status") !=
            "RESEARCH_SVM10_NO_MQ8_ABLATION_C_HISTORIC_DIAGNOSTIC_ONLY"
            or base10.get("data_source_sha256") != digest(FROZEN)):
        raise RuntimeError("10_CYCLE_BASELINE_NOT_SHA_PINNED")
    records = json.loads(exported.read_text(encoding="utf8"))
    if records["status"] != "SHA_VERIFIED_228_NATIVE_30_CYCLE_FEATURES":
        raise RuntimeError("UNVERIFIED_30_FEATURE_SET")
    if records["full_10_cycle_feature_manifest_sha256"] != digest(FROZEN):
        raise RuntimeError("RELABELED_DATASET_CHANGED")
    lookup30 = {r["relative_path"]: r for r in records["records"]}
    if len(lookup30) != 228:
        raise RuntimeError("UNEXPECTED_30_CYCLE_DATASET")
    def aligned(rows):
        return [lookup30[x["relative_path"]] for x in rows]
    tr30, te30 = aligned(tr10), aligned(te10)
    indices = [i for i, _ in kept]
    X, y = (np.asarray([[r["features30"][i] for i in indices] for r in tr30], float),
            np.asarray([r["roast"] for r in tr30], dtype=object))
    T, t = (np.asarray([[r["features30"][i] for i in indices] for r in te30], float),
            np.asarray([r["roast"] for r in te30], dtype=object))
    old_x, old_y = xy(tr10, indices)
    old_t, old_ty = xy(te10, indices)
    if not np.array_equal(y, old_y) or not np.array_equal(t, old_ty):
        raise RuntimeError("LABELS_NOT_PAIRED")
    if X.shape!=(156,24) or T.shape!=(72,24):
        raise RuntimeError("FEATURE_SHAPE_WRONG")
    origin = np.array([r["origin"] for r in tr30])
    folds = list(LeaveOneGroupOut().split(X, y, groups=origin))
    if len(folds)!=9:
        raise RuntimeError("EXPECTED_9_ORIGIN_FOLDS")
    svm_trials = []
    rf_trials = []
    for gamma, c in SVM_GRID:
        pp = np.empty(156,dtype=object)
        for tr,va in folds:
            s, model = train_svm(X,y,tr,c,gamma)
            pp[va] = model.predict(s.transform(X[va]))
        metrics = score(y,pp)
        svm_trials.append({"C":c,"gamma":gamma,"cv":metrics})
        print("SVM30_3S_CV",c,gamma,round(metrics["macro_f1"],5),
              round(metrics["balanced_accuracy"],5),flush=True)
    best_svm = max(svm_trials,key=lambda r:(
        r["cv"]["macro_f1"],r["cv"]["balanced_accuracy"],
        -r["C"],-r["gamma"]))
    print("LOCK_SVM",best_svm["C"],best_svm["gamma"],flush=True)
    for trees,depth in RF_GRID:
        pp=np.empty(156,dtype=object)
        for tr,va in folds:
            model=train_rf(X,y,tr,trees,depth)
            pp[va]=model.predict(X[va])
        metrics=score(y,pp)
        rf_trials.append({"n_estimators":trees,"max_depth":depth,"cv":metrics})
        print("RF30_3S_CV",trees,depth,round(metrics["macro_f1"],5),
              round(metrics["balanced_accuracy"],5),flush=True)
    best_rf=max(rf_trials,key=lambda r:(
        r["cv"]["macro_f1"],r["cv"]["balanced_accuracy"],
        -r["n_estimators"],-r["max_depth"]))
    print("LOCK_RF",best_rf["n_estimators"],best_rf["max_depth"],flush=True)
    s, clf=train_svm(X,y,np.arange(156),best_svm["C"],best_svm["gamma"])
    rf=train_rf(X,y,np.arange(156),best_rf["n_estimators"],best_rf["max_depth"])
    pred_svm=clf.predict(s.transform(T))
    pred_rf=rf.predict(T)
    score_svm=score(t,pred_svm)
    score_rf=score(t,pred_rf)
    def checks(old,new):
        return {
            "accuracy_diff_percentage_points":100*(new["accuracy"]-old["accuracy"]),
            "balanced_accuracy_diff_percentage_points":100*(new["balanced_accuracy"]-old["balanced_accuracy"]),
            "macro_f1_diff_percentage_points":100*(new["macro_f1"]-old["macro_f1"]),
        }
    report={
        "status":"SVM30_3S_VS_SVM10_3S_HISTORICAL_DIAGNOSTIC_COMPLETE_NOT_DEPLOYED",
        "source_sha256":digest(exported),
        "n_train":156,"n_historical_C":72,
        "n_sensor_sources":3,"n_features":24,
        "cycles_10":10,"cycles_30":30,
        "duration_minutes_10":5,"duration_minutes_30":15,
        "labels_physically_confirmed":False,
        "historical_C_was_previously_examined":True,
        "no_hyperparam_tuning_on_C":True,
        "selection":"LeaveOneGroupOut(origin) train only; macro-F1 then balanced accuracy",
        "svm30_CV_candidates":svm_trials,
        "rf30_CV_candidates":rf_trials,
        "svm30":{
            "C":best_svm["C"],"gamma":best_svm["gamma"],
            "cv":best_svm["cv"],"C_diagnostic":score_svm,
            "n_support_vectors":int(len(clf.support_vectors_))},
        "rf30":{
            "n_estimators":best_rf["n_estimators"],
            "max_depth":best_rf["max_depth"],
            "cv":best_rf["cv"],"C_diagnostic":score_rf,
            "n_nodes":int(sum(t.tree_.node_count for t in rf.estimators_))},
        "svm10_from_preexisting_model":{
            "cv":base10["svm_best"]["cv"],
            "C_diagnostic":base10["svm_best"]["diagnostic_C"],
            "params":{"C":base10["svm_best"]["C"],
                      "gamma":base10["svm_best"]["gamma"]}},
        "rf10_from_preexisting_model":{
            "cv":base10["rf_best"]["cv"],
            "C_diagnostic":base10["rf_best"]["diagnostic_C"],
            "params":{"n_estimators":base10["rf_best"]["n_estimators"],
                      "max_depth":base10["rf_best"]["max_depth"]}},
        "svm_comparison_C_delta":checks(
            base10["svm_best"]["diagnostic_C"],score_svm),
        "rf_comparison_C_delta":checks(
            base10["rf_best"]["diagnostic_C"],score_rf),
        "no_firmware_flash":True,"data_unchanged":True,
        "interpretation_warning":"Historical cohort C is not an independent fresh test; 30-cycle 15-min AI inference requires changing firmware and validation",
    }
    joblib.dump({"scaler":s,"model":clf,"feature_names":records["features_kept"],
                 "status":"research_only"},out/"svm30_3s.joblib",compress=3)
    joblib.dump({"model":rf,"feature_names":records["features_kept"],
                 "status":"research_only"},out/"rf30_3s.joblib",compress=3)
    report["svm30_joblib_sha256"]=digest(out/"svm30_3s.joblib")
    report["rf30_joblib_sha256"]=digest(out/"rf30_3s.joblib")
    with (out/"predictions_C72_30cycle.csv").open("w",newline="",encoding="utf8") as f:
        wr=csv.writer(f)
        wr.writerow(("relative_path","actual","SVM30_3sensor","RF30_3sensor"))
        for case,a,b,c in zip(te30,t,pred_svm,pred_rf):
            wr.writerow((case["relative_path"],a,b,c))
    (out/"evaluation_manifest.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("SVM30_3S_FINAL",json.dumps({
        "svm10_cv":base10["svm_best"]["cv"]["balanced_accuracy"],
        "svm30_cv":best_svm["cv"]["balanced_accuracy"],
        "svm10_C":base10["svm_best"]["diagnostic_C"],
        "svm30_C":score_svm,
        "rf10_cv":base10["rf_best"]["cv"]["balanced_accuracy"],
        "rf30_cv":best_rf["cv"]["balanced_accuracy"],
        "rf10_C":base10["rf_best"]["diagnostic_C"],
        "rf30_C":score_rf,
        "svm30_params":[best_svm["C"],best_svm["gamma"]],
        "rf30_params":[best_rf["n_estimators"],best_rf["max_depth"]],
        "svm30_SV":len(clf.support_vectors_),
        "rf30_nodes":sum(t.tree_.node_count for t in rf.estimators_),
        "no_flash":True,
    },ensure_ascii=False),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--extract",action="store_true")
    m.add_argument("--train",action="store_true")
    p.add_argument("--out",type=Path,default=DEFAULT_OUT)
    a=p.parse_args()
    if a.extract:
        extract(a.out)
    elif a.train:
        train(a.out)
