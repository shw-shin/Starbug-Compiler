#!/usr/bin/env bash
# build_llvm.sh: configure and build the Starbug LLVM fork (plan 2.1).
#
# Source:  compiler/llvm-project (leomarek/llvm-project codex/starbug-vliw, pinned in repos.lock)
# Output:  build/llvm (= $STARBUG_LLVM in scripts/env.sh); logs in build/logs/
#
# Configuration follows starbug-llvm docs/paper/07-reproduction.md §2:
#   Ninja, Release, no assertions, statistics disabled (LLVM defaults for Release).
# Choices the team document does not specify, made here:
#   LLVM_ENABLE_PROJECTS=clang      clang is the driver the benchmarks call
#   LLVM_TARGETS_TO_BUILD=RISCV     only target used; codegen for RISC-V is unaffected
#   LLVM_USE_LINKER=mold            faster, lower-memory links than ld.bfd
#   LLVM_PARALLEL_LINK_JOBS=2       links are the memory peak
#   LLVM_CCACHE_BUILD=ON            later rebuilds (phase 4) reuse unchanged objects
# Targets: clang llc llvm-size (used by the benchmark makefiles) + llvm-objdump llvm-mc.
#
# Usage: scripts/build_llvm.sh [-j N]     (default -j 8; the team needed -j3 at 31 GB RAM)
set -euo pipefail
WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$WS/compiler/llvm-project/llvm"
OUT="${STARBUG_LLVM:-$WS/build/llvm}"
LOGS="$WS/build/logs"
JOBS=8
[[ ${1:-} == -j ]] && JOBS=$2
mkdir -p "$OUT" "$LOGS"

echo "source: $(git -C "$WS/compiler/llvm-project" describe --always --tags) $(git -C "$WS/compiler/llvm-project" log -1 --format='%h %s')"
echo "output: $OUT   jobs: $JOBS"

if [[ ! -f $OUT/build.ninja ]]; then
  cmake -G Ninja -S "$SRC" -B "$OUT" \
    -DCMAKE_BUILD_TYPE=Release \
    -DLLVM_ENABLE_ASSERTIONS=OFF \
    -DLLVM_ENABLE_PROJECTS=clang \
    -DLLVM_TARGETS_TO_BUILD=RISCV \
    -DLLVM_USE_LINKER=mold \
    -DLLVM_PARALLEL_LINK_JOBS=2 \
    -DLLVM_CCACHE_BUILD=ON \
    2>&1 | tee "$LOGS/llvm-configure.log"
fi

start=$(date +%s)
ninja -C "$OUT" -j "$JOBS" clang llc llvm-size llvm-objdump llvm-mc 2>&1 | tee "$LOGS/llvm-build.log"
echo "build time: $(( $(date +%s) - start )) s" | tee -a "$LOGS/llvm-build.log"
"$OUT/bin/clang" --version | head -2
"$OUT/bin/llc" --version | grep -i -E "llvm version|riscv"
