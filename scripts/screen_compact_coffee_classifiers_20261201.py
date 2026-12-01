#!/usr/bin/env python3
"""Compare practical coffee roast classification models using existing E-Nose data.

Experiment 10 cycles / 5 minutes, three physical sensors, 24 native features
excluding MQ8. Existing A+B=156 and user ZIP MING=23 for each training fold.
Score ONLY old A+B out-of-origin records (156), while excluding new MING
whenever MING is the origin held out. The historical C is NOT touched or used
for model selection. New ZIP labels are used for training, not independent test.

Exploratory non-nested LeaveOneGroupOut CV for model comparison only, not
deployment evidence or prospective performance claims. No data/firmware writes.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.cross_decomposition import PLSRegression
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import ExtraTreesClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, confusion_matrix
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC, SVC

from svm10_no_mq8_ablation_20261201 import read as load_verified
from train_with_uploaded_ming_20261127 import OUTPUT_DEFAULT, EXPECTED_ZIP_SHA256

OUT_DEFAULT=Path("private/svm10_relabel_20261201/compact_classifier_screening_20261201")
FROZEN_ZIP=OUTPUT_DEFAULT/"new_ming_23_verified_features.json"
TARGETS=("dark","light","medium")
TEST_MODELS=[
    "SVM_RBF_locked_C03_g003",
    "LinearSVC_C01",
    "LinearSVC_C1",
    "LogReg_C01",
    "LogReg_C1",
    "LogReg_C10",
    "LDA_shrink_auto",
    "PLSDA_2",
    "PLSDA_4",
    "ExtraTrees_48_depth4",
    "GradBoost_45_depth1",
    "GradBoost_45_depth2",
]


class PLSDA(BaseEstimator,ClassifierMixin):
    """Minimal projection classifier, target encoding fixed to all 3 classes."""
    def __init__(self,n_components=2):
        self.n_components=n_components
    def fit(self,X,y,sample_weight=None):
        self.classes_=np.asarray(TARGETS)
        onehot=(np.asarray(y)[:,None]==self.classes_[None,:]).astype(float)
        self.scale_=StandardScaler().fit(X)
        self.model_=PLSRegression(n_components=self.n_components,scale=False)
        if sample_weight is not None:
            # Scikit-learn PLSRegression does not support sample_weight.
            # Weighted row duplication is unsuitable for half-weight ZIP
            # repeats, so sample-weighted PLS is excluded from this screen.
            raise ValueError("WEIGHTS_UNSUPPORTED_FOR_PLS")
        self.model_.fit(self.scale_.transform(X),onehot)
        return self
    def predict(self,X):
        pred=self.model_.predict(self.scale_.transform(X))
        return self.classes_[np.argmax(pred,axis=1)]


def model_for(name):
    if name=="SVM_RBF_locked_C03_g003":
        return Pipeline([("scaler",StandardScaler()),
            ("classifier",SVC(C=.3,gamma=.03,kernel="rbf",
                              class_weight="balanced"))])
    if name.startswith("LinearSVC_C"):
        c={"LinearSVC_C01":.1,"LinearSVC_C1":1.0}[name]
        return Pipeline([("scaler",StandardScaler()),
            ("classifier",LinearSVC(C=c,class_weight="balanced",
                                    random_state=42,max_iter=10000))])
    if name.startswith("LogReg_C"):
        c={"LogReg_C01":.1,"LogReg_C1":1.0,"LogReg_C10":10.0}[name]
        return Pipeline([("scaler",StandardScaler()),
            ("classifier",LogisticRegression(C=c,class_weight="balanced",
                solver="lbfgs",max_iter=3000,random_state=42))])
    if name=="LDA_shrink_auto":
        return Pipeline([("scaler",StandardScaler()),
            ("classifier",LinearDiscriminantAnalysis(
                solver="lsqr",shrinkage="auto"))])
    if name.startswith("PLSDA_"):
        return PLSDA(n_components=int(name.split("_")[1]))
    if name=="ExtraTrees_48_depth4":
        return ExtraTreesClassifier(n_estimators=48,max_depth=4,
                                    min_samples_leaf=2,class_weight="balanced",
                                    random_state=42,n_jobs=1)
    if name.startswith("GradBoost_45_depth"):
        return GradientBoostingClassifier(n_estimators=45,learning_rate=.07,
                                          max_depth=int(name[-1]),
                                          min_samples_leaf=5,random_state=42)
    raise KeyError(name)


def fit(model,X,y,weights,name):
    # Pipeline accepts sample_weight only on its estimator, not the scaler;
    # scaler is fitted on training only to prevent validation leakage.
    # Duplication-adjusted weights apply to SVC, LinearSVC, LogReg, ExtraTrees.
    if isinstance(model,Pipeline):
        if name=="LDA_shrink_auto":
            return model.fit(X,y)
        return model.fit(X,y,classifier__sample_weight=weights)
    if name.startswith("PLSDA") or name.startswith("GradBoost"):
        # For models with no supported sample weights in this setup,
        # reduce three duplicated Medium batch groups by retaining only
        # one fixed representative per group in all folds.
        raise ValueError("CALL_WITH_REDUCED_REPEATS")
    return model.fit(X,y,sample_weight=weights)


def main(out:Path, uniform_groups:bool=False):
    if out.exists():
        raise FileExistsError("DO_NOT_OVERWRITE_EXISTING_BENCHMARK")
    data,train,hold,_,selected,_,_=load_verified()
    z=json.loads(FROZEN_ZIP.read_text(encoding="utf8"))
    if (z.get("status")!="23_USER_MING_RECORDINGS_SHA_PINNED_NATIVE_FEATURES"
        or z.get("source_zip_sha256")!=EXPECTED_ZIP_SHA256
        or len(z["records"])!=23):
        raise RuntimeError("ZIP_DATASET_NOT_VERIFIED")
    idx=[i for i,_ in selected]
    base=np.asarray([[r["features10"][i] for i in idx] for r in train],float)
    extra=np.asarray([[r["features10"][i] for i in idx] for r in z["records"]],float)
    X=np.vstack([base,extra])
    Y=np.asarray([r["roast"] for r in train]+[r["roast"] for r in z["records"]],dtype=object)
    W=np.asarray([1.]*156+[r["sample_weight"] for r in z["records"]],dtype=float)
    origins=np.asarray([r["origin"] for r in train]+[r["origin"] for r in z["records"]],dtype=object)
    if X.shape!=(179,24) or Counter(Y)!={"dark":59,"light":61,"medium":59} or len(hold)!=72:
        raise RuntimeError("UNEXPECTED_FEATURE_SET")
    if not np.isfinite(X).all():
        raise RuntimeError("NONFINITE_FEATURES")
    # For PLS-DA / GradientBoosting, use stable subset of 20 unique ZIP
    # label/batch groups (rather than treating duplicates as independent).
    chosen={}
    for i,r in enumerate(z["records"]):
        chosen.setdefault(r["group_key"],156+i)
    unique_extra=np.asarray(sorted(chosen.values()),int)
    assert len(unique_extra)==20
    folds=list(LeaveOneGroupOut().split(base,Y[:156],
                           groups=origins[:156]))
    assert len(folds)==9
    results=[]
    out.mkdir(parents=True)
    for name in TEST_MODELS:
        prediction=np.empty(156,dtype=object)
        for tr,va in folds:
            o=origins[va[0]]
            if any(origins[j]!=o for j in va):
                raise RuntimeError("ORIGIN_VALIDATION_CONTAINS_MULTIPLE_ORIGINS")
            is_nonweighted_model=(name.startswith("PLSDA") or
                                  name.startswith("GradBoost"))
            include=(unique_extra if (is_nonweighted_model or uniform_groups)
                     else np.arange(156,179))
            additions=include[origins[include]!=o]
            ids=np.concatenate([tr,additions])
            if o in origins[ids]:
                raise RuntimeError("ORIGIN_LEAKAGE")
            clf=model_for(name)
            if is_nonweighted_model:
                clf.fit(X[ids],Y[ids])
            else:
                fit(clf,X[ids],Y[ids],
                    np.ones(len(ids),dtype=float) if uniform_groups else W[ids],name)
            prediction[va]=clf.predict(X[va])
        record={
            "model":name,
            "valid_n":156,
            "balanced_accuracy":float(balanced_accuracy_score(Y[:156],prediction)),
            "macro_f1":float(f1_score(Y[:156],prediction,average="macro")),
            "accuracy":float(accuracy_score(Y[:156],prediction)),
            "recall":{
                k:float(np.mean(prediction[Y[:156]==k]==k))
                for k in TARGETS
            },
            "confusion_order":list(TARGETS),
            "confusion_matrix":confusion_matrix(
                    Y[:156],prediction,labels=TARGETS).tolist(),
                "model_uses_20_distinct_zip_groups_instead_of_weighting":
                is_nonweighted_model or uniform_groups,
        }
        results.append(record)
        print("ORIGIN_CV_MODEL",name,
              "balanced",round(record["balanced_accuracy"]*100,2),
              "F1",round(record["macro_f1"]*100,2),
              "accuracy",round(record["accuracy"]*100,2),flush=True)
    results.sort(key=lambda d:(-d["macro_f1"],-d["balanced_accuracy"],d["model"]))
    # Fit top two on all 156+23, still NO cohort-C inspection.
    for item in results[:2]:
        name=item["model"]
        m=model_for(name)
        unweighted=(name.startswith("PLSDA") or name.startswith("GradBoost"))
        include=(np.concatenate([np.arange(156),unique_extra])
                 if (unweighted or uniform_groups) else np.arange(179))
        if unweighted:
            m.fit(X[include],Y[include])
        else:
            fit(m,X[include],Y[include],
                np.ones(len(include),dtype=float) if uniform_groups else W[include],name)
        path=out/(name+".joblib")
        joblib.dump({"model":m,"features":[n for _,n in selected],
                     "status":"research_not_deployed",
                     "trained_source":(
                          "156 A+B, 20 distinct ZIP MING label/batch groups"
                          if (unweighted or uniform_groups)
                          else "156 A+B, 23 ZIP MING weighted by label/batch"),
                     "validation":"156 out-of-origin folds, C not examined"},path,compress=3)
        item["private_model_artifact"]=path.name
        item["private_model_sha256"]=sha256(path.read_bytes()).hexdigest()
        if name.startswith("LogReg") or name.startswith("LinearSVC"):
            model=m.named_steps["classifier"]
            item["linear_coef_shape"]=list(model.coef_.shape)
            item["coefficient_float32_bytes"]=int(model.coef_.size*4)
            item["actual_avr_flash_verified"]=False
    manifest={
        "status":"RESEARCH_COMPACT_CLASSIFIER_10_CYCLE_GROUP_CV",
        "source_zip_sha256":EXPECTED_ZIP_SHA256,
        "n_features":24,
        "sensors":["TGS822","TGS2602","TGS816"],
        "mq8_used":False,
        "cycles":10,
        "training_old":156,
        "training_extra":23,
        "uniform_one_per_batch_all_models":uniform_groups,
        "training_new_distinct_batch_groups":20,
        "same_176_rows_in_every_fitting_fold":uniform_groups,
        "label_distribution":dict(Counter(Y)),
        "cv_origin_disjoint":True,
        "cv_validation_old_156_only":True,
        "new_ming_excluded_when_ming_held_out":True,
        "historical_C_not_examined":True,
        "selection_on_training_cv":True,
        "evaluation_not_pristine_independent":True,
        "candidate_count":len(TEST_MODELS),
        "results":results,
        "device_unchanged":True,
        "no_firmware_flash":True,
        "caution":"Model selection CV can be optimistic. Need new held-out prospective batch/session set, and label verification. 'Best' is preliminary.",
    }
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("CLASSIFIER_SCREEN_FINAL",json.dumps({
        "best":results[:5],
        "cv_in_fold_new_ming_not_tested":True,
        "output_path":str(out/"manifest.json"),
        "firmware_unchanged":True,
    },ensure_ascii=False),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=OUT_DEFAULT)
    ap.add_argument("--uniform-groups",action="store_true",
                    help="Use exactly one ZIP capture per label/batch for EVERY model")
    args=ap.parse_args()
    main(args.out,args.uniform_groups)
