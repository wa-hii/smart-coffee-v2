#!/usr/bin/env python3
"""Reversibly isolate 46 cohort-C SVM10 mistakes, without deleting any CSV.

This is a TEMPORARY DIAGNOSTIC EXCLUSION of test data, NOT training cleanup:
incorrect prediction is not proof that a recording or its label is wrong.
No retraining and no device/COM3 access. A checksum-verified immutable copy is
made before each CSV is moved outside the training/evaluation dataset tree.

  python scripts/quarantine_svm10_mispredicted_cohort_c_20261201.py
  python scripts/quarantine_svm10_mispredicted_cohort_c_20261201.py --apply
  python scripts/quarantine_svm10_mispredicted_cohort_c_20261201.py --restore
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private" / "svm10_relabel_20261201"
DATA = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/data/dataset sorting")
# Must be OUTSIDE dataset sorting, so rglob across cohort status folders excludes it.
QUARANTINE = DATA.parent / "prediction_mismatch_quarantine_svm10_20261201"
BACKUP = PRIVATE / "mispredicted_46_originals_backup"
PREDICTIONS = PRIVATE / "retrained_cv_selected_v1/holdout_c_predictions.csv"
FEATURES = PRIVATE / "svm10_updated_228_sha_locked_features.json"
MANIFEST = QUARANTINE / "manifest.json"


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def planned() -> tuple[list[dict], list[dict]]:
    data = json.loads(FEATURES.read_text(encoding="utf-8"))
    if data.get("status") != "SHA_PINNED_228_UPDATED_SVM10_FEATURES":
        raise ValueError("FEATURES_MUST_BE_VERIFIED_228_RECORDS")
    refs = {r["relative_path"]: r for r in data["rows"]}
    with PREDICTIONS.open(encoding="utf-8-sig", newline="") as f:
        results = list(csv.DictReader(f))
    if (len(refs) != 228 or len(results) != 72 or
            len({r["relative_path"] for r in results}) != 72):
        raise RuntimeError("UNEXPECTED_HOLDOUT_OR_COHORT_SIZE")
    if {r["relative_path"] for r in results} != {
            path for path, r in refs.items() if r["cohort"] == "c"}:
        raise RuntimeError("PREDICTION_AND_FEATURE_COHORT_DIFFER")
    entries = []
    correct = []
    for item in results:
        rel = item["relative_path"]
        r = refs[rel]
        src = DATA / Path(rel)
        if (not rel.startswith("c/kept/") or r["cohort"] != "c"
                or item["origin"] != r["origin"]
                or item["actual"] != r["roast"]
                or (item["actual"] == item["predicted"]) != (item["match"] == "1")
                or item["match"] not in ("0", "1")):
            raise RuntimeError(f"BAD_EVALUATION_PREDICTION:{rel}")
        if not src.is_file() or digest(src) != r["sha256"]:
            raise RuntimeError(f"SOURCE_FILE_CHANGED_SINCE_TRAINING:{rel}")
        with src.open(encoding="utf-8-sig", newline="") as h:
            row = next(csv.DictReader(h), None)
        if (row is None or row["sample_id"] != r["sample_id"]
                or row["roast_level"].lower() != r["roast"]):
            raise RuntimeError(f"CSV_LABEL_MISMATCH:{rel}")
        if item["match"] == "1":
            correct.append(rel)
            continue
        dst = QUARANTINE / Path(rel)
        backup = BACKUP / Path(rel)
        if dst.exists() or backup.exists():
            raise FileExistsError(f"QUARANTINE_OR_BACKUP_ALREADY_EXISTS:{rel}")
        entries.append({
            "relative_path": rel, "actual": item["actual"],
            "prediction": item["predicted"], "sha256": r["sha256"],
            "quarantine_relative_path": rel,
            "reason": "misclassified_on_retrained_svm10_cohort_c_NOT_invalid_data",
            "source_group": "c", "will_be_excluded_from_data_sorting": True,
        })
    if (len(entries), len(correct)) != (46, 26):
        raise RuntimeError(f"EXPECTED_46_MISMATCHES_AND_26_MATCHES:{len(entries)}:{len(correct)}")
    if Counter(e["actual"] for e in entries) != {"medium": 27, "dark": 19}:
        raise RuntimeError("UNEXPECTED_WRONG_LABEL_DISTRIBUTION")
    return entries, correct


def apply() -> None:
    if QUARANTINE.exists() or BACKUP.exists():
        raise FileExistsError("QUARANTINE_ALREADY_EXISTS_REFUSE_REAPPLY")
    entries, correct = planned()
    print("PRECHECK_PASS", len(entries), "will_move", len(correct),
          "correct_predictions_to_preserve", flush=True)
    BACKUP.mkdir(parents=True, exist_ok=False)
    # All backups completed and hash-verified before moving any original.
    for entry in entries:
        rel = Path(entry["relative_path"])
        original = DATA / rel
        duplicate = BACKUP / rel
        duplicate.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, duplicate)
        if digest(duplicate) != entry["sha256"]:
            raise RuntimeError(f"BACKUP_CHECKSUM_FAILED_STOP_NO_MOVE:{rel}")
    QUARANTINE.mkdir(parents=True, exist_ok=False)
    manifest = {
        "status": "BACKUP_VERIFIED_BEFORE_MOVE",
        "created_at": datetime.now().isoformat(),
        "dataset_root": str(DATA),
        "quarantine_root": str(QUARANTINE),
        "backup_root": str(BACKUP),
        "model_name": "retrained_svm10_A_B_156_not_deployed",
        "evaluation_set": "cohort_c_72",
        "misclassified_to_quarantine": 46,
        "correct_predictions_kept": 26,
        "cohort_a_b_training_unchanged": True,
        "label_is_not_known_to_be_incorrect": True,
        "model_training_performed": False,
        "atmega_firmware_modified": False,
        "warnings": [
            "Choosing test data using prediction correctness invalidates future comparisons on remaining test files",
            "Removing 46 files from cohort C does NOT change a model trained on cohorts A+B",
            "Do not label any of these files as corrupt without independent ground truth",
            "Do not treat remaining C=26 as an independent test set",
        ],
        "entries": entries,
        "correct_predictions_left_in_cohort_c": correct,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        for e in entries:
            rel = Path(e["relative_path"])
            src = DATA / rel
            dst = QUARANTINE / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not src.is_file() or digest(src) != e["sha256"] or dst.exists():
                raise RuntimeError(f"SOURCE_CHANGED_DURING_TRANSACTION:{rel}")
            src.rename(dst)
            if digest(dst) != e["sha256"]:
                raise RuntimeError(f"QUARANTINED_FILE_CHECKSUM_MISMATCH:{rel}")
    except BaseException:
        manifest["status"] = "INTERRUPTED_REVIEW_MANIFEST_AND_BACKUP"
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        raise
    manifest["status"] = "46_FILES_QUARANTINED_AND_VERIFIED"
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for e in entries:
        rel = Path(e["relative_path"])
        assert not (DATA / rel).exists()
        assert digest(QUARANTINE / rel) == digest(BACKUP / rel) == e["sha256"]
    assert len(list((DATA / "c/kept").glob("*.csv"))) == 26
    assert len(list(DATA.rglob("kept/*.csv"))) == 186
    print("QUARANTINE_APPLIED_VERIFIED", json.dumps({
        "files_moved": 46, "original_heldout_remaining": 26,
        "all_kept_remaining": 186, "train_a_b_unchanged": True,
        "quarantine": str(QUARANTINE), "backup": str(BACKUP),
        "no_model_or_firmware_change": True,
    }), flush=True)


def restore() -> None:
    if not MANIFEST.is_file():
        raise FileNotFoundError("NO_VERIFIED_QUARANTINE_MANIFEST")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if (manifest.get("status") != "46_FILES_QUARANTINED_AND_VERIFIED"
            or len(manifest.get("entries", [])) != 46):
        raise RuntimeError("NO_FINISHED_QUARANTINE_TO_RESTORE")
    for e in manifest["entries"]:
        rel = Path(e["relative_path"])
        if ((DATA/rel).exists() or not (QUARANTINE/rel).is_file()
                or digest(QUARANTINE/rel) != e["sha256"]
                or digest(BACKUP/rel) != e["sha256"]):
            raise RuntimeError(f"RESTORE_PREFLIGHT_FAIL:{rel}")
    for e in manifest["entries"]:
        rel = Path(e["relative_path"])
        (DATA/rel).parent.mkdir(parents=True, exist_ok=True)
        (QUARANTINE/rel).rename(DATA/rel)
        assert digest(DATA/rel) == e["sha256"]
    manifest["status"] = "46_FILES_RESTORED_FROM_QUARANTINE"
    manifest["restored_at"] = datetime.now().isoformat()
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert len(list((DATA/"c/kept").glob("*.csv"))) == 72
    print("ALL_46_RESTORED_AND_VERIFIED", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--restore", action="store_true")
    args = cli.parse_args()
    if args.apply:
        apply()
    elif args.restore:
        restore()
    else:
        entries, correct = planned()
        print("DRY_RUN_ONLY", len(entries), "mismatches would be moved,",
              len(correct), "correct predictions remain")
        for e in entries:
            print("MOVE", e["relative_path"], e["actual"], "=>", e["prediction"])
