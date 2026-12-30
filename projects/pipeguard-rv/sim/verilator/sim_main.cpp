// =============================================================================
// PipeGuard-RV — Verilator C++ Simulation & Fault-Injection Runner
// =============================================================================
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>

#include "Vtb_pipeguard_verilator.h"
#include "verilated.h"
#include "verilated_vcd_c.h"

int main(int argc, char** argv) {
    auto contextp = std::make_unique<VerilatedContext>();
    contextp->commandArgs(argc, argv);

    std::string bench_name = "unnamed";
    std::string vcd_path;
    uint64_t max_cycles = 100000;
    bool has_expected = false;
    uint32_t expected_val = 0;

    // Fault injection parameters
    uint32_t fault_target = 0;
    uint64_t fault_cycle = 0;
    uint32_t fault_mask = 0x1u;
    uint64_t fault_dur = 1;
    bool json_out = false;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--name") == 0 && i + 1 < argc) {
            bench_name = argv[++i];
        } else if (std::strcmp(argv[i], "--max-cycles") == 0 && i + 1 < argc) {
            max_cycles = std::strtoull(argv[++i], nullptr, 0);
        } else if (std::strcmp(argv[i], "--expected") == 0 && i + 1 < argc) {
            has_expected = true;
            expected_val = static_cast<uint32_t>(std::strtoull(argv[++i], nullptr, 0));
        } else if (std::strcmp(argv[i], "--vcd") == 0 && i + 1 < argc) {
            vcd_path = argv[++i];
        } else if (std::strcmp(argv[i], "--fault-target") == 0 && i + 1 < argc) {
            fault_target = static_cast<uint32_t>(std::strtoul(argv[++i], nullptr, 0));
        } else if (std::strcmp(argv[i], "--fault-cycle") == 0 && i + 1 < argc) {
            fault_cycle = std::strtoull(argv[++i], nullptr, 0);
        } else if (std::strcmp(argv[i], "--fault-mask") == 0 && i + 1 < argc) {
            fault_mask = static_cast<uint32_t>(std::strtoul(argv[++i], nullptr, 0));
        } else if (std::strcmp(argv[i], "--fault-dur") == 0 && i + 1 < argc) {
            fault_dur = std::strtoull(argv[++i], nullptr, 0);
        } else if (std::strcmp(argv[i], "--json") == 0) {
            json_out = true;
        }
    }

    auto dut = std::make_unique<Vtb_pipeguard_verilator>(contextp.get());

    std::unique_ptr<VerilatedVcdC> tfp;
    if (!vcd_path.empty()) {
        contextp->traceEverOn(true);
        tfp = std::make_unique<VerilatedVcdC>();
        dut->trace(tfp.get(), 99);
        tfp->open(vcd_path.c_str());
    }

    dut->fi_enable = 0;
    dut->fi_target = 0;
    dut->fi_mask = 0;

    auto tick = [&]() {
        dut->clk = 0;
        dut->eval();
        if (tfp) tfp->dump(contextp->time());
        contextp->timeInc(5);

        dut->clk = 1;
        dut->eval();
        if (tfp) tfp->dump(contextp->time());
        contextp->timeInc(5);
    };

    // Synchronous reset for 3 cycles
    dut->rst = 1;
    for (int i = 0; i < 3; ++i) {
        tick();
    }
    dut->rst = 0;

    uint64_t cycles = 0;
    uint64_t branch_redirects = 0;
    uint64_t load_use_stalls = 0;
    uint64_t fault_cycles = 0;
    uint64_t mem_errors = 0;
    uint64_t illegal_insns = 0;
    int64_t first_detect_cycle = -1;
    bool completed = false;
    int drain_cycles = 0;

    // 64-bit FNV-1a hash of fetch_pc sequence for independent CF deviation check
    uint64_t pc_hash = 14695981039346656037ULL;

    while (cycles < max_cycles) {
        if (fault_target != 0 && cycles >= fault_cycle && cycles < (fault_cycle + fault_dur)) {
            dut->fi_enable = 1;
            dut->fi_target = static_cast<uint8_t>(fault_target);
            dut->fi_mask = fault_mask;
        } else {
            dut->fi_enable = 0;
            dut->fi_target = 0;
            dut->fi_mask = 0;
        }

        tick();
        ++cycles;

        pc_hash ^= static_cast<uint64_t>(dut->fetch_pc);
        pc_hash *= 1099511628211ULL;

        if (dut->branch_redirect) ++branch_redirects;
        if (dut->load_use_stall) ++load_use_stalls;
        if (dut->fault_detected) {
            ++fault_cycles;
            if (first_detect_cycle < 0) {
                first_detect_cycle = static_cast<int64_t>(cycles);
            }
        }
        if (dut->fault_sticky && first_detect_cycle < 0) {
            first_detect_cycle = static_cast<int64_t>(cycles);
        }
        if (dut->memory_alignment_error || dut->memory_access_error || dut->alignment_fault) {
            ++mem_errors;
        }
        if (dut->illegal_instruction) ++illegal_insns;

        if (dut->done_flag == 1u) {
            completed = true;
            if (++drain_cycles >= 8) {
                break;
            }
        }
    }

    if (tfp) {
        tfp->close();
    }

    uint32_t result = dut->result_word;
    bool result_ok = (!has_expected) || (result == expected_val);

    if (json_out) {
        std::printf(
            "{\"bench\":\"%s\",\"fault_target\":%u,\"fault_cycle\":%llu,"
            "\"fault_mask\":\"0x%08x\",\"fault_dur\":%llu,\"cycles\":%llu,"
            "\"completed\":%s,\"result\":\"0x%08x\",\"result_ok\":%s,"
            "\"pc_hash\":\"0x%016llx\",\"branch_redirects\":%llu,"
            "\"load_use_stalls\":%llu,\"fault_sticky\":%u,\"fault_class\":%u,"
            "\"first_detect_cycle\":%lld,\"mem_errors\":%llu,\"illegal_insns\":%llu}\n",
            bench_name.c_str(),
            fault_target,
            static_cast<unsigned long long>(fault_cycle),
            fault_mask,
            static_cast<unsigned long long>(fault_dur),
            static_cast<unsigned long long>(cycles),
            completed ? "true" : "false",
            result,
            result_ok ? "true" : "false",
            static_cast<unsigned long long>(pc_hash),
            static_cast<unsigned long long>(branch_redirects),
            static_cast<unsigned long long>(load_use_stalls),
            static_cast<unsigned>(dut->fault_sticky),
            static_cast<unsigned>(dut->fault_class),
            static_cast<long long>(first_detect_cycle),
            static_cast<unsigned long long>(mem_errors),
            static_cast<unsigned long long>(illegal_insns));
        return 0;
    }

    bool monitor_ok = (dut->fault_sticky == 0) && (fault_cycles == 0);
    bool cpu_ok = completed && (mem_errors == 0) && (illegal_insns == 0);
    bool pass = result_ok && monitor_ok && cpu_ok;

    std::printf(
        "BENCH=%-15s STATUS=%-4s CYCLES=%-6llu REDIR=%-4llu STALL=%-4llu "
        "RESULT=0x%08x (exp=%s) FAULT_STICKY=%u FAULT_CLASS=%u MEM_ERR=%llu ILL=%llu\n",
        bench_name.c_str(),
        pass ? "PASS" : "FAIL",
        static_cast<unsigned long long>(cycles),
        static_cast<unsigned long long>(branch_redirects),
        static_cast<unsigned long long>(load_use_stalls),
        result,
        has_expected ? ([&]() {
            static char buf[16];
            std::snprintf(buf, sizeof(buf), "0x%08x", expected_val);
            return buf;
        })() : "n/a",
        static_cast<unsigned>(dut->fault_sticky),
        static_cast<unsigned>(dut->fault_class),
        static_cast<unsigned long long>(mem_errors),
        static_cast<unsigned long long>(illegal_insns));

    return pass ? 0 : 1;
}
