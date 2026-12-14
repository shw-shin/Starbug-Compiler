# Build like hw/cvw/examples/C/forwarding_probe, from this experiment folder (copied from 3.4).
# Needs: source scripts/env.sh (WALLY, RISCV on PATH).
TARGET ?= loop_bench

RISCV_PREFIX ?= riscv64-unknown-elf
CC = $(RISCV_PREFIX)-gcc
OBJDUMP = $(RISCV_PREFIX)-objdump
SIZE = $(RISCV_PREFIX)-size

COMMON_DIR = $(WALLY)/examples/C/common
ARCH = rv32gc
ABI = ilp32

CFLAGS = -O1 -gdwarf-2 -march=$(ARCH) -mabi=$(ABI) -mcmodel=medany -Wall \
	-nostdlib -static -fno-tree-loop-distribute-patterns
LDFLAGS = -T$(COMMON_DIR)/test.ld -I$(COMMON_DIR)

SRCS = $(TARGET)_main.c $(TARGET).S $(COMMON_DIR)/crt.S $(COMMON_DIR)/syscalls.c
ELF = $(TARGET).elf

.PHONY: all dump clean

all: $(ELF)

$(ELF): $(SRCS) Makefile
	$(CC) $(CFLAGS) $(LDFLAGS) $(SRCS) -lgcc -o $@
	$(SIZE) $@

dump: $(ELF)
	$(OBJDUMP) -d $(ELF) > $(ELF).dis

clean:
	rm -f $(ELF) $(ELF).dis
