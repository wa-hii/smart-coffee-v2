#!/usr/bin/env python3
"""Independent replay of top-two uniform-batch classifier screening CV."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import LeaveOneGroupOut

from screen_compact_coffee_classifiers_20261201 import model_for, fit
from svm10_no_mq8_ablation_20261201 import read as load
from train_with_uploaded_ming_20261127 import OUTPUT_DEFAULT, EXPECTED_ZIP_SHA256

TARGET=Path("private/svm10_relabel_20261201/compact_classifier_uniform_weights_20261201")


def main():
    report=json.loads((TARGET/"manifest.json").read_text(encoding="utf8"))
    user_data=json.loads((OUTPUT_DEFAULT/"new_ming_23_verified_features.json").read_text(encoding="utf8"))
    old,tr,te,_,selected,_,_=load()
    assert user_data["source_zip_sha256"]==EXPECTED_ZIP_SHA256
    assert report["uniform_one_per_batch_all_models"]
    assert report["same_176_rows_in_every_fitting_fold"]
    assert report["n_features"]==24
    assert report["training_old"]==156 and report["training_extra"]==23
    assert report["training_new_distinct_batch_groups"]==20
    assert report["cv_origin_disjoint"] and report["historical_C_not_examined"]
    assert report["no_firmware_flash"] and report["device_unchanged"]
    assert len(tr)==156 and len(te)==72
    idx=[i for i,_ in selected]
    old_X=np.asarray([[e["features10"][i] for i in idx] for e in tr],dtype=float)
    old_Y=np.asarray([e["roast"] for e in tr])
    group={}
    for item in user_data["records"]:
        group.setdefault(item["group_key"],item)
    assert len(group)==20 and Counter(e["roast"] for e in group.values())=={
        "light":9,"medium":11}
    unique=list(group.values())
    all_X=np.vstack([old_X,np.asarray([[e["features10"][i] for i in idx] for e in unique],dtype=float)])
    all_Y=np.asarray([*old_Y,*(e["roast"] for e in unique)])
    origins=np.asarray([*(e["origin"] for e in tr),*(e["origin"] for e in unique)])
    assert all_X.shape==(176,24)
    folds=list(LeaveOneGroupOut().split(old_X,old_Y,
                              groups=[e["origin"] for e in tr]))
    assert len(folds)==9
    for candidate in report["results"][:2]:
        name=candidate["model"]
        pred=np.empty(156,dtype=object)
        for training,validation in folds:
            origin=origins[validation[0]]
            extra=np.asarray([j for j in range(156,176) if origins[j]!=origin],dtype=int)
            ix_all=np.concatenate([training,extra])
            assert all(origins[ix_all]!=origin)
            model=model_for(name)
            fit(model,all_X[ix_all],all_Y[ix_all],np.ones(len(ix_all)),name)
            pred[validation]=model.predict(old_X[validation])
        scores={
            "accuracy":accuracy_score(old_Y,pred),
            "balanced_accuracy":balanced_accuracy_score(old_Y,pred),
            "macro_f1":f1_score(old_Y,pred,average="macro")
        }
        for key,value in scores.items():
            assert abs(value-candidate[key])<1e-12,(name,key,value,candidate[key])
        artifact=TARGET/candidate["private_model_artifact"]
        assert sha256(artifact.read_bytes()).hexdigest()==candidate["private_model_sha256"]
        fit_model=joblib.load(artifact)
        assert fit_model["status"]=="research_not_deployed"
        assert len(fit_model["features"])==24
        assert "C not examined" in fit_model["validation"]
        print("CROSS_VALIDATION_REPRODUCED",name,scores)
    print("COMPACT_COFFEE_SCREENING_INTEGRITY_PASS",
          {"uniform_training":176,"validation":156,"independent_C_excluded":True,
           "physical_device_not_touched":True})


if __name__=="__main__":
    main()
