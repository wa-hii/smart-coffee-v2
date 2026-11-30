#!/usr/bin/env python3
"""Strict COM11 SVM30 backup/flash gate: never touches other devices.

USAGE:
  python scripts/com11_svm30_guarded_deploy.py backup
  python scripts/com11_svm30_guarded_deploy.py flash --backup-dir PATH \
      --approval I_APPROVE_COM11_A10KNJBLA_EMBEDDED_SVM30_FLASH

This requires an AVR STK500v2/Wiring bootloader on the target, and does not
modify the bootloader, fuses, EEPROM, Nextion, Pi, or other serial ports.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from serial.tools import list_ports

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private/com11_svm30_deployment"
AVR = Path.home() / ".platformio/packages/tool-avrdude/avrdude.exe"
AVR_CONFIG = AVR.with_name("avrdude.conf")
HEX = ROOT / ".pio/build/svm30_standalone/firmware.hex"
HEADER = ROOT / "private/embedded_svm30_model.h"
PORT = "COM11"
SERIAL = "A10KNJBLA"
APP_LIMIT = 253952
FLASH_LENGTH = 262144
EEPROM_LENGTH = 4096
HEX_SHA = "6d6b45f0bfcfda0c14b9cd6de1e9a32479e92ab3ee1cccd8e69dce3d530eeba2"
IMAGE_BYTES = 50006  # The 2026-11-11 standalone SVM30 image; override only for audited releases.
HEADER_SHA = "3c4589bb6d5b95b8eb20892adfebc45728d28f7abe00041a90baF0893851426b".lower()
APPROVAL = "I_APPROVE_COM11_A10KNJBLA_EMBEDDED_SVM30_FLASH"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gate() -> None:
    found = [p for p in list_ports.comports() if p.device.upper() == PORT]
    if len(found) != 1 or found[0].vid != 0x0403 or found[0].pid != 0x6001:
        raise RuntimeError("TARGET_COM11_USB_ID_MISMATCH")
    if found[0].serial_number != SERIAL:
        raise RuntimeError("TARGET_COM11_FTDI_SERIAL_MISMATCH")
    if not AVR.is_file() or not AVR_CONFIG.is_file():
        raise RuntimeError("AVRDUDE_NOT_INSTALLED")
    if not HEX.is_file() or sha(HEX) != HEX_SHA:
        raise RuntimeError("SVM30_HEX_NOT_EXACT_PINNED_BUILD")
    if not HEADER.is_file() or sha(HEADER) != HEADER_SHA:
        raise RuntimeError("PRIVATE_SVM30_MODEL_HEADER_MISMATCH")
    # Fail closed if any Intel HEX record addresses the protected bootloader.
    base = 0
    total = 0
    for line in HEX.read_text(encoding="ascii").splitlines():
        if not line.startswith(":"):
            raise RuntimeError("INVALID_INTEL_HEX_RECORD")
        record = bytes.fromhex(line[1:])
        if len(record) != record[0] + 5 or sum(record) % 256:
            raise RuntimeError("INVALID_INTEL_HEX_CHECKSUM")
        offset = int.from_bytes(record[1:3], "big")
        record_type = record[3]
        payload = record[4:-1]
        if record_type == 0:
            if base + offset + len(payload) > APP_LIMIT:
                raise RuntimeError("HEX_TOUCHES_BOOTLOADER_REGION")
            total += len(payload)
        elif record_type == 4:
            base = int.from_bytes(payload, "big") << 16
        elif record_type == 2:
            base = int.from_bytes(payload, "big") << 4
        elif record_type not in (1, 3, 5):
            raise RuntimeError("UNKNOWN_INTEL_HEX_RECORD_TYPE")
    if total != IMAGE_BYTES:
        raise RuntimeError(f"UNEXPECTED_SVM30_IMAGE_BYTES:{total}")
    print(f"PINNED_TARGET_PASS {PORT} {SERIAL} firmware_bytes={total}", flush=True)


def avrdude(directory: Path, name: str, args: list[str],
            timeout: int = 160, stdin: str | None = None) -> str:
    cmd = [
        str(AVR), "-C", str(AVR_CONFIG), "-p", "m2560",
        "-c", "wiring", "-P", PORT, "-b", "115200",
        *args,
    ]
    try:
        run = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=timeout, text=True, encoding="utf-8", errors="replace",
            input=stdin,
        )
    except subprocess.TimeoutExpired as exc:
        (directory / f"{name}.timeout.txt").write_text(
            str(exc), encoding="utf-8"
        )
        raise RuntimeError(f"{name}_TIMEOUT_NO_FURTHER_ACTION") from exc
    output = run.stdout or ""
    (directory / f"{name}.log").write_text(output, encoding="utf-8")
    if run.returncode != 0 or "Device signature = 0x1e9801" not in output:
        raise RuntimeError(f"{name}_AVRDUDE_FAIL_NO_FURTHER_ACTION:{run.returncode}")
    print(f"{name}_PASS", flush=True)
    return output


def physically_verify_ff_suffix(directory: Path, coverage: int) -> int:
    missing = FLASH_LENGTH - coverage
    if missing < 0 or missing > 4096:
        raise RuntimeError("UNEXPECTED_FLASH_SUFFIX_LENGTH")
    if missing == 0:
        return 0
    output = avrdude(
        directory, "04_terminal_suffix_readonly", ["-t"],
        timeout=50, stdin=f"dump flash 0x{coverage:x} {missing}\nquit\n",
    )
    values = bytearray()
    next_addr = coverage
    for line in output.splitlines():
        match = re.match(r"^([0-9a-fA-F]{5,6})\s+(.+?)\s*\|", line.strip())
        if not match:
            continue
        addr = int(match.group(1), 16)
        payload = bytes.fromhex(match.group(2))
        if addr != next_addr or not payload or addr + len(payload) > FLASH_LENGTH:
            raise RuntimeError("SUFFIX_READ_NONCONTIGUOUS")
        values.extend(payload)
        next_addr += len(payload)
    if len(values) != missing or any(v != 255 for v in values):
        raise RuntimeError("SUFFIX_NOT_PHYSICALLY_VERIFIED_FF")
    print(f"PHYSICAL_FLASH_SUFFIX_FF_VERIFIED bytes={missing}", flush=True)
    return missing


def backup(resume_dir: Path | None = None) -> None:
    gate()
    if resume_dir is None:
        directory = PRIVATE / (
            "backup_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        )
        directory.mkdir(parents=True, exist_ok=False)
    else:
        directory = resume_dir.resolve()
        if directory.parent != PRIVATE.resolve() or not directory.is_dir():
            raise RuntimeError("UNTRUSTED_BACKUP_RESUME_PATH")
        if (directory / "manifest.json").exists():
            raise RuntimeError("CANNOT_RESUME_ALREADY_VERIFIED_BACKUP")
    print(f"BACKUP_DIR={directory}", flush=True)
    avrdude(directory, "01_signature", ["-n", "-v"], timeout=25)
    for index in ((1, 2) if resume_dir is None else (2,)):
        flash = directory / f"flash_full_{index}.bin"
        eeprom = directory / f"eeprom_full_{index}.bin"
        if flash.exists() or eeprom.exists():
            raise RuntimeError("BACKUP_READ_OUTPUT_EXISTS")
        avrdude(
            directory, f"0{index+1}_read_flash_eeprom",
            ["-n", "-U", f"flash:r:{flash}:r",
             "-U", f"eeprom:r:{eeprom}:r"],
        )
        if not (FLASH_LENGTH - 4096 <= flash.stat().st_size <= FLASH_LENGTH):
            raise RuntimeError("FLASH_BACKUP_LENGTH_INVALID")
        if eeprom.stat().st_size != EEPROM_LENGTH:
            raise RuntimeError("EEPROM_BACKUP_LENGTH_INVALID")
        if not any(b != 255 for b in flash.read_bytes()[:APP_LIMIT]):
            raise RuntimeError("FLASH_ALL_FF_NOT_RECOVERABLE")
    lengths = [(directory / f"flash_full_{i}.bin").stat().st_size
               for i in (1, 2)]
    if lengths[0] != lengths[1]:
        raise RuntimeError("FLASH_DOUBLE_READ_LENGTH_MISMATCH")
    if not all((directory / f"eeprom_full_{i}.bin").stat().st_size
               == EEPROM_LENGTH for i in (1, 2)):
        raise RuntimeError("EEPROM_BACKUP_LENGTH_INVALID")
    if (sha(directory / "flash_full_1.bin") != sha(directory / "flash_full_2.bin")
            or sha(directory / "eeprom_full_1.bin") != sha(directory / "eeprom_full_2.bin")):
        raise RuntimeError("BACKUP_DOUBLE_READ_MISMATCH")
    checked_ff = physically_verify_ff_suffix(directory, lengths[0])
    if checked_ff:
        for index in (1, 2):
            with (directory / f"flash_full_{index}.bin").open("ab") as dest:
                dest.write(bytes([255]) * checked_ff)
        if any((directory / f"flash_full_{i}.bin").stat().st_size != FLASH_LENGTH
               for i in (1, 2)):
            raise RuntimeError("RECONSTRUCTED_FLASH_LENGTH_INVALID")
    manifest = {
        "status": "DOUBLE_READ_FLASH_EEPROM_BACKUP_VERIFIED",
        "target": PORT, "usb_serial": SERIAL, "mcu_signature": "0x1e9801",
        "flash_size": FLASH_LENGTH, "eeprom_size": EEPROM_LENGTH,
        "flash_sha256": sha(directory / "flash_full_1.bin"),
        "eeprom_sha256": sha(directory / "eeprom_full_1.bin"),
        "firmware_hex_sha256": HEX_SHA, "model_header_sha256": HEADER_SHA,
        "original_avrdude_flash_bytes": lengths[0],
        "physically_verified_ff_suffix_bytes": checked_ff,
        "note": "Readback via bootloader; ISP independent verification not done.",
    }
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{PORT}_BACKUP_DOUBLE_READ_PASS_FLASH_AND_EEPROM", flush=True)
    print(f"BACKUP_FLASH_SHA256={manifest['flash_sha256']}", flush=True)
    print(f"BACKUP_EEPROM_SHA256={manifest['eeprom_sha256']}", flush=True)


def flash(backup_dir: Path, approval: str) -> None:
    if approval != APPROVAL:
        raise RuntimeError("EXPLICIT_TARGET_FLASH_APPROVAL_REQUIRED")
    gate()
    backup_dir = backup_dir.resolve()
    if backup_dir.parent != PRIVATE.resolve():
        raise RuntimeError("BACKUP_NOT_FROM_PRIVATE_COM11_DIR")
    manifest_file = backup_dir / "manifest.json"
    if not manifest_file.is_file():
        raise RuntimeError("VERIFIED_COM11_BACKUP_REQUIRED")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if (manifest.get("status") != "DOUBLE_READ_FLASH_EEPROM_BACKUP_VERIFIED"
            or manifest.get("target") != PORT
            or manifest.get("usb_serial") != SERIAL
            or manifest.get("firmware_hex_sha256") != HEX_SHA
            or manifest.get("flash_sha256") != sha(backup_dir / "flash_full_1.bin")
            or manifest.get("eeprom_sha256") != sha(backup_dir / "eeprom_full_1.bin")):
        raise RuntimeError("BACKUP_MANIFEST_NOT_VALID_FOR_THIS_TARGET")
    print("FLASH_PERMISSION_VALIDATED_NO_EEPROM_WRITE", flush=True)
    avrdude(backup_dir, "04_flash_svm30", ["-D", "-U", f"flash:w:{HEX}:i"])
    avrdude(backup_dir, "05_flash_independent_verify",
            ["-n", "-U", f"flash:v:{HEX}:i"])
    after_eeprom = backup_dir / "postflash_eeprom_full.bin"
    avrdude(backup_dir, "06_eeprom_readback",
            ["-n", "-U", f"eeprom:r:{after_eeprom}:r"])
    if after_eeprom.stat().st_size != EEPROM_LENGTH:
        raise RuntimeError("POSTFLASH_EEPROM_LENGTH_MISMATCH")
    if sha(after_eeprom) != manifest["eeprom_sha256"]:
        raise RuntimeError("POSTFLASH_EEPROM_CHANGED")
    manifest["status"] = "SVM30_FLASH_WRITTEN_VERIFIED_EEPROM_PRESERVED"
    manifest["postflash_hex_sha256"] = sha(HEX)
    manifest["postflash_eeprom_sha256"] = sha(after_eeprom)
    manifest_file.write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{PORT}_SVM30_UPLOAD_VERIFY_PASS_EEPROM_PRESERVED", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="phase", required=True)
    backup_cli = sub.add_parser("backup")
    backup_cli.add_argument("--resume-dir", type=Path)
    upload = sub.add_parser("flash")
    upload.add_argument("--backup-dir", required=True, type=Path)
    upload.add_argument("--approval", required=True)
    args = parser.parse_args()
    if args.phase == "backup":
        backup(args.resume_dir)
    else:
        flash(args.backup_dir, args.approval)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"STOP: {exc}", file=sys.stderr, flush=True)
        sys.exit(2)
