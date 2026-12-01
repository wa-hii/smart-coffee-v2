#!/usr/bin/env python3
"""Replay and verify 30-cycle 3-sensor model comparison, without new fitting."""
from __future__ import annotations

from hashlib import sha256
import csv
import json
from pathlib import Path

import joblib
import numpy as np

from svm10_no_mq8_ablation_20261201 import FROZEN, read
from train_evaluate_svm10_relabel_20261201 import score

P=Path("private/svm10_relabel_20261201/svm30_three_sensor_20261201")


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def main():
    src=json.loads((P/"features30_228.json").read_text(encoding="utf8"))
    r=json.loads((P/"evaluation_manifest.json").read_text(encoding="utf8"))
    assert src["status"]=="SHA_VERIFIED_228_NATIVE_30_CYCLE_FEATURES"
    assert r["status"]=="SVM30_3S_VS_SVM10_3S_HISTORICAL_DIAGNOSTIC_COMPLETE_NOT_DEPLOYED"
    assert src["full_10_cycle_feature_manifest_sha256"]==sha(FROZEN)
    assert len(src["records"])==228
    assert r["source_sha256"]==sha(P/"features30_228.json")
    _,train,test,_,features,_,_=read()
    assert len(train)==156 and len(test)==72
    assert r["n_train"]==156 and r["n_historical_C"]==72
    assert r["no_firmware_flash"] and r["data_unchanged"]
    assert r["historical_C_was_previously_examined"]
    assert len(src["features_kept"])==24
    assert src["features_kept"]==[name for _,name in features]
    source={a["relative_path"]:a for a in src["records"]}
    assert set(source)==set(r["relative_path"] for r in train+test)
    for e in test:
        a=source[e["relative_path"]]
        assert a["roast"]==e["roast"] and a["sha256"]==e["sha256"]
    idx=[i for i,_ in features]
    X=np.asarray([[source[e["relative_path"]]["features30"][i]
                    for i in idx] for e in test],float)
    Y=np.asarray([e["roast"] for e in test])
    assert X.shape==(72,24) and np.isfinite(X).all()
    m=joblib.load(P/"svm30_3s.joblib")
    f=joblib.load(P/"rf30_3s.joblib")
    assert sha(P/"svm30_3s.joblib")==r["svm30_joblib_sha256"]
    assert sha(P/"rf30_3s.joblib")==r["rf30_joblib_sha256"]
    assert m["feature_names"]==src["features_kept"]
    assert f["feature_names"]==src["features_kept"]
    pred_s=m["model"].predict(m["scaler"].transform(X))
    pred_f=f["model"].predict(X)
    assert score(Y,pred_s)["confusion"]==r["svm30"]["C_diagnostic"]["confusion"]
    assert score(Y,pred_f)["confusion"]==r["rf30"]["C_diagnostic"]["confusion"]
    assert int(np.sum(Y==pred_s))==35
    assert int(np.sum(Y==pred_f))==27
    with (P/"predictions_C72_30cycle.csv").open(encoding="utf8",newline="") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==72
    for record,p_s,p_f,example in zip(rows,pred_s,pred_f,test):
        assert record["relative_path"]==example["relative_path"]
        assert record["actual"]==example["roast"]
        assert record["SVM30_3sensor"]==p_s
        assert record["RF30_3sensor"]==p_f
    print("SVM30_3_SENSOR_COMPARISON_INTEGRITY_PASS",{
       "full_data":228,"training":156,"C_diagnostics":72,
       "features":24,"SVM_correct":35,"RF_correct":27,
       "model_not_flashed":True,
    })


if __name__=="__main__":
    main()
