# =============================================================================
# PipeGuard-RV — Bare-Metal RV32I C Benchmark Builder
# =============================================================================
CC      := riscv64-unknown-elf-gcc
OBJCOPY := riscv64-unknown-elf-objcopy
OBJDUMP := riscv64-unknown-elf-objdump
PYTHON  := python3

CFLAGS  := -march=rv32i -mabi=ilp32 -Os -nostdlib -ffreestanding -fno-builtin \
           -fno-pic -Wall -Wextra
LDFLAGS := -T link.ld -nostdlib -Wl,--gc-sections

BUILD_DIR := build
BENCHMARKS := crc8 insertion_sort binary_search iot_pid_ctrl state_machine

.PHONY: all clean disasm

all: $(addprefix $(BUILD_DIR)/,$(addsuffix .imem.hex,$(BENCHMARKS)))

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/%.elf: benchmarks/%.c crt0.S link.ld | $(BUILD_DIR)
	$(CC) $(CFLAGS) $(LDFLAGS) crt0.S $< -o $@

$(BUILD_DIR)/%.imem.hex $(BUILD_DIR)/%.dmem.hex: $(BUILD_DIR)/%.elf bin2hex.py
	$(OBJCOPY) -O binary --only-section=.text $< $(BUILD_DIR)/$*.imem.bin
	$(OBJCOPY) -O binary --only-section=.rodata --only-section=.data $< $(BUILD_DIR)/$*.dmem.bin
	$(PYTHON) bin2hex.py \
		--imem-bin $(BUILD_DIR)/$*.imem.bin \
		--dmem-bin $(BUILD_DIR)/$*.dmem.bin \
		--imem-hex $(BUILD_DIR)/$*.imem.hex \
		--dmem-hex $(BUILD_DIR)/$*.dmem.hex \
		--dmem-base 0x280

disasm: $(addprefix $(BUILD_DIR)/,$(addsuffix .elf,$(BENCHMARKS)))
	for elf in $^; do $(OBJDUMP) -d "$$elf" > "$${elf%.elf}.dump"; done

clean:
	rm -rf $(BUILD_DIR)
