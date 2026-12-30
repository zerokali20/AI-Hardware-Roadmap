# =============================================================================
# PipeGuard-RV — Verilator C++ Build & C-Workload Execution
# =============================================================================
PROJ_DIR  := $(abspath ../..)
RTL_CORE  := $(PROJ_DIR)/rtl/core
RTL_MON   := $(PROJ_DIR)/rtl/monitors
RTL_TOP   := $(PROJ_DIR)/rtl/top
RTL_INC   := $(PROJ_DIR)/rtl/common

VERILATOR := verilator
BUILD_DIR := build

CORE_SVS := \
	$(RTL_CORE)/program_counter.sv \
	$(RTL_CORE)/instruction_memory.sv \
	$(RTL_CORE)/instruction_fetch.sv \
	$(RTL_CORE)/if_id_register.sv \
	$(RTL_CORE)/rv32i_decoder.sv \
	$(RTL_CORE)/immediate_generator.sv \
	$(RTL_CORE)/register_file.sv \
	$(RTL_CORE)/if_id_stage.sv \
	$(RTL_CORE)/id_ex_register.sv \
	$(RTL_CORE)/alu.sv \
	$(RTL_CORE)/alu_control.sv \
	$(RTL_CORE)/branch_unit.sv \
	$(RTL_CORE)/forwarding_unit.sv \
	$(RTL_CORE)/hazard_detection_unit.sv \
	$(RTL_CORE)/pipeline_control.sv \
	$(RTL_CORE)/execute_forwarding_stage.sv \
	$(RTL_CORE)/ex_mem_register.sv \
	$(RTL_CORE)/data_memory.sv \
	$(RTL_CORE)/memory_stage.sv \
	$(RTL_CORE)/mem_wb_register.sv \
	$(RTL_CORE)/writeback_stage.sv

MON_SVS := \
	$(RTL_MON)/pc_monitor.sv \
	$(RTL_MON)/branch_monitor.sv \
	$(RTL_MON)/pipeline_monitor.sv \
	$(RTL_MON)/full_monitor.sv

TOP_SVS := \
	$(RTL_TOP)/execute_forwarding_stage_obs.sv \
	$(RTL_TOP)/riscv_pipeline_cpu_obs.sv \
	$(RTL_TOP)/pipeguard_cpu.sv \
	tb_pipeguard_verilator.sv

VFLAGS := --cc --exe --build --trace -j 0 \
	-I$(RTL_INC) \
	--top-module tb_pipeguard_verilator \
	-Wno-UNUSEDSIGNAL -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-INITIALDLY -Wno-BLKSEQ

.PHONY: all build-all run campaign clean

all: build-all

define BUILD_CFG_RULE
$(BUILD_DIR)/Vpipeguard_$(1): tb_pipeguard_verilator.sv sim_main.cpp $(CORE_SVS) $(MON_SVS) $(TOP_SVS)
	mkdir -p $(BUILD_DIR)
	$(VERILATOR) $(VFLAGS) -GMONITOR_CFG=$(2) \
		--Mdir $(BUILD_DIR)/obj_$(1) \
		-o $(abspath $(BUILD_DIR)/Vpipeguard_$(1)) \
		$(CORE_SVS) $(MON_SVS) $(TOP_SVS) $(abspath sim_main.cpp)
endef

$(eval $(call BUILD_CFG_RULE,b0,0))
$(eval $(call BUILD_CFG_RULE,m0,1))
$(eval $(call BUILD_CFG_RULE,m1,2))
$(eval $(call BUILD_CFG_RULE,m2,3))
$(eval $(call BUILD_CFG_RULE,m3,4))

build-all: $(BUILD_DIR)/Vpipeguard_b0 $(BUILD_DIR)/Vpipeguard_m0 $(BUILD_DIR)/Vpipeguard_m1 $(BUILD_DIR)/Vpipeguard_m2 $(BUILD_DIR)/Vpipeguard_m3

run: build-all
	$(MAKE) -C $(PROJ_DIR)/sw all
	python3 run_c_benchmarks.py

campaign: build-all
	$(MAKE) -C $(PROJ_DIR)/sw all
	python3 run_verilator_campaign.py

clean:
	rm -rf $(BUILD_DIR)
