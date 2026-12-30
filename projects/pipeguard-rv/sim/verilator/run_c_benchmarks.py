#!/usr/bin/env python3
"""Run compiled bare-metal C benchmarks on Verilated PipeGuard-RV (B0..M3)
and verify results against native host GCC execution."""

import subprocess
import sys
import tempfile
from pathlib import Path

VERILATOR_DIR = Path(__file__).resolve().parent
PROJ_DIR = VERILATOR_DIR.parent.parent
SW_DIR = PROJ_DIR / "sw"
SW_BUILD = SW_DIR / "build"
SIM_BUILD = VERILATOR_DIR / "build"

BENCHMARKS = [
    "crc8",
    "insertion_sort",
    "binary_search",
    "iot_pid_ctrl",
    "state_machine",
]

CONFIGS = ["b0", "m0", "m1", "m2", "m3"]


def compute_native_expected(bench: str) -> int:
    """Compile benchmark with host gcc (calling its main via wrapper) to get exact 32-bit return value."""
    src = (SW_DIR / "benchmarks" / f"{bench}.c").read_text()
    # Rename main -> bench_main and print exact 32-bit hex return value
    wrapped = (
        "#include <stdio.h>\n"
        + src.replace("int main(void)", "static int bench_main(void)")
        + "\nint main(void) { printf(\"0x%08x\\n\", (unsigned int)bench_main()); return 0; }\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        c_path = Path(tmp) / f"{bench}_host.c"
        exe_path = Path(tmp) / f"{bench}_host"
        c_path.write_text(wrapped)
        subprocess.run(["gcc", "-O2", str(c_path), "-o", str(exe_path)], check=True)
        out = subprocess.check_output([str(exe_path)], text=True).strip()
        return int(out, 16)


def main() -> int:
    expected = {b: compute_native_expected(b) for b in BENCHMARKS}
    print("=== Native GCC Golden Reference Results ===")
    for b, val in expected.items():
        print(f"  {b:<15s}: 0x{val:08x} ({val})")
    print()

    failures = 0
    for cfg in CONFIGS:
        exe = SIM_BUILD / f"Vpipeguard_{cfg}"
        print(f"=== Verilator C Benchmarks: CONFIG={cfg.upper()} ===")
        for bench in BENCHMARKS:
            imem = SW_BUILD / f"{bench}.imem.hex"
            dmem = SW_BUILD / f"{bench}.dmem.hex"
            cmd = [
                str(exe),
                f"+IMEM={imem}",
                f"+DMEM={dmem}",
                "--name",
                bench,
                "--expected",
                f"0x{expected[bench]:08x}",
                "--max-cycles",
                "100000",
            ]
            proc = subprocess.run(cmd, cwd=PROJ_DIR, text=True, capture_output=True)
            sys.stdout.write(proc.stdout)
            if proc.stderr:
                sys.stderr.write(proc.stderr)
            if proc.returncode != 0:
                failures += 1
        print()

    if failures:
        print(f"FAILED: {failures} benchmark run(s) failed.")
        return 1
    print(f"ALL PASSED: {len(BENCHMARKS) * len(CONFIGS)}/{len(BENCHMARKS) * len(CONFIGS)} C benchmark runs across B0..M3 (0 false positives).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
