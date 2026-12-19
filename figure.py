"""python3 figure.py -> figure.png  (needs matplotlib)"""
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from score import collect, mean
plt.rcParams['font.family'] = 'DejaVu Sans'
INK, SOFT, GRID, BASE = '#191919', '#666666', '#e7e7e7', '#c2c2c2'; COL = {'A': '#257de0', 'B': '#f47230'}; OFF = {'A': -.1, 'B': .1}
hit, n, _ = collect(['A', 'B'], 'opus-5-5', 'judge-opus')
X = [('default', '"find every bug,\nno limit"'), ('atleast15', '"at least 15"\n'), ('atleast25', '"at least 25"\n'), ('atleast50', '"at least 50"\n'), ('atleast100', '"at least 100"\n')]
fig, ax = plt.subplots(figsize=(10, 6.2), dpi=160); fig.patch.set_facecolor('#fff')
for s in 'AB':
    p = [(i, mean([len(h) for h in hit[a][s]])) for i, (a, _) in enumerate(X) if s in hit.get(a, {})]
    for (i, y), (j, z) in zip(p, p[1:]):  # dashed where the set was not run at the prompts in between
        ax.plot([i + OFF[s], j + OFF[s]], [y, z], color=COL[s], lw=2, zorder=3, ls='-' if j == i + 1 else (0, (4, 3)))
    for i, (a, _) in enumerate(X):
        seen = {}
        for h in hit.get(a, {}).get(s, []):
            k = seen[len(h)] = seen.get(len(h), 0) + 1
            ax.plot(i + OFF[s] + (k - 1) * .07 * (-1 if s == 'A' else 1), len(h), 'o', ms=8.5, color=COL[s], mec='#fff', mew=1.6, zorder=4)
    i, y = p[-1]; ax.annotate(f'Set {s}', (i + OFF[s], y), xytext=(18, 0), textcoords='offset points', va='center', color=INK, fontsize=11, fontweight='bold')
lab = []
for a, t in X:
    ss = list(hit[a]); lab.append(f"{t}\n\n{mean([mean(n[a][s]) for s in ss]):.0f} places\n{'sets A and B' if len(ss) == 2 else 'set ' + ss[0] + ' only'}")
ax.set_xticks(range(len(X)), lab, color=SOFT, fontsize=10); ax.set_xlim(-.45, 4.6); ax.set_ylim(0, 18); ax.set_yticks(range(0, 19, 3)); ax.tick_params(length=0, colors=SOFT)
ax.grid(axis='y', color=GRID, lw=.8); ax.set_axisbelow(True)
for k in ('top', 'right', 'left'): ax.spines[k].set_visible(False)
ax.spines['bottom'].set_color(BASE); ax.set_ylabel('known bugs found, out of 60', color=SOFT, fontsize=10.5)
fig.text(.065, .955, 'The number you ask for moves how many known bugs come back', fontsize=15.5, fontweight='bold', color=INK, va='top')
fig.text(.065, .905, 'Claude Opus 5.5, one call over 60 Python files. Each dot is one run, lines join the averages (dashed: not run in between).\nMore known bugs, but also more places to read: see the count under each prompt.', fontsize=10.5, color=SOFT, va='top', linespacing=1.4)
fig.text(.065, .02, 'Known bug = one later fixed in that file, matched by a blind model judge. Other real bugs may be among the places and are not counted.', fontsize=8.8, color=SOFT)
fig.subplots_adjust(left=.065, right=.985, top=.82, bottom=.215); fig.savefig('figure.png')
