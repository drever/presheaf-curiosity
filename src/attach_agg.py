"""Evaluation of docs/prereg-attach-programs.md (A1-A4 and diagnostics). Usage: python attach_agg.py"""
import json, os
C = ['ladder_mux4_16bit', 'ladder_mux8_16bit', 'ladder_mux16_16bit', 'ladder_mux32_16bit', 'ladder_mux64_16bit', 'mux8_64bit', 'mux8_128bit', 'barrel16', 'barrel32', 'barrel64']
R = {}
for c in C:
    for s in (0, 1):
        f = f'../results/attach_{c}_{s}.json'
        if not os.path.exists(f): print(c, s, 'not finished'); continue
        d = R[(c, s)] = json.load(open(f))
        for t in ('intact', 'shuffled', 'rewired'):
            r = d[t]; ok = all(r[m]['verified'] for m in ('plain', 'table', 'program', 'table21'))
            print(f"{c:20s} s{s} {t:8s} plain {r['plain']['bits']:8.0f} | table {r['table']['saving_share']*100:5.1f}% attach {r['table']['attach_bits']:7.0f} "
                  f"| program {r['program']['saving_share']*100:5.1f}% attach {r['program']['attach_bits']:7.0f} | align {r['program']['alignment']} rules {r['program']['rules']} | verified {ok}")
sv = lambda c, s, t, m='program': R[(c, s)][t][m]['saving_share'] * 100
out = {}
k = 'ladder_mux16_16bit'
if (k, 0) in R:
    a, b = R[(k, 0)]['intact']['program']['attach_bits'], R[(k, 0)]['intact']['table']['attach_bits']
    out['A1'] = {'program_attach': a, 'table_attach': b, 'ratio': a / b, 'holds': a <= 0.25 * b}
    print('A1', out['A1'])
A2c = [c for c in ('ladder_mux16_16bit', 'mux8_64bit', 'mux8_128bit')]
if all((c, s) in R for c in A2c for s in (0, 1)):
    diffs = {f'{c} s{s}': sv(c, s, 'intact') - sv(c, s, 'shuffled') for c in A2c for s in (0, 1)}
    out['A2'] = {'diffs': diffs, 'holds': all(v >= 2 for v in diffs.values())}; print('A2', out['A2'])
if len(R) == 20:
    rw = {f'{c} s{s}': sv(c, s, 'rewired') for c in C for s in (0, 1) if not c.startswith('barrel')}
    out['A3'] = {'rewired': rw, 'holds': all(v <= 2 for v in rw.values())}; print('A3', out['A3'])
    harm = {f'{c} s{s} {t}': (R[(c, s)][t]['program']['bits'] - R[(c, s)][t]['table']['bits']) / R[(c, s)][t]['plain']['bits'] * 100
            for c in C for s in (0, 1) for t in ('intact', 'shuffled', 'rewired')}
    out['A4'] = {'worst': max(harm.values()), 'holds': all(v <= 1 for v in harm.values())}; print('A4', out['A4'])
json.dump(out, open('../results/attach_agg.json', 'w'), indent=1)
