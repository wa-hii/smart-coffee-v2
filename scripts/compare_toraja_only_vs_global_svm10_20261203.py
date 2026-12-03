#!/usr/bin/env python3
"""Toraja-only vs existing global SVM10, on matched no-MQ8 features.

TRAIN: ONLY TOR cohort A+B (26), with group-disjoint leave-batch-out CV.
DIAGNOSTIC: historical TOR cohort C (8, missing all Medium, previously exposed).
Existing global SVM10 was trained on 179 from multiple origins.
No modification to original dataset/model/firmware or MCU flash.
"""
from __future__ import annotations

import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "private/svm10_relabel_20261201/svm10_updated_228_sha_locked_features.json"
GLOBAL = ROOT / "private/svm10_relabel_20261201/new_ming_20261127_training_3s/SVM_10cycles_3s.joblib"
CONTRACT = ROOT / "private/svm10_3sensor_20261201/model_manifest.json"
OUT = ROOT / "private/svm10_3sensor_20261201/toraja_only_comparison"
LABELS = ("dark", "light", "medium")


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def score(actual, predicted):
    actual = np.asarray(actual)
    predicted = np.asarray(predicted)
    return {
        "n": len(actual),
        "correct": int((actual == predicted).sum()),
        "accuracy": round(float(accuracy_score(actual, predicted)), 6),
        "balanced_accuracy": round(float(balanced_accuracy_score(actual, predicted)), 6),
        "macro_f1": round(float(f1_score(actual, predicted, labels=LABELS, average="macro", zero_division=0)), 6),
        "confusion_labels": list(LABELS),
        "confusion": confusion_matrix(actual, predicted, labels=LABELS).tolist(),
        "recall_by_class": {
            label: (round(float(((actual == label) & (predicted == label)).sum()) /
                          int((actual == label).sum()), 6)
                    if int((actual == label).sum()) else None)
            for label in LABELS
        },
    }


def main():
    d = json.loads(DATASET.read_text(encoding="utf-8"))
    manifest = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if (len(d["rows"]) != 228 or
            d["train_cohorts"] != ["a", "b"] or
            d["locked_test_cohort"] != "c" or
            manifest["model_features"] != 24 or
            manifest["mq8_is_ai_feature"] is not False or
            sha(GLOBAL) != manifest["source_joblib_sha256"]):
        raise RuntimeError("DATASET_OR_MODEL_PROVENANCE_INVALID")
    g = joblib.load(GLOBAL)
    feature_ids = manifest["raw_extractor_indices"]
    if ([d["feature_names"][i] for i in feature_ids] != list(g["feature_names"]) or
            any(d["feature_names"][i].startswith("mq8_") for i in feature_ids)):
        raise RuntimeError("MODEL_INPUT_FEATURES_NOT_EQUIVALENT")
    samples = sorted((r for r in d["rows"] if r["origin"] == "TOR"),
                     key=lambda r:(r["cohort"], r["batch"], r["roast"], r["filename"]))
    if len(samples) != 34 or len({r["sha256"] for r in samples}) != 34:
        raise RuntimeError("TOR_SAMPLES_INCORRECT")
    X = np.asarray([[r["features10"][i] for i in feature_ids] for r in samples],float)
    y = np.asarray([r["roast"] for r in samples])
    train_mask = np.asarray([r["cohort"] in ("a","b") for r in samples],bool)
    test_mask = np.asarray([r["cohort"]=="c" for r in samples],bool)
    if (len(X[train_mask]) != 26 or len(X[test_mask]) != 8
            or Counter(y[train_mask]) != Counter({"dark":7,"light":9,"medium":10})
            or Counter(y[test_mask]) != Counter({"dark":3,"light":5})
            or not np.isfinite(X).all()):
        raise RuntimeError("TOR_SPLIT_WRONG")
    Xtrain, ytrain = X[train_mask], y[train_mask]
    Xtest, ytest = X[test_mask], y[test_mask]
    groups = np.asarray([r["batch"] for r in samples])[train_mask]
    splits = list(LeaveOneGroupOut().split(Xtrain,ytrain,groups))
    if len(splits)<5:
        raise RuntimeError("INSUFFICIENT_BATCH_GROUPS")
    def tor_model():
        # Locked hyperparams from the global model, deliberately NOT selected on C.
        return make_pipeline(StandardScaler(),SVC(C=0.3,gamma=0.03,kernel="rbf"))
    oof = np.empty(len(ytrain),dtype=object)
    for fit_ids, valid_ids in splits:
        if len(set(ytrain[fit_ids])) != 3:
            raise RuntimeError("FOLD_HAS_MISSING_TRAINING_CLASS")
        est=tor_model()
        est.fit(Xtrain[fit_ids],ytrain[fit_ids])
        oof[valid_ids]=est.predict(Xtrain[valid_ids])
    tor=tor_model()
    tor.fit(Xtrain,ytrain)
    tor_train=tor.predict(Xtrain)
    tor_C=tor.predict(Xtest)
    global_train = g["model"].predict(g["scaler"].transform(Xtrain))
    global_C = g["model"].predict(g["scaler"].transform(Xtest))
    result = {
        "status":"TOR_ONLY_OFFLINE_SVM10_COMPARISON_NO_MQ8",
        "training_only_toraja":True,
        "origin_testing_only_toraja":True,
        "models_and_flash_not_modified":True,
        "hyperparams":"SVM RBF C=0.3 gamma=0.03, locked from prior multi-origin candidate",
        "n_toraja":len(samples),
        "n_train_toraja":len(ytrain),
        "n_historical_C":len(ytest),
        "n_batch_groups_in_train":len(splits),
        "class_counts_train":dict(Counter(map(str,ytrain))),
        "class_counts_C":dict(Counter(map(str,ytest))),
        "warnings":[
            "TOR-only A+B resubstitution is optimistically biased.",
            "TOR-only leave-batch-out OOF tests new held-out batches within A+B, NOT new physical origin samples.",
            "C was previously exposed and lacks Medium Toraja. It is only a historical diagnostic.",
            "Original dataset ground truth relabel not physically verified."
        ],
        "model_source_sha256":sha(GLOBAL),
        "dataset_sha256":sha(DATASET),
        "toraja_only_A_B_in_sample":score(ytrain,tor_train),
        "toraja_only_A_B_leave_one_batch_out":score(ytrain,oof),
        "toraja_only_C_historical":score(ytest,tor_C),
        "global_179_A_B_in_sample":score(ytrain,global_train),
        "global_179_C_historical":score(ytest,global_C),
    }
    OUT.mkdir(parents=True,exist_ok=True)
    out_json=OUT/"toraja_only_vs_global_results.json"
    out_csv=OUT/"toraja_only_vs_global_predictions.csv"
    out_json.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    cols=("cohort","filename","batch","ground_truth","toraja_only_pred","toraja_only_correct",
          "global_pred","global_correct","toraja_only_batch_oof_pred")
    with out_csv.open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=cols)
        writer.writeheader()
        j=0
        k=0
        for r in samples:
            train=r["cohort"] in ("a","b")
            if train:
                p=str(tor_train[j]); q=str(global_train[j]); oo=str(oof[j]); j+=1
            else:
                p=str(tor_C[k]); q=str(global_C[k]); oo="";k+=1
            writer.writerow(dict(cohort=r["cohort"],filename=r["filename"],batch=r["batch"],
                                 ground_truth=r["roast"],toraja_only_pred=p,
                                 toraja_only_correct=p==r["roast"],global_pred=q,
                                 global_correct=q==r["roast"],toraja_only_batch_oof_pred=oo))
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    print("REPORT",out_json,flush=True)
    print("RECORDS",out_csv,flush=True)

if __name__=="__main__":
    main()
