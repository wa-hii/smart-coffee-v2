#!/usr/bin/env python3
"""Pure offline 10-cycle candidate contract + malformed-session rejection.

Compiles production feature extractor/classifier in native C++ twice:
historical 30 cycles and new 10 cycles. Never opens a device or port.
"""
from __future__ import annotations

from pathlib import Path
import json
import subprocess
import tempfile

from audit_svm10_on_pinned_dataset import build_native

ROOT = Path(__file__).resolve().parents[1]
S = (ROOT / "src/main.cpp").read_text(encoding="utf-8")
F = (ROOT / "src/embedded_svm30_features.cpp").read_text(encoding="utf-8")
H = (ROOT / "src/embedded_svm30_features.h").read_text(encoding="utf-8")
P = (ROOT / "scripts/platformio_svm10_v7.ini").read_text(encoding="utf-8")


def session(cycles: int) -> list[str]:
    lines = []
    for c in range(1, cycles + 1):
        for sample in range(1, 31):
            phase = 0 if sample <= 25 else 1
            idx = sample if phase == 0 else sample - 25
            # Deterministic, positive, 10-channel synthetic sensor data.
            adc = [13000 + k * 60 + ((c * 13 + sample * 7 + k) % 90) +
                   (55 if phase else 0) for k in range(10)]
            lines.append(" ".join(map(str, [c, phase, idx, *adc])))
    return lines


def execute(exe: Path, rows: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([str(exe)], input="\n".join(rows) + "\n",
                          capture_output=True, text=True, timeout=25)


def test():
    assert "#define ACQ_DATA_REPETITIONS 30" in S
    assert "#define ACQ_AI_REPETITIONS EMBEDDED_SVM_CYCLES" in S
    assert '"standalone-svm10-v7-candidate-20261130"' in S
    assert "ACQ_AI_REPETITIONS *" in S
    assert "EST. REMAINING %02u:%02u" in S
    assert "acqTotalSamples != EmbeddedSvm30::kSamples" in S
    assert "#define EMBEDDED_SVM_CYCLES 30" in H
    assert "kSamples = kCycles * 30" in H
    assert "featureStats_[i].n != kCycles" in F
    for token in ("-DEMBEDDED_SVM_CYCLES=10", "-DENABLE_PI_RF30_RETURN=0",
                  "-DENABLE_MANUAL_ACTUATOR_TESTS=0", "-fstack-usage"):
        assert token in P
    assert "upload_port" not in P and "upload_protocol" not in P
    good10 = session(10)
    good30 = session(30)
    assert len(good10) == 300 and len(good30) == 900
    with tempfile.TemporaryDirectory(prefix="svm10_native_negative_") as tmp:
        ten = Path(tmp) / "svm10.exe"
        thirty = Path(tmp) / "svm30.exe"
        build_native(ten, 10)
        build_native(thirty, 30)
        ten_result = execute(ten, good10)
        thirty_result = execute(thirty, good30)
        assert ten_result.returncode == 0, ten_result.stderr
        assert thirty_result.returncode == 0, thirty_result.stderr
        ten_info = json.loads(ten_result.stdout)
        old_info = json.loads(thirty_result.stdout)
        assert (ten_info["cycles"], ten_info["samples"],
                len(ten_info["features"])) == (10, 300, 30)
        assert (old_info["cycles"], old_info["samples"],
                len(old_info["features"])) == (30, 900, 30)
        assert execute(ten, good30).returncode != 0
        assert execute(thirty, good10).returncode != 0
        cases = {
            "299_short": good10[:-1],
            "301_extra": good10 + [good10[-1]],
            "phase_wrong": good10[:25] + [
                good10[25].replace(" 1 ", " 0 ", 1)] + good10[26:],
            "index_wrong": good10[:25] + [
                " ".join([good10[25].split()[0],
                          good10[25].split()[1], "3",
                          *good10[25].split()[3:]])] + good10[26:],
            "cycle_wrong": good10[:30] + [
                " ".join(["11", *good10[30].split()[1:]])] + good10[31:],
            "adc_out_of_range": good10[:50] + [
                " ".join([*good10[50].split()[:3], "40000",
                          *good10[50].split()[4:]])] + good10[51:],
            "non_numeric_adc": good10[:50] + [
                " ".join([*good10[50].split()[:3], "nan",
                          *good10[50].split()[4:]])] + good10[51:],
        }
        for name, rows in cases.items():
            result = execute(ten, rows)
            if result.returncode == 0 or '"roast":' in result.stdout:
                raise AssertionError(f"BROKEN_SVM10_CAPTURE_ACCEPTED:{name}")
    print("SVM10_5MIN_NATIVE_QA_PASS", {
        "ai_cycles": 10, "ai_samples": 300,
        "ai_duration_s": 300, "take_data_cycles": 30,
        "legacy_30cycles_regression": "PASS",
        "broken_sessions_rejected": len(cases),
        "coefficients": "original 30-cycle for candidate only",
        "uart_or_hardware_used": False,
    })


if __name__ == "__main__":
    test()
