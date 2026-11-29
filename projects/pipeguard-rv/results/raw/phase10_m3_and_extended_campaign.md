# Extended Research Report — `M3` (`full_monitor`) & Multi-Bit / Persistent Fault Campaign

| Field | Value |
|---|---|
| **Date** | 2026-11-30 |
| **Extension Scope** | `M3` (`MONITOR_CFG=4`, independent EX-stage branch-intent recomputation) + `extended.yaml` (single-transient, 2-bit transient, 3-cycle persistent faults) |
| **Summary Dataset** | `results/processed/campaign_summary_extended.csv`, `results/processed/campaign_summary_extended.json` |
| **Synthesis Summary** | `results/synthesis/synth_summary.json` |

## 1. `M3` Verification & Lint

- `make test CONFIG=m3` (`m3_equiv`): **PASS** (15 directed + 10 random RV32I lock-step zero-FP checks, plus direct `branch_taken` flip and `branch_target` corruption tests).
- `make lint` (`MONITOR_CFG=0..4`): Verilator 5.020 exits **0**.

## 2. Extended Campaign Results (`experiments/configs/extended.yaml`)

- **Scope:** 8 workloads × 10 fault targets (7 single-bit transient, 1 two-bit transient `pc_multibit_2b`, 1 three-cycle persistent `pc_stall_persist3`, 2 remaining single-bit pipeline-control) × 2 injections = **160 experiments per config** (**800 total**).
- **Relevant deviations:** 137 (23 masked, 0 nonactivated, 0 timeout, 0 invalid).
- **Fault-free cycles:** 450 per config (**0.00% FPR** across all 5 configs).

| Config | Detected / Relevant | Coverage | Mean Latency (cyc) | Total Cells | Total Ovh. | Logic-Only Ovh. (excl. mem) |
|---|---:|---:|---:|---:|---:|---:|
| `B0` | 0 / 137 | **0.00%** | — | 77,245 | — | — |
| `M0` | 37 / 137 | **27.01%** | 0.00 | 77,350 | +0.14% | +1.36% |
| `M1` | 78 / 137 | **56.93%** | 0.0128 | 77,803 | +0.72% | +7.27% |
| `M2` | 117 / 137 | **85.40%** | 0.00 | 78,380 | +1.47% | +14.87% |
| `M3` | **137 / 137** | **100.00%** | 0.00 | 79,431 | +2.83% | +28.59% |

## 3. Key Takeaway

Replicating the EX-stage branch comparator and target adder in `M3` (`full_monitor.sv`) closes the remaining `branch_control` gap (`M2` 85.40% → `M3` **100.00%**, including 2-bit PC and 3-cycle persistent stall faults) at the cost of roughly doubling monitor logic-only overhead relative to `M2` (`+14.87%` → `+28.59%` of non-memory core logic, or `+1.47%` → `+2.83%` of total cells).
