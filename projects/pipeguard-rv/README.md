<p align="center">
  <img src="docs/assets/hero_banner.png" alt="PipeGuard-RV — Lightweight Hardware Runtime Monitors for RV32I" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/ISA-RV32I%205--Stage%20Pipeline-0ea5e9?style=flat-square" alt="RV32I">
  <img src="https://img.shields.io/badge/Simulator-Verilator%205.020%20%7C%20cocotb%202.1-10b981?style=flat-square" alt="Verilator and cocotb">
  <img src="https://img.shields.io/badge/Formal%20BMC-8%2F8%20PASS%20(depth%2025)-8b5cf6?style=flat-square" alt="Formal BMC">
  <img src="https://img.shields.io/badge/Fault--Free%20FPR-0.00%25-22c55e?style=flat-square" alt="0.00% FPR">
  <img src="https://img.shields.io/badge/M3%20Coverage-100%25-7c3aed?style=flat-square" alt="M3 Coverage">
</p>

---

**PipeGuard-RV** is a reproducible hardware-security and fault-tolerance research framework built around the 5-stage RV32I pipeline from [`labs/06-riscv-pipeline`](../../labs/06-riscv-pipeline). It evaluates a progressive ladder of passive, synthesizable SystemVerilog monitors (`B0` → `M0` → `M1` → `M2` → `M3`) to quantify the trade-off between **control-flow fault detection coverage**, **silent data corruption (SDC) elimination**, **false-positive immunity**, **detection latency**, and **hardware cell overhead**.

## Why PipeGuard-RV?

- **Lightweight alternative to full duplication:** Instead of duplicating the entire processor core (lock-step DMR), PipeGuard-RV taps only pipeline control and branch-intent signals to catch control-flow corruption in **0–1 clock cycles** with **+0.14% to +2.83%** total Yosys generic-cell overhead.
- **Zero-edit golden baseline:** The canonical 26-file Lab 06 RTL snapshot in [`rtl/core/`](rtl/core/) is never altered (SHA-256 verified via `SHA256SUMS`). Monitors attach passively through an observation-only wrapper with **zero cycle penalty** during fault-free execution.
- **Verified end-to-end:** Backed by 30/30 baseline regression suites (`319/319 PASS`), 8/8 Yosys SAT BMC formal proofs (depth 25), cocotb synthetic fault campaigns, and a **1,350-trial Verilator fault-injection campaign on 5 compiled bare-metal C programs**.

---

## Architecture at a Glance

```mermaid
flowchart LR
    subgraph CORE["riscv_pipeline_cpu_obs (Unmodified CPU Logic)"]
        direction LR
        IF["IF"] --> ID["ID"] --> EX["EX"] --> MEM["MEM"] --> WB["WB"]
        CTRL["Hazard &<br/>Pipeline Control"] -.-> IF
        CTRL -.-> ID
        CTRL -.-> EX
    end

    subgraph MON["pipeguard_cpu — Passive Monitor (MONITOR_CFG = 0..4)"]
        direction TB
        M0["M0: PC alignment & bounds"]
        M1["M1: + Branch redirect & PC flow"]
        M2["M2: + Hazard, stall, flush & stage PCs"]
        M3["M3: + EX branch comparator & target"]
    end

    CORE -- "obs_* read-only tap" --> MON
    MON --> ALM["Alarm Interface<br/>fault_detected<br/>fault_sticky<br/>fault_class[3:0]"]
```

There is deliberately **no software `fault_clear` input**—only synchronous `rst` clears `fault_sticky`—so the alarm latch itself cannot be bypassed by a fault on a clear wire. See [`docs/architecture.md`](docs/architecture.md) for the full signal tap and 4-bit fault-class encoding.

---

## See It in Action — Real Verilator Fault Waveform

The plot below is rendered directly from a **real Verilator 5.020 VCD trace** of compiled [`crc8.c`](sw/benchmarks/crc8.c) executing on `PipeGuard-RV`. At cycle 100, a single-cycle transient flip on the EX-stage `branch_taken` wire suppresses a branch redirect and silently corrupts the CRC-8 output (`0x0000000a` instead of golden `0x0000000c`):

- **`M2` (`pipeline_monitor`)** trusts the shared EX-stage `branch_taken` wire, so it sees a self-consistent pipeline and **stays completely silent**.
- **`M3` (`full_monitor`)** independently recomputes branch intent from the EX-stage operands and raises `fault_detected` in **0 cycles**, latching `fault_sticky` on the very next rising clock edge.

<p align="center">
  <img src="docs/assets/fault_detection_waveform.png" alt="Real Verilator waveform showing M2 missing and M3 catching an EX-stage branch_taken fault in crc8.c" width="100%">
</p>

---

## Progressive Monitor Ladder (`B0`–`M3`)

| Config | Module | What It Checks | Blind Spot Closed | Monitor Cells |
|---|---|---|---|---:|
| **`B0`** (`0`) | *(none)* | Unprotected reference (alarms tied to `0`) | Baseline for coverage & cost | `0` |
| **`M0`** (`1`) | [`pc_monitor.sv`](rtl/monitors/pc_monitor.sv) | 4-byte PC alignment + `[PC_MIN, PC_MAX]` bounds | Misaligned & out-of-bounds fetches | `104` |
| **`M1`** (`2`) | [`branch_monitor.sv`](rtl/monitors/branch_monitor.sv) | `M0` + cycle-correct `fetch_pc` (`+4` vs. `pc_target`, stall hold) | Illegal jumps & bad redirect targets | `557` |
| **`M2`** (`3`) | [`pipeline_monitor.sv`](rtl/monitors/pipeline_monitor.sv) | `M1` + strict PC flow, load-use recomputation, stall/flush/priority & stage progression | Hazard, stall, flush & stage-register errors | `1,139` |
| **`M3`** (`4`) | [`full_monitor.sv`](rtl/monitors/full_monitor.sv) | `M2` + independent EX-stage `branch_taken`, `branch_target` & `invalid_branch` recomputation | Shared-signal EX-stage branch corruption | `2,191` |

---

## Experimental Results & Visual Gallery

### Measured Summary Table

| Config | `full` Campaign<br>($N=185$, 1-bit) | `extended` Campaign<br>($N=137$, 1b/2b/3-cyc) | Verilator Real-C<br>($N=227$, 5 C benches) | Undetected SDC<br>(Real-C) | Undetected Crash/Hang<br>(Real-C) | Yosys Cells<br>(`synth -noabc`) | Total Overhead | Logic-Only Overhead<br>(excl. mem) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`B0`** | 0.00% | 0.00% | 0.00% | 52 | 65 | 77,245 | — | — |
| **`M0`** | 25.95% | 27.01% | 26.87% | 52 | 4 | 77,350 | +0.14% | +1.36% |
| **`M1`** | 51.89% | 56.93% | 42.73% | 34 | 1 | 77,803 | +0.72% | +7.27% |
| **`M2`** | 84.32% | 85.40% | 85.90% | 5 | 0 | 78,380 | +1.47% | +14.87% |
| **`M3`** | — | **100.00%** | **100.00%** | **0** | **0** | 79,431 | +2.83% | +28.59% |

> **Note:** Fault-free false-positive rate is **`0.00%`** across every configuration and campaign (25 lock-step programs, 450 cocotb fault-free cycles/config, and 3,306 Verilator real-C cycles/config). Yosys `-noabc` cell counts measure technology-independent generic cells—**not** physical silicon area, FPGA LUTs, timing ($F_{\max}$), or power.

### Coverage vs. Hardware Cost & Fault-Category Breakdown

<table>
  <tr>
    <td width="50%"><img src="results/figures/fig6_coverage_vs_cost.png" alt="Coverage vs Hardware Overhead Pareto Trade-off" width="100%"></td>
    <td width="50%"><img src="results/figures/fig2_coverage_by_category.png" alt="Detection Coverage by Fault Category" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><em>Pareto trade-off (<code>extended</code> campaign, N=137): <code>M3</code> reaches 100% coverage at +2.83% total cells.</em></td>
    <td align="center"><em>Why <code>M3</code> matters: <code>M2</code> stalls at 44% on EX-stage branch control; <code>M3</code> closes it to 100%.</em></td>
  </tr>
</table>

### Real Bare-Metal C Benchmarks on Verilator (1,350 Fault-Injection Trials)

<table>
  <tr>
    <td width="54%"><img src="results/figures/fig7_verilator_c_outcomes.png" alt="Real C Fault Outcomes per Configuration" width="100%"></td>
    <td width="46%"><img src="results/figures/fig8_verilator_c_heatmap.png" alt="Per-Benchmark Coverage Heatmap" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><em>Outcome breakdown across 227 relevant deviations per config: SDC drops from 52 (<code>B0</code>) to 0 (<code>M3</code>).</em></td>
    <td align="center"><em>Consistent scaling across all 5 compiled RV32I C benchmarks.</em></td>
  </tr>
</table>

### Additional Figures

<table>
  <tr>
    <td width="50%"><img src="results/figures/fig1_coverage_by_config.png" alt="Detection Coverage by Monitor Configuration" width="100%"></td>
    <td width="50%"><img src="results/figures/fig5_hardware_overhead.png" alt="Yosys Generic Cell Overhead vs B0" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><em>Overall detection coverage across configurations (<code>extended</code> campaign, N=137).</em></td>
    <td align="center"><em>Incremental Yosys generic cells vs. <code>B0</code> (total &amp; logic-only excluding memories).</em></td>
  </tr>
</table>

---

## Real Bare-Metal C Benchmarks (`sw/`)

Compiled with `riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os -nostdlib -ffreestanding` and cross-checked bit-for-bit against native host GCC inside [`sim/verilator/`](sim/verilator/):

| Benchmark | RV32I Insns | Cycles | Branch Redirects | Load-Use Stalls | Golden Result | `FAULT_STICKY` (`B0`–`M3`) |
|---|---:|---:|---:|---:|---|---:|
| [`crc8.c`](sw/benchmarks/crc8.c) | 24 | 1,286 | 185 | 16 | `0x0000000c` | `0` (`0.00%` FPR) |
| [`insertion_sort.c`](sw/benchmarks/insertion_sort.c) | 38 | 593 | 65 | 41 | `0x513439f2` | `0` (`0.00%` FPR) |
| [`binary_search.c`](sw/benchmarks/binary_search.c) | 31 | 369 | 41 | 23 | `0x0007f50f` | `0` (`0.00%` FPR) |
| [`iot_pid_ctrl.c`](sw/benchmarks/iot_pid_ctrl.c) | 45 | 696 | 117 | 24 | `0x00016601` | `0` (`0.00%` FPR) |
| [`state_machine.c`](sw/benchmarks/state_machine.c) | 52 | 362 | 66 | 0 | `0x0002006f` | `0` (`0.00%` FPR) |

---

## Verification & Formal Assurance

| Check | Scope | Result |
|---|---|---|
| **Baseline Snapshot Regression** | 30/30 Lab 06 suites against immutable `rtl/core/` | **319/319 PASS** (`FAIL=0`) |
| **Formal Verification (Yosys SAT BMC)** | `m0`, `m1`, `m2`, `m3` × (`invariants` + `clean` zero-FP), depth 25 | **8/8 PASS** |
| **Monitor Integration & Lock-Step** | Directed + random RV32I programs (`B0`–`M3`) | **0 false positives** |
| **Verilator Real-C Suite** | 5 compiled C benchmarks × 5 configs (`B0`–`M3`) | **25/25 PASS** (exact GCC match) |
| **Verilator Real-C Fault Campaign** | 270 faults × 5 configs (1,350 trials, 75.07s) | **`M3`: 100.00%**, 0 SDC, 0 crash/hang |

---

## Quick Start (WSL Ubuntu)

```bash
cd /mnt/d/AI-Hardware-Roadmap/projects/pipeguard-rv

# 1. Baseline 30-suite regression against rtl/core snapshot
make baseline-test

# 2. Unit, lock-step equivalence & synthetic fault tests
make test CONFIG=b0   # also m0, m1, m2, m3

# 3. Static lint (Verilator) & bounded formal proofs (Yosys SAT BMC, depth 25)
make lint
make formal

# 4. Yosys synthesis across B0..M3 & stat parsing
make synth CONFIG=all

# 5. cocotb fault-injection campaigns & figure generation
make smoke
make campaign
make analyze

# 6. Bare-metal RV32I C benchmarks & fast Verilator fault-injection campaign
make verilator-c
make verilator-campaign

# 7. Regenerate README banner, real Verilator waveform & C-campaign plots
python3 scripts/make_readme_assets.py

# 8. End-to-end reproduction
make reproduce
```

---

## Documentation & Research Paper

| Document | Contents |
|---|---|
| [`paper/draft_v1.md`](paper/draft_v1.md) & [`references.bib`](paper/references.bib) | Full reproducible paper draft with verified citations |
| [`docs/architecture.md`](docs/architecture.md) | `pipeguard_cpu` wrapper, `M0`–`M3` rules, `obs_*` tap & 4-bit fault codes |
| [`docs/threat_model.md`](docs/threat_model.md) | Fault model, assumptions, and out-of-scope attacks |
| [`docs/signal_map.md`](docs/signal_map.md) | Observable vs. internal pipeline wire audit |
| [`docs/experimental_methodology.md`](docs/experimental_methodology.md) | Pinned toolchain, fault-injection protocol, and metrics |
| [`docs/limitations.md`](docs/limitations.md) | Generic-cell caveat, simulation bounds, and future work |
| [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) & [`CHANGELOG.md`](CHANGELOG.md) | Phase 0–9 completion record and release history (`v0.1.0`–`v1.2.0`) |

<details>
<summary><strong>Repository Structure</strong></summary>

```text
projects/pipeguard-rv/
├── README.md                       # Project overview, visual gallery, results, and usage
├── IMPLEMENTATION_PLAN.md          # Phase 0–9 roadmap and verified status
├── CHANGELOG.md                    # Release and phase changelog (v0.1.0–v1.2.0)
├── AGENTS.md                       # Working rules and signal observability constraints
├── Makefile                        # Simulation, lint, formal, synth, campaign, verilator targets
├── requirements.txt                # Python dependencies
├── programs/test_program.hex       # Default ROM hex (mirrored in tb/ for relative $readmemh)
│
├── rtl/
│   ├── core/                       # Unmodified 26-file Lab 06 snapshot + PROVENANCE.md + SHA256SUMS
│   ├── common/pipeguard_defs.svh   # Shared MONITOR_CFG and 4-bit fault-class definitions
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
├── sw/                             # Bare-metal RV32I C runtime (crt0.S, link.ld, bin2hex.py) & 5 C benchmarks
├── sim/verilator/                  # Native Verilator C++ runner & 1,350-trial C fault-injection campaign
├── simulation/fault_campaign_tb.py # Golden-trace cocotb fault-injection harness
├── workloads/workloads.py          # 8 deterministic RV32I workloads (incl. iot_controller)
├── experiments/                    # configs/{smoke,full,extended}.yaml, run_campaign.py, metrics.py
├── formal/                         # m{0,1,2,3}_formal.sv, m{0,1,2,3}.sby, run_formal.sh
├── synthesis/synth.tcl             # Parameterized Yosys synthesis script
├── scripts/                        # setup.sh, parse_synth.py, analyze_results.py, make_readme_assets.py, reproduce_all.sh
├── results/
│   ├── raw/                        # Phase verification & campaign markdown reports
│   ├── processed/                  # Tracked summary CSV/JSON datasets
│   ├── synthesis/                  # Stat reports, comparative_synthesis.md, synth_summary.{csv,json}
│   └── figures/                    # fig1..fig8 PNG figures
├── docs/
│   ├── assets/                     # hero_banner.png, fault_detection_waveform.png
│   └── *.md                        # Architecture, threat model, methodology, signal map, limitations
└── paper/                          # outline.md, references.bib, draft_v1.md
```

</details>
