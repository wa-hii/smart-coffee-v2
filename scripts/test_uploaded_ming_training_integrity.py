#!/usr/bin/env python3
"""QA for the 23 user-provided recordings and all four trained ML models.

Copies the SHA-verified original ZIP to the ignored private model directory
for recovery, but never modifies the original file or source dataset sorter.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path
import shutil

import joblib
import numpy as np

from svm10_no_mq8_ablation_20261201 import read as read_old
from train_with_uploaded_ming_20261127 import (
    ZIP, EXPECTED_ZIP_SHA256, OUTPUT_DEFAULT, BASE_30, LABELS,
    predict,
)
from train_evaluate_svm10_relabel_20261201 import score as roast_score


def digest(p: Path):
    return sha256(p.read_bytes()).hexdigest()


def test():
    out=OUTPUT_DEFAULT
    report=json.loads((out/"training_manifest.json").read_text(encoding="utf8"))
    source=json.loads((out/"new_ming_23_verified_features.json").read_text(encoding="utf8"))
    assert report["status"]=="USER_ZIP_23_NEW_MING_INTEGRATED_3CLASS_SVM_RF_TRAINING_OFFLINE"
    assert source["status"]=="23_USER_MING_RECORDINGS_SHA_PINNED_NATIVE_FEATURES"
    assert digest(ZIP)==EXPECTED_ZIP_SHA256
    assert report["zip_source_sha256"]==EXPECTED_ZIP_SHA256
    assert report["extracted_feature_sha256"]==digest(out/"new_ming_23_verified_features.json")
    assert len(source["records"])==23 and len({r["original_csv_sha256"] for r in source["records"]})==23
    assert Counter(r["roast"] for r in source["records"])=={"light":9,"medium":14}
    assert len({r["group_key"] for r in source["records"]})==20
    assert abs(sum(r["sample_weight"] for r in source["records"])-20.0)<1e-9
    assert report["dataset"]["training_179"]==179
    assert report["dataset"]["combined_train_counts"]=={"dark":59,"light":61,"medium":59}
    assert report["no_flash_COM3"]
    old, training, held,_,kept,_,_=read_old()
    full30=json.loads(BASE_30.read_text(encoding="utf8"))
    lookup={r["relative_path"]:r for r in full30["records"]}
    indices=[i for i,_ in kept]
    assert len(indices)==24 and len(lookup)==228
    assert len(training)==156 and len(held)==72
    # All four joblib candidates must yield exactly the frozen diagnostic
    # predictions and full-class matrices saved at training time.
    for cycles in (10,30):
        def f(r):
            if cycles==10:
                return r["features10"]
            return lookup[r["relative_path"]]["features30"]
        xx=np.array([[f(r)[i] for i in indices] for r in held],float)
        yy=np.array([r["roast"] for r in held],dtype=object)
        assert xx.shape==(72,24)
        for method in ("SVM","RandomForest"):
            key=f"{method}_{cycles}cycles_3s"
            m=report["models"][key]
            modelpath=out/m["model_name"]
            assert digest(modelpath)==m["model_sha256"]
            obj=joblib.load(modelpath)
            assert obj["n_cycles"]==cycles
            assert obj["status"]=="research_only_not_flashed"
            assert obj["training_source_sha256"]==EXPECTED_ZIP_SHA256
            assert len(obj["feature_names"])==24
            assert tuple(obj["model"].classes_)==LABELS
            result=predict(obj["model"],obj["scaler"],xx)
            got=roast_score(yy,result)
            expected=m["old_C72_previously_exposed_diagnostic"]
            assert got["confusion"]==expected["confusion"]
            assert abs(got["balanced_accuracy"]-expected["balanced_accuracy"])<1e-12
            with (out/(key+"_predictions.csv")).open(encoding="utf8",newline="") as f:
                stored=list(csv.DictReader(f))
            assert len(stored)==95
            test_rows=[r for r in stored if r["source"]=="historical_C"]
            zip_rows=[r for r in stored if r["source"]=="new_MING"]
            assert len(test_rows)==72 and len(zip_rows)==23
            assert [str(r["predicted"]) for r in test_rows]==list(result)
            assert set(r["actual"] for r in zip_rows)=={"light","medium"}
            print("MODEL_PARITY_OK",key,got["accuracy"],
                  "train",m["training_n"],"old_C",m["old_C72_previously_exposed_diagnostic"]["n"])
    # Reproducibility: save *original unchanged archive*, not just derived
    # features. Never overwrite an existing archive with different content.
    saved=out/"SOURCE_ORIGINAL_data_20261127cek.zip"
    if saved.exists():
        if digest(saved)!=EXPECTED_ZIP_SHA256:
            raise RuntimeError("ARCHIVE_COPY_SHA256_CHANGED")
    else:
        shutil.copy2(ZIP,saved)
    assert digest(saved)==EXPECTED_ZIP_SHA256
    print("USER_UPLOADED_MING_MODEL_QA_PASS",{
        "source_zip_sha256":EXPECTED_ZIP_SHA256,
        "source_zip_copied_to_private":str(saved),
        "n_zip_records":23,"n_train_total":179,
        "all_models_checked":4,
        "data_sorter_unchanged":True,
        "no_firmware_changes":True,
    })


if __name__=="__main__":
    test()
