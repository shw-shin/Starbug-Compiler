#!/usr/bin/env bash
# install_toolchain.sh: install only the tools Starbug needs, using cvw's own
# per-tool installer scripts (so versions and build steps match cvw exactly).
#
# Usage:
#   scripts/install_toolchain.sh                 # install everything below into ~/riscv
#   scripts/install_toolchain.sh --only spike    # install one step (python|gnu|elf2hex|spike|verilator)
#   scripts/install_toolchain.sh --clean         # remove source/build dirs after each tool
#   RISCV=/path scripts/install_toolchain.sh     # different install prefix
#
# Installed (versions pinned inside hw/cvw/bin/installation/*-install.sh):
#   python     uv venv at $RISCV/riscv-python (Python 3.11, pip-installed hw/cvw/bin/requirements.txt)
#   gnu        riscv-gnu-toolchain (GCC 14.2.0, multilib)        -> riscv64-unknown-elf-*
#   elf2hex    SiFive elf2hex                                     -> ELF to Verilog hex
#   spike      riscv-isa-sim                                      -> reference ISA simulator
#   verilator  Verilator v5.036                                   -> RTL simulator
#
# Skipped on purpose (not needed for Starbug): QEMU, Sail, Skywater lib, Buildroot,
# site-setup.sh download (scripts/env.sh replaces it).
#
# Prerequisites: apt packages listed in README.md (Reproduce, step 1), and uv on PATH.
# Each tool records $RISCV/versions/<tool>.version, so rerunning skips finished tools.
# Logs: $RISCV/logs/<tool>.log (written by cvw's helper functions).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export WALLY="$ROOT/hw/cvw"
export RISCV="${RISCV:-$HOME/riscv}"
INST="$WALLY/bin/installation"

ONLY=""
CLEAN_ARG=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --only)  ONLY="$2"; shift ;;
    --clean) CLEAN_ARG=(--clean) ;;
    -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

[[ -d "$INST" ]] || { echo "cvw not found at $WALLY (run scripts/clone_all.sh first)" >&2; exit 1; }
command -v uv >/dev/null || { echo "uv not found on PATH" >&2; exit 1; }

want() { [[ -z "$ONLY" || "$ONLY" == "$1" ]]; }

# cvw environment check: detects distro, sets RISCV/PATH/PKG_CONFIG_PATH/NUM_THREADS,
# loads helper functions (git_checkout, check_tool_version, logger, section_header).
# It parses positional args, so pass only the prefix (+ --clean).
set +u
# shellcheck disable=SC1091
source "$WALLY/bin/wally-environment-check.sh" "$RISCV" "${CLEAN_ARG[@]}"
set -u

# --- python (uv instead of cvw's python-setup.sh) -----------------------------
if want python; then
  section_header "Setting up Python environment with uv"
  STATUS="python_virtual_environment"
  # Commits that cvw's python-setup.sh pins for the git requirements.
  export RISCOF_VERSION=be84132874963e001c14d846a140a3edd9c9d48f
  export RISCV_CONFIG_VERSION=54171f205be802f9f8e0b1cf4156a6cc826fb467
  export RISCV_ISAC_VERSION=450de2eabfe4fcdfdf54135b5ab2dbb1d94805f8
  REQ="$RISCV/logs/requirements.resolved.txt"
  envsubst < "$WALLY/bin/requirements.txt" > "$REQ"
  # Same path cvw expects, so cvw's site-setup.sh / activate-tools.sh pick it up.
  # uv only provides Python 3.11 and the venv (--seed adds pip). Packages go through
  # the venv's pip, because uv rejects python-constraint 1.4.0 (needed by riscv-isac):
  # its sdist filename is not PEP 625 compliant.
  [[ -x "$RISCV/riscv-python/bin/pip" ]] \
    || uv venv --python 3.11 --seed --clear --prompt cvw "$RISCV/riscv-python"
  "$RISCV/riscv-python/bin/pip" install --require-virtualenv -r "$REQ"
  echo -e "${SUCCESS_COLOR}Python environment ready.${ENDC}"
fi

# Activate venv (and nothing else on Ubuntu 22.04) the way cvw does.
set +u
# shellcheck disable=SC1091
source "$INST/activate-tools.sh"
set -u

# --- tools, via cvw's own installers --------------------------------------------
# The GitHub mirrors bminor/binutils-gdb and bminor/newlib that riscv-gnu-toolchain
# uses for its submodules are no longer reachable (checked 2026-11-25). Redirect them
# to the official sourceware repos for this script only (global git config untouched).
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=url.https://sourceware.org/git/binutils-gdb.git.insteadOf
export GIT_CONFIG_VALUE_0=https://github.com/bminor/binutils-gdb.git
export GIT_CONFIG_KEY_1=url.https://sourceware.org/git/newlib-cygwin.git.insteadOf
export GIT_CONFIG_VALUE_1=https://github.com/bminor/newlib.git
set +u
want gnu       && source "$INST/riscv-gnu-toolchain-install.sh"
want elf2hex   && source "$INST/elf2hex-install.sh"      # needs riscv64-unknown-elf-gcc
want spike     && source "$INST/spike-install.sh"
want verilator && source "$INST/verilator-install.sh"
set -u

echo -e "${SUCCESS_COLOR}${BOLD}Starbug toolchain install finished. Next: source scripts/env.sh${ENDC}"
