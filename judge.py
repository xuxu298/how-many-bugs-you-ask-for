"""Blind judge: does a finding describe the SAME defect as the real fix? The judge never sees which prompt produced it.

    python3 judge.py <set> [opus-5-5|sonnet-5-5]      ->  judgments/judge-<opus|sonnet>.<set>.json   (only new items are judged)
"""
import glob, json, os, random, sys
from review import ask, HERE
from score import key, near
P = '''You will judge whether a code reviewer's comment identifies the SAME defect that a later real fix repaired.
Each item has: the commit title and diff of the real fix, the code around it before the fix, and one reviewer comment (line and text). Answer true only if the comment points at the defect the fix repairs (same cause or same wrong behaviour; wording may differ). Answer false if it describes another problem, is too vague to tell, or only happens to be near the line.
Reply with ONLY a JSON array of {k} objects, one per item, in order: {{"id": "<item id>", "same": true or false}}.

{code}'''
s = sys.argv[1]; model = sys.argv[2] if len(sys.argv) > 2 else 'opus-5-5'
bugs = json.load(open(f'{HERE}/data/{s}.json'))['bugs']; src = {f['name']: f for f in json.load(open(f'{HERE}/build/{s}.json'))}
out = f"{HERE}/judgments/judge-{model.split('-')[0]}.{s}.json"; done = json.load(open(out)) if os.path.exists(out) else {}
item = {key(b, x): (b, x) for f in glob.glob(f'{HERE}/raw/{s}/*.json') for b, x in near(bugs, json.load(open(f))['findings'])}
todo = [k for k in sorted(item) if k not in done]; random.Random(3).shuffle(todo)
for i in range(0, len(todo), 12):
    t = []
    for k in todo[i:i + 12]:
        b, x = item[k]; f = src[b['file']]; L = f['code'].split('\n'); n = b['lines'] + [int(x['line'])]
        t.append(f"=== {k} ===\nFIX TITLE: {f['title']}\nFIX DIFF:\n{f['diff'][:2500]}\nCODE BEFORE FIX:\n" + '\n'.join(L[max(0, min(n) - 12):min(len(L), min(n) + 80, max(n) + 12)])
                 + f"\nREVIEWER COMMENT at line {x['line']}: {x.get('why')}")
    _, a = ask(model, P.format(k=len(t), code='\n\n'.join(t)))
    done.update({y['id']: bool(y['same']) for y in a if y.get('id') in item}); json.dump(done, open(out, 'w'), indent=0, sort_keys=True)
print(s, 'items', len(item), 'judged', sum(k in done for k in item), 'same defect', sum(done.get(k, False) for k in item))
