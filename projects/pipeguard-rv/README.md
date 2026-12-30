# PipeGuard-RV

**Lightweight Hardware Runtime Monitors for Control-Flow and Pipeline Integrity in Resource-Constrained RV32I Processors**

PipeGuard-RV is a reproducible hardware security and fault-tolerance research framework built around the five-stage RV32I pipeline from `labs/06-riscv-pipeline`. It evaluates passive, synthesizable SystemVerilog monitors across five configurations (`B0`, `M0`, `M1`, `M2`, `M3`) to quantify the trade-off between control-flow fault-detection coverage, detection latency, false-positive immunity, and Yosys generic-cell overhead.

---

## Configurations

| Config | Module | Observation Scope |
|---|---|---|
| `B0` (`MONITOR_CFG=0`) | None | Unprotected reference (`fault_detected=0`, `fault_sticky=0`, `fault_class=0`) |
| `M0` (`MONITOR_CFG=1`) | `rtl/monitors/pc_monitor.sv` | 4-byte PC alignment + configurable `[PC_MIN, PC_MAX]` bounds |
| `M1` (`MONITOR_CFG=2`) | `rtl/monitors/branch_monitor.sv` | `M0` + cycle-correct PC progression, branch redirect & target validation, conservative PC hold |
| `M2` (`MONITOR_CFG=3`) | `rtl/monitors/pipeline_monitor.sv` | `M1` + strict PC progression, independent load-use hazard check, stall/flush/priority & stage progression |
| `M3` (`MONITOR_CFG=4`) | `rtl/monitors/full_monitor.sv` | `M2` + independent EX-stage branch-comparator & target recomputation |

---

## Measured Results Summary

- **Baseline Snapshot Verification:** 30/30 Lab 06 suites (`319/319 PASS`, `FAIL=0`) against `rtl/core/` (SHA-256 verified against `labs/06-riscv-pipeline/rtl/`).
- **Formal Verification:** 25-cycle Yosys 0.33 SAT Bounded Model Checking (`make formal`) passes across all monitor configurations (`invariants` + `clean` zero-FP proofs).
- **Fault-Free False-Positive Rate:** `0.00%` across all configurations (25 lock-step programs + 450 fault-free cycles per config across 8 workloads).

| Config | `full` Coverage ($N=185$, 1-bit) | `extended` Coverage ($N=137$, 1-bit/2-bit/3-cyc) | Verilator Real-C ($N=227$, 5 C benches) | Yosys Cells (`synth -noabc`) | Total Overhead | Monitor Cells | Logic-Only Overhead (excl. mem) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `B0` | 0.00% | 0.00% | 0.00% (52 SDC, 65 crash) | 77,245 | — | 0 | — |
| `M0` | 25.95% | 27.01% | 26.87% (52 SDC, 4 crash) | 77,350 | +0.14% | 104 | +1.36% |
| `M1` | 51.89% | 56.93% | 42.73% (34 SDC, 1 crash) | 77,803 | +0.72% | 557 | +7.27% |
| `M2` | 84.32% | 85.40% | 85.90% (5 SDC, 0 crash) | 78,380 | +1.47% | 1,139 | +14.87% |
| `M3` | — | **100.00%** | **100.00%** (0 SDC, 0 crash) | 79,431 | +2.83% | 2,191 | +28.59% |

*(Note: Yosys `-noabc` counts reflect technology-independent generic cells, not physical silicon area, LUTs, timing, or power.)*

---

## Quick Start (WSL Ubuntu)

```bash
cd /mnt/d/AI-Hardware-Roadmap/projects/pipeguard-rv

# 1. Baseline 30-suite regression against rtl/core snapshot
make baseline-test

# 2. Unit, lock-step equivalence & synthetic fault tests
make test CONFIG=b0
make test CONFIG=m0
make test CONFIG=m1
make test CONFIG=m2
make test CONFIG=m3

# 3. Static lint (Verilator) & bounded formal proofs (Yosys SAT BMC, depth 25)
make lint
make formal

# 4. Yosys synthesis across B0..M3 & stat parsing
make synth CONFIG=all

# 5. Fault-injection campaigns & figure generation
make smoke
make campaign
make analyze

# 6. Bare-metal RV32I C benchmarks & fast Verilator fault-injection campaign
make verilator-c
make verilator-campaign

# 7. End-to-end reproduction
make reproduce
```

---

## Repository Structure

```text
projects/pipeguard-rv/
├── README.md                       # Project overview, results summary, and usage
├── IMPLEMENTATION_PLAN.md          # Phase 0–9 roadmap and verified status
├── CHANGELOG.md                    # Release and phase changelog (v0.1.0–v1.1.0)
├── AGENTS.md                       # Working rules and signal observability constraints
├── Makefile                        # Simulation, lint, formal, synthesis, campaign, analyze
├── requirements.txt                # Python dependencies
├── .gitignore / .gitattributes     # Build artifact ignores and LF script enforcement
├── programs/test_program.hex       # Default ROM hex (mirrored in tb/ for relative $readmemh)
│
├── rtl/
│   ├── core/                       # Unmodified 26-file Lab 06 snapshot + PROVENANCE.md + SHA256SUMS
│   ├── common/pipeguard_defs.svh   # Shared MONITOR_CFG and fault-class definitions
│   ├── monitors/                   # pc_monitor.sv, branch_monitor.sv, pipeline_monitor.sv, full_monitor.sv
│   └── top/                        # pipeguard_cpu.sv, riscv_pipeline_cpu_obs.sv, execute_forwarding_stage_obs.sv
│
├── tb/
│   ├── Makefile                    # Suite targets (b0..m3 equiv, pc_mon, branch_mon, pipe_mon, campaign_*)
│   ├── baseline/Makefile           # Isolated 30-suite runner for rtl/core/
│   ├── common/                     # rv32i.py, programs.py
│   ├── hdl/tb_lockstep.sv          # Reference vs. pipeguard_cpu lock-step testbench
│   └── test_*.py                   # Monitor unit and integration testbenches
│
├── simulation/fault_campaign_tb.py # Golden-trace cocotb fault-injection harness
├── sw/                             # Bare-metal RV32I C runtime (crt0.S, link.ld, bin2hex.py) & 5 C benchmarks
├── sim/verilator/                  # Native Verilator C++ runner & 1,350-trial C fault-injection campaign
├── workloads/workloads.py          # 8 deterministic RV32I workloads (incl. iot_controller)
├── experiments/
│   ├── configs/{smoke,full,extended}.yaml
│   ├── run_campaign.py
│   └── metrics.py
│
├── formal/                         # m{0,1,2,3}_formal.sv, m{0,1,2,3}.sby, run_formal.sh
├── synthesis/synth.tcl             # Parameterized Yosys synthesis script
├── scripts/                        # setup.sh, check_results.py, run_baseline_regression.sh, parse_synth.py, analyze_results.py, reproduce_all.sh
├── results/
│   ├── raw/                        # Phase verification & campaign markdown reports (CSVs git-ignored)
│   ├── processed/                  # Tracked summary CSV/JSON datasets
│   ├── synthesis/                  # Stat reports, comparative_synthesis.md, synth_summary.{csv,json}
│   └── figures/                    # 6 publication figures (fig1..fig6)
├── docs/                           # Scope, threat model, architecture, signal map, methodology, limitations
└── paper/                          # outline.md, references.bib, draft_v1.md
```
