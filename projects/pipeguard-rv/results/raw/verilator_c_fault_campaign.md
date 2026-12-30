# Verilator Real-C Bare-Metal Fault-Injection Campaign

- **Simulator:** Verilator 5.020 C++ native runner (`sim/verilator/`)
- **Compiler:** `riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -Os -nostdlib -ffreestanding`
- **Benchmarks (5):** `crc8`, `insertion_sort`, `binary_search`, `iot_pid_ctrl`, `state_machine`
- **Total Trials:** `270` faults × `5` configs = `1350` simulations (75.07s wall-clock)
- **Fault-Free Verification:** 25/25 runs match native host GCC (`3,306` cycles/config, `0.00%` FPR across all configs)

## Overall Coverage & Undetected Failure Breakdown

| Config | Relevant Deviations | Detected | Coverage | Undetected SDC | Undetected Crash/Hang | Mean Latency (cyc) | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|
| `B0` | 227 | 0 | **0.00%** | 52 | 65 | — | 0.00% |
| `M0` | 227 | 61 | **26.87%** | 52 | 4 | 4.70 | 0.00% |
| `M1` | 227 | 97 | **42.73%** | 34 | 1 | 3.33 | 0.00% |
| `M2` | 227 | 195 | **85.90%** | 5 | 0 | 1.00 | 0.00% |
| `M3` | 227 | 227 | **100.00%** | 0 | 0 | 1.00 | 0.00% |

## Coverage by Fault Class

| Config | `pc` | `branch_control` | `pipeline_control` |
|---|---:|---:|---:|
| `B0` | 0.00% (0/112) | 0.00% (0/32) | 0.00% (0/83) |
| `M0` | 53.57% (60/112) | 0.00% (0/32) | 1.20% (1/83) |
| `M1` | 85.71% (96/112) | 0.00% (0/32) | 1.20% (1/83) |
| `M2` | 100.00% (112/112) | 0.00% (0/32) | 100.00% (83/83) |
| `M3` | 100.00% (112/112) | 100.00% (32/32) | 100.00% (83/83) |

## Coverage by C Benchmark

| Benchmark | `B0` | `M0` | `M1` | `M2` | `M3` |
|---|---:|---:|---:|---:|---:|
| `crc8` | 0.00% | 26.67% | 37.78% | 84.44% | 100.00% |
| `insertion_sort` | 0.00% | 25.53% | 38.30% | 87.23% | 100.00% |
| `binary_search` | 0.00% | 27.66% | 51.06% | 87.23% | 100.00% |
| `iot_pid_ctrl` | 0.00% | 26.67% | 42.22% | 86.67% | 100.00% |
| `state_machine` | 0.00% | 27.91% | 44.19% | 83.72% | 100.00% |
