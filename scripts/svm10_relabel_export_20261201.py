#!/usr/bin/env python3
"""Strict, read-only 10-cycle training feature export from relabeled CSVs.

Uses the SAME native C++ 30-dimensional embedded feature accumulator as AVR.
Training cohort a+b; lockout evaluation cohort c. Never mutates CSVs,
rewrites the 2026-11-10 audit, updates a model, or accesses hardware.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

from audit_svm10_on_pinned_dataset import build_native, native
from svm30_roast_model import ADC_COLUMNS
from svm30_embedded_features import FEATURE_ORDER

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/data/dataset sorting")
RELABELED = Path("D:/ENOSE/smart-coffee-v2-hardware/smart-coffee-v2-hardware/private/m_tem_to_d_tem_relabel_backups/backup_20261201_213055_013892/manifest.json")
CLASS = {"L": "light", "M": "medium", "D": "dark"}
TOTAL = 900


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out: Path) -> None:
    if out.exists():
        raise FileExistsError(f"REFUSE_OVERWRITE_EXISTING_DATASET_EXPORT:{out}")
    manifest = json.loads(RELABELED.read_text(encoding="utf-8"))
    if manifest.get("status") != "RELABELED_AND_VERIFIED" or len(manifest.get("entries", [])) != 23:
        raise RuntimeError("M_TEM_RELABEL_MANIFEST_NOT_VERIFIED")
    for entry in manifest["entries"]:
        target = DATA / entry["destination"]
        if not target.is_file() or digest(target) != entry["new_sha256"]:
            raise RuntimeError(f"RELABEL_FILE_CHANGED:{target}")
    if list(DATA.rglob("M-TEM*.csv")):
        raise RuntimeError("M_TEM_STILL_PRESENT")
    kept = sorted(p for p in DATA.rglob("*.csv") if p.is_file() and p.parent.name == "kept")
    if len(kept) != 232:
        raise RuntimeError(f"EXPECTED_232_KEPT_GOT_{len(kept)}")
    out.mkdir(parents=True)
    exe = out / "svm10_native_feature_extractor.exe"
    build_native(exe, 10)
    accepted = []
    rejected = []
    seen_paths = set()
    sensor_trace = defaultdict(list)
    for path in kept:
        rel = path.relative_to(DATA).as_posix()
        name = path.name
        key = name.split("_B")[0]
        origin = key[2:]
        label = CLASS.get(key[:1])
        if not label or len(key) < 4 or key[1:2] != "-" or key == "M-TEM":
            raise ValueError(f"UNEXPECTED_FILENAME:{rel}")
        with path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            header = reader.fieldnames or []
            rows = list(reader)
        if (len(header) != len(set(header)) or
                not set(ADC_COLUMNS).issubset(header) or
                not {"timestamp", "sample_id", "roast_level", "origin",
                     "batch_id", "run_id", "phase", "sample_idx"}.issubset(header)):
            raise RuntimeError(f"UNEXPECTED_CSV_SCHEMA:{rel}")
        if "INCOMPLETE" in name.upper() or len(rows) != TOTAL:
            rejected.append({"path": rel, "rows": len(rows),
                             "reason": "incomplete_or_not_900"})
            continue
        if any(r["sample_id"] != key or r["roast_level"].lower() != label for r in rows):
            raise RuntimeError(f"INVALID_LABEL:{rel}")
        if any((r.get(col) is None or r[col] == "") for r in rows for col in ADC_COLUMNS):
            raise RuntimeError(f"MISSING_ADC:{rel}")
        lines = []
        sensor_lines = []
        prev_ts = None
        for i, row in enumerate(rows):
            cyc, index = divmod(i, 30)
            phase = "purging" if index < 25 else "collecting"
            sample_index = index + 1 if index < 25 else index - 24
            if (int(row["run_id"]) != cyc + 1 or
                    row["phase"] != phase or
                    int(row["sample_idx"]) != sample_index):
                raise RuntimeError(f"INVALID_CYCLE_SEQUENCE:{rel}:{i}")
            vals = [float(row[k]) for k in ADC_COLUMNS]
            if any(v < 0 or v > 32767 or int(v) != v for v in vals):
                raise RuntimeError(f"INVALID_ADC_VALUE:{rel}:{i}")
            v = [str(int(x)) for x in vals]
            lines.append(" ".join([str(cyc+1), str(0 if phase == "purging" else 1),
                                   str(sample_index), *v]))
            sensor_lines.append("|".join(v))
        case = native(exe, lines, 300)
        if len(case["features"]) != 30:
            raise RuntimeError(f"INVALID_SVM10_FEATURES:{rel}")
        batch = name.split("_B", 1)[1].split("_", 1)[0].split(".", 1)[0]
        if not batch.isdigit():
            raise RuntimeError(f"INVALID_BATCH_ID:{rel}")
        cohort = path.relative_to(DATA).parts[0]
        if cohort not in ("a", "b", "c"):
            raise RuntimeError(f"INVALID_COHORT:{rel}")
        trace_sha = hashlib.sha256("\n".join(sensor_lines).encode()).hexdigest()
        sensor_trace[trace_sha].append(rel)
        if rel in seen_paths:
            raise RuntimeError("DUPLICATE_FILENAME")
        seen_paths.add(rel)
        accepted.append({
            "relative_path": rel, "filename": name, "cohort": cohort,
            "origin": origin, "batch": batch, "roast": label, "sample_id": key,
            "sha256": digest(path), "sensor_sha256": trace_sha,
            "n_samples_raw": 900, "ai_cycles": 10, "n_samples_for_ai": 300,
            "features10": case["features"],
        })
        if len(accepted) % 50 == 0:
            print("SVM10_RELABEL_EXTRACTED", len(accepted), flush=True)
    if len(accepted) != 228 or len(rejected) != 4:
        raise RuntimeError(f"EXPECTED_228_VALID_AND_4_INCOMPLETE:{len(accepted)}/{len(rejected)}")
    if len({r["sample_id"] for r in accepted}) != 20:
        raise RuntimeError("EXPECTED_20_ORIGIN_ROAST_TYPES")
    if Counter(r["cohort"] for r in accepted) != {"a": 64, "b": 92, "c": 72}:
        raise RuntimeError("EXPECTED_COHORT_COUNTS_64_92_72")
    if any(len(v) > 1 for v in sensor_trace.values()):
        raise RuntimeError("DUPLICATE_RAW_SENSOR_TRACE_PRESENT")
    train = [r for r in accepted if r["cohort"] in ("a", "b")]
    held = [r for r in accepted if r["cohort"] == "c"]
    train_groups = {(r["origin"], r["batch"]) for r in train}
    held_groups = {(r["origin"], r["batch"]) for r in held}
    if not train_groups.isdisjoint(held_groups):
        raise RuntimeError("ORIGIN_BATCH_TRAIN_TEST_LEAKAGE")
    data = {
        "status": "SHA_PINNED_228_UPDATED_SVM10_FEATURES",
        "data_root": str(DATA),
        "source_relabel_manifest_sha256": digest(RELABELED),
        "rows": accepted,
        "rejected": rejected,
        "feature_names": list(FEATURE_ORDER),
        "feature_extractor": "native production C++ first 300 of 900 records",
        "train_cohorts": ["a", "b"], "locked_test_cohort": "c",
        "class_counts": dict(Counter(r["roast"] for r in accepted)),
        "train_counts": dict(Counter(r["roast"] for r in train)),
        "test_counts": dict(Counter(r["roast"] for r in held)),
        "holdout_never_used_for_fitting_or_hyperparameter_selection": True,
        "ground_truth_relabel_physically_unverified": True,
        "source_csvs_mutated": False,
        "hardware_access": False,
    }
    (out / "svm10_updated_228_sha_locked_features.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("SVM10_NEW_DATASET_EXPORT_PASS", json.dumps({
        "accepted": len(accepted), "rejected": len(rejected),
        "train": len(train), "test": len(held),
        "types": len({r["sample_id"] for r in accepted}),
        "train_classes": data["train_counts"], "test_classes": data["test_counts"],
    }), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path)
    run(ap.parse_args().out)
