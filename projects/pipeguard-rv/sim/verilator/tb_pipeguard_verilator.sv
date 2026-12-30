// =============================================================================
// PipeGuard-RV — Verilator Top Wrapper for Real Bare-Metal C Workloads
//
// Wraps pipeguard_cpu without modifying rtl/core/ or rtl/top/:
//   - Loads +IMEM=<path> into instruction_memory (256 x 32-bit words)
//   - Loads +DMEM=<path> into data_memory (1024 x 8-bit bytes)
//   - Exposes mailbox signature words at DMEM[0x3F0] (result) & DMEM[0x3F4] (done)
// =============================================================================
`include "pipeguard_defs.svh"

module tb_pipeguard_verilator #(
    parameter int MONITOR_CFG = `PG_CFG_B0
) (
    input  logic                         clk,
    input  logic                         rst,

    // Fault-injection control (0 = disabled / fault-free)
    input  logic                         fi_enable,
    input  logic [3:0]                   fi_target,
    input  logic [31:0]                  fi_mask,

    output logic [31:0]                  fetch_pc,
    output logic                         load_use_stall,
    output logic                         branch_redirect,
    output logic                         alignment_fault,
    output logic                         memory_alignment_error,
    output logic                         memory_access_error,
    output logic                         illegal_instruction,

    output logic                         fault_detected,
    output logic                         fault_sticky,
    output logic [`PG_FAULT_CLASS_W-1:0] fault_class,

    output logic [31:0]                  result_word,
    output logic [31:0]                  done_flag
);

    logic [31:0] w_fetch_pc;
    logic        w_load_use_stall;
    logic [31:0] decode_pc, execute_pc, mem_pc, wb_pc;
    logic [31:0] wb_data;
    logic [4:0]  wb_rd;
    logic        wb_reg_write;

    assign fetch_pc       = w_fetch_pc;
    assign load_use_stall = w_load_use_stall;

    pipeguard_cpu #(
        .MONITOR_CFG (MONITOR_CFG)
    ) dut (
        .clk                    (clk),
        .rst                    (rst),
        .fetch_pc               (w_fetch_pc),
        .decode_pc              (decode_pc),
        .execute_pc             (execute_pc),
        .mem_pc                 (mem_pc),
        .wb_pc                  (wb_pc),
        .wb_data                (wb_data),
        .wb_rd                  (wb_rd),
        .wb_reg_write           (wb_reg_write),
        .load_use_stall         (w_load_use_stall),
        .branch_redirect        (branch_redirect),
        .alignment_fault        (alignment_fault),
        .memory_alignment_error (memory_alignment_error),
        .memory_access_error    (memory_access_error),
        .illegal_instruction    (illegal_instruction),
        .fault_detected         (fault_detected),
        .fault_sticky           (fault_sticky),
        .fault_class            (fault_class)
    );

    // Little-endian mailbox words written by sw/crt0.S
    assign result_word = {
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F3],
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F2],
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F1],
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F0]
    };

    assign done_flag = {
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F7],
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F6],
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F5],
        dut.u_core.memory_unit.data_mem_unit.memory[10'h3F4]
    };

    string imem_path;
    string dmem_path;
    integer idx;
    logic mem_loaded;

    initial mem_loaded = 1'b0;

    // Load IMEM/DMEM on the first reset clock edge so it always executes
    // strictly after instruction_memory's own initial block.
    always @(posedge clk) begin
        if (rst && !mem_loaded) begin
            mem_loaded <= 1'b1;
            for (idx = 0; idx < 1024; idx = idx + 1) begin
                dut.u_core.memory_unit.data_mem_unit.memory[idx] = 8'h00;
            end

            if ($value$plusargs("IMEM=%s", imem_path)) begin
                for (idx = 0; idx < 256; idx = idx + 1) begin
                    dut.u_core.frontend.fetch_unit.imem_unit.memory[idx] = 32'h0000_0013;
                end
                $readmemh(imem_path, dut.u_core.frontend.fetch_unit.imem_unit.memory);
            end

            if ($value$plusargs("DMEM=%s", dmem_path)) begin
                $readmemh(dmem_path, dut.u_core.memory_unit.data_mem_unit.memory);
            end
        end
    end

    // Controlled transient/multi-cycle fault injection (non-looping latch + force/release)
    // Targets:
    //   1 = pc_unit.pc (fetch PC register)
    //   2 = branch_taken (EX branch decision)
    //   3 = branch_target (EX branch target address)
    //   4 = load_use_stall (hazard unit output)
    //   5 = pc_stall (pipeline_control PC stall)
    //   6 = id_ex_flush (pipeline_control ID/EX flush)
    logic        fi_active;
    logic [3:0]  fi_active_target;
    logic [31:0] fi_forced_32;
    logic        fi_forced_1;

    initial begin
        fi_active        = 1'b0;
        fi_active_target = 4'd0;
    end

    always @(negedge clk) begin
        if (fi_enable && !fi_active) begin
            fi_active        = 1'b1;
            fi_active_target = fi_target;
            case (fi_target)
                4'd1: begin
                    fi_forced_32 = dut.u_core.frontend.fetch_unit.pc_unit.pc ^ fi_mask;
                    force dut.u_core.frontend.fetch_unit.pc_unit.pc = fi_forced_32;
                end
                4'd2: begin
                    fi_forced_1 = dut.u_core.branch_taken ^ fi_mask[0];
                    force dut.u_core.branch_taken = fi_forced_1;
                end
                4'd3: begin
                    fi_forced_32 = dut.u_core.branch_target ^ fi_mask;
                    force dut.u_core.branch_target = fi_forced_32;
                end
                4'd4: begin
                    fi_forced_1 = dut.u_core.load_use_stall ^ fi_mask[0];
                    force dut.u_core.load_use_stall = fi_forced_1;
                end
                4'd5: begin
                    fi_forced_1 = dut.u_core.pc_stall ^ fi_mask[0];
                    force dut.u_core.pc_stall = fi_forced_1;
                end
                4'd6: begin
                    fi_forced_1 = dut.u_core.id_ex_flush ^ fi_mask[0];
                    force dut.u_core.id_ex_flush = fi_forced_1;
                end
                default: begin
                    fi_active = 1'b0;
                end
            endcase
        end
        else if (!fi_enable && fi_active) begin
            case (fi_active_target)
                4'd1: release dut.u_core.frontend.fetch_unit.pc_unit.pc;
                4'd2: release dut.u_core.branch_taken;
                4'd3: release dut.u_core.branch_target;
                4'd4: release dut.u_core.load_use_stall;
                4'd5: release dut.u_core.pc_stall;
                4'd6: release dut.u_core.id_ex_flush;
                default: begin end
            endcase
            fi_active        = 1'b0;
            fi_active_target = 4'd0;
        end
    end

endmodule
