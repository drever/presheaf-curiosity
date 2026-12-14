"""Chapter two, step 2: attachments as programs over the copy index (docs/prereg-attach-programs.md).

Same decomposition as slicecoder.py (cut, classes, representative per class), with two changes:
  1. edges among non-factored nodes are coded before the copies, so the decoder knows the residual graph, and from it
     the register chains (maximal paths of DFF -> DFF data edges) and the order of nodes per type;
  2. each slot of a factored class gets a rule, coded once per class, over the copy index k:
       TABLE          the adaptive table of slicecoder.py
       CONST(v)       the same node in every copy
       CHAIN(c,a,b)   position a*k + b of register chain c, a in {+1, -1}
       SEQ(a,b)       the (a*k + b)-th node of the slot's type
     and per copy one adaptive flag says whether the rule holds; where it does not, the table codes the node.
The encoder chooses the order of the copies and, per copy, the isomorphism onto the representative (canonical
labelling with slots refined by chain number and by shared-node id, falling back level by level); the decoder needs
neither. Rule choice per slot is by an estimate of its cost (the file length itself is exact).
In lambda notation a class with rules is  map (\\k. slice (r_1 k) ... (r_s k)) [0 .. m-1]."""
import collections, math, pynauty
from coder2 import Enc, Dec, put_gamma, get_gamma
from slicecoder import put_str, get_str

LEVELS = ('full', 'chain', 'id', 'plain')

def chains_of(redges, ntype):
    """redges: (a, b, pin) among residual ids; returns {node: (chain number, position)} and chain lengths."""
    isreg = lambda v: ntype[v].startswith('DFF')
    succ = collections.defaultdict(list); pred = collections.defaultdict(list)
    for a, b, p in redges:
        if p == 'D' and isreg(a) and isreg(b): succ[a].append(b); pred[b].append(a)
    nxt = {a: s[0] for a, s in succ.items() if len(s) == 1 and len(pred[s[0]]) == 1 and s[0] != a}
    prv = {b: a for a, b in nxt.items()}
    pos, lens = {}, []
    for v in sorted(set(nxt) | set(prv)):
        if v in prv: continue
        path, x, seen = [v], v, {v}
        while x in nxt and nxt[x] not in seen: x = nxt[x]; path.append(x); seen.add(x)
        if len(path) < 2: continue
        for i, u in enumerate(path): pos[u] = (len(lens), i)
        lens.append(len(path))
    # cycles (no head) are left out
    return pos, lens

def canon_order(nodes, edges, colour):
    ix = {v: i for i, v in enumerate(nodes)}; col = [colour[v] for v in nodes]; adj = collections.defaultdict(list)
    for a, b, l in edges:
        t = len(col); col += [('t',) + tuple(l), ('h',)]; adj[ix[a]].append(t); adj[t].append(t + 1); adj[t + 1].append(ix[b])
    cl = collections.defaultdict(set)
    for i, c in enumerate(col): cl[c].add(i)
    keys = sorted(cl, key=repr)
    g = pynauty.Graph(len(col), directed=False, adjacency_dict=dict(adj), vertex_coloring=[cl[c] for c in keys])
    lab = pynauty.canon_label(g)
    return pynauty.certificate(g) + repr(keys).encode(), [nodes[i] for i in lab if i < len(nodes)]

def colours(I, typ, new, chainpos, shared, level):
    c = {}
    for v in I['order']:
        if v in I['internal']: c[v] = ('i', typ[v]); continue
        x = new[v]; extra = ()
        if level in ('full', 'chain') and x in chainpos: extra = ('ch', chainpos[x][0])
        elif level in ('full', 'id') and x in shared: extra = ('id', x)
        c[v] = ('s', typ[v]) + extra
    return c

def kt_bits(bits):
    c = [1, 1]; s = 0.0
    for b in bits: s += math.log2(sum(c) / c[b]); c[b] += 1
    return s

def encode(E, typ, info, classes, factored, want_bytes=True, use_rules=True):
    """use_rules=False: every slot gets TABLE, i.e. section 21's attachment code in this file layout (the baseline)."""
    types = sorted(set(typ.values())); tix = {t: i for i, t in enumerate(types)}
    pins = collections.defaultdict(set)
    for a, b, l in E: pins[typ[b]].add(l[2])
    pins = {t: sorted(pins[t]) for t in types}
    w = Enc(); parts = {}; diag = {'alignment': collections.Counter(), 'rules': collections.Counter()}
    def mark(name, b0): parts[name] = parts.get(name, 0) + w.bits - b0
    b0 = w.bits; put_gamma(w, len(types))
    for t in types:
        put_str(w, t); put_gamma(w, len(pins[t]))
        for p in pins[t]: put_str(w, p)
    mark('header', b0)
    fac = [c for c in sorted(classes) if c in factored]
    in_fac = {v for c in fac for k in classes[c] for v in info[k]['internal']}
    rest = sorted((v for v in typ if v not in in_fac), key=lambda v: (tix[typ[v]], v))
    new = {v: i for i, v in enumerate(rest)}; g = len(rest)
    b0 = w.bits; cnt = collections.Counter(typ[v] for v in rest)
    for t in types: put_gamma(w, cnt[t])
    start = {}; s = 0
    for t in types: start[t] = s; s += cnt[t]
    mark('numbering', b0)
    # residual edges first
    b0 = w.bits; fac_edges = {id(e) for c in fac for k in classes[c] for e in info[k]['edges']}
    rr = [e for e in E if e[0] in new and e[1] in new and id(e) not in fac_edges]; rr_ids = {id(e) for e in rr}
    ins = collections.defaultdict(list)
    for a, b, l in rr: ins[new[b]].append((l[2], new[a]))
    ntype_rest = [typ[v] for v in rest]
    for j in range(g):
        put_gamma(w, len(ins[j])); P = pins[ntype_rest[j]]
        for p, a in sorted(ins[j]):
            w.uni(a, g)
            if len(P) > 1: w.uni(P.index(p), len(P))
    mark('residual', b0)
    chainpos, chainlens = chains_of([(new[a], new[b], l[2]) for a, b, l in rr], ntype_rest)
    _chain_index.clear(); _chain_index.update({v: u for u, v in chainpos.items()})
    # alignment of copies onto the representative (copy 0 at the finest level)
    plans = []
    for c in fac:
        ks = classes[c]; att = collections.Counter(new[v] for k in ks for v in info[k]['order'] if v not in info[k]['internal'])
        shared = {x for x, n in att.items() if n >= 2}
        I0 = info[ks[0]]; base = {}
        for lv in LEVELS: base[lv] = canon_order(I0['order'], I0['edges'], colours(I0, typ, new, chainpos, shared, lv))
        rep = base['full'][1]; rpos = {v: i for i, v in enumerate(rep)}
        maps = []
        for k in ks:
            I = info[k]; done = False
            for lv in LEVELS:
                key, order = canon_order(I['order'], I['edges'], colours(I, typ, new, chainpos, shared, lv)) if k != ks[0] else base[lv]
                if key == base[lv][0]:
                    m = [None] * len(rep)
                    for v, u in zip(order, base[lv][1]): m[rpos[u]] = v
                    maps.append((k, m)); diag['alignment'][lv] += 1; done = True; break
            assert done, 'copy not isomorphic to its representative'
        slots = [j for j, v in enumerate(rep) if v not in I0['internal']]
        def okey(km):
            k, m = km; cp = [chainpos[new[m[j]]][1] for j in slots if new[m[j]] in chainpos]
            return (min(cp) if cp else 0, k)
        maps.sort(key=okey)
        plans.append((c, rep, I0, maps, slots))
    # representatives
    b0 = w.bits; put_gamma(w, len(fac))
    for c, rep, I0, maps, slots in plans:
        pos = {v: i for i, v in enumerate(rep)}; m = len(rep); put_gamma(w, m)
        for v in rep: w.uni(tix[typ[v]], len(types)); w.uni(int(v in I0['internal']), 2)
        rin = collections.defaultdict(list)
        for a, b, l in I0['edges']: rin[pos[b]].append((l[2], pos[a]))
        for j in range(m):
            put_gamma(w, len(rin[j])); P = pins[typ[rep[j]]]
            for p, a in sorted(rin[j]):
                w.uni(a, m)
                if len(P) > 1: w.uni(P.index(p), len(P))
        put_gamma(w, len(maps) - 1)
    mark('classes', b0)
    # rules and copies
    nid = g; b0r = 0; b0c = 0
    for c, rep, I0, maps, slots in plans:
        M = len(maps); rules = {}
        bstart = w.bits
        for j in slots:
            t = typ[rep[j]]; xs = [new[m[j]] for _, m in maps]; ex = math.log2(cnt[t] + 1)
            cands = [('TABLE',)]
            cands.append(('CONST', collections.Counter(xs).most_common(1)[0][0]))
            votes = collections.Counter()
            for k, x in enumerate(xs):
                if x in chainpos:
                    ch, p = chainpos[x]
                    for a in (1, -1): votes[('CHAIN', ch, a, p - a * k)] += 1
                for a in (1, -1): votes[('SEQ', a, x - start[t] - a * k)] += 1
            cands += [r for r, _ in votes.most_common(4)]
            def predict(r, k):
                if r[0] == 'CONST': return r[1]
                if r[0] == 'CHAIN':
                    p = r[2] * k + r[3]; return chain_node(r[1], p)
                if r[0] == 'SEQ':
                    i = r[1] * k + r[2]; return start[t] + i if 0 <= i < cnt[t] else None
            def est(r):
                if r[0] == 'TABLE':
                    seen = collections.Counter(); sb = 0.0
                    for x in xs:
                        tot = sum(seen.values()) + 1
                        sb += math.log2(tot / seen[x]) if seen[x] else math.log2(tot) + ex
                        seen[x] += 1
                    return sb
                hits = [int(predict(r, k) != x) for k, x in enumerate(xs)]
                par = {'CONST': ex, 'CHAIN': math.log2(max(1, len(chainlens))) + 1 + math.log2(max(chainlens or [1]) + 2 * M),
                       'SEQ': 1 + math.log2(cnt[t] + 2 * M)}[r[0]]
                return par + kt_bits(hits) + sum(hits) * (ex + 1)
            rules[j] = min(cands, key=est) if use_rules else ('TABLE',)
            diag['rules'][rules[j][0]] += 1
        # code the rules
        for j in slots:
            r = rules[j]; t = typ[rep[j]]; w.uni(('TABLE', 'CONST', 'CHAIN', 'SEQ').index(r[0]), 4)
            if r[0] == 'CONST': w.uni(r[1] - start[t], cnt[t])
            elif r[0] == 'CHAIN':
                w.uni(r[1], len(chainlens)); w.uni(int(r[2] == -1), 2); w.uni(r[3] + M - 1, chainlens[r[1]] + 2 * M)
            elif r[0] == 'SEQ':
                w.uni(int(r[1] == -1), 2); w.uni(r[2] + M - 1, cnt[t] + 2 * M)
        b0r += w.bits - bstart; bstart = w.bits
        seen = collections.defaultdict(list); counts = collections.defaultdict(collections.Counter); flags = {j: [1, 1] for j in slots}
        for k, (_, m) in enumerate(maps):
            used = set()
            for j, v in enumerate(m):
                if rep[j] in I0['internal']: new[v] = nid; nid += 1; continue
                t = typ[v]; x = new[v]; r = rules[j]
                if r[0] != 'TABLE':
                    pr = rule_predict(r, k, t, start, cnt, chainnode)
                    hit = int(pr != x); w.freq(hit, flags[j]); flags[j][hit] += 1
                    if not hit: counts[t][x] += 1; used.add(x); (x in seen[t]) or seen[t].append(x); continue
                cand = [y for y in seen[t] if y not in used]; table = [counts[t][y] for y in cand] + [1]
                if x in cand: w.freq(cand.index(x), table)
                else:
                    w.freq(len(cand), table)
                    free = [y for y in range(start[t], start[t] + cnt[t]) if y not in used and y not in counts[t]]
                    w.uni(free.index(x), len(free)); seen[t].append(x)
                counts[t][x] += 1; used.add(x)
        b0c += w.bits - bstart
    parts['rules'] = b0r; parts['copies'] = b0c
    # remaining edges (between pieces, or touching unfactored internal nodes already in the residual numbering)
    # coded as a list: count, then sink, source and pin per edge (usually empty, so no per-node overhead)
    b0 = w.bits; n = nid; inv = {i: v for v, i in new.items()}
    left = sorted((new[e[1]], new[e[0]], e[2][2]) for e in E if id(e) not in fac_edges and id(e) not in rr_ids)
    put_gamma(w, len(left) + 1)
    for j, a, p in left:
        w.uni(j, n); w.uni(a, n); P = pins[typ[inv[j]]]
        if len(P) > 1: w.uni(P.index(p), len(P))
    mark('edges', b0)
    graph = sorted((new[a], new[b], l[2]) for a, b, l in E)
    return (w.tobytes() if want_bytes else None), {'bits': w.bits, 'parts': parts, 'factored_classes': len(fac),
            'copies_n': sum(len(classes[c]) for c in fac), 'graph': graph, 'types': [typ[inv[j]] for j in range(n)],
            'alignment': dict(diag['alignment']), 'rules': dict(diag['rules'])}

# chain lookup shared by encoder and decoder (set per call)
_chain_index = {}
def chain_node(ch, p): return _chain_index.get((ch, p))
def chainnode(ch, p): return _chain_index.get((ch, p))

def rule_predict(r, k, t, start, cnt, cn):
    if r[0] == 'CONST': return r[1]
    if r[0] == 'CHAIN': return cn(r[1], r[2] * k + r[3])
    if r[0] == 'SEQ':
        i = r[1] * k + r[2]; return start[t] + i if 0 <= i < cnt[t] else None

def decode(b):
    d = Dec(b); types = [None] * get_gamma(d); pins = {}
    for i in range(len(types)):
        types[i] = get_str(d); pins[types[i]] = [get_str(d) for _ in range(get_gamma(d))]
    cnt = {t: get_gamma(d) for t in types}; ntype = [t for t in types for _ in range(cnt[t])]; g = len(ntype)
    start = {}; s = 0
    for t in types: start[t] = s; s += cnt[t]
    edges = []
    for j in range(g):
        P = pins[ntype[j]]
        for _ in range(get_gamma(d)):
            a = d.uni(g); p = P[d.uni(len(P))] if len(P) > 1 else P[0]; edges.append((a, j, p))
    chainpos, chainlens = chains_of(edges, ntype)
    _chain_index.clear(); _chain_index.update({v: u for u, v in chainpos.items()})
    reps = []
    for _ in range(get_gamma(d)):
        m = get_gamma(d); rt = []; isint = []
        for _ in range(m): rt.append(types[d.uni(len(types))]); isint.append(d.uni(2))
        re = []
        for j in range(m):
            for _ in range(get_gamma(d)):
                a = d.uni(m); P = pins[rt[j]]; p = P[d.uni(len(P))] if len(P) > 1 else P[0]; re.append((a, j, p))
        reps.append((rt, isint, re, get_gamma(d) + 1))
    nid = g
    for rt, isint, re, M in reps:
        slots = [j for j in range(len(rt)) if not isint[j]]; rules = {}
        for j in slots:
            kind = ('TABLE', 'CONST', 'CHAIN', 'SEQ')[d.uni(4)]; t = rt[j]
            if kind == 'CONST': rules[j] = ('CONST', start[t] + d.uni(cnt[t]))
            elif kind == 'CHAIN':
                ch = d.uni(len(chainlens)); a = -1 if d.uni(2) else 1; rules[j] = ('CHAIN', ch, a, d.uni(chainlens[ch] + 2 * M) - M + 1)
            elif kind == 'SEQ':
                a = -1 if d.uni(2) else 1; rules[j] = ('SEQ', a, d.uni(cnt[t] + 2 * M) - M + 1)
            else: rules[j] = ('TABLE',)
        seen = collections.defaultdict(list); counts = collections.defaultdict(collections.Counter); flags = {j: [1, 1] for j in slots}
        for k in range(M):
            used = set(); mp = {}
            for j, t in enumerate(rt):
                if isint[j]: mp[j] = nid; ntype.append(t); nid += 1; continue
                r = rules[j]
                if r[0] != 'TABLE':
                    hit = d.freq(flags[j]); flags[j][hit] += 1
                    if not hit:
                        x = rule_predict(r, k, t, start, cnt, chainnode)
                        counts[t][x] += 1; used.add(x); (x in seen[t]) or seen[t].append(x); mp[j] = x; continue
                cand = [y for y in seen[t] if y not in used]; table = [counts[t][y] for y in cand] + [1]
                q = d.freq(table)
                if q < len(cand): x = cand[q]
                else:
                    free = [y for y in range(start[t], start[t] + cnt[t]) if y not in used and y not in counts[t]]
                    x = free[d.uni(len(free))]; seen[t].append(x)
                counts[t][x] += 1; used.add(x); mp[j] = x
            edges += [(mp[a], mp[b], p) for a, b, p in re]
    n = nid
    for _ in range(get_gamma(d) - 1):
        j = d.uni(n); a = d.uni(n); P = pins[ntype[j]]; p = P[d.uni(len(P))] if len(P) > 1 else P[0]; edges.append((a, j, p))
    assert d.done()
    return sorted(edges), ntype

def verify(b, info):
    edges, ntype = decode(b)
    return edges == info['graph'] and ntype == info['types']
