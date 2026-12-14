"""Tree inputs for the FunC demo (Kobayashi et al.), built from the multiplexer of sections 19-23.
Each output bit k of an N-to-1 multiplexer becomes one tree: an AND tree over NAND(select line i, data register),
where the data register of input i at bit k is the k-th stage of a shift register, written q^k(a_i), i.e. a
Church-numeral-like chain. The bits are joined into a list with cons/nil. Tree syntax as in the paper: application
by juxtaposition, parentheses for arguments, e.g.  cons (and (nand s0 a0) (nand s1 a1)) nil.
Variants:
  uniform   every bit pairs s_i with a_i at the same leaf (the clean program  map (\\k. slice (q^k)) [0..B-1])
  permuted  same pairing, but the NAND leaves are put in a different order in each bit (like the synthesised netlists)
  shuffled  the pairing itself is scrambled per bit: s_pi(i) with a_i (Kardashev's control)
Usage: python scripts/func_examples.py  -> func_inputs/*.txt"""
import random, os
def stage(i, k):
    t = 'a%d' % i
    for j in range(k): t = ('q %s' % t) if j == 0 else ('q (%s)' % t)
    return t if k == 0 else '(%s)' % t
def andtree(xs):
    while len(xs) > 1: xs = ['(and %s %s)' % (xs[j], xs[j + 1]) for j in range(0, len(xs), 2)]
    return xs[0]
def tree(N, B, variant, rng):
    bits = []
    for k in range(B):
        sel = list(range(N))
        while variant == 'shuffled' and k > 0 and sel == list(range(N)): rng.shuffle(sel)   # pairing must change
        leaves = ['(nand s%d %s)' % (sel[i], stage(i, k)) for i in range(N)]
        if variant in ('permuted', 'shuffled') and k > 0: rng.shuffle(leaves)
        bits.append(andtree(leaves))
    t = 'nil'
    for b in reversed(bits): t = '(cons %s %s)' % (b, t)
    return t[1:-1]
def size(t):   # term size as in the paper: symbols plus applications
    toks = t.replace('(', ' ( ').replace(')', ' ) ').split()
    syms = [x for x in toks if x not in '()']
    # each application node joins a head with one argument: #apps = sum over symbols of their arity
    ar = {'cons': 2, 'and': 2, 'nand': 2, 'q': 1}
    return len(syms) + sum(ar.get(x, 0) for x in syms)
if __name__ == '__main__':
    os.makedirs('func_inputs', exist_ok=True)
    for N, B in ((2, 2), (4, 4), (4, 8)):
        for v in ('uniform', 'permuted', 'shuffled'):
            t = tree(N, B, v, random.Random(1000 * N + B))
            f = 'func_inputs/mux%d_%dbit_%s.txt' % (N, B, v); open(f, 'w').write(t + '\n')
            print(f, 'size', size(t), 'chars', len(t))
