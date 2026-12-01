#!/usr/bin/env python3
"""Compile native C++ and verify 30-feature SVM10 MQ8 prediction parity.

Verify across 228 previously audited feature vectors plus 23 ZIP vectors,
including historical C for numerical parity ONLY (not statistical selection).
Does not open serial, change hardware, or upload firmware.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import subprocess

import joblib
import numpy as np

from svm10_no_mq8_ablation_20261201 import read as read_frozen
from train_with_uploaded_ming_20261127 import OUTPUT_DEFAULT as MING_DIR
from train_retrained_svm10_with_mq8_20261201 import OUT, LABELS

ROOT=Path(__file__).resolve().parents[1]


def sha(p:Path)->str:
    return sha256(p.read_bytes()).hexdigest()


def main():
    manifest=json.loads((OUT/"training_manifest.json").read_text(encoding="utf8"))
    if manifest["status"]!="SVM10_MQ8_AUGMENTED_179_TRAINED_EXPERIMENTAL_NOT_DEPLOYED":
        raise RuntimeError("MODEL_RETRAIN_PROVENANCE_WRONG")
    header=OUT/"embedded_svm10_mq8_model.h"
    model_file=OUT/"svm10_four_sensor_MQ8_augmented179.joblib"
    if (sha(header)!=manifest["private_header_sha256"] or
            sha(model_file)!=manifest["model_sha256"]):
        raise RuntimeError("MODEL_OR_HEADER_SHA256_CHANGED")
    bundle=joblib.load(model_file)
    scaler=bundle["scaler"]
    classifier=bundle["model"]
    if (len(bundle["feature_names"])!=30 or
            tuple(map(str,classifier.classes_))!=LABELS or
            len(classifier.support_vectors_)!=manifest["support_vectors"]):
        raise RuntimeError("MODEL_SCHEMA_UNEXPECTED")
    frozen,_,_,_,_,_,_=read_frozen()
    z=json.loads((MING_DIR/"new_ming_23_verified_features.json").read_text(encoding="utf8"))
    paths=[e["relative_path"] for e in frozen["rows"]]+[
        "ZIP_MING/"+e["filename"] for e in z["records"]]
    X=np.asarray([e["features10"] for e in frozen["rows"]]+[
        e["features10"] for e in z["records"]],float)
    if X.shape!=(251,30) or len(paths)!=251:
        raise RuntimeError("PARITY_DATASET_LENGTH_CHANGED")
    cpp_binary=OUT/"native_cpp_svm10_mq8_predict.exe"
    cmd=["g++","-std=c++11","-O2","-DENABLE_AVR_SVM30=1",
         "-DEMBEDDED_SVM_CYCLES=10",
         "-DSMART_COFFEE_SVM10_MQ8_RETRAINED=1","-Isrc",
         "scripts/tests/svm10_mq8_native_classifier_parity.cpp",
         "src/embedded_svm30_classifier.cpp",
         "-o",str(cpp_binary)]
    subprocess.run(cmd,check=True,cwd=ROOT,timeout=80)
    stdin="\n".join(" ".join(f"{float(v):.10g}" for v in row)
                    for row in X)+"\n"
    r=subprocess.run([str(cpp_binary.resolve())],input=stdin,text=True,
                     capture_output=True,timeout=100)
    if r.returncode:
        raise RuntimeError(f"C++_MODEL_EXEC_FAILED:{r.returncode}:{r.stderr[:250]}")
    lines=[line.split() for line in r.stdout.strip().splitlines()]
    if len(lines)!=251 or any(len(line)!=5 for line in lines):
        raise RuntimeError("NATIVE_MODEL_OUTPUT_RECORD_COUNT_CHANGED")
    pred=np.asarray([line[0] for line in lines],dtype=object)
    ground=np.asarray(classifier.predict(scaler.transform(X)),dtype=object)
    mismatches=np.where(pred!=ground)[0]
    # Confirm the compiled MCU-facing implementation's numerical signs
    # are stable. sklearn itself uses float64 and AVR uses float32.
    margins=np.array([int(line[1]) for line in lines],int)
    pairs=np.array([[float(v) for v in line[2:]] for line in lines],float)
    results={
        "status":"SVM10_MQ8_NATIVE_CPP_MODEL_PARITY",
        "n_records":251,
        "n_original_cohort_data":228,
        "n_uploaded_zip_ming":23,
        "n_predictions_matching_sklearn":int(np.sum(pred==ground)),
        "n_prediction_mismatches":len(mismatches),
        "example_mismatch_sources":[paths[i] for i in mismatches[:10]],
        "n_native_vote_ties":int(np.sum(margins==0)),
        "n_support_vectors":manifest["support_vectors"],
        "header_sha256":sha(header),
        "model_sha256":sha(model_file),
        "valid_finite_pair_scores":bool(np.isfinite(pairs).all()),
        "model_uses_mq8":True,
        "historical_C_used_for_inference_parity_only":True,
        "no_AVR_physical_hardware_validation":True,
        "firmware_flash_performed":False,
    }
    (OUT/"native_parity_manifest.json").write_text(
        json.dumps(results,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("NATIVE_CPP_PARITY",json.dumps(results,ensure_ascii=False),flush=True)
    if len(mismatches)>0 or not np.isfinite(pairs).all():
        raise RuntimeError("NATIVE_CPP_MODEL_PARITY_FAIL_DO_NOT_FLASH")


if __name__=="__main__":
    main()
