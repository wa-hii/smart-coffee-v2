#!/usr/bin/env python3
"""Offline V7 GUI contract + saved Editor-simulator replay for SVM30.

This test never opens a serial port, Nextion LCD, valve, or Raspberry Pi.
Requires the exact V7 HMI/TFT assets via CLI rather than copying over
uncommitted user-owned files in the separate UI workspace.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nextion/NX4827T043_011/tools"))
import build_figma_fix_hmi as hmi_parser  # noqa: E402


def _attr(record: bytes, name: str) -> int:
    return int.from_bytes(hmi_parser.attr_bytes(record, name), "little")


def _components(page: bytes) -> dict[str, bytes]:
    return {
        hmi_parser.component_name(record): record
        for *_, record in hmi_parser.component_records(page)
    }


def verify(hmi_path: Path, tft_path: Path, sim_qa: Path | None,
           cancel_qa: Path | None) -> None:
    hmi_data = hmi_path.read_bytes()
    tft_data = tft_path.read_bytes()
    page_names = [
        "pSplash", "pHome", "pTake", "pDataRun", "pDataDone", "pTest",
        "pTestRun", "pResult", "pCal", "pSettings", "pHistory", "pAlert",
    ]
    for i, name in enumerate(page_names):
        page = hmi_parser.get_page(hmi_data, i)
        assert page[24:40].split(b"\0")[0].decode() == name, (i, name)
    ptest = _components(hmi_parser.get_page(hmi_data, 5))
    prun = _components(hmi_parser.get_page(hmi_data, 6))
    presult = _components(hmi_parser.get_page(hmi_data, 7))
    assert {"tMode", "tPi", "tSensors", "mStart"}.issubset(ptest)
    assert {"s0", "tPi", "jAI", "tEta", "mCancel",
            "tStep1", "tStep2", "tStep3", "tStep4"}.issubset(prun)
    assert {"tRoast", "mSave", "mHome"}.issubset(presult)
    assert _attr(prun["s0"], "id") == 10
    assert _attr(prun["s0"], "ch") == 4
    assert _attr(prun["s0"], "w") == 425
    assert _attr(prun["s0"], "h") == 46
    assert hmi_parser.attr_bytes(prun["jAI"], "type") == b"j"
    assert hmi_parser.attr_bytes(presult["tRoast"], "type") == b"t"
    assert not ({"tRConf", "tOrigin", "tOConf", "jLight",
                 "jMedium", "jDark"} & set(presult))
    assert struct.unpack_from("<H", tft_data, 56)[0] == 12
    assert struct.unpack_from("<I", tft_data, 60)[0] == len(tft_data)
    expected_model = struct.pack("<I", hmi_parser.EXPECTED_MODEL_CRC)
    assert tft_data[46:50] == expected_model

    source = (ROOT / "src/main.cpp").read_text(encoding="utf-8")
    transport = (ROOT / "src/nextion_transport.cpp").read_text(
        encoding="utf-8"
    )
    hmi_events = {
        item.decode("ascii")
        for item in re.findall(rb"EVT:[A-Z_]+", hmi_data)
    }
    handled = set(re.findall(r"EVT:[A-Z_]+", source))
    assert hmi_events and not (hmi_events - handled), sorted(hmi_events - handled)
    for required in ("EVT:AI_START", "EVT:AI_CANCEL", "EVT:RESULT_SAVE",
                     "EVT:HOME", "EVT:TEST_START"):
        assert required in hmi_events
    assert "NextionTransport nextion(Serial2)" in source
    assert "#define NEXTION_BAUD 9600UL" in source
    assert 'nextion.command("cle 10,255")' in source
    assert "nextion.tryWaveformPoint(" in source
    assert "NextionV7::waveformPoint(" in source
    assert 'nextion.text("tPi", "SVM30")' in source
    assert 'nextion.text("tMode", "SVM30 LOCAL")' in source
    assert 'nextion.text("tRoast", resultReady ? displayLabel : "N/A")' in source
    assert 'serial_.print(F("add "))' in transport
    assert "updateNextionTestRunStatus();" in source
    adc = source.rsplit("void adsCallback() {", 1)[1]
    ui = source.split("void uiCallback() {", 1)[1].split(
        "void expireAiRf30Reply()", 1
    )[0]
    assert "svm30Capture.add(sensors.getAdcArray()" in adc
    assert "nextion.tryWaveformPoint(" not in adc
    assert "nextionAiWavePoints[channel]" in adc
    assert "updateNextionTestRunStatus();" in ui

    if sim_qa is not None:
        sim = json.loads(sim_qa.read_text(encoding="utf-8"))
        assert sim["completed"] is True
        cases = sim["cases"]
        # V7 original simulator's cancel test was corrected and rerun
        # separately in v7_cancel_qa.json. Preserve the provenance.
        bad = [entry["name"] for entry in cases
               if entry.get("ok") is not True and entry["name"] != "cancel"]
        assert not bad, f"V7_SAVED_SIMULATOR_FAILURES:{bad}"
        assert sum(e["name"].startswith("wave") for e in cases) >= 8
        if any(e["name"] == "cancel" and e.get("ok") is not True
               for e in cases):
            assert cancel_qa is not None
            last_cancel = json.loads(cancel_qa.read_text(encoding="utf-8"))
            assert last_cancel.get("length_ok") is True
        print(f"NEXTION_EDITOR_V7_SAVED_SIM_REPLAY_PASS cases={len(cases)}")

    # Compile and run the real NextionTransport against fake HardwareSerial,
    # exercising 900 synthetic waveform points and FIFO saturation.
    with tempfile.TemporaryDirectory(prefix="svm30_v7_uart_") as temp:
        exe = Path(temp) / "nextion_uart_sim.exe"
        cmd = [
            "g++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
            "-Iscripts/tests/nextion_v7_stub", "-Isrc",
            "scripts/tests/test_nextion_v7_uart.cpp",
            "src/nextion_transport.cpp", "-o", str(exe),
        ]
        subprocess.run(cmd, cwd=ROOT, check=True, timeout=40)
        subprocess.run([str(exe)], cwd=ROOT, check=True, timeout=20)
    print(f"NEXTION_V7_SVM30_STATIC_CONTRACT_PASS pages={len(page_names)} "
          f"events={len(hmi_events)} s0=id10:4ch result=tRoast")
    print(f"V7_HMI_SHA256={hashlib.sha256(hmi_data).hexdigest()}")
    print(f"V7_TFT_SHA256={hashlib.sha256(tft_data).hexdigest()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hmi", required=True, type=Path)
    parser.add_argument("--tft", required=True, type=Path)
    parser.add_argument("--sim-qa", type=Path)
    parser.add_argument("--cancel-qa", type=Path)
    args = parser.parse_args()
    verify(args.hmi, args.tft, args.sim_qa, args.cancel_qa)


if __name__ == "__main__":
    main()
