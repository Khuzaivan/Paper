"""Exploratory main benchmark; frozen V2.1 draft; no model calls without explicit consent."""
import argparse
import os
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from pathlib import Path

import benchmark_v2_aggregated as b

VERSION = '2.1-aggregated-main.1'
TIMEOUT = 300
PROTOCOL = '535e93cd214b6c769316e55054642c54bf44c53b0efa4e01c28201a12bb03025'
AUDIT = '2f676a743e0baf515b04dad7d904753251db22a825a2715521bc79ee104bcb76'

def frozen(root):
    data, prompts, hashes, rag_hash, status = b.prepare(root)
    pp = root/'Evaluation/Main_Protocol_Aggregated_V2_Draft.md'
    ap = root/'Evaluation/Main_Schedule_Audit_V2_Private.json'
    b.require(b.filehash(pp)==PROTOCOL and b.filehash(ap)==AUDIT, 'Frozen protocol/schedule hashes differ')
    plan = b.read(ap)
    jobs = b.schedule('main')
    b.require(plan['jobs']==jobs and len(jobs)==75 and len({j['job_id'] for j in jobs})==75, 'Schedule mismatch')
    b.require(plan['input_hashes_sha256']==hashes and plan['rag_prompt_sha256']==rag_hash and plan['data_status']==status, 'Data snapshot mismatch')
    b.require(plan['prompt_hashes_sha256']=={sid:b.sha(s) for sid,s in prompts.items()}, 'Prompt mismatch')
    for name, key in [('benchmark_v2_aggregated.py','pilot_benchmark_sha256'),('evaluate_v2_aggregated.py','pilot_evaluator_sha256')]:
        b.require(b.filehash(Path(__file__).with_name(name))==plan[key], 'Pilot module hash mismatch: '+name)
    subset = plan['audit_subset_private']
    b.require(len(subset)==25 and len({x['job_id'] for x in subset})==25 and len({x['audit_id'] for x in subset})==25,'Audit subset mismatch')
    expected={j['job_id']:j for j in jobs}
    for x in subset:
        j=expected[x['job_id']]
        b.require(all(x[k]==j[k] for k in ('model','sample_id','repeat')) and x['repeat']==plan['repeat_by_sample'][x['sample_id']] and x['audit_id']=='V21-'+b.sha(x['job_id'])[:12], 'Audit identity mismatch')
    b.require(len({(x['model'],x['sample_id']) for x in subset})==25, 'Audit balance mismatch')
    second=[x for x in subset if x['second_reviewer_planned']]
    b.require(len(second)==5 and len({x['model'] for x in second})==len({x['sample_id'] for x in second})==5,'Second audit balance mismatch')
    return data,prompts,hashes,rag_hash,status,jobs,plan

def manifest_for(snapshot, cli_version):
    _,prompts,hashes,rag_hash,status,jobs,plan = snapshot
    return {
        'version':VERSION,'phase':'main','data_variant':'mean_before_rf','data_status':status,
        'script_sha256':b.filehash(Path(__file__)), 'evaluator_sha256':b.filehash(Path(__file__).with_name('evaluate_v2_aggregated_main.py')),
        'pilot_benchmark_sha256':plan['pilot_benchmark_sha256'],'pilot_evaluator_sha256':plan['pilot_evaluator_sha256'],
        'protocol_sha256':PROTOCOL,'schedule_audit_sha256':AUDIT,'hashes':hashes,'rag_prompt_sha256':rag_hash,
        'prompt_hashes':{sid:b.sha(s) for sid,s in prompts.items()},'jobs':jobs,'seed':b.SEED,'timeout_seconds':TIMEOUT,'pacing_seconds':b.PAUSE,
        'opencode_version':cli_version,'opencode_settings':{'pure':True,'agent':'default','title':'explicit','prompt_transport':'stdin','tool_policy':'reject_observed_tool_events_not_sandbox','sampling':'provider defaults','max_tokens':'provider defaults'},
        'openrouter_settings':{'max_tokens':b.MAX_TOKENS,'sampling':'provider defaults','allow_same_model_fallbacks':True,'zero_price_cap':True},
        'ack_data_and_audit':True,'ack_provisional_protocol':True,'approval_scope':'operator acceptance of exploratory draft, not supervisor approval or final data validation',
        'attempt_policy':'first_attempt_only_no_manual_retry_no_model_substitution'
    }

def load_record(path,j,prompt_hash):
    if not path.exists(): return {'job':j,'attempts':[]}
    r=b.read(path)
    b.require(r['job']==j and len(r['attempts'])==1,'Unexpected job record: '+str(path))
    e=r['attempts'][0]
    b.require(e['attempt']==1 and e['prompt_sha256']==prompt_hash,'Attempt mismatch: '+str(path))
    return r

def run_jobs(out,manifest,prompts,jobs,invoke,catalog,pause):
    out.mkdir(parents=True,exist_ok=True)
    mf=out/'manifest.json'; lock=out/'run.lock'
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: raise ValueError('run.lock exists. Verify no benchmark process is running before removing a stale lock.')
    try:
        with os.fdopen(fd,'w') as f: f.write(f'pid={os.getpid()} utc={b.now()}\n')
        if mf.exists():
            old=b.read(mf)
            b.require({k:v for k,v in old.items() if k!='operator_accepted_utc'}==manifest and bool(old.get('operator_accepted_utc')),'Manifest differs. Do not change settings or overwrite results.')
        else:
            b.require(not any(out.glob('*.json')),'Results exist without manifest; refusing to overwrite')
            b.save(mf,{**manifest,'operator_accepted_utc':b.now()})
        # Validate every prior record before issuing any new calls.
        records={}
        for j in jobs:
            prompt_hash=b.sha(prompts[j['sample_id']])
            dest=out/(j['job_id']+'.json')
            r=load_record(dest,j,prompt_hash)
            if r['attempts'] and r['attempts'][0]['status']=='running':
                r['attempts'][0].update(status='interrupted',finished_utc=b.now())
                b.save(dest,r)
            records[j['job_id']]=r
        for index,j in enumerate(jobs,1):
            r=records[j['job_id']]
            if r['attempts']: continue
            if j['provider']=='OpenRouter':
                error=catalog(j)
                if error:
                    b.save(out/'catalog_block.json',{'utc':b.now(),'job':j,'status':error})
                    print('PAUSED before generation:',error,flush=True); break
            print(f"[{index}/{len(jobs)}] {j['model']} | {j['sample_id']} | repeat {j['repeat']}",flush=True)
            dest=out/(j['job_id']+'.json'); prompt=prompts[j['sample_id']]
            e={'attempt':1,'status':'running','started_utc':b.now(),'prompt_sha256':b.sha(prompt)}
            r['attempts'].append(e); b.save(dest,r); tick=time.perf_counter()
            try:
                result=invoke(j,prompt)
                e.update(b.assess(result),latency_seconds=time.perf_counter()-tick,finished_utc=b.now())
            except BaseException:
                e.update(status='interrupted',latency_seconds=time.perf_counter()-tick,finished_utc=b.now())
                b.save(dest,r); raise
            b.save(dest,r)
            print(f"  {e['status']} | {e['latency_seconds']:.3f} s",flush=True)
            if e['status'] in b.BLOCK:
                print('PAUSED. Wait until access recovers, then resume unattempted jobs only.'); break
            pause(b.PAUSE)
        counts=Counter(r['attempts'][0]['status'] if r['attempts'] else 'not_attempted' for r in records.values())
        print('Summary:',b.dump(dict(counts))); print('Results:',out)
        return counts
    finally: lock.unlink(missing_ok=True)

def self_test(snapshot):
    _,prompts,_,_,_,jobs,_=snapshot
    manifest=manifest_for(snapshot,'mock-only')
    # Exercise quota pause, no retry, interrupted marker recovery, catalog pause and resume.
    small=[next(j for j in jobs if j['provider']=='OpenCode'), next(j for j in jobs if j['provider']=='OpenRouter')]
    called=[]
    def quota(j,p): called.append(j['job_id']); return {'status':'quota_error','raw_response':''}
    def timeout(j,p): called.append(j['job_id']); return {'status':'timeout','raw_response':''}
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)
        c=run_jobs(out,manifest,prompts,small,quota,lambda j:None,lambda n:None)
        assert c=={'quota_error':1,'not_attempted':1}
        c=run_jobs(out,manifest,prompts,small,timeout,lambda j:'rate_limit',lambda n:None)
        assert c=={'quota_error':1,'not_attempted':1} and len(called)==1
        c=run_jobs(out,manifest,prompts,small,timeout,lambda j:None,lambda n:None)
        assert c=={'quota_error':1,'timeout':1} and len(called)==2
        r=b.read(out/(small[1]['job_id']+'.json'));r['attempts'][0]['status']='running'; b.save(out/(small[1]['job_id']+'.json'),r)
        c=run_jobs(out,manifest,prompts,small,timeout,lambda j:None,lambda n:None)
        assert c=={'quota_error':1,'interrupted':1} and len(called)==2
        try: run_jobs(out,{**manifest,'timeout_seconds':1},prompts,small,timeout,lambda j:None,lambda n:None)
        except ValueError: pass
        else: raise AssertionError('Manifest mismatch was not rejected')
    print('SELF-TEST OK: frozen inputs and protocol, schedule/audit balance, pause, resume, interruption, no retries, manifest mismatch. No network calls.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase',choices=['main'],default='main')
    p.add_argument('--run',action='store_true')
    p.add_argument('--self-test',action='store_true')
    p.add_argument('--timeout',type=int,choices=[TIMEOUT],default=TIMEOUT)
    p.add_argument('--ack-data-and-audit',action='store_true')
    p.add_argument('--ack-provisional-protocol',action='store_true')
    p.add_argument('--root',type=Path,default=b.ROOT)
    a=p.parse_args();root=a.root.resolve()
    b.require(not (a.run and a.self_test),'Choose run or self-test')
    snapshot=frozen(root)
    _,prompts,_,rag_hash,status,jobs,_=snapshot
    print(f'main: {len(jobs)} jobs | RAG SHA256: {rag_hash}')
    print('Ground truth status:',status)
    print('Protocol SHA256:',PROTOCOL)
    if a.self_test: self_test(snapshot);return
    if not a.run: print('Dry run OK. No model calls.');return
    b.require(a.ack_data_and_audit and a.ack_provisional_protocol,'Run requires both acknowledgment flags; read the draft first.')
    exe=shutil.which('opencode');b.require(exe,'OpenCode not found in PATH')
    v=subprocess.run([exe,'--version'],capture_output=True,text=True,timeout=15)
    b.require(v.returncode==0 and (v.stdout.strip() or v.stderr.strip()),'Cannot verify OpenCode version')
    key=b.dotenv_values(root/'.env').get('OPENROUTER_API_KEY');b.require(key,'OPENROUTER_API_KEY missing in .env')
    manifest=manifest_for(snapshot,v.stdout.strip() or v.stderr.strip())
    run_jobs(root/'Results/main_aggregated',manifest,prompts,jobs,
             lambda j,prompt:b.run_cli(exe,j['model'],prompt,TIMEOUT) if j['provider']=='OpenCode' else b.run_router(key,j['model'],prompt,TIMEOUT),
             lambda j:b.router_catalog(key,j['model']),time.sleep)

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,subprocess.SubprocessError) as e: raise SystemExit('ERROR: '+str(e))
    except KeyboardInterrupt: raise SystemExit('\nInterrupted. Resume only unattempted jobs with the same command.')
