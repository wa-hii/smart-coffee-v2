#!/usr/bin/env python3
"""Offline SVM10 feature ablation: all 30 features vs excluding six MQ8 features.

No original data is changed. Same 156 train A+B with origin-disjoint CV, 72
cohort-C historical diagnostic cases. This C cohort was exposed already and
must not be represented as independent confirmation for model selection.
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
from sklearn.metrics import accuracy_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier

from train_evaluate_svm10_relabel_20261201 import score

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "private/svm10_relabel_20261201/svm10_updated_228_sha_locked_features.json"
SVM_BASE = ROOT / "private/svm10_relabel_20261201/retrained_cv_selected_v1/evaluation_manifest.json"
RF_BASE = ROOT / "private/svm10_relabel_20261201/rf_vs_svm_cv20261201/comparison_manifest.json"
QUARANTINE = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/data/prediction_mismatch_quarantine_svm10_20261201/manifest.json")

SVM_GRID = [(gamma,c) for gamma in (0.03,0.1) for c in (0.3,1.0,3.0,10.0)]
RF_GRID = [(trees,depth) for trees in (24,48,96) for depth in (4,6,8)]


def digest(p: Path):
    return sha256(p.read_bytes()).hexdigest()


def read():
    data=json.loads(FROZEN.read_text(encoding="utf8"))
    q=json.loads(QUARANTINE.read_text(encoding="utf8"))
    old_svm=json.loads(SVM_BASE.read_text(encoding="utf8"))
    old_rf=json.loads(RF_BASE.read_text(encoding="utf8"))
    if (data["status"]!="SHA_PINNED_228_UPDATED_SVM10_FEATURES" or
        len(data["rows"])!=228 or
        q["status"]!="46_FILES_QUARANTINED_AND_VERIFIED" or
        len(q["entries"])!=46 or
        old_svm["features_sha256"]!=digest(FROZEN) or
        old_rf["source_features_sha256"]!=digest(FROZEN)):
        raise RuntimeError("FROZEN_DATASET_OR_BASELINE_MANIFEST_INVALID")
    train=[r for r in data["rows"] if r["cohort"] in ("a","b")]
    test=[r for r in data["rows"] if r["cohort"]=="c"]
    if len(train)!=156 or len(test)!=72:
        raise RuntimeError("TRAIN_TEST_SPLIT_CHANGED")
    f=data["feature_names"]
    excluded=[(i,x) for i,x in enumerate(f) if x.startswith("mq8_")]
    selected=[(i,x) for i,x in enumerate(f) if not x.startswith("mq8_")]
    if len(f)!=30 or len(excluded)!=6 or len(selected)!=24:
        raise RuntimeError("FEATURE_COUNT_UNEXPECTED")
    if (not np.isfinite(np.array([r["features10"] for r in data["rows"]],float)).all()):
        raise RuntimeError("NONFINITE_FEATURES")
    return data,train,test,excluded,selected,old_svm,old_rf


def xy(rows, indices):
    return (np.array([[r["features10"][i] for i in indices] for r in rows],dtype=np.float64),
            np.array([r["roast"] for r in rows],dtype=object))


def train_svm(x,y,ix,c,gamma):
    scale=StandardScaler().fit(x[ix])
    clf=SVC(kernel="rbf",C=c,gamma=gamma,class_weight="balanced",
            decision_function_shape="ovo").fit(scale.transform(x[ix]),y[ix])
    return scale,clf


def train_rf(x,y,ix,trees,depth):
    clf=RandomForestClassifier(n_estimators=trees,max_depth=depth,
                min_samples_leaf=2,class_weight="balanced_subsample",
                max_features="sqrt",bootstrap=True,random_state=42,n_jobs=1)
    clf.fit(x[ix],y[ix])
    return clf


def main(out:Path):
    if out.exists():
        raise FileExistsError(f"REFUSING_OVERWRITE:{out}")
    data,train,test,excluded,selected,base_svm,base_rf=read()
    x,y=xy(train,[i for i,_ in selected])
    xt,yt=xy(test,[i for i,_ in selected])
    origins=np.array([r["origin"] for r in train])
    folds=list(LeaveOneGroupOut().split(x,y,groups=origins))
    if len(folds)!=9:
        raise RuntimeError("CV_ORIGIN_GROUPS_CHANGED")
    experiments={"SVM":[], "RandomForest":[]}
    print("EXCLUDE_MQ8_FEATURES",excluded,flush=True)
    print("KEEP_FEATURE_COUNT",len(selected),"ORIGIN_CV_FOLDS",len(folds),flush=True)
    for gamma,c in SVM_GRID:
        preds=np.empty(len(y),dtype=object)
        for tr,va in folds:
            if set(origins[tr]) & set(origins[va]):
                raise RuntimeError("ORIGIN_LEAKAGE")
            scale,clf=train_svm(x,y,tr,c,gamma)
            preds[va]=clf.predict(scale.transform(x[va]))
        s=score(y,preds)
        experiments["SVM"].append({"gamma":gamma,"C":c,"cv":s})
        print("SVM_CV_NO_MQ8",c,gamma,round(s["macro_f1"],5),round(s["balanced_accuracy"],5),flush=True)
    svm_choice=max(experiments["SVM"],key=lambda z:(
        z["cv"]["macro_f1"],z["cv"]["balanced_accuracy"],-z["C"],-z["gamma"]))
    print("LOCKED_SVM_CHOICE",svm_choice["C"],svm_choice["gamma"],flush=True)
    for trees,depth in RF_GRID:
        preds=np.empty(len(y),dtype=object)
        for tr,va in folds:
            clf=train_rf(x,y,tr,trees,depth)
            preds[va]=clf.predict(x[va])
        s=score(y,preds)
        experiments["RandomForest"].append({"n_estimators":trees,"max_depth":depth,"cv":s})
        print("RF_CV_NO_MQ8",trees,depth,round(s["macro_f1"],5),round(s["balanced_accuracy"],5),flush=True)
    rf_choice=max(experiments["RandomForest"],key=lambda z:(
        z["cv"]["macro_f1"],z["cv"]["balanced_accuracy"],-z["n_estimators"],-z["max_depth"]))
    print("LOCKED_RF_CHOICE",rf_choice["n_estimators"],rf_choice["max_depth"],flush=True)
    n=len(y)
    scale,svm=train_svm(x,y,np.arange(n),svm_choice["C"],svm_choice["gamma"])
    rf=train_rf(x,y,np.arange(n),rf_choice["n_estimators"],rf_choice["max_depth"])
    svmp=svm.predict(scale.transform(xt))
    rfp=rf.predict(xt)
    svm_test=score(yt,svmp)
    rf_test=score(yt,rfp)
    svm_nodes={"support_vectors":int(len(svm.support_vectors_)), "estimated_support_data_flash_bytes":int(len(svm.support_vectors_)*24*4)}
    rf_nodes={"trees":len(rf.estimators_),"nodes":sum(t.tree_.node_count for t in rf.estimators_),"rough_binary_12_bytes_per_node":sum(t.tree_.node_count for t in rf.estimators_)*12}
    report={
        "status":"RESEARCH_SVM10_NO_MQ8_ABLATION_C_HISTORIC_DIAGNOSTIC_ONLY",
        "training_count":156, "diagnostic_C_count":72,
        "test_C_previous_exposure":True,
        "test_C_previous_quarantine_not_used_for_selection":True,
        "data_source_sha256":digest(FROZEN),
        "features_original":data["feature_names"],
        "features_removed":[x for _,x in excluded],
        "features_kept":[x for _,x in selected],
        "selection_method":"origin-disjoint CV only A+B; macro-F1 then balanced accuracy",
        "svm_grid":experiments["SVM"],
        "rf_grid":experiments["RandomForest"],
        "svm_best":{"C":svm_choice["C"],"gamma":svm_choice["gamma"],"cv":svm_choice["cv"],"diagnostic_C":svm_test, "memory":svm_nodes},
        "rf_best":{"n_estimators":rf_choice["n_estimators"],"max_depth":rf_choice["max_depth"],"cv":rf_choice["cv"],"diagnostic_C":rf_test,"memory":rf_nodes},
        "all_features_baselines":{
            "svm_cv":base_svm["selected_cv_metrics"],
            "svm_C":base_svm["holdout_c_evaluated_once"],
            "rf_cv":base_rf["rf_train_cv"],
            "rf_C":base_rf["rf_diagnostic_test_C"],
        },
        "physical_sensor_mq8_disconnected":False,
        "firmware_recompiled":False,
        "flash_performed":False,
        "labels_modified":False,
        "not_production_approved":True,
        "physical_new_independent_test_required":True,
        "caution":"C diagnostic data were inspected before this ablation; do NOT claim unbiased holdout gain."
    }
    out.mkdir(parents=True)
    joblib.dump({"scaler":scale,"classifier":svm,"feature_names":report["features_kept"],"status":"research_only"},out/"svm_no_mq8.joblib",compress=3)
    joblib.dump({"classifier":rf,"feature_names":report["features_kept"],"status":"research_only"},out/"rf_no_mq8.joblib",compress=3)
    with (out/"predictions_72_diagnostic_C.csv").open("w",newline="",encoding="utf8") as f:
        wr=csv.writer(f)
        wr.writerow(("relative_path","actual","SVM_without_MQ8","RF_without_MQ8"))
        for r,a,b,c in zip(test,yt,svmp,rfp):
            wr.writerow((r["relative_path"],a,b,c))
    for filename in ("svm_no_mq8.joblib","rf_no_mq8.joblib"):
        report[filename+"_sha256"]=digest(out/filename)
    (out/"ablation_manifest.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("NO_MQ8_RESULTS",json.dumps({
      "SVM_CV":{"acc":svm_choice["cv"]["accuracy"],"balanced":svm_choice["cv"]["balanced_accuracy"],"f1":svm_choice["cv"]["macro_f1"]},
      "SVM_C":{"acc":svm_test["accuracy"],"balanced":svm_test["balanced_accuracy"],"f1":svm_test["macro_f1"],"confusion":svm_test["confusion"]},
      "RF_CV":{"acc":rf_choice["cv"]["accuracy"],"balanced":rf_choice["cv"]["balanced_accuracy"],"f1":rf_choice["cv"]["macro_f1"]},
      "RF_C":{"acc":rf_test["accuracy"],"balanced":rf_test["balanced_accuracy"],"f1":rf_test["macro_f1"],"confusion":rf_test["confusion"]},
      "SV_count":svm_nodes["support_vectors"],"RF_nodes":rf_nodes["nodes"],
      "SVM_choices":[svm_choice["C"],svm_choice["gamma"]],
      "RF_choices":[rf_choice["n_estimators"],rf_choice["max_depth"]],
      "saved":str(out)
    },ensure_ascii=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    main(parser.parse_args().out)
