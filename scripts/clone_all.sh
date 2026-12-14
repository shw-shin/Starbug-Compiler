#!/usr/bin/env bash
# clone_all.sh: clone the external repositories pinned in repos.lock and verify their commits.
#
# Usage:
#   scripts/clone_all.sh                 # clone default repositories + verify
#   scripts/clone_all.sh --with-optional # also repositories marked optional (rvr-starbug)
#   scripts/clone_all.sh --verify-only   # verify existing clones only, no cloning (works offline)
#   scripts/clone_all.sh --dry-run       # print the commands only
#
# Behavior:
#   - Fetches the "full history" of the given branch (--single-branch, not shallow/blobless).
#   - Checks out the pinned commit as a detached HEAD and adds a local tag `lock-base` there.
#     Improvement work later starts with `git switch -c <work-branch> lock-base`.
#   - For recursive repositories, initializes submodules at the pinned commit (full history).
#   - submodule entries are only verified: the commit the parent points to must equal the lock value.
#   - Existing directories are left alone (no overwrite/reset) and only verified.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK="$ROOT/repos.lock"

WITH_OPTIONAL=0
VERIFY_ONLY=0
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --with-optional) WITH_OPTIONAL=1 ;;
    --verify-only)   VERIFY_ONLY=1 ;;
    --dry-run)       DRY_RUN=1 ;;
    -h|--help)       sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

ok()   { printf '  \033[32mOK\033[0m   %s\n' "$*"; }
warn() { printf '  \033[33mWARN\033[0m %s\n' "$*"; }
fail() { printf '  \033[31mFAIL\033[0m %s\n' "$*"; FAILED=$((FAILED + 1)); }
run()  { echo "  \$ $*"; [[ $DRY_RUN -eq 1 ]] || "$@"; }

FAILED=0
SUBMODULE_CHECKS=()   # "url commit"

# --- 1. Clone + checkout ------------------------------------------------------
clone_one() {
  local path="$1" url="$2" branch="$3" commit="$4" opt="$5"
  local dest="$ROOT/$path"
  echo "== $path  ($url @ $branch)"

  if [[ -e "$dest" ]]; then
    if [[ ! -d "$dest/.git" ]]; then
      fail "$path exists but is not a git repository. Check manually."
      return
    fi
    echo "  Already exists -> skip clone (init missing submodules only), verify"
    if [[ "$opt" == "recursive" && $VERIFY_ONLY -eq 0 ]]; then
      init_submodules "$dest"
    fi
    return
  fi

  if [[ $VERIFY_ONLY -eq 1 ]]; then
    fail "$path missing (not cloning because of --verify-only)"
    return
  fi

  run mkdir -p "$(dirname "$dest")"
  run git clone --branch "$branch" --single-branch "$url" "$dest"

  # In case the branch was force-pushed and no longer contains the pinned commit
  if [[ $DRY_RUN -eq 0 ]] && ! git -C "$dest" cat-file -e "${commit}^{commit}" 2>/dev/null; then
    warn "Pinned commit not in branch history -> fetching the commit directly"
    run git -C "$dest" fetch origin "$commit"
  fi

  run git -C "$dest" -c advice.detachedHead=false checkout --detach "$commit"
  run git -C "$dest" tag -f lock-base "$commit"

  if [[ "$opt" == "recursive" ]]; then
    init_submodules "$dest"
  fi
}

# Initialize only the paths listed in .gitmodules.
# (cvw@lm/fp has a stray committed gitlink `starbug/be` with no URL, so a bare
#  `submodule update --init` aborts with "No url found".)
init_submodules() {
  local dest="$1" paths=()
  [[ -f "$dest/.gitmodules" ]] || return 0
  mapfile -t paths < <(git -C "$dest" config -f .gitmodules --get-regexp '\.path$' | awk '{print $2}')
  [[ ${#paths[@]} -gt 0 ]] || return 0
  run git -C "$dest" submodule update --init --recursive -- "${paths[@]}"
}

# --- 2. Verify -----------------------------------------------------------------
verify_one() {
  local path="$1" url="$2" commit="$3"
  local dest="$ROOT/$path"
  [[ -d "$dest/.git" ]] || return 0   # clone failure/skip already reported above

  local head origin
  head="$(git -C "$dest" rev-parse HEAD)"
  origin="$(git -C "$dest" remote get-url origin)"

  [[ "$origin" == "$url" ]] && ok "$path origin = $url" \
                            || fail "$path origin mismatch: $origin (expected $url)"
  [[ "$head" == "$commit" ]] && ok "$path HEAD = ${commit:0:12}" \
                             || warn "$path HEAD ${head:0:12} ≠ lock ${commit:0:12} (fine if you moved to a work branch)"

  git -C "$dest" cat-file -e "${commit}^{commit}" 2>/dev/null \
    && ok "$path pinned commit present locally" \
    || fail "$path pinned commit missing locally"

  if [[ -n "$(git -C "$dest" rev-parse --is-shallow-repository | grep true || true)" ]]; then
    fail "$path is a shallow clone (not full history)"
  fi
}

verify_submodule() {
  local url="$1" commit="$2"
  local name="${url##*/}"; name="${name%.git}"
  local found=0
  # Find submodules pointing at this URL in every clone
  while IFS= read -r gm; do
    local top; top="$(dirname "$gm")"
    while IFS=' ' read -r key sub_url; do
      local norm="${sub_url%.git}"
      [[ "$norm" == "${url%.git}" ]] || continue
      local sm_name="${key#submodule.}"; sm_name="${sm_name%.url}"
      local sm_path; sm_path="$(git -C "$top" config -f .gitmodules "submodule.$sm_name.path")"
      local pinned; pinned="$(git -C "$top" ls-tree HEAD "$sm_path" | awk '{print $3}')"
      found=1
      local rel="${top#$ROOT/}/$sm_path"
      [[ "$pinned" == "$commit" ]] && ok "$name ($rel) commit pinned by parent = ${commit:0:12}" \
                                   || warn "$name ($rel) parent pins ${pinned:0:12} != lock ${commit:0:12}"
      if [[ -e "$top/$sm_path/.git" ]]; then
        local sub_head; sub_head="$(git -C "$top/$sm_path" rev-parse HEAD)"
        [[ "$sub_head" == "$pinned" ]] && ok "$name checkout = commit pinned by parent" \
                                       || fail "$name checkout ${sub_head:0:12} != parent pin ${pinned:0:12}"
      else
        fail "$name submodule not initialized ($rel)"
      fi
    done < <(git -C "$top" config -f .gitmodules --get-regexp '\.url$' || true)
  done < <(find "$ROOT/hw" "$ROOT/compiler" "$ROOT/sim" "$ROOT/docs" -maxdepth 3 -name .gitmodules 2>/dev/null)
  [[ $found -eq 1 ]] || fail "No repository has $name as a submodule"
}

# --- 3. Main -------------------------------------------------------------------
[[ -f "$LOCK" ]] || { echo "repos.lock not found: $LOCK" >&2; exit 1; }

if [[ $VERIFY_ONLY -eq 0 && $DRY_RUN -eq 0 ]]; then
  git ls-remote https://github.com/rvru/cvw HEAD >/dev/null 2>&1 \
    || { echo "Cannot reach GitHub. Check the network and rerun (or use --verify-only)." >&2; exit 1; }
fi

ENTRIES=()
while read -r path url branch commit opt; do
  [[ -z "${path:-}" || "$path" == \#* ]] && continue
  if [[ "$opt" == "submodule" ]]; then
    SUBMODULE_CHECKS+=("$url $commit"); continue
  fi
  if [[ "$opt" == "optional" && $WITH_OPTIONAL -eq 0 ]]; then
    echo "== $path  (optional, skipped; include with --with-optional)"; continue
  fi
  ENTRIES+=("$path $url $branch $commit $opt")
done < "$LOCK"

echo; echo "### Clone"
for e in "${ENTRIES[@]}"; do clone_one $e; done

[[ $DRY_RUN -eq 1 ]] && { echo; echo "(dry-run: verification skipped)"; exit 0; }

echo; echo "### Verify"
for e in "${ENTRIES[@]}"; do
  read -r path url branch commit opt <<<"$e"
  verify_one "$path" "$url" "$commit"
done
for s in "${SUBMODULE_CHECKS[@]}"; do verify_submodule $s; done

echo
if [[ $FAILED -eq 0 ]]; then
  echo "Done: 0 failures"
else
  echo "Done: ${FAILED} failure(s) (see FAIL lines above)"; exit 1
fi
