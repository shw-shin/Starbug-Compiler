#!/usr/bin/env python3
"""compare_static.py (plan 3.5): compare the team's bench/results.json (static bundle stats
of the 13 integer kernels, from run_bench.py --skip-sim) with ours, field by field.
Usage: compare_static.py TEAM_RESULTS_JSON OUR_JSON
"""
import json, sys
t, o = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
F = ['total_instructions', 'hint_instructions', 'payload_instructions', 'bundled_instructions',
     'scalar_instructions', 'bundle_size_histogram', 'lane_utilisation', 'lane_class_mix',
     'bundle_coverage_pct', 'static_ilp', 'unsafe_bundles', 'bundles_with_warnings']
eq = 0
for k in sorted(t):
    a, b = t[k]['starbug'].get('bundles', {}), o[k]['starbug'].get('bundles', {})
    same = all(a.get(f) == b.get(f) for f in F)
    eq += same
    print(f"{k:12s} team hints/total/bundled {a.get('hint_instructions')}/{a.get('total_instructions')}/"
          f"{a.get('bundled_instructions')}  ours {b.get('hint_instructions')}/{b.get('total_instructions')}/"
          f"{b.get('bundled_instructions')}  {'all fields equal' if same else 'differ'}")
print(f"all {len(F)} statistics equal: {eq}/{len(t)}")
