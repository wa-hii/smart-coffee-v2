#!/usr/bin/env python3
"""Exploratory TOR-only SVM tuning, nested group-held-out, no MQ8.

Outer validation: leave-one-batch-out on 26 TOR A+B (13 groups).
Inner selection: leave-one-batch-out on each outer train fold.
Tune using ONLY TOR A+B. Evaluate TOR C afterward once, diagnostic only.
Does NOT change existing global SVM10 firmware or model.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import balanced_accuracy_score, f1_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from compare_toraja_only_vs_global_svm10_20261203 import (
    CONTRACT, DATASET, GLOBAL, LABELS, OUT, score, sha
)

GRID = [(c, gamma) for c in (0.3, 1.0, 3.0, 10.0)
        for gamma in (0.003, 0.01, 0.03, 0.1)]


def model(params):
    c, gamma = params
    return make_pipeline(StandardScaler(), SVC(kernel="rbf", C=c, gamma=gamma))


def select(X,y,groups):
    # Score with OUT-OF-GROUP records aggregated across the full input, not
    # inner-fold micro-sample averages. F1 and balanced acc include all 3 labels.
    folds = list(LeaveOneGroupOut().split(X,y,groups))
    if len(folds) < 5:
        raise RuntimeError("TOO_FEW_GROUPS_FOR_INNER_SELECTION")
    scores = []
    for params in GRID:
        pred = np.empty(len(y), dtype=object)
        for train_ids, valid_ids in folds:
            if len(set(y[train_ids]))!=3:
                raise RuntimeError("INNER_TRAIN_FOLD_MISSING_CLASS")
            m = model(params)
            m.fit(X[train_ids],y[train_ids])
            pred[valid_ids] = m.predict(X[valid_ids])
        f = float(f1_score(y,pred,average="macro",labels=LABELS,zero_division=0))
        b = float(balanced_accuracy_score(y,pred))
        scores.append((f,b,params))
    scores.sort(key=lambda x:(-x[0],-x[1],x[2][0],x[2][1]))
    return scores[0],scores


def main():
    d=json.loads(DATASET.read_text(encoding="utf-8"))
    manifest=json.loads(CONTRACT.read_text(encoding="utf-8"))
    if (len(d["rows"]) != 228 or manifest["model_features"]!=24
            or manifest["mq8_is_ai_feature"] is not False
            or sha(GLOBAL)!=manifest["source_joblib_sha256"]):
        raise RuntimeError("NOT_3S_NO_MQ8_PINNED_MODEL")
    g = joblib.load(GLOBAL)
    ids=manifest["raw_extractor_indices"]
    if [d["feature_names"][i] for i in ids] != list(g["feature_names"]):
        raise RuntimeError("FEATURE_ORDER_MISMATCH")
    tor = sorted((r for r in d["rows"] if r["origin"]=="TOR"),
                 key=lambda r:(r["cohort"],r["batch"],r["roast"],r["filename"]))
    X=np.asarray([[r["features10"][i] for i in ids] for r in tor],dtype=float)
    y=np.asarray([r["roast"] for r in tor])
    batches=np.asarray([r["batch"] for r in tor])
    mask=np.asarray([r["cohort"] in ("a","b") for r in tor],bool)
    Xtrain,ytrain,group=X[mask],y[mask],batches[mask]
    Xc,yc=X[~mask],y[~mask]
    if (len(Xtrain)!=26 or len(Xc)!=8 or len(set(group))!=13
            or len(set(ytrain))!=3 or set(yc)!={"dark","light"}):
        raise RuntimeError("INVALID_TOR_SPLIT")
    outer_folds=list(LeaveOneGroupOut().split(Xtrain,ytrain,group))
    outer_pred=np.empty(len(ytrain),dtype=object)
    choices=[]
    for idx,(train_ids,test_ids) in enumerate(outer_folds):
        best,_=select(Xtrain[train_ids],ytrain[train_ids],group[train_ids])
        candidate=model(best[2])
        candidate.fit(Xtrain[train_ids],ytrain[train_ids])
        outer_pred[test_ids]=candidate.predict(Xtrain[test_ids])
        choices.append({"heldout_batch":str(group[test_ids][0]),
                        "selected_C":best[2][0],"selected_gamma":best[2][1],
                        "inner_macro_f1":round(best[0],5),"inner_balanced_accuracy":round(best[1],5)})
    final_best,ranked=select(Xtrain,ytrain,group)
    final=model(final_best[2])
    final.fit(Xtrain,ytrain)
    pred_c=final.predict(Xc)
    result={
        "status":"TOR_ONLY_SVM_NESTED_GROUP_CV_EXPLORATORY_NOT_DEPLOYED",
        "n_toraja_train":26,
        "n_toraja_C":8,
        "n_train_batches":13,
        "n_hyperparams":len(GRID),
        "mq8_included":False,
        "nested_outer_batch_cv":score(ytrain,outer_pred),
        "final_model_params":{"C":final_best[2][0],"gamma":final_best[2][1]},
        "final_params_train_A_B_LOBO_selection_score":{
            "macro_f1":round(final_best[0],6),
            "balanced_accuracy":round(final_best[1],6)
        },
        "final_model_A_B_training_accuracy":score(ytrain,final.predict(Xtrain)),
        "final_model_C_historical_diagnostic":score(yc,pred_c),
        "global_model_C_same_8":score(yc,g["model"].predict(g["scaler"].transform(Xc))),
        "outer_selected_params":choices,
        "top_5_inner_candidates":[{"C":v[2][0],"gamma":v[2][1],"macro_f1":round(v[0],6),
                                     "balanced_accuracy":round(v[1],6)} for v in ranked[:5]],
        "warnings":[
            "Only 26 TOR data A+B: no robust guarantee for new TOR samples",
            "Nested CV was batch-group-disjoint but batch is NOT guaranteed distinct physical material",
            "Historical C was previously exposed and has no Medium examples",
            "Original TOR physical roast ground truth has not been independently reverified",
            "The model is OFFLINE exploratory and has NOT been exported/flashed to AVR"
        ],
        "model_source_sha256":sha(GLOBAL),
        "source_dataset_sha256":sha(DATASET)
    }
    OUT.mkdir(parents=True,exist_ok=True)
    p=OUT/"toraja_only_tuned_nested_cv_results.json"
    p.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2,ensure_ascii=False),flush=True)
    print("RESULT",p,flush=True)

if __name__=="__main__":
    main()
