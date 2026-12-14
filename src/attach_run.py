"""Attachments as programs (docs/prereg-attach-programs.md). Usage: python attach_run.py NAME SEED
Same cut, graphs and class choice as slices_run.py (the class choice is the MDL choice of section 21's table coder, so
that only the attachment code differs). Each graph is coded in progcoder.py's file layout three ways: plain (nothing
factored), table (every slot TABLE: section 21's attachment code) and program (rules); section 21's own coder is run
as a reference (table21). Every file is decoded and checked.
Writes ../results/attach_NAME_SEED.json"""
import sys, json, random, time
import symmetry as SYM, slicecoder as SC, progcoder as PC, slices_run as SR
from rewire import rewire

def run(E, typ, pieces):
    t0 = time.time(); info, classes = SC.analyse(E, typ, pieces); F = SC.best(E, typ, info, classes); out = {}
    for mode, FF, kw in (('plain', set(), {}), ('table', F, {'use_rules': False}), ('program', F, {})):
        b, inf = PC.encode(E, typ, info, classes, FF, **kw)
        out[mode] = {'bits': inf['bits'], 'parts': inf['parts'], 'alignment': inf['alignment'], 'rules': inf['rules'], 'verified': PC.verify(b, inf)}
    b, inf = SC.encode(E, typ, info, classes, F); out['table21'] = {'bits': inf['bits'], 'parts': inf['parts'], 'verified': SC.verify(b, inf)}
    out['factored_classes'] = len(F); out['copies'] = sum(len(classes[c]) for c in F)
    for m in ('table', 'program'):
        out[m]['saving_share'] = (out['plain']['bits'] - out[m]['bits']) / out['plain']['bits']
        out[m]['attach_bits'] = out[m]['parts'].get('copies', 0) + out[m]['parts'].get('rules', 0)
    out['seconds'] = round(time.time() - t0)
    return out

if __name__ == '__main__':
    name, seed = sys.argv[1], int(sys.argv[2])
    E, typ, outc = SYM.netlist(name, pins=True)
    used = {x for a, b, _ in E for x in (a, b)}; typ = {v: t for v, t in typ.items() if v in used}
    pieces, shared = SR.cut(E, typ, outc)
    res = {'name': name, 'seed': seed, 'edges': len(E), 'pieces': len(pieces)}
    Es, res['shuffle_stats'] = SR.permute_within(E, typ, pieces, shared, random.Random(7700 + seed))
    Er = rewire(E, random.Random(8900 + seed))[0]
    for tag, G in (('intact', E), ('shuffled', Es), ('rewired', Er)):
        res[tag] = r = run(G, typ, pieces)
        ok = all(r[m]['verified'] for m in ('plain', 'table', 'program', 'table21'))
        print(f"{name:20s} s{seed} {tag:8s} plain {r['plain']['bits']:8.0f} | table {r['table']['saving_share']*100:5.1f}% attach {r['table']['attach_bits']:7.0f} "
              f"| program {r['program']['saving_share']*100:5.1f}% attach {r['program']['attach_bits']:7.0f} "
              f"align {r['program']['alignment']} rules {r['program']['rules']} | verified {ok} {r['seconds']}s", flush=True)
    json.dump(res, open(f'../results/attach_{name}_{seed}.json', 'w'), indent=1)
