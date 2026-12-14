#!/usr/bin/env bash
# check_env.sh: check that this server can run the cross-check. Changes nothing.
# Usage: bash check_env.sh
# Prints what it finds; send the whole output back if anything says MISSING.

echo "== host / shell"
echo "host: $(hostname)   user: $(whoami)   bash: ${BASH_VERSION}"
echo "pwd:  $(pwd)"

echo
echo "== Questa"
echo "  Only vsim must be on PATH. vlog/vopt/vlib/vdel are used as commands inside"
echo "  vsim (compile.do), where Questa finds them in its own install directory."
for t in vsim vlog vopt vlib vdel; do
  p=$(command -v "$t" 2>/dev/null)
  printf '  %-5s %s\n' "$t" "${p:-not on PATH}"
done
if command -v vsim >/dev/null 2>&1; then
  vsim -version 2>&1 | head -2 | sed 's/^/  /'
  v=$(command -v vsim)
  real=$(readlink -f "$v")
  [[ $real != "$v" ]] && echo "  vsim resolves to: $real"
  if file "$real" 2>/dev/null | grep -qi 'script\|text'; then
    echo "  vsim is a wrapper script; lines that mention a Questa directory:"
    grep -n -i -E 'questa|modeltech|mentor|siemens|MODEL_TECH|exec' "$real" | head -8 | sed 's/^/    /'
  fi
  # look for vopt next to the real executable(s)
  for d in "$(dirname "$real")" $(grep -o -E '/[^ "]*(questa|modeltech)[^ "]*' "$real" 2>/dev/null | sort -u); do
    for b in "$d/vopt" "$d/bin/vopt" "$d/linux_x86_64/vopt"; do
      [[ -x $b ]] && echo "  found vopt: $b"
    done
  done
else
  echo "  vsim MISSING. Candidates on this machine:"
  for d in /clear/apps/elec8 /rs23/shared/questa/questasim /opt/questa* /opt/mentor*; do
    for b in "$d/bin/vsim" "$d/linux_x86_64/vsim"; do
      [[ -x "$b" ]] && echo "    $b"
    done
  done
  echo "  -> add the directory that holds vsim to PATH, e.g.:"
  echo "     export PATH=/clear/apps/elec8/bin:\$PATH"
fi

echo
echo "== license variables (Questa needs one of these, or a site default)"
for v in SALT_LICENSE_SERVER MGLS_LICENSE_FILE LM_LICENSE_FILE; do
  printf '  %-20s %s\n' "$v" "${!v:-<unset>}"
done

echo
echo "== other tools used by run_questa.sh"
for t in make tar sha256sum awk; do
  p=$(command -v "$t" 2>/dev/null)
  printf '  %-9s %s\n' "$t" "${p:-MISSING}"
done

echo
echo "== disk space here"
df -h . 2>/dev/null | tail -1 | sed 's/^/  /'
