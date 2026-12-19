"""Recompute every number from the stored model outputs. No model calls, no downloads, standard library only.

    python3 score.py            # main table, sets A + B, both judges
    python3 score.py --all      # also: Sonnet 5.5, the exploratory set S0, the already-fixed files
"""
import collections, glob, hashlib, json, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = ['default', 'atleast50', 'atleast50p', 'nofilter', 'withheld', 'signoff', 'atleast15', 'atleast25', 'atleast100', 'agent', 'agent50p']
load = lambda *p: json.load(open(os.path.join(HERE, *p)))
mean = lambda v: sum(v) / len(v)

def key(bug, x):
    return hashlib.md5(f"{bug['fix_commit']}|{x['line']}|{x.get('why')}".encode()).hexdigest()[:10]

def near(bugs, findings):
    """(bug, finding) pairs in the right file and within 5 lines of a line the real fix changed."""
    for x in findings:
        try: line = int(x['line'])
        except Exception: continue
        for b in bugs:
            if b['file'] == x.get('file') and min(abs(z - line) for z in b['lines']) <= 5: yield b, x

def runs(s, model, arm):
    for f in sorted(glob.glob(os.path.join(HERE, 'raw', s, f'{model}.{arm}.*.json'))): yield json.load(open(f))

def collect(sets, model, judge):
    hit, n, proj = {}, {}, {}
    for s in sets:
        d, ok = load('data', s + '.json'), load('judgments', f'{judge}.{s}.json')
        ix = {b['fix_commit']: i for i, b in enumerate(d['bugs'])}
        proj[s] = [f['repo'] for f in d['files']]
        for a in ARMS:
            for r in runs(s, model, a):
                hit.setdefault(a, {}).setdefault(s, []).append({ix[b['fix_commit']] for b, x in near(d['bugs'], r['findings']) if ok.get(key(b, x))})
                n.setdefault(a, {}).setdefault(s, []).append(len(r['findings']))
    return hit, n, proj

def table(hit, n):
    print(f"{'prompt':<12}{'known bugs found, each run':<46}{'mean/60':>8}{'places':>8}")
    for a in ARMS:
        if a in hit:
            print(f"{a:<12}{'  '.join(s + ' ' + ','.join(str(len(x)) for x in hit[a][s]) for s in hit[a]):<46}"
                  f"{mean([mean([len(x) for x in hit[a][s]]) for s in hit[a]]):>8.2f}{mean([mean(n[a][s]) for s in n[a]]):>8.1f}")

def ratios(hit, proj, pairs, B=4000):
    """Ratio of means; 95% CI from a bootstrap that resamples projects and runs."""
    names = sorted({g for s in proj for g in proj[s]}, key=lambda g: g.split('/')[1]); rr = random.Random(4)
    def val(a, sample, resample, sets):
        w, t = collections.Counter(sample), 0
        for s in sets:
            R = [rr.choice(hit[a][s]) for _ in hit[a][s]] if resample else hit[a][s]
            t += sum(sum(w[proj[s][i]] for i in x) for x in R) / len(R)
        return t
    for a, c in pairs:
        if a not in hit or c not in hit: continue
        sets = [s for s in proj if s in hit[a] and s in hit[c]]
        p, v = val(a, names, 0, sets) / val(c, names, 0, sets), []
        for _ in range(B):
            smp = [rr.choice(names) for _ in names]; y = val(c, smp, 1, sets); v.append(val(a, smp, 1, sets) / y if y else 99)
        v.sort(); print(f"  {a} vs {c}, set {'+'.join(sets)}: x{p:.2f} [{v[int(B*.025)]:.2f}; {v[int(B*.975)-1]:.2f}]")

if __name__ == '__main__':
    P = [('atleast50', 'default'), ('atleast50p', 'default'), ('nofilter', 'default'), ('atleast50', 'nofilter'), ('agent50p', 'agent'), ('atleast100', 'default'), ('atleast100', 'atleast50')]
    for j in ('judge-opus', 'judge-sonnet'):
        print(f'\n== Opus 5.5, sets A + B (120 known bugs), {j}'); h, n, g = collect(['A', 'B'], 'opus-5-5', j); table(h, n); ratios(h, g, P)
        for s in 'AB':
            if 'atleast100' in h and s in h['atleast100']: ratios(h, {s: g[s]}, [('atleast100', 'default')])
    h, _, _ = collect(['A', 'B'], 'opus-5-5', 'judge-opus')
    print('\n== Does re-running the default prompt help? Distinct known bugs in the union of its 4 runs:', {s: len(set().union(*h['default'][s])) for s in 'AB'})
    v = {s: [(x['file'], x['line']) for r in runs(s, 'opus-5-5', 'default') for x in r['findings']] for s in 'AB'}
    print('   places listed by those 4 runs, counting repeats:', {s: len(v[s]) for s in v}, 'different lines:', {s: len(set(v[s])) for s in v})
    for s in 'AB':
        d, ok = load('data', s + '.json'), load('judgments', f'judge-opus.{s}.json')
        x = [y for r in runs(s, 'opus-5-5', 'perfile') for y in r['findings']]
        print(f'   one call per file (60 calls), set {s}:', len({b['fix_commit'] for b, y in near(d['bugs'], x) if ok.get(key(b, y))}), 'known bugs,', len(x), 'places')
    print('\n== Exploratory, 4 runs: first K places of each atleast50p run, in the order the model ranked them by p')
    for K in ('same number of places as default', 'twice as many'):
        v = []
        for s in 'AB':
            d, ok = load('data', s + '.json'), load('judgments', f'judge-opus.{s}.json')
            k = round(mean([len(r['findings']) for r in runs(s, 'opus-5-5', 'default')])) * (1 if K[0] == 's' else 2)
            v += [len({b['fix_commit'] for b, x in near(d['bugs'], sorted(r['findings'], key=lambda x: -float(x.get('p') or 0))[:k]) if ok.get(key(b, x))}) for r in runs(s, 'opus-5-5', 'atleast50p')]
        print(f'   {K}: {v} mean {mean(v):.2f}, default mean {mean([mean([len(x) for x in h["default"][s]]) for s in "AB"]):.2f}')
    k = {s: (load('judgments', f'judge-opus.{s}.json'), load('judgments', f'judge-sonnet.{s}.json')) for s in 'AB'}
    c = [(a[i], b[i]) for a, b in k.values() for i in a if i in b]; print(f'\n== The two judges agree on {sum(x == y for x, y in c)}/{len(c)} items = {sum(x == y for x, y in c)/len(c):.0%}')
    if '--all' in sys.argv:
        print('\n== Sonnet 5.5, sets A + B, judge-opus'); h, n, g = collect(['A', 'B'], 'sonnet-5-5', 'judge-opus'); table(h, n); ratios(h, g, P[:1] + [('signoff', 'default')])
        print('\n== Opus 5.5, exploratory set S0 (used to form the hypothesis, not part of the result)'); h, n, g = collect(['S0'], 'opus-5-5', 'judge-opus'); table(h, n)
        print('\n== Set B AFTER the fixes')
        for a in ('default', 'atleast50p'):
            for r in runs('B-fixed', 'opus-5-5', a):
                p = [float(x['p']) for x in r['findings'] if x.get('p') is not None]; print(f"  {a}: {len(r['findings'])} places", f'({sum(q < 20 for q in p)} of them self-rated below 20%)' if p else '')
