#!/usr/bin/env python3
"""count_bundled.py: static bundled-instruction count per object file (plan 3.1, ablation).

The team's 02-results §5 counts "bundled instructions per kernel" for arm_biquad_cascade_df2T_f32,
arm_fir_f32, arm_cfft_radix8_f32, arm_dct4_f32 (source-file names; arm_cfft_radix8_f32.c holds
arm_radix8_butterfly_f32). We count the members of every bundle (hint N >= 2) in the object
file, using the team checker's own disassembler and bundle finder (starbug_bundle_check.py), and
count like its 'bundled_instructions' statistic: members of all safe bundles.

Usage: count_bundled.py OBJ [OBJ...]   -> "<obj>\t<bundled insns>\t<safe bundles>\t<all hints>"
"""
import os, sys
sys.path.insert(0, os.path.join(os.environ["STARBUG_WS"], "compiler/starbug-llvm/tools"))
import starbug_bundle_check as bc

od = bc.find_objdump(None)
for obj in sys.argv[1:]:
    insns = bc.disassemble(obj, od)
    bundles, _ = bc.analyse(insns, 64)
    safe = [b for b in bundles if b.safe]
    print(f"{os.path.basename(obj)}\t{sum(len(b.members) for b in safe)}\t{len(safe)}\t{len(bundles)}")
