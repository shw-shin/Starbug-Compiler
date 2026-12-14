#!/usr/bin/env python3
"""extract_loop.py (plan 3.3): copy a loop out of an ELF byte for byte, as assembler.

Prints a fragment that places the bytes of [START, END] (END = address of the last
instruction, the back-edge branch) at the same offset within a 64-byte I-cache line as in
the ELF, so hints, bundles and line straddles are exactly those of the original. Every
instruction is emitted as raw .hword data with its disassembly as a comment; the relative
back-edge branch stays valid because the bytes stay contiguous. Labels: <NAME>_loop (first
byte) and <NAME>_exit (just after END).
Usage: extract_loop.py ELF START END NAME
"""
import os, subprocess, sys
elf, start, end, name = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16), sys.argv[4]
od = os.environ.get("OBJDUMP", "riscv64-unknown-elf-objdump")
out = subprocess.run([od, "-d", "-z", f"--start-address={start:#x}", f"--stop-address={end + 4:#x}", elf],
                     capture_output=True, text=True, check=True).stdout
lines = []
for ln in out.splitlines():
    p = ln.split("\t")
    if len(p) < 3 or not p[0].strip().endswith(":"):
        continue
    addr = int(p[0].strip()[:-1], 16)
    if addr > end:
        break
    raw = p[1].strip()
    halves = [raw] if len(raw) == 4 else [raw[4:], raw[:4]]   # objdump prints the 32-bit word big-endian
    lines.append((addr, halves, "\t".join(p[2:]).strip()))
assert lines and lines[0][0] == start and lines[-1][0] == end, "range does not match instruction boundaries"
off = start % 64
print(f"    /* {name}: {os.path.basename(elf)} {start:#x}..{end:#x}, line offset {off} */")
print("    .balign 64")
if off:
    print(f"    .fill {off}, 1, 0")
print(f"{name}_loop:")
for addr, halves, text in lines:
    print(f"    .hword {', '.join('0x' + h for h in halves):16s} /* {addr:08x}: {text} */")
print(f"{name}_exit:")
