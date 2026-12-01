#!/usr/bin/env python3
"""Export previously trained 3-sensor SVM10 (179 records) into AVR PROGMEM.

Importantly: MQ8 is never a model input. Reuse the already trained model,
without changing or deleting the original CSV or flash image.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import joblib
import numpy as np

from export_svm30_for_avr import as_c_float, format_array
from svm30_embedded_features import FEATURE_ORDER

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"private/svm10_relabel_20261201/new_ming_20261127_training_3s"
OUT=ROOT/"private/svm10_3sensor_20261201"
EXPECTED_CLASSES=("dark","light","medium")


def sha(p:Path):
    return sha256(p.read_bytes()).hexdigest()


def main():
    if OUT.exists():
        raise FileExistsError("NO_OVERWRITE_EXISTING_3_SENSOR_EXPORT")
    model_path=SOURCE/"SVM_10cycles_3s.joblib"
    info=json.loads((SOURCE/"training_manifest.json").read_text(encoding="utf8"))
    entry=info["models"]["SVM_10cycles_3s"]
    if (info.get("status")!="USER_ZIP_23_NEW_MING_INTEGRATED_3CLASS_SVM_RF_TRAINING_OFFLINE"
            or entry["model_sha256"]!=sha(model_path)
            or entry["n_support_vectors"]!=154
            or info["dataset"]["training_179"]!=179
            or info["no_flash_COM3"] is not True):
        raise RuntimeError("OLD_3S_TRAINING_PROVENANCE_INVALID")
    obj=joblib.load(model_path)
    sv=obj["model"]
    scaler=obj["scaler"]
    names=list(obj["feature_names"])
    all_names=list(FEATURE_ORDER)
    indices=[all_names.index(name) for name in names]
    if (obj.get("n_cycles")!=10 or
            obj.get("status")!="research_only_not_flashed"
            or len(names)!=24 or len(set(names))!=24
            or any(name.startswith("mq8_") for name in names)
            or indices!=[i for i,name in enumerate(all_names)
                         if not name.startswith("mq8_")]
            or len(all_names)!=30
            or tuple(map(str,sv.classes_))!=EXPECTED_CLASSES
            or not np.array_equal(sv.n_support_,[48,47,59])
            or sv.support_vectors_.shape!=(154,24)
            or sv.dual_coef_.shape!=(2,154)
            or sv.intercept_.shape!=(3,)
            or not sv.kernel=="rbf"
            or abs(sv._gamma-0.03)>1e-10
            or abs(sv.C-0.3)>1e-10
            or scaler.mean_.shape!=(24,)
            or scaler.scale_.shape!=(24,)
            or not all(np.isfinite(a).all() for a in (
                sv.support_vectors_,sv.dual_coef_,sv.intercept_,
                scaler.mean_,scaler.scale_))
            or np.any(scaler.scale_<=0)):
        raise RuntimeError("MODEL_3S_FEATURE_ORDER_OR_DIMENSIONS_MISMATCH")
    OUT.mkdir(parents=True)
    header=OUT/"embedded_svm10_3sensor_model.h"
    body=[
        "// PRIVATE: 3-sensor SVM10, 24 features, MQ8 excluded (2026-12-01).",
        "// The raw MCU extractor still emits 30 values; PROGMEM index mapping",
        "// ensures all six MQ8 values are never used for inference.",
        "#pragma once","#include <stdint.h>",
        "#ifdef __AVR__","#include <avr/pgmspace.h>",
        "#else","#ifndef PROGMEM","#define PROGMEM","#endif","#endif",
        "namespace EmbeddedSvm30Parameters {",
        "static constexpr uint8_t kFeatures = 24;",
        "static constexpr uint8_t kSV = 154;",
        f"static constexpr float kGamma = {as_c_float(sv._gamma)};",
        format_array("kFeatureIndices",indices,ctype="uint8_t"),
        format_array("kNSupport",sv.n_support_,ctype="uint8_t"),
        format_array("kMean",scaler.mean_),
        format_array("kScale",scaler.scale_),
        format_array("kSVectors",sv.support_vectors_.ravel()),
        format_array("kDualCoef",sv.dual_coef_.ravel()),
        format_array("kIntercept",sv.intercept_),
        "}"
    ]
    header.write_text("\n".join(body)+"\n",encoding="utf8")
    manifest={
        "status":"SVM10_3S_NO_MQ8_AVR_HEADER_EXPORTED_NOT_DEPLOYED",
        "training_samples":179,"cycles":10,"duration_minutes":5,
        "take_data_cycles_contract":30,
        "model_classes":list(EXPECTED_CLASSES),
        "sensor_sources":["TGS822","TGS2602","TGS816"],
        "mq8_is_ai_feature":False,
        "original_30_feature_extractor_kept":True,
        "input_features":names,
        "raw_extractor_indices":indices,
        "removed_mq8_features":[x for x in all_names if x.startswith("mq8_")],
        "model_features":24,
        "support_vectors":154,"support_by_class":[48,47,59],
        "SVM_C":0.3,"gamma":float(sv._gamma),
        "estimated_support_vectors_flash_bytes":154*24*4,
        "source_joblib_sha256":sha(model_path),
        "source_training_manifest_sha256":sha(SOURCE/"training_manifest.json"),
        "header_sha256":sha(header),
        "training_cv":entry["old_156_origin_disjoint_cv"],
        "historic_C72_diagnostic_not_independent":entry["old_C72_previously_exposed_diagnostic"],
        "physical_labels_verification_complete":False,
        "firmware_flashed":False,
        "not_approved_for_production":True,
    }
    (OUT/"model_manifest.json").write_text(
        json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("SVM10_3_SENSOR_NO_MQ8_EXPORTED",json.dumps({
        "header":str(header),
        "header_sha256":sha(header),
        "included_features":len(names),
        "excluded_mq8":len(manifest["removed_mq8_features"]),
        "support_vectors":154,
        "class_support":manifest["support_by_class"],
        "not_flashed":True
    },ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
