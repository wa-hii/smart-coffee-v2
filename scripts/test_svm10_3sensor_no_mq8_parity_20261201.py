#!/usr/bin/env python3
"""SVM10 3-sensor numerical parity, MQ8-invariance, and 23 CSV end-to-end.

Builds native C++ code ONLY and compares with pinned sklearn 24-feature SVM.
Original files, model, HEX, USB, COM ports and MCU are never modified.
"""
from __future__ import annotations

import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import zipfile

import joblib
import numpy as np

from audit_svm10_on_pinned_dataset import native
from svm30_embedded_features import FEATURE_ORDER
from svm30_roast_model import ADC_COLUMNS
from svm10_no_mq8_ablation_20261201 import read as read_verified
from train_with_uploaded_ming_20261127 import ZIP,EXPECTED_ZIP_SHA256,OUTPUT_DEFAULT
from export_svm10_3sensor_for_avr_20261201 import OUT,SOURCE

ROOT=Path(__file__).resolve().parents[1]
DEFS=["-DENABLE_AVR_SVM30=1","-DEMBEDDED_SVM_CYCLES=10",
      "-DSMART_COFFEE_SVM10_3S_RETRAINED=1",
      "-DSMART_COFFEE_SVM10_MQ8_RETRAINED=0"]


def sha(p:Path):
    return sha256(p.read_bytes()).hexdigest()


def compile_cpp(source:Path,executable:Path,include_feature_extractor:bool):
    cmd=["g++","-std=c++11","-O2",*DEFS,"-Isrc",str(source)]
    if include_feature_extractor:
        cmd.append("src/embedded_svm30_features.cpp")
    cmd+=["src/embedded_svm30_classifier.cpp","-o",str(executable)]
    subprocess.run(cmd,cwd=ROOT,check=True,timeout=90)


def main():
    manifest=json.loads((OUT/"model_manifest.json").read_text(encoding="utf8"))
    header=OUT/"embedded_svm10_3sensor_model.h"
    model_path=SOURCE/"SVM_10cycles_3s.joblib"
    if (manifest["status"]!="SVM10_3S_NO_MQ8_AVR_HEADER_EXPORTED_NOT_DEPLOYED"
            or sha(header)!=manifest["header_sha256"]
            or sha(model_path)!=manifest["source_joblib_sha256"]):
        raise RuntimeError("RETRAINED_3S_HEADER_SOURCE_NOT_PINNED")
    obj=joblib.load(model_path)
    model=obj["model"]
    scaler=obj["scaler"]
    all_names=list(FEATURE_ORDER)
    indices=manifest["raw_extractor_indices"]
    excluded=[i for i,n in enumerate(all_names) if n.startswith("mq8_")]
    if (len(indices)!=24 or len(excluded)!=6 or
            set(indices)&set(excluded) or
            [all_names[i] for i in indices]!=list(obj["feature_names"])):
        raise RuntimeError("MQ8_FEATURES_WOULD_BE_INCLUDED")
    frozen,_,_,_,_,_,_=read_verified()
    zipdata=json.loads((OUTPUT_DEFAULT/"new_ming_23_verified_features.json").read_text(encoding="utf8"))
    raw=np.asarray([r["features10"] for r in frozen["rows"]]+[
        r["features10"] for r in zipdata["records"]],float)
    if raw.shape!=(251,30) or not np.isfinite(raw).all():
        raise RuntimeError("PARITY_DATASET_INVALID")
    model_features=raw[:,indices]
    truth=model.predict(scaler.transform(model_features))
    # If MQ8 values are replaced by extreme out-of-distribution values
    # predictions and pairwise decision scores MUST remain unchanged.
    altered=raw.copy()
    altered[:,excluded]=2e8
    zeroed=raw.copy()
    zeroed[:,excluded]=0
    three=np.concatenate([raw,altered,zeroed],axis=0)
    cpp=OUT/"native_3s_model_parity.exe"
    compile_cpp(ROOT/"scripts/tests/svm10_mq8_native_classifier_parity.cpp",cpp,False)
    text_in="\n".join(" ".join(f"{v:.10g}" for v in row) for row in three)+"\n"
    result=subprocess.run([str(cpp.resolve())],input=text_in,text=True,
                          capture_output=True,timeout=100)
    if result.returncode:
        raise RuntimeError(f"NATIVE_FAILED:{result.returncode}:{result.stderr[:300]}")
    lines=[x.split() for x in result.stdout.strip().splitlines()]
    if len(lines)!=753 or any(len(line)!=5 for line in lines):
        raise RuntimeError("INVALID_NATIVE_OUTPUT_ROWS")
    labels=np.asarray([row[0] for row in lines]).reshape(3,251)
    pair_values=np.asarray([[float(x) for x in row[2:]] for row in lines],
                           dtype=float).reshape(3,251,3)
    mismatches=sum(int(np.sum(row!=truth)) for row in labels)
    pair_delta=float(np.max(np.abs(pair_values-pair_values[0])))
    if mismatches or pair_delta>1e-7 or not np.isfinite(pair_values).all():
        raise RuntimeError(f"PARITY_OR_MQ8_INVARIANCE_FAILED:{mismatches}:{pair_delta}")

    # Full raw CSV -> 300 ADC samples -> production feature extractor ->
    # model in same C++ binary, comparing both raw features and Python SVM.
    cpp_full=OUT/"native_3s_end_to_end.exe"
    compile_cpp(ROOT/"scripts/tests/svm10_native_replay.cpp",cpp_full,True)
    if sha(ZIP)!=EXPECTED_ZIP_SHA256:
        raise RuntimeError("ZIP_MING_CHANGED")
    max_delta=0.0
    with zipfile.ZipFile(ZIP) as archive:
        for row in zipdata["records"]:
            content=archive.read(row["filename"])
            if sha256(content).hexdigest()!=row["original_csv_sha256"]:
                raise RuntimeError("ZIP_RECORD_CHECKSUM_FAIL")
            data=list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
            if len(data)!=900:
                raise RuntimeError("RAW_NOT_900_ROWS")
            lines=[]
            for j,sample in enumerate(data):
                cycle=j//30+1
                i=j%30
                phase=0 if i<25 else 1
                phase_index=i+1 if i<25 else i-24
                if (int(sample["run_id"])!=cycle or
                      sample["phase"]!=("purging" if i<25 else "collecting") or
                      int(sample["sample_idx"])!=phase_index):
                    raise RuntimeError("INCORRECT_RAW_PHASE")
                values=[str(int(float(sample[k]))) for k in ADC_COLUMNS]
                lines.append(" ".join(map(str,[cycle,phase,phase_index,*values])))
            rec=native(cpp_full,lines,300)
            test_features=np.asarray(rec["features"],float)
            previous=np.asarray(row["features10"],float)
            max_delta=max(max_delta,float(np.max(np.abs(test_features-previous))))
            predicted=str(model.predict(scaler.transform(
                       previous[indices].reshape(1,-1)))[0])
            if rec["roast"]!=predicted or rec["cycles"]!=10 or rec["samples"]!=300:
                raise RuntimeError(f"END_TO_END_PARITY_ERROR:{row['filename']}")
    if max_delta>1e-5:
        raise RuntimeError(f"FEATURE_EXTRACTOR_DRIFT:{max_delta}")
    report={
        "status":"SVM10_3S_NO_MQ8_NATIVE_PARITY_AND_MQ8_INVARIANCE_PASS",
        "n_source_records":251,
        "n_predictions_matching_python":251,
        "n_mq8_extreme_perturbation_predictions_unchanged":251,
        "n_mq8_zero_perturbation_predictions_unchanged":251,
        "max_pair_score_delta_when_mq8_changed":pair_delta,
        "MQ8_is_excluded_from_classification":True,
        "raw_zip_end_to_end_23_of_23":True,
        "raw_zip_max_feature_difference":max_delta,
        "model_header_sha256":sha(header),
        "model_source_sha256":sha(model_path),
        "physical_AVR_hardware_tested":False,
        "com3_flashed":False,
    }
    (OUT/"parity_manifest.json").write_text(
        json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("SVM10_3S_MQ8_INVARIANCE_PASS",json.dumps(report,ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
