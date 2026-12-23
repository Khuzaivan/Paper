"""T-Nose V2 hybrid benchmark. Default dry run; pilot requires explicit data/tool consent.
No automatic retry or model substitution. Main execution intentionally locked in this pilot release.
"""
import argparse
import hashlib
import json
import math
import os
import queue
import random
import shutil
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import requests
from dotenv import dotenv_values

VERSION = '2.1-aggregated-pilot.1'
ROOT = Path(__file__).resolve().parent.parent
MODELS = [('OpenCode', 'opencode/big-pickle'),
          ('OpenCode', 'opencode/iceman-free'),
          ('OpenCode', 'opencode/mimo-v2.6-flash-free'),
          ('OpenCode', 'opencode/deepseek-v4.1-flash-free'),
          ('OpenRouter', 'nvidia/nemotron-3-ultra-550b-a55b:free')]
SAMPLES = ['PEONY', 'GM 657', 'GM 664', 'GM+TR 650', 'GM 672']
PILOT = 'PEONY'
SENSORS = {'MQ2','MQ3','MQ4','MQ5','MQ6','MQ7','MQ135','MQ138','TGS2602','TGS2620'}
OR_BASE = 'https://openrouter.ai/api/v1'
SEED = 42
PAUSE = 4  # serial pacing, not included in latency
MAX_TOKENS = 8192  # OpenRouter only; CLI uses model defaults
BLOCK = {'quota_error','rate_limit','billing_error','auth_error','access_denied','payment_required',
         'nonzero_reported_cost','free_price_not_verified','not_listed','tool_event_violation',
         'cli_not_found','cli_start_error','network_error','catalog_error','model_mismatch','interrupted'}
RETRYABLE = {'quota_error','rate_limit','timeout','network_error','provider_error','auth_error','access_denied',
             'catalog_error','interrupted','cli_start_error','cli_not_found'}


def now(): return datetime.now(timezone.utc).isoformat()
def dump(x): return json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False)
def sha(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode('utf-8')).hexdigest()
def filehash(p): return sha(p.read_bytes())
def require(c, message):
    if not c: raise ValueError(message)
def no_dup(pairs):
    d = {}
    for k,v in pairs:
        if k in d: raise ValueError('duplicate key: '+k)
        d[k] = v
    return d

def reject_constant(x): raise ValueError('non-finite JSON: '+x)
def strict(s): return json.loads(s, object_pairs_hook=no_dup, parse_constant=reject_constant)
def read(p): return strict(p.read_text(encoding='utf-8-sig'))
def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name+'.', suffix='.tmp', dir=p.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write(dump(obj)+'\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def prepare(root):
    paths = {k: root/v for k,v in {
        'input':'Aggregation_Review/input_with_shap_v2.json', 'truth':'Aggregation_Review/ground_truth_v2.json',
        'validation':'Aggregation_Review/validation_manifest_v2.json', 'rag':'RAG/rag_context_v2.json',
        'rag_manifest':'RAG/rag_validation_manifest_v2.json', 'prompt':'Aggregation_Review/prompt_with_shap_v2.txt',
        'metrics':'Evaluation/Evaluation_Metrics_Aggregated.md'}.items()}
    hashes = {k:filehash(p) for k,p in paths.items()}
    vm, rm = read(paths['validation']), read(paths['rag_manifest'])
    require(vm['aggregation']=='shap_on_mean_sensor_row', 'Expected mean-before-RF manifest')
    for name, expected_hash in vm['output_hashes_sha256'].items():
        require(Path(name).name==name and filehash(root/'Aggregation_Review'/name)==expected_hash, 'Aggregation bundle hash mismatch: '+name)
    for k in ('input','truth','prompt'):
        require(hashes[k] == vm['output_hashes_sha256'][paths[k].name], 'Dataset hash mismatch: '+k)
    require(hashes['rag'] == rm['file_sha256'], 'RAG file hash mismatch')
    rows, truth = read(paths['input']), read(paths['truth'])
    data = {r['sample_id']:r for r in rows}; gt = {r['sample_id']:r for r in truth}
    require(len(rows)==len(truth)==len(data)==len(gt)==5 and set(data)==set(gt)==set(SAMPLES), 'Unexpected sample IDs')
    require({r['actual_category'] for r in truth}=={'A','C','D','E','F'}, 'Expected one sample per category')
    for sid,r in data.items():
        require(set(r)=={'sample_id','analysis_level','number_of_readings','model','prediction','aroma_verification','sensors','shap_metadata'}, 'Unexpected input keys: '+sid)
        require(set(r['prediction'])=={'predicted_category','aggregated_probability','class_probabilities'}, 'Unexpected prediction keys')
        require(r['prediction']==gt[sid]['prediction'] and r['aroma_verification']==gt[sid]['aroma_verification'], 'Prediction mismatch: '+sid)
        require(len(r['sensors'])==10 and {s['sensor'] for s in r['sensors']}==SENSORS, 'Wrong sensors: '+sid)
        require(all(set(s)=={'sensor','mean_sensor_value','shap_value'} for s in r['sensors']), 'Extra sensor keys: '+sid)
        g={s['sensor']:s for s in gt[sid]['sensors']}
        for s in r['sensors']:
            require(all(s[k]==g[s['sensor']][k] for k in ('mean_sensor_value','shap_value')), 'Input/GT mismatch: '+sid)
        require(r['shap_metadata']['aggregation']==gt[sid]['aggregation'] and r['shap_metadata']['explained_class']==gt[sid]['explained_class'], 'SHAP metadata mismatch')
        t=gt[sid]; ranked=sorted(r['sensors'],key=lambda x:(-abs(x['shap_value']),x['sensor']))
        require(r['number_of_readings']==60 and t['number_of_readings']==60 and r['shap_metadata']['aggregation']=='shap_on_mean_sensor_row', 'Wrong aggregation: '+sid)
        require(r['shap_metadata']['explained_class']==r['prediction']['predicted_category'] and r['shap_metadata']['base_value']==t['base_value'], 'SHAP class/base mismatch: '+sid)
        require(t['additivity_valid'] is True and abs(t['base_value']+sum(x['shap_value'] for x in ranked)-r['prediction']['aggregated_probability'])<1e-8, 'SHAP additivity mismatch: '+sid)
        require(t['top_3_sensors']==[x['sensor'] for x in ranked[:3]] and t['negative_sensors']==sorted(x['sensor'] for x in ranked if x['shap_value']<0), 'SHAP list mismatch: '+sid)
        for i,x in enumerate(ranked,1):
            require(g[x['sensor']]['rank_abs_shap']==i and g[x['sensor']]['direction']==('mendukung' if x['shap_value']>0 else 'mengurangi' if x['shap_value']<0 else 'netral'), 'SHAP rank/sign mismatch: '+sid)
    require(bool(gt[PILOT]['negative_sensors']) and any(x['shap_value']>0 for x in gt[PILOT]['sensors']), 'Pilot requires mixed SHAP signs')
    chunks=read(paths['rag'])['chunks']
    require(len(chunks)==9 and len({c['id'] for c in chunks})==9, 'Unexpected RAG chunks')
    context=dump([{k:c[k] for k in ('id','document_name','chunk_index','chunk_content')} for c in chunks])
    require(sha(context)==rm['prompt_context_sha256'], 'RAG prompt hash mismatch')
    template=paths['prompt'].read_text(encoding='utf-8-sig')
    require(template.count('{{SAMPLE_JSON}}')==template.count('{{RAG_CONTEXT}}')==1, 'Prompt placeholders invalid')
    prompts={sid:template.replace('{{SAMPLE_JSON}}',dump(row)).replace('{{RAG_CONTEXT}}',context) for sid,row in data.items()}
    return data, prompts, hashes, sha(context), vm['status']


def schedule(phase):
    jobs=[]
    for provider,model in MODELS:
        for sid in ([PILOT] if phase=='pilot' else SAMPLES):
            for repeat in range(1,2 if phase=='pilot' else 4):
                slug=model.split('/')[-1].replace(':','_')
                sample=sid.replace(' ','_').replace('+','plus')
                jobs.append(dict(job_id=f'{slug}__{sample}__r{repeat}',provider=provider,model=model,sample_id=sid,repeat=repeat,scenario='with_shap'))
    random.Random(SEED).shuffle(jobs)
    return jobs


def finite(x): return type(x) in (float,int) and math.isfinite(x)
def schema_errors(obj):
    errors=[]
    keys={'sample_id','predicted_category','aggregated_probability','sensors','top_3_sensors','negative_sensors','aroma_verification_status','explanation','source_ids'}
    if not isinstance(obj,dict) or set(obj)!=keys: return ['top-level fields differ']
    for k in ('sample_id','predicted_category','aroma_verification_status'):
        if obj[k] is not None and not isinstance(obj[k],str): errors.append(k)
    p=obj['aggregated_probability']
    if p is not None and not (finite(p) and 0<=p<=1): errors.append('aggregated_probability')
    rows=obj['sensors']; names=[]
    if not isinstance(rows,list) or len(rows)!=10: errors.append('sensors length')
    else:
        for i,s in enumerate(rows):
            if not isinstance(s,dict) or set(s)!={'sensor','mean_sensor_value','shap_value','direction','rank_abs_shap'}:
                errors.append(f'sensors[{i}] fields'); continue
            if isinstance(s['sensor'],str): names.append(s['sensor'])
            else: errors.append(f'sensors[{i}] name')
            for k in ('mean_sensor_value','shap_value'):
                if s[k] is not None and not finite(s[k]): errors.append(f'sensors[{i}].{k}')
            if s['direction'] not in ('mendukung','mengurangi','netral',None): errors.append(f'sensors[{i}].direction')
            r=s['rank_abs_shap']
            if r is not None and not (type(r)==int and 1<=r<=10): errors.append(f'sensors[{i}].rank_abs_shap')
        if len(names)!=10 or set(names)!=SENSORS: errors.append('sensor names must be unique and exact')
    for k in ('top_3_sensors','negative_sensors'):
        a=obj[k]
        if a is not None and not (isinstance(a,list) and all(isinstance(v,str) and v in SENSORS for v in a) and len(set(a))==len(a) and (k!='top_3_sensors' or len(a)==3)):
            errors.append(k)
    if not isinstance(obj['explanation'],str): errors.append('explanation')
    ids=obj['source_ids']
    if not (isinstance(ids,list) and all(type(v)==int for v in ids) and len(set(ids))==len(ids)): errors.append('source_ids')
    return errors


def assess(result):
    result.update(json_valid=False,schema_valid=False,parsed_response=None,schema_errors=[])
    try:
        obj=strict(result.get('raw_response',''))
        if not isinstance(obj,dict): raise ValueError('not an object')
        # rejects 1e999 and other nonfinite values even in extra fields
        dump(obj)
        result.update(json_valid=True,parsed_response=obj,schema_errors=schema_errors(obj))
        result['schema_valid']=not result['schema_errors']
    except (ValueError,TypeError,OverflowError): pass
    if result['status']=='received':
        result['status']='success' if result['schema_valid'] else 'schema_error' if result['json_valid'] else 'parse_error'
    return result


def cli_error(line):
    s=line.lower()
    if any(x in s for x in ('free usage limit','free usage exceeded')): return 'quota_error'
    if any(x in s for x in ('your balance is empty','insufficient balance')): return 'billing_error'
    if any(x in s for x in ('rate limit','too many requests','statuscode":429')): return 'rate_limit'
    return None


def parse_cli(stdout, returncode, failure=None):
    events=[]; invalid=0; parts={}
    for line in stdout.splitlines():
        if not line.strip(): continue
        try:
            e=strict(line)
            if not isinstance(e,dict): raise ValueError('event')
            events.append(e)
        except ValueError: invalid+=1
    for e in events:
        if e.get('type')=='text':
            p=e.get('part') or {}; parts[p.get('id',str(len(parts)))]=p.get('text','')
    finishes=[e.get('part') or {} for e in events if e.get('type')=='step_finish']
    tools=[e for e in events if e.get('type') in ('tool_use','tool') or (e.get('part') or {}).get('type')=='tool']
    cost= [f.get('cost') for f in finishes if f.get('cost') is not None]
    status=failure or 'received'
    if tools: status='tool_event_violation'
    elif any(c!=0 for c in cost): status='nonzero_reported_cost'
    elif not failure and (returncode!=0 or invalid or any(e.get('type')=='error' for e in events)): status='provider_error'
    elif not failure and (not finishes or finishes[-1].get('reason')!='stop'): status='provider_error'
    return dict(status=status,raw_response='\n'.join(parts.values()),returncode=returncode,step_finishes=finishes,
                forbidden_events=tools,invalid_event_lines=invalid,session_ids=sorted({e['sessionID'] for e in events if 'sessionID' in e}),stdout=stdout)


def run_cli(exe, model, prompt, timeout):
    # --pure is not a sandbox. Temp cwd plus event inspection are limited controls.
    # Do not pass research prompt on command line; use UTF-8 stdin as in V1 benchmark.
    with tempfile.TemporaryDirectory(prefix='tnose-v2-',ignore_cleanup_errors=True) as work:
        cmd=[exe,'run','--pure','--title','T-Nose V2 Benchmark','-m',model,'--format','json','--print-logs','--log-level','INFO']
        env=os.environ.copy(); env.pop('OPENCODE_CONFIG_CONTENT',None)
        try:
            p=subprocess.Popen(cmd,cwd=work,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        except OSError: return dict(status='cli_start_error',raw_response='')
        q=queue.Queue(); buf={'stdout':[],'stderr':[]}; closed=set(); failure=None
        def reader(name,stream):
            try:
                for line in iter(stream.readline,b''): q.put((name,line))
            finally: q.put((name,None))
        def writer():
            try: p.stdin.write(prompt.encode('utf-8')); p.stdin.flush()
            except (OSError,ValueError): pass
            finally: p.stdin.close()
        def stop():
            if p.poll() is not None: return
            if os.name=='nt':
                try: subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,timeout=5)
                except (OSError,subprocess.TimeoutExpired): pass
            if p.poll() is None: p.kill()
        for n in buf: threading.Thread(target=reader,args=(n,getattr(p,n)),daemon=True).start()
        threading.Thread(target=writer,daemon=True).start()
        def collect(n,b):
            if b is None: closed.add(n)
            else: buf[n].append(b)
        deadline=time.monotonic()+timeout
        try:
            while len(closed)<2 or p.poll() is None:
                left=deadline-time.monotonic()
                if left<=0: failure='timeout'; break
                try: n,b=q.get(timeout=min(.2,left))
                except queue.Empty: continue
                collect(n,b)
                if b is None: continue
                text=b.decode('utf-8',errors='replace')
                if n=='stderr': failure=cli_error(text)
                else:
                    try:
                        e=json.loads(text)
                        if e.get('type') in ('tool_use','tool') or (e.get('part') or {}).get('type')=='tool': failure='tool_event_violation'
                        elif e.get('type')=='error': failure=cli_error(text) or 'provider_error'
                    except (ValueError,AttributeError): pass
                if failure: break
            if failure: stop()
            p.wait(timeout=5)
        except KeyboardInterrupt: stop(); raise
        except subprocess.TimeoutExpired: stop(); failure=failure or 'timeout'
        drain=time.monotonic()+1
        while len(closed)<2 and time.monotonic()<drain:
            try: collect(*q.get(timeout=.05))
            except queue.Empty: pass
        stdout,stderr=(b''.join(buf[n]).decode('utf-8',errors='replace') for n in ('stdout','stderr'))
        # stderr may include local paths, workspace IDs etc. Save only classified diagnostic, not full log.
        return parse_cli(stdout,p.returncode,failure or cli_error(stderr))


def zero_price(model):
    p=model.get('pricing') or {}
    try:
        return all(Decimal(str(p[k]))==0 for k in ('prompt','completion')) and all(Decimal(str(v))==0 for k,v in p.items() if k!='discount' and v is not None)
    except (KeyError,InvalidOperation,TypeError,ValueError): return False


def http_status(code):
    return {401:'auth_error',403:'access_denied',402:'payment_required',429:'rate_limit',404:'not_listed'}.get(code,'provider_error')


def router_catalog(key,model):
    try:
        r=requests.get(OR_BASE+'/models',headers={'Authorization':'Bearer '+key},timeout=(10,30),allow_redirects=False)
        if r.status_code!=200: return http_status(r.status_code)
        row=next((m for m in r.json()['data'] if m['id']==model),None)
        if not row: return 'not_listed'
        return None if model.endswith(':free') and zero_price(row) else 'free_price_not_verified'
    except requests.RequestException: return 'catalog_error'
    except (ValueError,TypeError,KeyError): return 'catalog_error'


def run_router(key,model,prompt,timeout):
    payload={'model':model,'messages':[{'role':'user','content':prompt}], 'max_tokens':MAX_TOKENS,'stream':False,
             'provider':{'allow_fallbacks':True,'max_price':{'prompt':0,'completion':0}}}
    result={'status':'provider_error','raw_response':''}
    try:
        r=requests.post(OR_BASE+'/chat/completions',headers={'Authorization':'Bearer '+key},json=payload,
                        timeout=(10,timeout),allow_redirects=False)
        result.update(http_status=r.status_code,retry_after=r.headers.get('Retry-After'))
        if r.status_code!=200:
            result['status']=http_status(r.status_code)
            return result
        body=r.json(); usage=body.get('usage') or {}
        result.update(returned_model=body.get('model'),routed_provider=body.get('provider'),response_id=body.get('id'),usage=usage)
        if usage.get('cost') is not None and Decimal(str(usage['cost']))!=0:
            result['status']='nonzero_reported_cost'; return result
        # OpenRouter can return model ID without :free suffix; no other model accepted.
        if body.get('model') not in (model,model.removesuffix(':free')):
            result['status']='model_mismatch'; return result
        choice=body['choices'][0]; result['finish_reason']=choice.get('finish_reason')
        content=choice['message'].get('content')
        result['raw_response']=content if isinstance(content,str) else ''
        if not body.get('error') and result['finish_reason']=='stop': result['status']='received'
        elif not body.get('error') and result['finish_reason']=='length': result['status']='output_truncated'
        return result
    except requests.Timeout: return dict(result,status='timeout')
    except requests.RequestException: return dict(result,status='network_error')
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,InvalidOperation): return result


def self_test(root):
    data,prompts,hashes,rag_hash,status=prepare(root)
    assert len(schedule('pilot'))==5 and len(schedule('main'))==75
    assert len({j['job_id'] for j in schedule('main')})==75
    r=data[PILOT]; ss=sorted(r['sensors'],key=lambda s:(-abs(s['shap_value']),s['sensor']))
    obj={'sample_id':PILOT,'predicted_category':r['prediction']['predicted_category'], 'aggregated_probability':r['prediction']['aggregated_probability'],
         'sensors':[dict(s,direction='mendukung' if s['shap_value']>0 else 'mengurangi' if s['shap_value']<0 else 'netral',rank_abs_shap=i+1) for i,s in enumerate(ss)],
         'top_3_sensors':[s['sensor'] for s in ss[:3]],'negative_sensors':sorted(s['sensor'] for s in ss if s['shap_value']<0),
         'aroma_verification_status':'not_verified','explanation':'Synthetic fixture, not a real model response.','source_ids':[]}
    assert assess({'status':'received','raw_response':dump(obj)})['status']=='success'
    assert assess({'status':'received','raw_response':'{"x":1,"x":2}'})['status']=='parse_error'
    assert assess({'status':'received','raw_response':'{"x":NaN}'})['status']=='parse_error'
    obj['sensors'][0]['rank_abs_shap']=True
    assert assess({'status':'received','raw_response':dump(obj)})['status']=='schema_error'
    assert cli_error('Free usage limit reached')=='quota_error'
    stream='\n'.join(dump(e).replace('\n','') for e in [{'type':'text','part':{'id':'1','text':'{}'}},{'type':'step_finish','part':{'reason':'stop','cost':0}}])
    assert parse_cli(stream,0)['status']=='received'
    assert parse_cli(stream+'\n{"type":"tool_use"}',0)['status']=='tool_event_violation'
    assert zero_price({'pricing':{'prompt':'0','completion':'0'}})
    assert not zero_price({'pricing':{'prompt':'0.01','completion':'0'}})
    assert not zero_price({'pricing':{}})
    print('SELF-TEST OK: local input hashes, scheduling, strict JSON/schema, CLI event parsing, quota classification, zero-price checks. No network calls.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase',choices=['pilot','main'],default='pilot')
    p.add_argument('--run',action='store_true'); p.add_argument('--self-test',action='store_true')
    p.add_argument('--timeout',type=int,default=300); p.add_argument('--retry-transient',action='store_true')
    p.add_argument('--ack-data-and-audit',action='store_true',help='Confirm permission to send data externally, and understand tool-event audit is not isolation.')
    p.add_argument('--root',type=Path,default=ROOT,help=argparse.SUPPRESS)
    a=p.parse_args(); root=a.root.resolve()
    if a.self_test: self_test(root); return
    require(10<=a.timeout<=900,'Timeout must be 10–900 seconds')
    _,prompts,hashes,rag_hash,data_status=prepare(root)
    jobs=schedule(a.phase)
    print(f'{a.phase}: {len(jobs)} jobs | RAG SHA256: {rag_hash}')
    print('Ground truth status:',data_status)
    print('Sample:',PILOT if a.phase=='pilot' else ', '.join(SAMPLES))
    print('OpenRouter max_tokens:',MAX_TOKENS)
    if not a.run:
        print('Dry run OK. No model calls.'); return
    require(a.phase=='pilot','Main run locked: confirm session boundaries, classifier and protocol before final experiment.')
    require(a.ack_data_and_audit,'Run requires --ack-data-and-audit (research data permission; audit is not sandbox isolation).')
    exe=shutil.which('opencode'); require(exe,'OpenCode not found in PATH')
    v=subprocess.run([exe,'--version'],capture_output=True,text=True,timeout=15)
    require(v.returncode==0,'Cannot verify OpenCode version')
    version=v.stdout.strip() or v.stderr.strip()
    key=dotenv_values(root/'.env').get('OPENROUTER_API_KEY'); require(key,'OPENROUTER_API_KEY missing in .env')
    out=root/'Results'/'pilot_aggregated'; out.mkdir(parents=True,exist_ok=True)
    manifest={'version':VERSION,'script_sha256':filehash(Path(__file__)),'phase':a.phase,'hashes':hashes,'rag_prompt_sha256':rag_hash,
              'data_status':data_status,'seed':SEED,'timeout_seconds':a.timeout,'pacing_seconds':PAUSE,'opencode_version':version,
              'opencode_settings':{'pure':True,'agent':'default','title':'explicit','prompt_transport':'stdin','tool_policy':'reject_observed_tool_events_not_sandbox','sampling':'provider defaults','max_tokens':'provider defaults'},
              'openrouter_settings':{'max_tokens':MAX_TOKENS,'sampling':'provider defaults','allow_same_model_fallbacks':True,'zero_price_cap':True},
              'ack_data_and_audit':True,'data_variant':'mean_before_rf','jobs':jobs,'prompt_hashes':{sid:sha(s) for sid,s in prompts.items()}}
    mf=out/'manifest.json'; lock=out/'run.lock'
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: raise ValueError('run.lock exists. Verify no benchmark process is running before removing stale lock.')
    try:
        with os.fdopen(fd,'w') as f: f.write(f'pid={os.getpid()} utc={now()}\n')
        if mf.exists(): require(read(mf)==manifest,'Manifest differs. Do not overwrite existing results; archive old pilot first.')
        else: save(mf,manifest)
        for index,j in enumerate(jobs,1):
            dest=out/(j['job_id']+'.json'); record=read(dest) if dest.exists() else {'job':j,'attempts':[]}
            require(record['job']==j,'Job manifest mismatch')
            attempts=record['attempts']
            if attempts:
                prev=attempts[-1]
                if prev['status']=='running': prev['status']='interrupted'; save(dest,record)
                if not (a.retry_transient and prev['status'] in RETRYABLE):
                    print(f"[{index}/{len(jobs)}] skip {j['job_id']} | {prev['status']}"); continue
            # No catalog check counted as generation request; failure stops without marking a job attempted.
            if j['provider']=='OpenRouter':
                error=router_catalog(key,j['model'])
                if error:
                    save(out/'catalog_block.json',{'utc':now(),'job':j,'status':error})
                    print('PAUSED before model call:',error); break
            print(f"[{index}/{len(jobs)}] {j['model']} | {j['sample_id']} | repeat {j['repeat']}",flush=True)
            prompt=prompts[j['sample_id']]; entry={'attempt':len(attempts)+1,'status':'running','started_utc':now(),'prompt_sha256':sha(prompt)}
            attempts.append(entry); save(dest,record); tick=time.perf_counter()
            try:
                result=run_cli(exe,j['model'],prompt,a.timeout) if j['provider']=='OpenCode' else run_router(key,j['model'],prompt,a.timeout)
            except KeyboardInterrupt:
                entry.update(status='interrupted',latency_seconds=time.perf_counter()-tick,finished_utc=now()); save(dest,record); raise
            entry.update(assess(result),latency_seconds=time.perf_counter()-tick,finished_utc=now()); save(dest,record)
            print(f"  {entry['status']} | {entry['latency_seconds']:.3f} s",flush=True)
            if entry['status'] in BLOCK:
                print('PAUSED. No further model calls in this run.'); break
            time.sleep(PAUSE)
        statuses={}
        for j in jobs:
            dest=out/(j['job_id']+'.json'); st=read(dest)['attempts'][-1]['status'] if dest.exists() else 'not_attempted'
            statuses[st]=statuses.get(st,0)+1
        print('Summary:',dump(statuses)); print('Results:',out)
    finally:
        lock.unlink(missing_ok=True)

if __name__=='__main__':
    try: main()
    except (ValueError,OSError,KeyError,subprocess.SubprocessError) as e: raise SystemExit('ERROR: '+str(e))
    except KeyboardInterrupt: raise SystemExit('\nInterrupted. Saved completed attempts; use --retry-transient only when ready.')
