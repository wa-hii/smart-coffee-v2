#!/usr/bin/env python3
"""Verify saved 9-sensor research models and full historical-C predictions."""
from pathlib import Path
import csv
from hashlib import sha256
import json

import joblib
import numpy as np

from train_evaluate_svm10_relabel_20261201 import score

PRIVATE = Path("private/svm10_relabel_20261201")
FROZEN = PRIVATE / "svm10_updated_228_sha_locked_features.json"
OUT = PRIVATE / "no_mq8_ablation_20261201"

def hashfile(p):
    return sha256(p.read_bytes()).hexdigest()

def test():
    d=json.loads(FROZEN.read_text(encoding="utf8"))
    m=json.loads((OUT/"ablation_manifest.json").read_text(encoding="utf8"))
    assert m["status"]=="RESEARCH_SVM10_NO_MQ8_ABLATION_C_HISTORIC_DIAGNOSTIC_ONLY"
    assert m["data_source_sha256"]==hashfile(FROZEN)
    assert m["test_C_previous_exposure"] and not m["flash_performed"]
    assert len(m["features_removed"])==6 and len(m["features_kept"])==24
    assert all(n.startswith("mq8_") for n in m["features_removed"])
    selected=[i for i,n in enumerate(d["feature_names"]) if n in m["features_kept"]]
    assert len(selected)==24
    c=[r for r in d["rows"] if r["cohort"]=="c"]
    assert len(c)==72
    x=np.asarray([[r["features10"][i] for i in selected] for r in c],float)
    y=np.asarray([r["roast"] for r in c])
    svm=joblib.load(OUT/"svm_no_mq8.joblib")
    rf=joblib.load(OUT/"rf_no_mq8.joblib")
    assert len(svm["classifier"].support_vectors_)==128
    pred_svm=svm["classifier"].predict(svm["scaler"].transform(x))
    pred_rf=rf["classifier"].predict(x)
    assert score(y,pred_svm)["confusion"]==m["svm_best"]["diagnostic_C"]["confusion"]
    assert score(y,pred_rf)["confusion"]==m["rf_best"]["diagnostic_C"]["confusion"]
    with (OUT/"predictions_72_diagnostic_C.csv").open(newline="",encoding="utf8") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==72
    for entry,s,r,stored in zip(c,pred_svm,pred_rf,rows):
        assert stored["relative_path"]==entry["relative_path"]
        assert stored["actual"]==entry["roast"]
        assert stored["SVM_without_MQ8"]==s and stored["RF_without_MQ8"]==r
    assert m["svm_no_mq8.joblib_sha256"]==hashfile(OUT/"svm_no_mq8.joblib")
    assert m["rf_no_mq8.joblib_sha256"]==hashfile(OUT/"rf_no_mq8.joblib")
    print("SVM10_NO_MQ8_ABLATION_INTEGRITY_PASS",{
      "train":156,"historical_test":72,
      "features":24,"SVM_ncorrect":int(np.sum(y==pred_svm)),
      "RF_ncorrect":int(np.sum(y==pred_rf)),
      "hardware_unchanged":True,
    })

if __name__=="__main__":
    test()
