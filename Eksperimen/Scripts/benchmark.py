"""T-Nose SHAP benchmark, v0.2.1 (Windows cleanup fix). Run from Eksperimen/Scripts.
Default: dry run. --check tests the default CLI; --run executes pilot/main.
"""
from contextlib import contextmanager
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import threading
import queue
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / 'Eksperimen'
MODELS = ['opencode/big-pickle', 'opencode/nemotron-3.5-lightning-free',
          'opencode/hy4-flash-free', 'opencode/flint-40b-free', 'opencode/seaglass-alpha-free']
SCENARIOS = ['without_shap', 'with_shap']
PILOT = ['GM 646', 'GM 651', 'GM 654']
CONFIG = {'version': '0.2', 'agent': 'default', 'custom_permission': False, 'workspace': 'temporary', 'tool_policy': 'reject_observed_tool_events', 'prompt_transport': 'stdin'}

def dump(x):
    return json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False)

def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def read(p):
    return p.read_text(encoding='utf-8-sig')

def prepare():
    data, templates = {}, {}
    for s in SCENARIOS:
        rows = json.loads(read(ROOT / 'Dataset' / f'input_{s}.json'))
        data[s] = {r['sample_id']: r for r in rows}
        assert len(rows) == len(data[s]) == 27
        templates[s] = read(EXP / 'Prompts' / f'prompt_{s}.txt')
        assert templates[s].count('{{SAMPLE_JSON}}') == templates[s].count('{{RAG_CONTEXT}}') == 1
    assert templates[SCENARIOS[0]] == templates[SCENARIOS[1]], 'Prompt templates differ'
    assert data[SCENARIOS[0]].keys() == data[SCENARIOS[1]].keys()
    for sid, row in data['with_shap'].items():
        stripped = json.loads(dump(row)); stripped.pop('shap_metadata')
        for sensor in stripped['sensors']:
            sensor.pop('shap_value'); sensor.pop('direction')
        assert stripped == data['without_shap'][sid], f'Unequal paired inputs: {sid}'
        assert not {'actual_category','is_correct'} & row['prediction'].keys()
    rag = json.loads(read(EXP / 'RAG' / 'rag_context.json'))
    assert len({c['id'] for c in rag['chunks']}) == len(rag['chunks'])
    # Expose source IDs and contents, not retrieval ranking or administrative metadata.
    context = dump([{k:c[k] for k in ('id','document_name','chunk_index','chunk_content')} for c in rag['chunks']])
    return data, templates, context

def parse_events(stdout):
    events, invalid = [], []
    for line in stdout.splitlines():
        if not line.strip(): continue
        try: events.append(json.loads(line))
        except ValueError: invalid.append(line)
    parts = {}
    for e in events:
        if e.get('type') == 'text':
            p = e.get('part', {}); parts[p.get('id', str(len(parts)))] = p.get('text','')
    text = '\n'.join(parts.values())
    finishes = [e['part'] for e in events if e.get('type') == 'step_finish']
    forbidden = [e for e in events if e.get('type') in ('tool_use','tool','error') or e.get('part',{}).get('type') == 'tool']
    try:
        parsed = json.loads(text, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        if not isinstance(parsed, dict): parsed = None
    except ValueError: parsed = None
    return text, parsed, finishes, forbidden, invalid, events

def execute(model, prompt, timeout, work):
    exe = shutil.which('opencode')
    if not exe: raise RuntimeError('OpenCode not found in PATH')
    env = os.environ.copy()
    env.pop('OPENCODE_CONFIG_CONTENT', None)
    # Default agent and no permission override, matching successful smoke tests.
    cmd = [exe,'run','--dir',str(work),'--model',model,'--format','json','--title','T-Nose Benchmark','--print-logs','--log-level','INFO']
    started = datetime.now(timezone.utc).isoformat(); tick = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=Path.home(), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    messages = queue.Queue(); buffers = {'stdout': [], 'stderr': []}
    def reader(name, stream):
        try:
            for line in iter(stream.readline, b''):
                messages.put((name, line))
        finally: messages.put((name, None))
    def writer():
        try:
            p.stdin.write(prompt.encode('utf-8')); p.stdin.flush()
        except (BrokenPipeError, OSError): pass
        finally: p.stdin.close()
    for name in buffers:
        threading.Thread(target=reader, args=(name,getattr(p,name)), daemon=True).start()
    threading.Thread(target=writer, daemon=True).start()
    failure = None; closed = set()
    def stop():
        if p.poll() is not None: return
        if os.name == 'nt':
            try: subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'], capture_output=True, timeout=10)
            except (OSError, subprocess.TimeoutExpired): pass
        if p.poll() is None: p.kill()
    def collect(name, line):
        if line is None: closed.add(name)
        else: buffers[name].append(line)
    try:
        while len(closed) < 2 or p.poll() is None:
            remaining = timeout - (time.perf_counter()-tick)
            if remaining <= 0: failure = 'timeout'; break
            try: name,line = messages.get(timeout=min(.2,remaining))
            except queue.Empty: continue
            collect(name,line)
            if line is None: continue
            msg = line.decode('utf-8',errors='replace')
            if name == 'stderr' and 'Free usage limit reached' in msg:
                failure = 'quota_error'; break
            if name == 'stderr' and 'Insufficient balance' in msg and 'small=false' in msg:
                failure = 'billing_error'; break
            if name == 'stdout':
                try: event = json.loads(msg)
                except ValueError: continue
                if event.get('type') in ('tool_use','tool') or event.get('part',{}).get('type') == 'tool':
                    failure = 'tool_activity'; break
        if failure: stop()
        p.wait(timeout=10)
    except KeyboardInterrupt:
        stop(); raise
    except subprocess.TimeoutExpired:
        stop(); failure = failure or 'timeout'
    deadline=time.monotonic()+2
    while len(closed)<2 and time.monotonic()<deadline:
        try: collect(*messages.get(timeout=.1))
        except queue.Empty: pass
    while not messages.empty(): collect(*messages.get_nowait())
    latency = time.perf_counter()-tick
    stdout, stderr = (b''.join(buffers[n]).decode('utf-8',errors='replace') for n in ('stdout','stderr'))
    text, parsed, finishes, forbidden, invalid, events = parse_events(stdout)
    status = failure or 'ok'
    if not failure:
        if p.returncode != 0 or forbidden or invalid or not finishes or finishes[-1].get('reason') != 'stop': status = 'execution_error'
        elif parsed is None: status = 'invalid_json'
    return dict(model=model, started_utc=started, latency_seconds=latency, returncode=p.returncode,
                status=status, raw_response=text, parsed_response=parsed, step_finishes=finishes,
                session_ids=sorted({e['sessionID'] for e in events if 'sessionID' in e}),
                stdout=stdout, stderr=stderr, forbidden_events=forbidden, prompt_sha256=sha(prompt))

def save(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp'); tmp.write_text(dump(obj), encoding='utf-8'); tmp.replace(path)

@contextmanager
def temporary_workspace(prefix):
    work = tempfile.mkdtemp(prefix=prefix)
    try:
        yield work
    finally:
        # Windows may retain a directory handle after the CLI exits.
        # Cleanup failure must not discard an already saved experiment result.
        for attempt in range(3):
            try:
                shutil.rmtree(work)
                break
            except FileNotFoundError:
                break
            except OSError as exc:
                if attempt == 2:
                    print(f'WARNING: temporary workspace retained: {work} ({exc})', flush=True)
                else:
                    time.sleep(0.5)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--phase',choices=['pilot','main'],default='pilot')
    mode = ap.add_mutually_exclusive_group(); mode.add_argument('--check',action='store_true'); mode.add_argument('--run',action='store_true')
    ap.add_argument('--ack-audit-only',action='store_true',help='Acknowledge that tool-event auditing is not a security sandbox'); ap.add_argument('--timeout',type=int,default=120); ap.add_argument('--retry-failed',action='store_true'); a=ap.parse_args()
    data, templates, context = prepare()
    ids = PILOT if a.phase=='pilot' else sorted(data['with_shap'])
    jobs = [(m,s,i,r) for m in MODELS for s in SCENARIOS for i in ids for r in range(1, 2 if a.phase=='pilot' else 4)]
    random.Random(42).shuffle(jobs)
    print(f'{a.phase}: {len(jobs)} jobs | RAG SHA256: {sha(context)}',flush=True)
    if not (a.run or a.check): print('Dry run OK. No model calls.'); return
    log = EXP/'Logs'/'preflight.json'
    if a.check:
        results=[]
        with temporary_workspace('tnose-check-') as work:
            for m in MODELS:
                print('Checking',m,flush=True)
                res=execute(m,'Return only a JSON object with status equal to OK.',a.timeout,work)
                res['passed']=res['status']=='ok' and res['parsed_response']=={'status':'OK'}
                results.append(res); save(log,{'config':CONFIG,'results':results})
                print(res['status'],res['raw_response'][:100],flush=True)
                if not res['passed']: print('Preflight failed. See Logs/preflight.json'); return
        print('Preflight passed. Tool-event audit is not sandbox isolation.'); return
    if not a.ack_audit_only: raise SystemExit('Run blocked: tool-event audit is not isolation. Review risks before using --ack-audit-only.')
    if not log.exists(): raise SystemExit('Run --check first.')
    pre=json.loads(read(log))
    if pre['config']!=CONFIG or [r['model'] for r in pre['results'] if r['passed']]!=MODELS: raise SystemExit('Preflight not passed.')
    outdir=EXP/'Results'/a.phase
    manifest={'phase':a.phase,'models':MODELS,'seed':42,'config':CONFIG,'context_sha256':sha(context), 'templates_sha256':{s:sha(t) for s,t in templates.items()},'data_sha256':{s:sha(dump(d)) for s,d in data.items()},'timeout':a.timeout,'jobs':jobs}
    mf=outdir/'manifest.json'
    if mf.exists() and json.loads(read(mf))!=json.loads(dump(manifest)): raise SystemExit('Manifest changed; use a separate results directory before rerunning.')
    save(mf,manifest)
    for n,(m,s,i,r) in enumerate(jobs,1):
        key=f'{m.split("/")[1]}__{s}__{i.replace(" ","_")}__r{r}'
        p=outdir/f'{key}.json'
        if p.exists():
            old=json.loads(read(p))
            if old['status']=='ok' or not a.retry_failed: continue
            archive=outdir/'attempts'/f'{key}__{time.time_ns()}.json'; save(archive,old)
        prompt=templates[s].replace('{{SAMPLE_JSON}}',dump(data[s][i])).replace('{{RAG_CONTEXT}}',context)
        print(f'[{n}/{len(jobs)}] {key}',flush=True)
        with temporary_workspace('tnose-run-') as work:
            result=execute(m,prompt,a.timeout,work)
            result.update(sample_id=i,scenario=s,repeat=r,phase=a.phase)
            save(p,result)
        print(result['status'],round(result['latency_seconds'],2),'s',flush=True)
        if result['status'] in ('timeout','execution_error','quota_error','billing_error','tool_activity'):
            print('Execution problem; stopping to avoid wasting quota. Inspect result.'); break
    print('Results:',outdir)

if __name__=='__main__': main()
