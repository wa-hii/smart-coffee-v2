#!/usr/bin/env python3
"""Integrate user's ZIP as supplementary *training* for 3-class roast models.

Source ZIP 23 captures: 9 Light-MING, 14 Medium-MING, no Dark. Existing verified
156 records A+B supply the Dark and other origins. Training only. Old 72-record
C remains an exposed diagnostic set; don't claim its accuracy is independent.

The previous 10-cycle and 30-cycle 3-sensor model hyperparameters are LOCKED,
so any change is due to the additional data, not C-based tuning. Four candidate
models: SVM/RF x 10/30 cycles with same 24 native AVR features excluding MQ8.

Never touches raw original CSVs, external data sorter, Raspberry Pi or COM ports.
Two commands: --extract / --train. Outputs private and checksummed.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import zipfile

import joblib
import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from audit_svm10_on_pinned_dataset import build_native, native
from svm30_roast_model import ADC_COLUMNS
from svm10_no_mq8_ablation_20261201 import read as load_frozen_10
from train_evaluate_svm10_relabel_20261201 import score as classify_score

ZIP = Path.home() / "Downloads" / "data 20261127cek.zip"
EXPECTED_ZIP_SHA256 = "91da2f718ce15a32c9b2551bea047243d8be27b5ab7a7b71b5abd5f82d5616a6"
ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private/svm10_relabel_20261201"
BASE_30 = PRIVATE / "svm30_three_sensor_20261201/features30_228.json"
BASE_30_REPORT = PRIVATE / "svm30_three_sensor_20261201/evaluation_manifest.json"
BASE_10_REPORT = PRIVATE / "no_mq8_ablation_20261201/ablation_manifest.json"
OUTPUT_DEFAULT = PRIVATE / "new_ming_20261127_training_3s"
LABELS = ("dark", "light", "medium")

# Fix model selection from the PREVIOUS experiment before looking at new-data
# diagnostic or old-cohort C data: comparisons at matched hyperparameters.
SVM_C = 0.3
SVM_GAMMA = 0.03
RF_TREES = 48
RF_DEPTH = 4
RF_SEED = 42


def sha(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def extract(out: Path):
    if out.exists():
        raise FileExistsError(f"REFUSE_OVERWRITE:{out}")
    if not ZIP.is_file() or sha(ZIP) != EXPECTED_ZIP_SHA256:
        raise RuntimeError("USER_ZIP_MISSING_OR_SHA256_CHANGED")
    with zipfile.ZipFile(ZIP) as archive:
        names = archive.namelist()
        if len(names) != 46 or len(set(names)) != 46:
            raise RuntimeError("EXPECTED_23_CSV_PLUS_23_METADATA")
        csv_files = sorted(x for x in names if x.endswith(".csv"))
        if len(csv_files) != 23 or set(names) != (
                set(csv_files) | {f + ".json" for f in csv_files}):
            raise RuntimeError("ZIP_CONTENTS_CHANGED")
        for name in names:
            p = PurePosixPath(name)
            if (len(p.parts) != 1 or p.name.startswith(".") or
                    any(a in ("..", "") for a in p.parts)):
                raise RuntimeError("DANGEROUS_ARCHIVE_MEMBER")
        if len([x for x in csv_files if x.startswith("L-MING_")]) != 9 or len(
                [x for x in csv_files if x.startswith("M-MING_")]) != 14:
            raise RuntimeError("ZIP_CLASS_COUNTS_CHANGED")
        out.mkdir(parents=True)
        native_10 = out / "feature_native10.exe"
        native_30 = out / "feature_native30.exe"
        build_native(native_10, 10)
        build_native(native_30, 30)
        entries = []
        groups = defaultdict(list)
        trace_hashes = set()
        for file in csv_files:
            original = archive.read(file)
            file_sha = sha256(original).hexdigest()
            meta = json.loads(archive.read(file + ".json").decode("utf8"))
            rows = list(csv.DictReader(io.StringIO(original.decode("utf-8-sig"))))
            if (len(rows) != 900 or meta.get("rows") != 900 or
                    meta.get("status") != "COMPLETE_30_CYCLES_900_SAMPLES" or
                    meta.get("csv_filename") != file or
                    meta.get("csv_sha256") != file_sha):
                raise RuntimeError(f"INVALID_CSV_METADATA_OR_SHA:{file}")
            k = file.split("_B", 1)
            if len(k) != 2 or k[0] not in ("L-MING", "M-MING"):
                raise RuntimeError(f"NON_MING_OR_UNEXPECTED_CLASS:{file}")
            batch = k[1].split("_", 1)[0].split(".", 1)[0]
            if not batch.isdigit():
                raise RuntimeError(f"NO_BATCH_NUMBER:{file}")
            actual = "light" if k[0] == "L-MING" else "medium"
            if (meta.get("sample_id") != k[0] or
                    meta.get("roast_level") != actual or
                    meta.get("batch_id") != "B" + batch or
                    meta.get("origin_code") != "MING" or
                    meta.get("cycles") != 30 or
                    meta.get("temperature_missing_rows") != 0 or
                    meta.get("humidity_missing_rows") != 0):
                raise RuntimeError(f"META_FIELDS_DO_NOT_MATCH:{file}")
            cmds = []
            numeric_adc = []
            last_ts = None
            for i, row in enumerate(rows):
                if row["sample_id"] != k[0] or row["roast_level"] != actual or (
                        row["origin"] != "MING" or row["batch_id"] != "B" + batch):
                    raise RuntimeError(f"ROW_CLASS_OR_ORIGIN_WRONG:{file}:{i}")
                cy = i // 30 + 1
                index = i % 30
                phase = "purging" if index < 25 else "collecting"
                idx = index + 1 if index < 25 else index-24
                if (int(row["run_id"]) != cy or row["phase"] != phase or
                        int(row["sample_idx"]) != idx):
                    raise RuntimeError(f"INVALID_PHASE_OR_INDEX:{file}:{i}")
                ts = int(row["timestamp"])
                if last_ts is not None and ts <= last_ts:
                    raise RuntimeError(f"TIMESTAMP_NONMONOTONIC:{file}:{i}")
                last_ts = ts
                vals = [float(row[c]) for c in ADC_COLUMNS]
                if any(not np.isfinite(v) or v < 0 or v > 32767 or int(v) != v
                       for v in vals):
                    raise RuntimeError(f"ADC_NONINTEGRAL_OR_INVALID:{file}:{i}")
                for field in ("temperature", "humidity"):
                    if not np.isfinite(float(row[field])):
                        raise RuntimeError(f"MISSING_ENVIRONMENT:{file}:{i}")
                ivals = [int(v) for v in vals]
                numeric_adc.append(ivals)
                cmds.append(" ".join(map(str, [
                    cy, 0 if phase == "purging" else 1, idx, *ivals])))
            trace_sha = sha256(np.asarray(numeric_adc,dtype=np.int16).tobytes()).hexdigest()
            if trace_sha in trace_hashes:
                raise RuntimeError(f"EXACT_DUPLICATE_SENSOR_TRACE:{file}")
            trace_hashes.add(trace_sha)
            feat10 = native(native_10, cmds, 300)
            feat30 = native(native_30, cmds, 900)
            if (feat10["cycles"] != 10 or feat30["cycles"] != 30 or
                    len(feat10["features"]) != 30 or len(feat30["features"]) != 30):
                raise RuntimeError(f"NATIVE_CPP_FEATURE_FAIL:{file}")
            key = k[0] + "_B" + batch
            groups[key].append(file)
            entries.append({
                "filename": file, "cohort": "zip_20261127",
                "original_csv_sha256": file_sha,
                "sensor_trace_sha256": trace_sha,
                "sample_id": k[0], "roast": actual,
                "origin": "MING", "batch": batch,
                "group_key": key,
                "started_utc": meta["start_recorded_utc"],
                "features10": feat10["features"],
                "features30": feat30["features"],
            })
            print("MING_ZIP_NATIVE_EXTRACTED",len(entries),"/23",file,flush=True)
    if (len(entries) != 23 or len(groups) != 20 or
            dict(Counter(r["roast"] for r in entries)) !=
            {"light": 9, "medium": 14} or
            sum(len(v)>1 for v in groups.values()) != 3):
        raise RuntimeError("NEW_DATASET_GROUPING_UNEXPECTED")
    for r in entries:
        r["sample_weight"] = 1.0 / len(groups[r["group_key"]])
    obj = {
        "status":"23_USER_MING_RECORDINGS_SHA_PINNED_NATIVE_FEATURES",
        "source_zip":str(ZIP),
        "source_zip_sha256":EXPECTED_ZIP_SHA256,
        "n_csv":23,"n_light":9,"n_medium":14,"n_dark":0,
        "distinct_label_batch_groups":20,
        "repeated_label_batch_groups":{
            k:v for k,v in groups.items() if len(v)>1},
        "repeat_policy":"all 23 included; each repeated label-batch shares total sample_weight=1",
        "extractor":"production C++ embedded feature extractor; 10 and 30 cycles",
        "source_roasting_label_independently_verified":False,
        "records":entries,
        "no_data_changed":True,
        "no_device_access":True,
    }
    path = out/"new_ming_23_verified_features.json"
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("ZIP_FEATURES_EXTRACTED",json.dumps({
        "filename":str(path), "sha256":sha(path),
        "n":len(entries),"effective_new_weight":sum(e["sample_weight"] for e in entries),
        "group_count":len(groups),"repeats":obj["repeated_label_batch_groups"],
    }),flush=True)


def fit_model(name: str, x:np.ndarray, y:np.ndarray, weights:np.ndarray):
    if name=="SVM":
        scale=StandardScaler().fit(x)
        model=SVC(kernel="rbf",C=SVM_C,gamma=SVM_GAMMA,class_weight="balanced",
                  decision_function_shape="ovo")
        model.fit(scale.transform(x),y,sample_weight=weights)
        return model,scale
    if name=="RandomForest":
        model=RandomForestClassifier(n_estimators=RF_TREES,
                    max_depth=RF_DEPTH,min_samples_leaf=2,
                    class_weight="balanced_subsample",max_features="sqrt",
                    bootstrap=True,random_state=RF_SEED,n_jobs=1)
        model.fit(x,y,sample_weight=weights)
        return model,None
    raise ValueError(name)


def predict(model, scaler, x):
    return model.predict(scaler.transform(x) if scaler is not None else x)


def metrics_new_ming(true, pred):
    a=np.asarray(true)
    b=np.asarray(pred)
    out={
        "n":len(a),
        "accuracy":float(np.mean(a==b)),
        "classes_for_true":["light","medium"],
        "confusion_actual_light_medium_pred_dark_light_medium":
            confusion_matrix(a,b,labels=LABELS).tolist()[1:],
        "recall_light":float(np.mean(b[a=="light"]=="light")),
        "recall_medium":float(np.mean(b[a=="medium"]=="medium")),
        "predicted_dark_count":int(np.sum(b=="dark")),
        "macro_f1_over_light_medium":float(f1_score(a,b,labels=["light","medium"],
                                          average="macro",zero_division=0)),
    }
    return out


def train(out:Path):
    feature_file=out/"new_ming_23_verified_features.json"
    if not feature_file.is_file():
        raise RuntimeError("RUN_--extract_FIRST")
    if (out/"training_manifest.json").exists():
        raise FileExistsError("NO_OVERWRITE_EXISTING_TRAINING_REPORT")
    new_data=json.loads(feature_file.read_text(encoding="utf8"))
    if (new_data["status"]!="23_USER_MING_RECORDINGS_SHA_PINNED_NATIVE_FEATURES"
            or new_data["source_zip_sha256"] != EXPECTED_ZIP_SHA256
            or sha(ZIP) != EXPECTED_ZIP_SHA256
            or len(new_data["records"]) != 23):
        raise RuntimeError("UNEXPECTED_NEW_USER_DATASET")
    zip_rows=new_data["records"]
    frozen,old_train,old_test,_,selected,_,_=load_frozen_10()
    kept_idx=[i for i,_ in selected]
    if len(kept_idx)!=24:
        raise RuntimeError("NEED_24_NON_MQ8_FEATURES")
    old30=json.loads(BASE_30.read_text(encoding="utf8"))
    if old30["status"]!="SHA_VERIFIED_228_NATIVE_30_CYCLE_FEATURES":
        raise RuntimeError("30_CYCLE_OLD_FEATURES_NOT_PINNED")
    lookup30={r["relative_path"]:r for r in old30["records"]}
    old10report=json.loads(BASE_10_REPORT.read_text(encoding="utf8"))
    old30report=json.loads(BASE_30_REPORT.read_text(encoding="utf8"))
    if (old10report["svm_best"]["C"] != SVM_C or
            old10report["svm_best"]["gamma"] != SVM_GAMMA or
            old10report["rf_best"]["n_estimators"] != RF_TREES or
            old10report["rf_best"]["max_depth"] != RF_DEPTH or
            old30report["svm30"]["C"] != SVM_C or
            old30report["svm30"]["gamma"] != SVM_GAMMA or
            old30report["rf30"]["n_estimators"] != RF_TREES or
            old30report["rf30"]["max_depth"] != RF_DEPTH):
        raise RuntimeError("BASELINE_MODEL_PARAMETERS_NOT_PINNED")
    results={}
    summary=[]
    for ncycles in (10,30):
        oldfield="features10" if ncycles==10 else "features30"
        def old_vec(r):
            if ncycles==10:
                return r["features10"]
            origin=lookup30[r["relative_path"]]
            if r["sha256"]!=origin["sha256"] or r["roast"]!=origin["roast"]:
                raise RuntimeError("DATASET_30_SOURCE_MISMATCH")
            return origin["features30"]
        Xo=np.asarray([[old_vec(r)[i] for i in kept_idx]
                    for r in old_train],dtype=float)
        Xn=np.asarray([[r[oldfield][i] for i in kept_idx]
                    for r in zip_rows],dtype=float)
        Xt=np.asarray([[old_vec(r)[i] for i in kept_idx]
                    for r in old_test],dtype=float)
        if (Xo.shape!=(156,24) or Xn.shape!=(23,24) or
                Xt.shape!=(72,24)):
            raise RuntimeError("TRAIN_OR_TEST_SHAPE_MISMATCH")
        Yold=np.asarray([r["roast"] for r in old_train],dtype=object)
        Ynew=np.asarray([r["roast"] for r in zip_rows],dtype=object)
        Ytest=np.asarray([r["roast"] for r in old_test],dtype=object)
        X=np.vstack([Xo,Xn])
        Y=np.concatenate([Yold,Ynew])
        weights=np.asarray([1.]*156+[r["sample_weight"] for r in zip_rows])
        origins=np.asarray([r["origin"] for r in old_train]+
                           [r["origin"] for r in zip_rows])
        if (Counter(Y)!={"dark":59,"light":61,"medium":59} or
                len(X)!=179 or
                abs(sum(weights)-176)>1e-6):
            raise RuntimeError("NEW_DATA_DID_NOT_AUGMENT_OLD_CORRECTLY")
        folds=list(LeaveOneGroupOut().split(Xo,Yold,
                              groups=[r["origin"] for r in old_train]))
        if len(folds)!=9:
            raise RuntimeError("EXPECTED_9_ORIGIN_FOLDS")
        for method in ("SVM","RandomForest"):
            cross_old=np.empty(len(old_train),dtype=object)
            for tr,va in folds:
                origin_test=old_train[va[0]]["origin"]
                if any(old_train[i]["origin"]!=origin_test for i in va):
                    raise RuntimeError("CV_FOLD_MIXED_ORIGINS")
                # Old validation set is IDENTICAL to prior baseline CV: old A+B 156.
                # New 23 MING samples are excluded during the MING held-out fold.
                new_ix=[156+i for i,r in enumerate(zip_rows)
                            if r["origin"] != origin_test]
                all_tr=np.concatenate([tr,np.asarray(new_ix,dtype=int)])
                if origin_test in origins[all_tr]:
                    raise RuntimeError("ORIGIN_LEAKAGE_WITH_NEW_DATA")
                model,scale=fit_model(method,X[all_tr],Y[all_tr],weights[all_tr])
                cross_old[va]=predict(model,scale,Xo[va])
            oof=classify_score(Yold,cross_old)
            baseline=(old10report if ncycles==10 else old30report)
            if method=="SVM":
                base=baseline["svm_best"]["cv"] if ncycles==10 else baseline["svm30"]["cv"]
            else:
                base=baseline["rf_best"]["cv"] if ncycles==10 else baseline["rf30"]["cv"]
            model,scale=fit_model(method,X,Y,weights)
            # Every uploaded file is used in the FINAL model fit.
            c_predictions=predict(model,scale,Xt)
            cmetrics=classify_score(Ytest,c_predictions)
            # New ZIP evaluation on an independent *batch number* per fold:
            # old 156 always in fitting; current batch excluded from all ZIP train.
            new_predictions=np.empty(23,dtype=object)
            unique_batches=sorted({r["batch"] for r in zip_rows},key=int)
            for batch in unique_batches:
                train_ix=np.asarray([i for i,r in enumerate(zip_rows)
                    if r["batch"] != batch],dtype=int)
                val_ix=np.asarray([i for i,r in enumerate(zip_rows)
                    if r["batch"] == batch],dtype=int)
                old_indices=np.arange(156)
                merged=np.concatenate([old_indices,156+train_ix])
                mod,scl=fit_model(method,X[merged],Y[merged],weights[merged])
                new_predictions[val_ix]=predict(mod,scl,Xn[val_ix])
            new_score=metrics_new_ming(Ynew,new_predictions)
            key=f"{method}_{ncycles}cycles_3s"
            path=out/(key+".joblib")
            joblib.dump({
                "model":model, "scaler":scale,
                "feature_names":[name for _,name in selected],
                "n_cycles":ncycles,
                "training_dataset":"156 original A+B + 23 user MING ZIP",
                "training_source_sha256":EXPECTED_ZIP_SHA256,
                "status":"research_only_not_flashed",
            },path,compress=3)
            with (out/(key+"_predictions.csv")).open(
                    "w",newline="",encoding="utf8") as stream:
                w=csv.writer(stream)
                w.writerow(["source","relative_path","actual","predicted",
                            "evaluation_type"])
                for r,p in zip(old_test,c_predictions):
                    w.writerow(["historical_C",r["relative_path"],r["roast"],p,
                                "C_previously_examined"])
                for r,p in zip(zip_rows,new_predictions):
                    w.writerow(["new_MING",r["filename"],r["roast"],p,
                                "leave_same_batch_out_training_cv"])
            results[key]={
                "method":method,"cycles":ncycles,
                "training_n":179,"effective_weight":176,
                "old_156_origin_disjoint_cv":oof,
                "old_156_reference_cv_without_new_MING":base,
                "old_156_cv_delta_balanced_accuracy_percentage_points":
                    100*(oof["balanced_accuracy"]-base["balanced_accuracy"]),
                "old_156_cv_delta_macro_f1_percentage_points":
                    100*(oof["macro_f1"]-base["macro_f1"]),
                "new_MING_23_leave_batch_out_diagnostic":new_score,
                "old_C72_previously_exposed_diagnostic":cmetrics,
                "n_support_vectors":int(len(model.support_vectors_))
                                     if method=="SVM" else None,
                "forest_nodes":int(sum(e.tree_.node_count
                              for e in model.estimators_))
                              if method=="RandomForest" else None,
                "model_sha256":sha(path),
                "model_name":path.name,
            }
            print("MING_AUGMENTED_MODEL_FINISHED",key,json.dumps({
                "old_OOF_bal":oof["balanced_accuracy"],
                "old_OOF_macroF1":oof["macro_f1"],
                "cv_delta_pp":results[key]["old_156_cv_delta_balanced_accuracy_percentage_points"],
                "new_batch_CV":new_score,
                "old_C_exposed":cmetrics,
                "support_vectors":results[key]["n_support_vectors"],
                "forest_nodes":results[key]["forest_nodes"],
            }),flush=True)
    manifest={
        "status":"USER_ZIP_23_NEW_MING_INTEGRATED_3CLASS_SVM_RF_TRAINING_OFFLINE",
        "generated_at_local":datetime.now().isoformat(),
        "zip_source_sha256":EXPECTED_ZIP_SHA256,
        "extracted_feature_sha256":sha(feature_file),
        "dataset":{"old_a_b_156":156,"new_ming_23":23,"training_179":179,
                   "new_label_counts":{"light":9,"medium":14,"dark":0},
                   "combined_train_counts":{"dark":59,"light":61,"medium":59},
                   "group_weight_effective_new":20,
                   "historical_test_C_72":72},
        "model_families":["SVM","RandomForest"],
        "cycle_variants":[10,30],
        "n_features":24,
        "sensor_sources":["TGS822","TGS2602","TGS816"],
        "excluded_sensor":"MQ8",
        "locked_hyperparameters":{"SVM":{"C":SVM_C,"gamma":SVM_GAMMA},
                                  "RandomForest":{"trees":RF_TREES,"max_depth":RF_DEPTH}},
        "validation":{
            "A_B_old_156_origin_disjoint_cv_without_new_data_leakage":True,
            "new_23_batch_disjoint_cv":True,
            "C_72_is_previously_examined_and_NOT_independent":True,
            "new_23_in_final_fit_so_not_independent_prospective_test":True,
        },
        "ground_truth_labels_independently_verified":False,
        "source_csvs_and_quarantine_unchanged":True,
        "no_flash_COM3":True,
        "models":results,
        "interpretation":"All 23 ZIP captures used to train 3-class models with old A+B Dark. New-independent prospective test required before firmware promotion.",
        "sklearn_version":sklearn_version,
    }
    (out/"training_manifest.json").write_text(
        json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("MING_TRAINING_DONE",json.dumps({
        "source_zip":str(ZIP),
        "source_zip_sha256":EXPECTED_ZIP_SHA256,
        "n_training":179,
        "training_classes":manifest["dataset"]["combined_train_counts"],
        "models":list(results),
        "report":str(out/"training_manifest.json"),
        "flash_COM3":False,
    }),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--extract",action="store_true")
    group.add_argument("--train",action="store_true")
    ap.add_argument("--out",type=Path,default=OUTPUT_DEFAULT)
    args=ap.parse_args()
    if args.extract:
        extract(args.out)
    elif args.train:
        train(args.out)
