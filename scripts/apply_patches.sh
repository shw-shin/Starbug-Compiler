#!/usr/bin/env bash
# apply_patches.sh: apply this project's changes (patches/) to the clones made by clone_all.sh.
#
# Usage:
#   scripts/apply_patches.sh            # create the work branches and apply the patches
#   scripts/apply_patches.sh --check    # only check that every patch applies (no change)
#
# For each repository it creates a branch from the pinned commit (tag `lock-base`, set by
# clone_all.sh) and applies the patches with `git am`:
#   hw/cvw                  branch starbug-verilator   patches/cvw/*.patch          (Verilator build fix)
#   compiler/llvm-project   branch starbug-phase4      patches/llvm-project/*.patch (options, all default off)
#   compiler/starbug-llvm   branch starbug-phase4      patches/starbug-llvm/*.patch (checker rule)
# An existing branch is left alone. With every new option off, the compiler output equals the
# pinned compiler's (report, Section III-A).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECK=0
[[ ${1:-} == --check ]] && CHECK=1

apply() {
  local repo="$ROOT/$1" branch="$2" dir="$ROOT/patches/$3"
  echo "== $1 -> $branch"
  [[ -d $repo/.git || -f $repo/.git ]] || { echo "  missing clone: run scripts/clone_all.sh first" >&2; return 1; }
  git -C "$repo" rev-parse -q --verify lock-base >/dev/null || { echo "  no lock-base tag (clone_all.sh sets it)" >&2; return 1; }
  if [[ $CHECK -eq 1 ]]; then
    local tmp; tmp="$(mktemp)"
    GIT_INDEX_FILE="$tmp" git -C "$repo" read-tree lock-base
    for p in "$dir"/*.patch; do
      GIT_INDEX_FILE="$tmp" git -C "$repo" apply --cached --check "$p" && echo "  applies: $(basename "$p")"
      GIT_INDEX_FILE="$tmp" git -C "$repo" apply --cached "$p"
    done
    rm -f "$tmp"; return 0
  fi
  if git -C "$repo" rev-parse -q --verify "refs/heads/$branch" >/dev/null; then
    echo "  branch $branch exists; left alone"; return 0
  fi
  git -C "$repo" switch -c "$branch" lock-base
  git -C "$repo" -c user.name="${GIT_AUTHOR_NAME:-starbug}" -c user.email="${GIT_AUTHOR_EMAIL:-starbug@localhost}" \
      am --keep-cr "$dir"/*.patch
}

apply hw/cvw                starbug-verilator cvw
apply compiler/llvm-project starbug-phase4    llvm-project
apply compiler/starbug-llvm starbug-phase4    starbug-llvm
[[ $CHECK -eq 1 ]] || echo "Done. Next: scripts/make_starbug_scalar.sh, then scripts/build_llvm.sh"
