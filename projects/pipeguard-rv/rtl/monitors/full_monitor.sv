// =============================================================================
// PipeGuard-RV — M3: Full Branch-Intent + Pipeline-Aware Monitor
//
// Extends M2 (`pipeline_monitor`) by closing the EX-stage shared-signal gap:
// independently recomputes `exp_branch_taken`, `exp_branch_target`, and
// `exp_invalid_branch` from `(execute_pc, ex_operand_a, ex_rs2_fwd, ex_imm,
// ex_opcode, ex_funct3)` and cross-checks the EX-stage branch_unit outputs
// (`branch_taken`, `branch_target`, `invalid_branch`).
// =============================================================================
`include "pipeguard_defs.svh"

module full_monitor #(
    parameter logic [31:0] PC_MIN = 32'h0000_0000,
    parameter logic [31:0] PC_MAX = 32'h0000_03FC
) (
    input  logic                         clk,
    input  logic                         rst,

    input  logic [31:0]                  fetch_pc,
    input  logic [31:0]                  decode_pc,
    input  logic [31:0]                  execute_pc,
    input  logic [31:0]                  mem_pc,
    input  logic [31:0]                  wb_pc,

    input  logic                         branch_redirect,
    input  logic [31:0]                  pc_target,
    input  logic                         branch_taken,
    input  logic [31:0]                  branch_target,
    input  logic                         invalid_branch,
    input  logic                         alignment_fault,

    input  logic                         load_use_stall,
    input  logic                         pc_stall,
    input  logic                         id_ex_stall,
    input  logic                         id_ex_flush,

    input  logic [6:0]                   id_opcode,
    input  logic [4:0]                   id_rs1,
    input  logic [4:0]                   id_rs2,
    input  logic [4:0]                   ex_rd,
    input  logic                         ex_mem_read,

    // Independent EX-stage branch-intent recomputation inputs
    input  logic [31:0]                  ex_operand_a,
    input  logic [31:0]                  ex_rs2_fwd,
    input  logic [31:0]                  ex_imm,
    input  logic [6:0]                   ex_opcode,
    input  logic [2:0]                   ex_funct3,

    output logic                         fault_detected,
    output logic                         fault_sticky,
    output logic [`PG_FAULT_CLASS_W-1:0] fault_class
);

    localparam logic [6:0] OPCODE_BRANCH = 7'b1100011;
    localparam logic [6:0] OPCODE_JAL    = 7'b1101111;
    localparam logic [6:0] OPCODE_JALR   = 7'b1100111;

    logic                         m2_detected;
    logic                         m2_sticky;
    logic [`PG_FAULT_CLASS_W-1:0] m2_class;

    pipeline_monitor #(
        .PC_MIN (PC_MIN),
        .PC_MAX (PC_MAX)
    ) u_m2 (
        .clk             (clk),
        .rst             (rst),
        .fetch_pc        (fetch_pc),
        .decode_pc       (decode_pc),
        .execute_pc      (execute_pc),
        .mem_pc          (mem_pc),
        .wb_pc           (wb_pc),
        .branch_redirect (branch_redirect),
        .pc_target       (pc_target),
        .branch_taken    (branch_taken),
        .branch_target   (branch_target),
        .invalid_branch  (invalid_branch),
        .alignment_fault (alignment_fault),
        .load_use_stall  (load_use_stall),
        .pc_stall        (pc_stall),
        .id_ex_stall     (id_ex_stall),
        .id_ex_flush     (id_ex_flush),
        .id_opcode       (id_opcode),
        .id_rs1          (id_rs1),
        .id_rs2          (id_rs2),
        .ex_rd           (ex_rd),
        .ex_mem_read     (ex_mem_read),
        .fault_detected  (m2_detected),
        .fault_sticky    (m2_sticky),
        .fault_class     (m2_class)
    );

    logic        exp_branch_taken;
    logic [31:0] exp_branch_target;
    logic        exp_invalid_branch;
    logic        branch_taken_err;
    logic        branch_target_err;
    logic [`PG_FAULT_CLASS_W-1:0] ext_class;
    logic                         ext_fault_sticky;
    logic [`PG_FAULT_CLASS_W-1:0] ext_fault_class;

    always_comb begin
        exp_branch_taken   = 1'b0;
        exp_branch_target  = execute_pc + 32'd4;
        exp_invalid_branch = 1'b0;

        case (ex_opcode)
            OPCODE_BRANCH: begin
                exp_branch_target = execute_pc + ex_imm;
                case (ex_funct3)
                    3'b000: exp_branch_taken = (ex_operand_a == ex_rs2_fwd);
                    3'b001: exp_branch_taken = (ex_operand_a != ex_rs2_fwd);
                    3'b100: exp_branch_taken = ($signed(ex_operand_a) < $signed(ex_rs2_fwd));
                    3'b101: exp_branch_taken = ($signed(ex_operand_a) >= $signed(ex_rs2_fwd));
                    3'b110: exp_branch_taken = (ex_operand_a < ex_rs2_fwd);
                    3'b111: exp_branch_taken = (ex_operand_a >= ex_rs2_fwd);
                    default: begin
                        exp_branch_taken   = 1'b0;
                        exp_invalid_branch = 1'b1;
                    end
                endcase
            end

            OPCODE_JAL: begin
                exp_branch_taken  = 1'b1;
                exp_branch_target = execute_pc + ex_imm;
            end

            OPCODE_JALR: begin
                if (ex_funct3 == 3'b000) begin
                    exp_branch_taken  = 1'b1;
                    exp_branch_target = (ex_operand_a + ex_imm) & 32'hFFFF_FFFE;
                end
                else begin
                    exp_invalid_branch = 1'b1;
                end
            end

            default: begin
            end
        endcase

        branch_taken_err  = (branch_taken != exp_branch_taken) ||
                            (invalid_branch != exp_invalid_branch);
        branch_target_err = (exp_branch_taken && !exp_invalid_branch) &&
                            (branch_target != exp_branch_target);

        fault_detected = !rst && (m2_detected || branch_taken_err || branch_target_err);

        if (rst)
            ext_class = `PG_FC_NONE;
        else if (branch_target_err)
            ext_class = `PG_FC_REDIRECT_TARGET;
        else if (branch_taken_err)
            ext_class = `PG_FC_REDIRECT_SPURIOUS;
        else
            ext_class = `PG_FC_NONE;
    end

    assign fault_class = ext_fault_sticky ? ext_fault_class : m2_class;

    always_ff @(posedge clk) begin
        if (rst) begin
            fault_sticky     <= 1'b0;
            ext_fault_sticky <= 1'b0;
            ext_fault_class  <= `PG_FC_NONE;
        end
        else if (fault_detected && !fault_sticky) begin
            fault_sticky <= 1'b1;
            if (branch_taken_err || branch_target_err) begin
                ext_fault_sticky <= 1'b1;
                ext_fault_class  <= ext_class;
            end
        end
    end

endmodule
