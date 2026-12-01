#!/usr/bin/env python3
"""Freeze 3-sensor no-MQ8 ATmega2560 HEX, integrity-check; NEVER flash."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil

from intelhex import IntelHex

ROOT=Path(__file__).resolve().parents[1]
PRIVATE=ROOT/"private/svm10_3sensor_20261201"
BUILD=ROOT/".pio/build/svm10_3sensor_no_mq8"
RELEASE=PRIVATE/"build_only_release_20261201"
BUILD_ID="standalone-svm10-3s-no-mq8-20261201"
BOOTLOADER_START=253952


def sha(path:Path)->str:
    return sha256(path.read_bytes()).hexdigest()


def main():
    if RELEASE.exists():
        raise FileExistsError("DO_NOT_OVERWRITE_EXISTING_3_SENSOR_BUILD")
    model=json.loads((PRIVATE/"model_manifest.json").read_text(encoding="utf8"))
    parity=json.loads((PRIVATE/"parity_manifest.json").read_text(encoding="utf8"))
    header=PRIVATE/"embedded_svm10_3sensor_model.h"
    if (model.get("status")!="SVM10_3S_NO_MQ8_AVR_HEADER_EXPORTED_NOT_DEPLOYED"
            or model.get("model_features")!=24
            or model.get("support_vectors")!=154
            or model.get("mq8_is_ai_feature") is not False
            or len(model.get("removed_mq8_features",[]))!=6
            or parity.get("status")!="SVM10_3S_NO_MQ8_NATIVE_PARITY_AND_MQ8_INVARIANCE_PASS"
            or parity.get("n_predictions_matching_python")!=251
            or parity.get("n_mq8_extreme_perturbation_predictions_unchanged")!=251
            or parity.get("raw_zip_end_to_end_23_of_23") is not True
            or sha(header)!=model["header_sha256"]
            or sha(header)!=parity["model_header_sha256"]):
        raise RuntimeError("MODEL_FEATURE_MAPPING_OR_PARITY_NOT_VERIFIED")
    path=BUILD/"firmware.hex"
    elf=BUILD/"firmware.elf"
    if not path.is_file() or not elf.is_file():
        raise RuntimeError("BUILD_FIRMWARE_FIRST_WITH_3S_PROFILE")
    ih=IntelHex(str(path))
    addresses=ih.addresses()
    if not addresses or max(addresses)>=BOOTLOADER_START:
        raise RuntimeError("AVR_APPLICATION_OVERLAPS_BOOTLOADER_REGION")
    if BUILD_ID.encode() not in bytes(ih.tobinarray()):
        raise RuntimeError("INCORRECT_FIRMWARE_BUILD_ID")
    RELEASE.mkdir(parents=True)
    name="svm10_3sensor_no_mq8_ATmega2560_EXPERIMENTAL_NOT_FLASHED.hex"
    dst=RELEASE/name
    shutil.copy2(path,dst)
    if sha(dst)!=sha(path):
        raise RuntimeError("FREEZE_COPY_HASH_FAILED")
    manifest={
        "status":"THREE_SENSOR_SVM10_NO_MQ8_BUILD_ONLY_NOT_FLASHED",
        "build_id":BUILD_ID,
        "mcu":"ATmega2560",
        "model_sensor_sources":model["sensor_sources"],
        "model_feature_count":24,
        "model_support_vectors":154,
        "mq8_ai_feature":False,
        "mq8_adc_channel_remains_physically_available":True,
        "data_take30_not_enabled_on_standalone_firmware":True,
        "ai_cycles":10,
        "ai_duration_seconds":300,
        "source_training_n":179,
        "historical_C_accuracy_diagnostic_only":model["historic_C72_diagnostic_not_independent"]["accuracy"],
        "build_command":"pio run -c scripts/platformio_svm10_3sensor_no_mq8.ini -e svm10_3sensor_no_mq8",
        "firmware_filename":name,
        "firmware_hex_sha256":sha(dst),
        "firmware_elf_sha256":sha(elf),
        "model_header_sha256":sha(header),
        "max_flash_address":max(addresses),
        "program_flash_used_bytes":len(addresses),
        "flash_application_capacity_bytes":BOOTLOADER_START,
        "sram_static_used_bytes_from_PIO":4237,
        "sram_capacity_bytes":8192,
        "live_stack_peak_measured":False,
        "COM3_device_signature_verified":False,
        "backup_before_flashing_done":False,
        "physical_test_completed":False,
        "prospective_roast_accuracy_validated":False,
        "not_approved_for_production":True,
        "firmware_flash_performed":False,
    }
    (RELEASE/"manifest.json").write_text(
        json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("THREE_SENSOR_SVM10_BUILD_ONLY_READY",json.dumps({
        "filename":str(dst),
        "sha256":sha(dst),
        "program_bytes":len(addresses),
        "max_flash_address":hex(max(addresses)),
        "COM3_not_flashed":True,
        "MQ8_excluded":True,
    },ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
