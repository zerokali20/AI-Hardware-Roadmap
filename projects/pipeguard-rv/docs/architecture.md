# System Architecture — PipeGuard-RV

## 1. Architectural Overview

PipeGuard-RV implements a configurable family of passive, concurrent hardware runtime monitors for a 5-stage in-order RV32I processor pipeline (`riscv_pipeline_cpu` from `labs/06-riscv-pipeline`).

The canonical Lab 06 snapshot in `rtl/core/` is **never modified** (verified by `rtl/core/SHA256SUMS`). Instead, an observation-only copy in `rtl/top/riscv_pipeline_cpu_obs.sv` (with `rtl/top/execute_forwarding_stage_obs.sv`) forwards internal control and EX-stage signals as `obs_*` output ports without changing any datapath or control logic. A single parameterized top-level wrapper, `rtl/top/pipeguard_cpu.sv`, instantiates that core alongside the selected monitor configuration (`MONITOR_CFG = 0..4`).

```mermaid
flowchart LR
    subgraph CORE["riscv_pipeline_cpu_obs (Unmodified Logic)"]
        direction LR
        IF["IF"] --> ID["ID"] --> EX["EX"] --> MEM["MEM"] --> WB["WB"]
        CTRL["Hazard &<br/>Pipeline Control"] -.-> IF
        CTRL -.-> ID
        CTRL -.-> EX
    end

    subgraph MON["pipeguard_cpu — Selectable Monitor (MONITOR_CFG)"]
        direction TB
        B0["0: B0 Baseline (none)"]
        M0["1: M0 pc_monitor.sv"]
        M1["2: M1 branch_monitor.sv"]
        M2["3: M2 pipeline_monitor.sv"]
        M3["4: M3 full_monitor.sv"]
    end

    CORE -- "obs_* passive tap<br/>(no feedback into pipeline)" --> MON
    MON --> ALM["Alarm Interface<br/>fault_detected<br/>fault_sticky<br/>fault_class[3:0]"]
```

---

## 2. Monitor Configurations (`MONITOR_CFG`)

All shared configuration IDs and fault-class encodings live in `rtl/common/pipeguard_defs.svh`.

| `MONITOR_CFG` | Define | Module | Rules Checked | Blind Spot Closed |
|---:|---|---|---|---|
| `0` | `PG_CFG_B0` | *(none)* | Unprotected reference; alarms tied low (`0`) | Control group for area & coverage |
| `1` | `PG_CFG_M0` | `rtl/monitors/pc_monitor.sv` | `fetch_pc[1:0] == 2'b00` alignment; `PC_MIN <= fetch_pc <= PC_MAX` bounds | Catches misaligned / out-of-bounds PCs |
| `2` | `PG_CFG_M1` | `rtl/monitors/branch_monitor.sv` | `M0` + cycle-correct `fetch_pc` progression (`+4` vs. `pc_target` on redirect, conservative hold on stall) | Catches illegal jumps & target errors |
| `3` | `PG_CFG_M2` | `rtl/monitors/pipeline_monitor.sv` | `M1` + strict PC progression, independent load-use hazard check, redirect priority, stall/flush & IF→ID→EX→MEM→WB stage progression | Catches hazard, stall, flush & stage corruption |
| `4` | `PG_CFG_M3` | `rtl/monitors/full_monitor.sv` | `M2` + independent EX-stage recomputation of `branch_taken`, `branch_target`, and `invalid_branch` | Closes `M2`'s shared-signal EX branch gap |

### Implementation Notes
- **`M0` (`pc_monitor.sv`):** Combinational alignment and bounds check with registered sticky latch and deterministic fault priority (`PG_FC_PC_MISALIGNED` > `PG_FC_PC_OUT_OF_BOUNDS`).
- **`M1` (`branch_monitor.sv`):** Tracks previous-cycle `fetch_pc` and redirect intent so legal branches/jumps produce zero false positives.
- **`M2` (`pipeline_monitor.sv`):** Independently recomputes load-use stall conditions from `(id_opcode, id_rs1, id_rs2, ex_rd, ex_mem_read)`, enforces `redirect > alignment_fault > load_use_stall` priority, and validates every inter-stage PC transition.
- **`M3` (`full_monitor.sv`):** Wraps `pipeline_monitor` (`u_m2`) and adds independent EX-stage comparator/target logic driven by `(execute_pc, obs_ex_operand_a, obs_ex_rs2_fwd, obs_ex_imm, obs_ex_opcode, obs_ex_funct3)`. When an EX-stage branch error and an `u_m2` error occur simultaneously, `ext_fault_sticky`/`ext_fault_class` records the EX branch class; otherwise `fault_class` falls back cleanly to `u_m2`'s registered `m2_class` (verified by Yosys SAT BMC `m3_invariants` and `m3_clean`).

---

## 3. Observation Wrapper & Non-Invasive Tap Strategy

- **Zero-edit golden core:** `rtl/core/` contains the exact 26-file Lab 06 baseline (`PROVENANCE.md`, `SHA256SUMS`).
- **Observation wrapper (`rtl/top/riscv_pipeline_cpu_obs.sv`):** Replicates the structural wiring of `riscv_pipeline_cpu.sv` and exposes internal nets as output-only ports:
  - IF/ID: `obs_fetch_instruction`, `obs_decode_instruction`, `obs_id_opcode`, `obs_id_rs1`, `obs_id_rs2`
  - Pipeline control: `obs_pc_stall`, `obs_pc_redirect`, `obs_pc_target`, `obs_id_ex_stall`, `obs_id_ex_flush`, `obs_if_id_stall_gen`, `obs_if_id_flush_gen`
  - EX-stage branch intent & hazard fields: `obs_branch_taken`, `obs_branch_target`, `obs_invalid_branch`, `obs_ex_rd`, `obs_ex_mem_read`, `obs_ex_mem_write`, `obs_ex_reg_write`, `obs_ex_jump`
  - EX-stage recomputation inputs (`M3`, via `rtl/top/execute_forwarding_stage_obs.sv`): `obs_ex_operand_a`, `obs_ex_rs2_fwd`, `obs_ex_imm`, `obs_ex_opcode`, `obs_ex_funct3`
- **No pipeline feedback:** Monitor outputs never drive CPU control, stalls, or writeback signals. During fault-free execution, IPC and cycle counts are identical across `B0`–`M3` (verified by cycle-for-cycle lock-step tests and Verilator real-C benchmarks).

---

## 4. Common Alarm Interface & Fault-Class Encoding

Every configuration in `rtl/top/pipeguard_cpu.sv` exposes an identical 3-signal alarm interface:

```systemverilog
output logic                         fault_detected, // Combinational: asserted in the cycle a rule fails (0 in B0)
output logic                         fault_sticky,   // Registered: set on fault_detected, cleared ONLY by rst
output logic [`PG_FAULT_CLASS_W-1:0] fault_class     // 4-bit code of the first alarm latched since reset
```

> **Design Decision — No `fault_clear` Port:** There is deliberately no software- or port-driven alarm clear input. A clear pin would itself become a fault-injection/bypass target. Synchronous `rst` is the sole reset mechanism for `fault_sticky` and `fault_class`.

### `fault_class[3:0]` Codes (`rtl/common/pipeguard_defs.svh`)

| Code | Macro | Monitor | Meaning |
|---:|---|---|---|
| `4'd0` | `PG_FC_NONE` | All | No fault latched since reset |
| `4'd1` | `PG_FC_PC_MISALIGNED` | `M0`–`M3` | `fetch_pc[1:0] != 2'b00` |
| `4'd2` | `PG_FC_PC_OUT_OF_BOUNDS` | `M0`–`M3` | `fetch_pc` outside `[PC_MIN, PC_MAX]` |
| `4'd3` | `PG_FC_PC_TRANSITION` | `M1`–`M3` | Illegal sequential/hold PC transition |
| `4'd4` | `PG_FC_REDIRECT_TARGET` | `M1`–`M3` | Redirect or EX branch target mismatch |
| `4'd5` | `PG_FC_REDIRECT_SPURIOUS` | `M1`–`M3` | Spurious redirect or EX `branch_taken`/`invalid_branch` mismatch |
| `4'd6` | `PG_FC_STALL_INCONSIST` | `M2`–`M3` | Stall inconsistent with recomputed load-use hazard |
| `4'd7` | `PG_FC_FLUSH_INCONSIST` | `M2`–`M3` | Flush inconsistent with control priority |
| `4'd8` | `PG_FC_REDIRECT_PRIORITY` | `M2`–`M3` | Redirect priority violation (`redirect > align > load-use`) |
| `4'd9` | `PG_FC_STAGE_PROGRESS` | `M2`–`M3` | Inter-stage PC progression mismatch (IF→ID→EX→MEM→WB) |
| `4'd10` | `PG_FC_SIDE_EFFECT` | Reserved | Provisional code for architectural side-effect checks |

---

## 5. Verification & Simulation Wrappers

- **Lock-Step Equivalence (`tb/hdl/tb_lockstep.sv`):** Instantiates unmodified `riscv_pipeline_cpu` alongside `pipeguard_cpu` to verify bit-exact equivalence and `0.00%` FPR across 15 directed and 10 random RV32I programs.
- **Formal Verification (`formal/m{0,1,2,3}_formal.sv`):** Proves invariant correctness (`ASSUME_CLEAN=0`) and zero false positives (`ASSUME_CLEAN=1`) via Yosys SAT BMC (depth 25).
- **Verilator Real-C Runner (`sim/verilator/tb_pipeguard_verilator.sv`):** Loads compiled bare-metal RV32I C benchmarks (`sw/`), monitors mailbox results (`DMEM[0x3F0]`/`DMEM[0x3F4]`), and drives `force`/`release` fault injection without modifying RTL.
