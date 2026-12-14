# env.sh: environment for working on Starbug in this workspace.
# Use with:  source scripts/env.sh
#
# Replaces cvw's setup.sh + site-setup.sh, which in this fork hardcode
# RISCV=/opt/riscv or /rs23/shared/riscv and QUESTA_HOME=/rs23/... (Rice servers).
# cvw files are not modified.
#
# Overridable before sourcing:
#   RISCV          toolchain prefix          (default: ~/riscv)
#   QUESTA_HOME    Questa install, if any    (default: unset -> Questa not on PATH)
#   STARBUG_LLVM   Starbug LLVM build dir    (default: <workspace>/build/llvm)

_sb_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

export STARBUG_WS="$_sb_root"
export WALLY="$_sb_root/hw/cvw"
export RISCV="${RISCV:-$HOME/riscv}"
export STARBUG_LLVM="${STARBUG_LLVM:-$_sb_root/build/llvm}"

_sb_prepend() { case ":$PATH:" in *":$1:"*) ;; *) PATH="$1:$PATH" ;; esac; }
_sb_prepend "$RISCV/bin"
_sb_prepend "$WALLY/bin"                       # wsim, regression-wally, ...
[[ -n "${QUESTA_HOME:-}" ]] && _sb_prepend "$QUESTA_HOME/bin"
export PATH
export PKG_CONFIG_PATH="$RISCV/lib64/pkgconfig:$RISCV/lib/pkgconfig:$RISCV/share/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export LD_LIBRARY_PATH="$RISCV/lib:$RISCV/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

# Verilator / Spike locations cvw scripts look for
export VERILATOR_ROOT="${VERILATOR_ROOT:-$RISCV/share/verilator}"
[[ -d "$VERILATOR_ROOT" ]] || unset VERILATOR_ROOT

# cvw sim/verilator/Makefile has NONPROF?=--stats. Verilator treats lint warnings
# (PINMISSING, WIDTH* in the Starbug RTL) as fatal; keep them as warnings.
# Do not use OPT= for this: it also reaches the generated C++ make and g++ rejects it.
# See experiments/2026-11-25-env-validation/.
export NONPROF="${NONPROF:---stats -Wno-fatal}"

# Starbug benchmark makefiles default to /rs23/... ; point them at our LLVM build.
export STARBUG_LLVM_BUILD="$STARBUG_LLVM"

# Python venv created by scripts/install_toolchain.sh
if [[ -e "$RISCV/riscv-python/bin/activate" ]]; then
  # shellcheck disable=SC1091
  source "$RISCV/riscv-python/bin/activate"
else
  echo "env.sh: no venv at $RISCV/riscv-python (run scripts/install_toolchain.sh)" >&2
fi

ulimit -c 300000 2>/dev/null || true

echo "Starbug env: WALLY=$WALLY"
echo "             RISCV=$RISCV"
echo "             STARBUG_LLVM=$STARBUG_LLVM"
echo "             QUESTA_HOME=${QUESTA_HOME:-<unset>}"
for _t in riscv64-unknown-elf-gcc elf2hex spike verilator clang vsim; do
  if [[ $_t == clang ]]; then _p="$STARBUG_LLVM/bin/clang"; [[ -x $_p ]] || _p=""
  else _p="$(command -v "$_t" 2>/dev/null || true)"; fi
  printf '             %-24s %s\n' "$_t" "${_p:-<not found>}"
done
unset _sb_root _t _p
unset -f _sb_prepend
