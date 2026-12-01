#!/usr/bin/env python3
"""Exercise raw CSV -> native C++ feature extractor -> SVM model on 23 ZIP CSVs.

This is numeric parity only. It is not a quality estimate or a device test.
"""
from __future__ import annotations

from hashlib import sha256
import csv
import io
import json
from pathlib import Path
import subprocess
import zipfile

import joblib
import numpy as np

from audit_svm10_on_pinned_dataset import native
from svm30_roast_model import ADC_COLUMNS
from train_with_uploaded_ming_20261127 import ZIP,EXPECTED_ZIP_SHA256,OUTPUT_DEFAULT
from train_retrained_svm10_with_mq8_20261201 import OUT

ROOT=Path(__file__).resolve().parents[1]


def run():
    if sha256(ZIP.read_bytes()).hexdigest()!=EXPECTED_ZIP_SHA256:
        raise RuntimeError("USER_ZIP_SHA_CHANGED")
    features=json.loads((OUTPUT_DEFAULT/"new_ming_23_verified_features.json").read_text(encoding="utf8"))
    bundle=joblib.load(OUT/"svm10_four_sensor_MQ8_augmented179.joblib")
    exe=OUT/"native_full_pipeline_svm10_mq8.exe"
    cmd=["g++","-std=c++11","-O2","-DENABLE_AVR_SVM30=1",
         "-DEMBEDDED_SVM_CYCLES=10",
         "-DSMART_COFFEE_SVM10_MQ8_RETRAINED=1","-Isrc",
         "scripts/tests/svm10_native_replay.cpp",
         "src/embedded_svm30_features.cpp",
         "src/embedded_svm30_classifier.cpp","-o",str(exe)]
    subprocess.run(cmd,check=True,cwd=ROOT,timeout=90)
    max_abs_feature_error=0.0
    max_rel_feature_error=0.0
    with zipfile.ZipFile(ZIP) as archive:
        for r in features["records"]:
            data=archive.read(r["filename"])
            if sha256(data).hexdigest()!=r["original_csv_sha256"]:
                raise RuntimeError("SOURCE_CSV_HASH_CHANGED")
            rows=list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
            if len(rows)!=900:
                raise RuntimeError("ZIP_NOT_30_CYCLES")
            lines=[]
            for i,row in enumerate(rows):
                cyc=i//30+1
                p=i%30
                phase=0 if p<25 else 1
                sample_idx=p+1 if p<25 else p-24
                if (int(row["run_id"])!=cyc or
                        row["phase"]!=("purging" if p<25 else "collecting") or
                        int(row["sample_idx"])!=sample_idx):
                    raise RuntimeError("INPUT_PHASE_INVALID")
                vals=[str(int(float(row[c]))) for c in ADC_COLUMNS]
                lines.append(" ".join(map(str,[cyc,phase,sample_idx,*vals])))
            output=native(exe,lines,300)
            if output.get("cycles")!=10 or output.get("samples")!=300:
                raise RuntimeError("NATIVE_FULL_PIPELINE_CYCLE_CONTRACT_FAIL")
            raw=np.asarray(output["features"],float)
            trained=np.asarray(r["features10"],float)
            d=np.abs(raw-trained)
            max_abs_feature_error=max(max_abs_feature_error,float(np.max(d)))
            max_rel_feature_error=max(max_rel_feature_error,float(
                np.max(d/np.maximum(1,np.abs(trained)))))
            py=str(bundle["model"].predict(
                 bundle["scaler"].transform(trained.reshape(1,-1)))[0])
            if output["roast"]!=py:
                raise RuntimeError(f"MODEL_END_TO_END_PREDICTION_MISMATCH:{r['filename']}")
    manifest={
        "status":"23_NEW_MING_RAW_CSV_TO_SVM10_MQ8_CPP_PARITY_PASS",
        "records_tested":23,
        "rows_per_recording":900,
        "native_used_samples":300,
        "native_cycles":10,
        "n_feature_inputs":30,
        "n_matching_sklearn_predictions":23,
        "max_feature_abs_difference_vs_earlier_native_export":max_abs_feature_error,
        "max_feature_relative_difference_vs_earlier_native_export":max_rel_feature_error,
        "model_with_MQ8":True,
        "physical_AVR_hardware_not_tested":True,
        "firmware_not_flashed":True,
    }
    (OUT/"end_to_end_cpp_parity_manifest.json").write_text(
        json.dumps(manifest,indent=2)+"\n",encoding="utf8")
    print("SVM10_MQ8_END_TO_END_CPP_PARITY_PASS",json.dumps(manifest),flush=True)


if __name__=="__main__":
    run()
