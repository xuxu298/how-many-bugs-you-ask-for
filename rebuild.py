"""Download the source files from GitHub (they are not redistributed here) and check them by hash.

    python3 rebuild.py A B [B-fixed S0]      ->  build/<set>.json
Needs internet and git. Only review.py and judge.py need this; score.py does not.
"""
import hashlib, json, os, subprocess, sys, tempfile, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))

def get(url):
    for t in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'python'}), timeout=60).read()
        except Exception as e: err = e; time.sleep(2 + 3 * t)
    raise RuntimeError(f'{url}: {err}')

text = lambda b: b.decode('utf8', 'replace').replace('\r\n', '\n').replace('\r', '\n')
raw = lambda f, c: text(get(f"https://raw.githubusercontent.com/{f['repo']}/{c}/{f['path']}"))
number = lambda t: '\n'.join(f'{i + 1}: {l}' for i, l in enumerate(t.split('\n')))

def fix(f, bug, before):
    """Title and changed lines of the real fix, shown to the judge."""
    after = raw(f, bug['fix_commit'])
    with tempfile.TemporaryDirectory() as d:
        for n, t in (('a', before), ('b', after)): open(f'{d}/{n}', 'w', encoding='utf8', newline='').write(t)
        out = subprocess.run(['git', 'diff', '--no-index', '-U0', 'a', 'b'], cwd=d, capture_output=True, text=True, errors='replace').stdout
    patch = text(get(f"https://github.com/{f['repo']}/commit/{bug['fix_commit']}.patch")).split('\n')
    i = next((k for k, l in enumerate(patch) if l.startswith('Subject: ')), None); title = ''
    if i is not None:
        title = patch[i][9:]
        while patch[i + 1].startswith(' '): i += 1; title += patch[i]
        title = title.replace('[PATCH] ', '', 1)
    return title, '\n'.join(l for l in out.split('\n') if l[:1] in '-+' and l[:3] not in ('---', '+++') and l)

def build(s):
    d = json.load(open(f'{HERE}/data/{s}.json')); bug = {b['file']: b for b in d.get('bugs', [])}
    def one(f):
        t = raw(f, f['commit']); n = number(t); good = hashlib.sha256(n.encode('utf8', 'surrogatepass')).hexdigest() == f['numbered_sha256']
        r = {'name': f['name'], 'code': n}
        if f['name'] in bug: r['title'], r['diff'] = fix(f, bug[f['name']], t)
        return r, good
    with ThreadPoolExecutor(4) as e: R = list(e.map(one, d['files']))
    os.makedirs(f'{HERE}/build', exist_ok=True); json.dump([r for r, _ in R], open(f'{HERE}/build/{s}.json', 'w'))
    print(s, len(R), 'files,', sum(g for _, g in R), 'match the stored hash', [r['name'] for r, g in R if not g] or '')

if __name__ == '__main__':
    for s in sys.argv[1:] or ['A', 'B']: build(s)
