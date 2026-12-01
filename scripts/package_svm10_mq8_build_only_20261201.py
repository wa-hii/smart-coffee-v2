#!/usr/bin/env python3
"""Immutable local build-only package for SVM10+MQ8 candidate on ATmega2560.

Checks model, C++ parity, toolchain output, bootloader region, and build ID.
Never accesses a COM port, AVRDUDE, or any connected hardware. Never uploads.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil

from intelhex import IntelHex

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/"private/svm10_mq8_20261201"
RELEASE=PRIVATE/"build_only_release_20261201"
BUILD=ROOT/".pio/build/svm10_mq8_candidate"
EXPECTED_ID="standalone-svm10-mq8-exp-20261201"
BOOTLOADER_START=253952


def digest(file:Path)->str:
    return sha256(file.read_bytes()).hexdigest()


def main():
    if RELEASE.exists():
        raise FileExistsError("BUILD_ONLY_RELEASE_ALREADY_EXISTS")
    train=json.loads((PRIVATE/"training_manifest.json").read_text(encoding="utf8"))
    parity=json.loads((PRIVATE/"native_parity_manifest.json").read_text(encoding="utf8"))
    header=PRIVATE/"embedded_svm10_mq8_model.h"
    model=PRIVATE/"svm10_four_sensor_MQ8_augmented179.joblib"
    if (train.get("status") !=
             "SVM10_MQ8_AUGMENTED_179_TRAINED_EXPERIMENTAL_NOT_DEPLOYED"
            or train["support_vectors"]!=155
            or train["num_features"]!=30
            or train["model_sensor_sources"]!=[
                "TGS822","TGS2602","TGS816","MQ8"]
            or train["private_header_sha256"]!=digest(header)
            or train["model_sha256"]!=digest(model)
            or parity.get("n_prediction_mismatches")!=0
            or parity.get("n_predictions_matching_sklearn")!=251
            or parity.get("header_sha256")!=digest(header)
            or parity.get("model_sha256")!=digest(model)):
        raise RuntimeError("TRAINING_HEADER_OR_PARITY_NOT_VERIFIED")
    image=BUILD/"firmware.hex"
    elf=BUILD/"firmware.elf"
    if not image.is_file() or not elf.is_file():
        raise FileNotFoundError("AVR_BUILD_NOT_COMPLETE")
    ih=IntelHex(str(image))
    addresses=ih.addresses()
    if not addresses or max(addresses)>=BOOTLOADER_START:
        raise RuntimeError("FIRMWARE_OVERWRITES_BOOTLOADER_REGION")
    blob=bytes(ih.tobinarray())
    if EXPECTED_ID.encode() not in blob:
        raise RuntimeError("FIRMWARE_ID_NOT_MQ8_RETRAINED_BUILD")
    if len(addresses)!=54452:
        raise RuntimeError(f"RECHECK_PLATFORMIO_IMAGE_SIZE:{len(addresses)}")
    if (ROOT/"scripts/platformio_svm10_mq8_candidate.ini").is_file() is False:
        raise FileNotFoundError("MISSING_ISOLATED_PLATFORMIO_PROFILE")
    RELEASE.mkdir(parents=True)
    name="svm10_mq8_10cycle_ATmega2560_experimental_NOT_FLASHED.hex"
    dst=RELEASE/name
    shutil.copy2(image,dst)
    if digest(dst)!=digest(image):
        raise RuntimeError("FIRMWARE_COPY_MISMATCH")
    manifest={
        "status":"AVR_SVM10_MQ8_BUILD_ONLY_NOT_FLASHED",
        "experimental_build_id":EXPECTED_ID,
        "target_board":"ATmega2560",
        "model_sensor_sources":train["model_sensor_sources"],
        "model_features":30,"model_support_vectors":155,
        "training_sample_count":179,
        "ai_cycles":10,"ai_duration_seconds":300,
        "data_cycles_contract":30,
        "standalone_take_data_disabled":True,
        "build_cmd":"pio run -c scripts/platformio_svm10_mq8_candidate.ini -e svm10_mq8_candidate",
        "firmware_filename":name,
        "firmware_hex_sha256":digest(dst),
        "firmware_elf_sha256":digest(elf),
        "source_private_header_sha256":digest(header),
        "native_prediction_parity_251_of_251":True,
        "flash_used_bytes":54452,
        "flash_application_capacity_bytes":253952,
        "static_sram_used_bytes_from_platformio":4237,
        "static_sram_capacity_bytes":8192,
        "max_program_hex_address":max(addresses),
        "bootloader_region_starts_at":BOOTLOADER_START,
        "stack_runtime_not_measured":True,
        "COM_port_verified":False,
        "COM3_not_connected_in_latest_readonly_port_scan":True,
        "avr_device_signature_verified":False,
        "hardware_inference_verified":False,
        "source_roasting_labels_physically_verified":False,
        "accuracy_gate_passed":False,
        "not_approved_for_flash":True,
        "not_flash_uploaded":True,
        "no_tft_upload":True,
    }
    (RELEASE/"build_only_manifest.json").write_text(
        json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("BUILD_ONLY_MQ8_CANDIDATE_VERIFIED",json.dumps({
        "image":str(dst),"sha256":digest(dst),
        "model_header_sha256":digest(header),
        "bytes":len(addresses),
        "bootloader_start":BOOTLOADER_START,
        "firmware_flash_attempted":False,
    }),flush=True)


if __name__=="__main__":
    main()
