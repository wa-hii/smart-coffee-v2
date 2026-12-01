#!/usr/bin/env python3
"""Train a 4-sensor MQ8-inclusive 10-cycle SVM on A+B plus new MING ZIP.

Uses the existing *native C++* 30-feature contract; all 23 new MING recordings
are included with repeat-group weights. Hyperparameters selected by
LeaveOneGroupOut(origin) CV on 156 old A+B examples ONLY (excluding MING ZIP
whenever MING is held out). The 72 old C cases are diagnostic, already exposed.
No model is deployed, no serial/device writes, no original data modified.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn import __version__ as sklearn_version
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from export_svm30_for_avr import as_c_float, format_array
from svm30_embedded_features import FEATURE_ORDER
from svm10_no_mq8_ablation_20261201 import read as read_old
from train_evaluate_svm10_relabel_20261201 import score
from train_with_uploaded_ming_20261127 import (
    OUTPUT_DEFAULT as MING_DIR,
    EXPECTED_ZIP_SHA256,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "private/svm10_mq8_20261201"
ZIPPED = MING_DIR / "new_ming_23_verified_features.json"
GRID = [(c, gamma) for c in (0.3, 1.0, 3.0) for gamma in (0.03, 0.1)]
LABELS = ("dark", "light", "medium")


def sha(path:Path)->str:
    return sha256(path.read_bytes()).hexdigest()


def make_model(x:np.ndarray,y:np.ndarray,w:np.ndarray,c:float,gamma:float):
    scale=StandardScaler().fit(x)
    clf=SVC(kernel="rbf",C=c,gamma=gamma,class_weight="balanced",
            decision_function_shape="ovo",probability=False)
    clf.fit(scale.transform(x),y,sample_weight=w)
    return scale,clf


def run(out:Path):
    if out.exists():
        raise FileExistsError(f"REFUSE_OVERWRITE_MODEL_OR_FIRMWARE_DATA:{out}")
    frozen,old_train,old_test,_,keep,_,_=read_old()
    uploaded=json.loads(ZIPPED.read_text(encoding="utf8"))
    if (uploaded.get("status")!="23_USER_MING_RECORDINGS_SHA_PINNED_NATIVE_FEATURES"
            or uploaded.get("source_zip_sha256")!=EXPECTED_ZIP_SHA256
            or len(uploaded.get("records",[]))!=23):
        raise RuntimeError("MING_ZIP_RECORDS_NOT_VERIFIED")
    new=uploaded["records"]
    if ((len(old_train),len(old_test))!=(156,72) or
            len(FEATURE_ORDER)!=30 or tuple(frozen["feature_names"])!=FEATURE_ORDER):
        raise RuntimeError("FEATURE_SOURCE_CONTRACT_MISMATCH")
    Xo=np.asarray([e["features10"] for e in old_train],dtype=float)
    Xn=np.asarray([e["features10"] for e in new],dtype=float)
    Xt=np.asarray([e["features10"] for e in old_test],dtype=float)
    X=np.vstack([Xo,Xn])
    yold=np.asarray([e["roast"] for e in old_train],dtype=object)
    ynew=np.asarray([e["roast"] for e in new],dtype=object)
    yt=np.asarray([e["roast"] for e in old_test],dtype=object)
    y=np.concatenate([yold,ynew])
    w=np.asarray([1.0]*156+[float(e["sample_weight"]) for e in new])
    origins=np.asarray([e["origin"] for e in old_train]+[e["origin"] for e in new])
    if (X.shape!=(179,30) or Xt.shape!=(72,30)
            or Counter(y)!={"dark":59,"light":61,"medium":59}
            or abs(w.sum()-176.0)>1e-9
            or not np.isfinite(X).all() or not np.isfinite(Xt).all()
            or len({e["group_key"] for e in new})!=20):
        raise RuntimeError("TRAINING_SHAPE_WEIGHTS_OR_CLASSES_WRONG")
    if sum(name.startswith("mq8_") for name in FEATURE_ORDER)!=6:
        raise RuntimeError("MQ8_MUST_BE_IN_TRAINING_FEATURES")
    fold=list(LeaveOneGroupOut().split(Xo,yold,
               groups=[e["origin"] for e in old_train]))
    if len(fold)!=9:
        raise RuntimeError("EXPECTED_9_ORIGINS")
    search=[]
    for c,gamma in GRID:
        pred=np.empty(156,dtype=object)
        for train_ix,val_ix in fold:
            held_origin=old_train[val_ix[0]]["origin"]
            new_ix=[156+i for i,e in enumerate(new) if e["origin"]!=held_origin]
            ids=np.concatenate([train_ix,np.asarray(new_ix,dtype=int)])
            if held_origin in origins[ids]:
                raise RuntimeError("FOLD_ORIGIN_LEAKAGE")
            s,clf=make_model(X[ids],y[ids],w[ids],c,gamma)
            pred[val_ix]=clf.predict(s.transform(Xo[val_ix]))
        s=score(yold,pred)
        search.append({"C":c,"gamma":gamma,"cv":s})
        print("MQ8_CV",c,gamma,round(s["balanced_accuracy"]*100,2),
              round(s["macro_f1"]*100,2),flush=True)
    chosen=max(search,key=lambda item:(item["cv"]["macro_f1"],
                                      item["cv"]["balanced_accuracy"],
                                      -item["C"],-item["gamma"]))
    s,clf=make_model(X,y,w,chosen["C"],chosen["gamma"])
    ns=int(len(clf.support_vectors_))
    n_support=tuple(map(int,clf.n_support_))
    if (tuple(map(str,clf.classes_))!=LABELS
            or ns>250 or ns!=sum(n_support)
            or clf.support_vectors_.shape!=(ns,30)
            or clf.dual_coef_.shape!=(2,ns)
            or clf.intercept_.shape!=(3,)
            or not np.isfinite(clf.support_vectors_).all()):
        raise RuntimeError("MODEL_INCOMPATIBLE_WITH_30_FEATURE_AVR_CONTRACT")
    # Snapshot after CV choice: old C is historically inspected, report only.
    pc=clf.predict(s.transform(Xt))
    sc=score(yt,pc)
    # Additional batch-disjoint internal diagnostic for new MING
    batches=sorted({e["batch"] for e in new},key=int)
    pnew=np.empty(23,dtype=object)
    for batch in batches:
        tr_new=np.asarray([156+i for i,e in enumerate(new) if e["batch"]!=batch],dtype=int)
        va=np.asarray([i for i,e in enumerate(new) if e["batch"]==batch],dtype=int)
        ids=np.concatenate([np.arange(156,dtype=int),tr_new])
        scal,foldmodel=make_model(X[ids],y[ids],w[ids],chosen["C"],chosen["gamma"])
        pnew[va]=foldmodel.predict(scal.transform(Xn[va]))
    out.mkdir(parents=True)
    model_path=out/"svm10_four_sensor_MQ8_augmented179.joblib"
    joblib.dump({
        "model":clf,"scaler":s,"feature_names":tuple(FEATURE_ORDER),
        "cycles":10,"source_MING_zip_sha256":EXPECTED_ZIP_SHA256,
        "training_n":179,"status":"experimental_not_deployed",
    },model_path,compress=3)
    header_path=out/"embedded_svm10_mq8_model.h"
    body=[
        "// PRIVATE: experimental 4-sensor MQ8 retrained SVM10 model (2026-12-01).",
        "// STRICT: cannot be deployed without validating firmware/AVR numerical parity.",
        "#pragma once","#include <stdint.h>","#ifdef __AVR__",
        "#include <avr/pgmspace.h>","#else","#ifndef PROGMEM",
        "#define PROGMEM","#endif","#endif",
        "namespace EmbeddedSvm30Parameters {",
        "static constexpr uint8_t kFeatures = 30;",
        f"static constexpr uint8_t kSV = {ns};",
        f"static constexpr float kGamma = {as_c_float(clf._gamma)};",
        format_array("kNSupport",clf.n_support_,ctype="uint8_t"),
        format_array("kMean",s.mean_),
        format_array("kScale",s.scale_),
        format_array("kSVectors",clf.support_vectors_.ravel()),
        format_array("kDualCoef",clf.dual_coef_.ravel()),
        format_array("kIntercept",clf.intercept_),
        "}"
    ]
    header_path.write_text("\n".join(body)+"\n",encoding="utf8")
    csvout=out/"historical_C72_and_new_MING23_predictions.csv"
    with csvout.open("w",encoding="utf8",newline="") as fo:
        writer=csv.writer(fo)
        writer.writerow(["cohort","path","actual","predicted","type"])
        for e,p in zip(old_test,pc):
            writer.writerow(["C_historical",e["relative_path"],e["roast"],p,
                             "ALREADY_EXPOSED_DO_NOT_OPTIMIZE"])
        for e,p in zip(new,pnew):
            writer.writerow(["ZIP_MING",e["filename"],e["roast"],p,
                             "leave_same_batch_out"])
    new_metrics={
        "n":23,
        "accuracy":float(np.mean(ynew==pnew)),
        "recall_light":float(np.mean(pnew[ynew=="light"]=="light")),
        "recall_medium":float(np.mean(pnew[ynew=="medium"]=="medium")),
        "counts_predicted":dict(Counter(pnew))
    }
    manifest={
        "status":"SVM10_MQ8_AUGMENTED_179_TRAINED_EXPERIMENTAL_NOT_DEPLOYED",
        "cycles":10,"ai_test_minutes":5,
        "take_data_cycles_unchanged":30,
        "training_n":179,"training_classes":dict(Counter(y)),
        "training_old_A_B":156,"training_zip_MING":23,
        "zip_group_repeat_weight_total":20,
        "training_origin_disjoint_cv":True,
        "training_cv_n":156,
        "feature_order":list(FEATURE_ORDER),
        "model_sensor_sources":["TGS822","TGS2602","TGS816","MQ8"],
        "num_features":30,
        "mq8_features":[n for n in FEATURE_ORDER if n.startswith("mq8_")],
        "candidate_grid":search,
        "selected":{ "C":chosen["C"],"gamma":chosen["gamma"],
                     "cross_validation":chosen["cv"]},
        "historical_C_already_exposed_n":72,
        "historical_C_for_diagnostics_only":sc,
        "new_MING_batch_disjoint_internal_diagnostics":new_metrics,
        "support_vectors":ns,
        "support_vectors_per_class":n_support,
        "estimated_sv_vectors_flash_bytes":ns*30*4,
        "estimated_svm_coefficients_flash_bytes":2*ns*4,
        "source_zip_sha256":EXPECTED_ZIP_SHA256,
        "feature_source_zip_verified_json_sha256":sha(ZIPPED),
        "model_sha256":sha(model_path),
        "private_header_sha256":sha(header_path),
        "source_csv_modified":False,
        "com3_firmware_modified":False,
        "future_validation_needed":[
            "Correct code for variable support vector count",
            "Verify native C++ output parity against sklearn",
            "Build firmware AVR and measure Flash/RAM",
            "Verify physical roast ground truth; independent prospective dataset",
        ],
        "sklearn_version":sklearn_version,
    }
    (out/"training_manifest.json").write_text(
        json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print("MQ8_SVM10_FINAL",json.dumps({
        "C":chosen["C"],"gamma":chosen["gamma"],
        "cv":chosen["cv"],
        "old_C_diagnostic":sc,"new_MING_cv":new_metrics,
        "support_vectors":ns,"n_support_by_class":n_support,
        "header":str(header_path),"model":str(model_path),
        "not_flashed":True
    },ensure_ascii=False),flush=True)


if __name__=="__main__":
    run(OUT)
