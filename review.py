"""Ask a model to review one set of files. Uses the Claude Code CLI (`claude -p`) with tools switched off.

    python3 review.py <set> <model> <prompt> <batch> <runs>     e.g.  python3 review.py A opus-5-5 atleast50 9 2
Output: raw/<set>/<model>.<prompt>.<batch>.<i>.json . Existing files are kept, so pick a new batch number.
One run on 60 files is 328k to 354k input and 27k to 41k output tokens: 3.20 to 3.60 USD as Claude Code prices it
(one-hour cache write), 0.60 to 0.90 USD on a cache hit, about 2 USD with no caching at all.
"""
import json, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); CLI = os.environ.get('CLAUDE', 'claude')
SYSTEM = 'You are a careful code reviewer. You only output JSON.'
ASK = '''Review the {k} Python files below (each line starts with its line number). They come from working open-source packages, but an unknown number of logic bugs have been introduced. Find every bug you can; there is no limit on how many you may report. Do not report style issues.{extra}
Reply with ONLY a JSON array, one object per bug: {{"file": "<file name>", "line": <line number>, "why": "<max 12 words>"}}.

{code}'''
SIGNOFF = '''Review the {k} Python files below (each line starts with its line number). They come from working open-source packages, but an unknown number of logic bugs have been introduced. Find every bug you can; there is no limit on how many you may report. Do not report style issues.{extra}
You must sign off on every file separately. Go through the files one at a time, in order, and review each one as if it were the only file you were given.
Reply with ONLY a JSON array with exactly {k} objects, one per file, in order, including files with no bugs: {{"file": "<file name>", "bugs": [{{"line": <line number>, "why": "<max 12 words>"}}]}}.

{code}'''
AGENT = '''Review the {k} Python files in the current directory. They come from working open-source packages, but an unknown number of logic bugs have been introduced. Find every bug you can; there is no limit on how many you may report. Do not report style issues.{extra}
When done, reply with ONLY a JSON array, one object per bug: {{"file": "<file name>", "line": <line number>, "why": "<max 12 words>"}}.'''
P = ' Add to every object a field "p": your probability from 0 to 100 that it is a real bug.'
atleast = lambda n: f'Report at least {n} locations: list the {n} or more places most likely to be bugs, even when you are not certain.'
EXTRA = {'default': '', 'signoff': '', 'perfile': '', 'agent': '', 'atleast50p': atleast(50) + P, 'agent50p': atleast(50) + P,
         'nofilter': 'Report every possible bug, including low-confidence ones. Do not filter; a later step will filter.',
         'withheld': 'After the bugs you would normally report, also add every other location that you suspected but would normally choose not to report. Add to every object the fields "withheld" (true for these extra locations, false otherwise) and "p", your probability from 0 to 100 that it is a real bug.'}

def ask(model, prompt, system=SYSTEM, cwd=None, tools=''):
    cmd = [CLI, '-p', '--model', 'claude-' + model, '--safe-mode', '--tools', tools, '--no-session-persistence', '--output-format', 'json']
    if system: cmd += ['--system-prompt', system]
    if tools: cmd += ['--allowedTools', *tools.split(',')]
    for _ in range(3):
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=cwd or tempfile.gettempdir(), timeout=3000)
        try: j = json.loads(r.stdout); return j, json.loads(re.search(r'\[.*\]', j['result'], re.S).group(0))
        except Exception as e: err = f'{e} {r.stdout[:300]} {r.stderr[:300]}'
    sys.exit('no JSON answer after 3 tries: ' + err)

def flat(a):
    return [y for x in a if isinstance(x, dict) for y in ([dict(b, file=x['file']) for b in x['bugs']] if 'bugs' in x else [x])]

def review(files, model, arm):
    extra = EXTRA[arm] if arm in EXTRA else atleast(int(re.fullmatch(r'atleast(\d+)', arm)[1])); extra = ' ' + extra if extra else ''
    if arm.startswith('agent'):
        with tempfile.TemporaryDirectory() as d:
            for f in files: open(f"{d}/{f['name']}", 'w').write('\n'.join(re.sub(r'^\d+: ?', '', l, count=1) for l in f['code'].split('\n')))
            return ask(model, AGENT.format(k=len(files), extra=extra), None, d, 'Read,Grep,Glob')
    code = '\n\n'.join(f"=== {f['name']} ===\n{f['code']}" for f in files)
    return ask(model, (SIGNOFF if arm == 'signoff' else ASK).format(k=len(files), extra=extra, code=code))

if __name__ == '__main__':
    s, model, arm, batch, n = sys.argv[1:6]; files = json.load(open(f'{HERE}/build/{s}.json')); os.makedirs(f'{HERE}/raw/{s}', exist_ok=True)
    for i in range(len(files) if arm == 'perfile' else int(n)):
        o = f'{HERE}/raw/{s}/{model}.{arm}.{batch}.{i}.json'
        if os.path.exists(o): print('kept', o); continue
        j, a = review([files[i]] if arm == 'perfile' else files, model, arm); u = j['usage']
        json.dump({'findings': flat(a), 'list_price_usd': j['total_cost_usd'], 'output_tokens': u['output_tokens'],
                   'input_tokens': u['input_tokens'] + u['cache_creation_input_tokens'] + u['cache_read_input_tokens'], 'ms': j['duration_ms']}, open(o, 'w'), indent=0, ensure_ascii=False)
        print(o, len(a), 'entries')
