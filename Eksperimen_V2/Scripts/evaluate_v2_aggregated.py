"""Offline T-Nose V2.1 mean-before-RF evaluator. Pilot results are diagnostic; no API calls.
Requires benchmark_v2_aggregated.py in the same Scripts folder.
"""
import argparse, csv, json, math, re, statistics, hashlib
from collections import defaultdict, Counter
from itertools import combinations
from pathlib import Path
from benchmark_v2_aggregated import prepare, read, sha, schedule, assess, require, ROOT, VERSION, MAX_TOKENS, filehash

FIELDS={'RA':'rank_abs_shap','SA':'direction','VA':'mean_sensor_value','SVA':'shap_value'}
TOL={'mean_sensor_value':1e-9,'shap_value':1e-10,'aggregated_probability':1e-10}
FIXED=['FA','RA','SA','VA','SVA','top3','negative_set','coverage','Q']
def pct(a,b): return 100*a/b if b else None
def avg(xs):
    xs=[x for x in xs if x is not None]
    return statistics.mean(xs) if xs else None

def equal(k,a,b,tol=None):
    if a is None or b is None: return False
    return abs(a-b)<=(TOL[k] if tol is None else tol) if k in TOL else a==b

def score(job, entry, g, ids):
    status=entry.get('status','not_attempted')
    checked=assess({'status':status,'raw_response':entry.get('raw_response','')})
    valid=status=='success' and checked['schema_valid'] and not entry.get('forbidden_events')
    if status=='success' and not valid: status='evaluator_rejected'
    o=checked['parsed_response'] if valid else None
    r={**job,'status':status,'valid':bool(valid),'json_valid':checked['json_valid'],'latency_seconds':entry.get('latency_seconds'), 'S':0,'C':0,'U':0,'citation_mismatch':None,'citation_order_ok':None,'word_count':None,'sensor_order':None,'negative_correct':0,'negative_total':len(g['negative_sensors']),'narrative_NC':None,'narrative_HR':None,'structured_HR':None}
    r.update({k:0.0 for k in FIXED});r['negative_recall']=pct(0,r['negative_total']);r['VA_relaxed']=r['SVA_relaxed']=r['FA_relaxed']=0.0
    for k in ['FA',*FIELDS]:
        r[k+'_correct']=r[k+'_answered']=0;r[k+'_conditional']=None;r[k+'_coverage']=0.0
    if not o:return r,None
    def claim(x,ok):
        if x is not None:r['S' if ok else 'C']+=1
    facts={'sample_id':g['sample_id'],'predicted_category':g['prediction']['predicted_category'],'aggregated_probability':g['prediction']['aggregated_probability'],'aroma_verification_status':g['aroma_verification']['status']}
    n=sum(o[k] is not None for k in facts); c=sum(equal(k,o[k],v) for k,v in facts.items())
    r.update(FA=pct(c,4),FA_correct=c,FA_answered=n,FA_conditional=pct(c,n),FA_coverage=pct(n,4))
    r['FA_relaxed']=pct(sum(equal(k,o[k],v,0.00005 if k=='aggregated_probability' else None) for k,v in facts.items()),4)
    for k,v in facts.items():claim(o[k],equal(k,o[k],v))
    slots=n; sr={s['sensor']:s for s in o['sensors']}; gr={s['sensor']:s for s in g['sensors']}
    for metric,k in FIELDS.items():
        n=sum(sr[s][k] is not None for s in gr); c=sum(equal(k,sr[s][k],gr[s][k]) for s in gr)
        r.update({metric:pct(c,10),metric+'_correct':c,metric+'_answered':n,metric+'_conditional':pct(c,n),metric+'_coverage':pct(n,10)})
        slots+=n
        for s in gr:claim(sr[s][k],equal(k,sr[s][k],gr[s][k]))
    for metric,k,t in [('VA','mean_sensor_value',0.005),('SVA','shap_value',0.00005)]:r[metric+'_relaxed']=pct(sum(equal(k,sr[s][k],gr[s][k],t) for s in gr),10)
    top,neg=o['top_3_sensors'],o['negative_sensors']; gt,gn=g['top_3_sensors'],g['negative_sensors']
    r['top3']=pct(sum(a==b for a,b in zip(top or [],gt)),3)
    r['negative_set']=100.0 if neg==gn else 0.0
    claim(top,top==gt);claim(neg,neg is not None and set(neg)==set(gn));slots+=int(top is not None)+int(neg is not None)
    r['negative_correct']=sum(sr[s]['direction']=='mengurangi' for s in gn);r['negative_recall']=pct(r['negative_correct'],len(gn))
    r['sensor_order']=100.0 if list(sr)==[x['sensor'] for x in sorted(g['sensors'],key=lambda x:x['rank_abs_shap'])] else 0.0
    r['coverage']=pct(slots,46);r['Q']=avg([r[k] for k in ['FA','RA','SA','VA','SVA']]+[avg([r['top3'],r['negative_set']])])
    cited={int(x) for x in re.findall(r'\[ID\s+(\d+)\]',o['explanation'])}; listed=set(o['source_ids'])
    for i in listed:r['U' if i not in ids else 'S' if i in cited else 'C']+=1
    r['citation_mismatch']=len(cited^listed);r['citation_order_ok']=o['source_ids']==sorted(listed);r['word_count']=len(o['explanation'].split())
    r['structured_HR']=pct(r['C']+r['U'],r['S']+r['C']+r['U'])
    return r,o

def p95(xs):
    if not xs:return None
    xs=sorted(xs);i=(len(xs)-1)*.95;lo=int(i);return xs[lo]+(xs[min(lo+1,len(xs)-1)]-xs[lo])*(i-lo)

def consistency(rows,outputs):
    groups=defaultdict(list)
    for r in rows:groups[r['sample_id']].append(r)
    counts={k:[0,0,0] for k in ['predicted_category','rank_abs_shap','direction','shap_value']}
    for rs in groups.values():
        for a,b in combinations(rs,2):
            x,y=outputs.get(a['job_id']),outputs.get(b['job_id'])
            for k,v in counts.items():
                v[2]+=1 if k=='predicted_category' else 10
                if x is None or y is None:continue
                pairs=[(x[k],y[k])] if k=='predicted_category' else [(s[k],{t['sensor']:t for t in y['sensors']}[s['sensor']][k]) for s in x['sensors']]
                for u,w in pairs:
                    v[1]+=int(u is not None and w is not None);v[0]+=int(equal(k,u,w))
    out={}
    for k,(c,a,n) in counts.items():out.update({f'CS_{k}':pct(c,n),f'CS_{k}_conditional':pct(c,a),f'CS_{k}_coverage':pct(a,n)})
    out['CS']=avg([out['CS_'+k] for k in counts]);out['CS_conditional']=avg([out['CS_'+k+'_conditional'] for k in counts]);return out

def summarize(rows,outputs,phase):
    groups=defaultdict(list)
    for r in rows:groups[r['model']].append(r)
    result=[]
    for model,rs in groups.items():
        valid=[r for r in rs if r['valid']];lat=[r['latency_seconds'] for r in valid if r['latency_seconds'] is not None];failed=[r['latency_seconds'] for r in rs if not r['valid'] and r['latency_seconds'] is not None]
        s,c,u=(sum(r[k] for r in rs) for k in 'SCU'); denom=len(rs)
        d={'model':model,'provider':rs[0]['provider'],'scheduled':denom,'valid':len(valid),'success_rate':pct(len(valid),denom),'json_validity':pct(sum(r['json_valid'] for r in rs),denom),'S':s,'C':c,'U':u,'structured_HR':pct(c+u,s+c+u),'narrative_HR':None,'narrative_NC':None,'median_latency':statistics.median(lat) if lat else None,'mean_latency':avg(lat),'p95_latency':p95(lat),'latency_n':len(lat),'failed_latency_mean':avg(failed),'negative_recall':pct(sum(r['negative_correct'] for r in rs),sum(r['negative_total'] for r in rs))}
        for k in FIXED+['VA_relaxed','SVA_relaxed','FA_relaxed']:d[k]=avg([r[k] for r in rs])
        for k in ['FA',*FIELDS]:
            n=sum(r[k+'_answered'] for r in rs);cc=sum(r[k+'_correct'] for r in rs);d[k+'_conditional']=pct(cc,n);d[k+'_answered']=n;d[k+'_coverage']=avg([r[k+'_coverage'] for r in rs])
        per=defaultdict(list)
        for r in rs:per[r['sample_id']].append(r)
        d['structured_HR_macro_sample']=avg([pct(sum(x['C']+x['U'] for x in v),sum(x['S']+x['C']+x['U'] for x in v)) for v in per.values()]);d['samples_with_valid']=sum(any(x['valid'] for x in v) for v in per.values());d['samples_with_defined_HR']=sum(any(x['S']+x['C']+x['U'] for x in v) for v in per.values())
        d.update(consistency(rs,outputs));d['automatic_eligibility']=None if phase=='pilot' else len(valid)>=12 and d['samples_with_valid']==5 and d['coverage']>=80
        result.append(d)
    return sorted(result,key=lambda d:(d['structured_HR'] is None,d['structured_HR'] if d['structured_HR'] is not None else math.inf,-d['Q'],-d['success_rate'],-(d['CS'] or 0),d['median_latency'] if d['median_latency'] is not None else math.inf))

def csvout(path,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=['pilot','main'],default='pilot');p.add_argument('--root',type=Path,default=ROOT);p.add_argument('--self-test',action='store_true');a=p.parse_args();root=a.root
    require(a.phase=='pilot', 'Main evaluation locked in this pilot release; finalize protocol first')
    _,prompts,hashes,rag_hash,data_status=prepare(root);truth={r['sample_id']:r for r in read(root/'Aggregation_Review/ground_truth_v2.json')};ids={x['id'] for x in read(root/'RAG/rag_context_v2.json')['chunks']}
    if a.self_test:
        g=truth['PEONY'];o={k:g[k] for k in ['sample_id','sensors','top_3_sensors','negative_sensors']};o.update(g['prediction']);o.pop('class_probabilities');o.update(aroma_verification_status='not_verified',explanation='[ID 1394]',source_ids=[1394]);j={'job_id':'test','model':'test','sample_id':'PEONY'}
        def test(o):return score(j,{'status':'success','raw_response':json.dumps(o)},g,ids)[0]
        r=test(o);assert r['Q']==100 and r['S']==47 and r['structured_HR']==0
        o['sensors'][0]['shap_value']=None;r=test(o);assert r['SVA']==90 and r['SVA_conditional']==100 and r['coverage']<100 and r['structured_HR']==0
        o['source_ids']=[99999];r=test(o);assert r['U']==1
        r,_=score(j,{'status':'timeout'},g,ids);assert r['Q']==0 and r.get('structured_HR') is None
        print('Self-test OK (correct, null, unsupported source, timeout). No model calls.');return
    jobs=schedule(a.phase);expected={j['job_id']:j for j in jobs};records=defaultdict(list);attempt_rows=[]
    dirs=[root/'Results'/('pilot_aggregated' if a.phase=='pilot' else 'main_aggregated')]
    for folder in dirs:
        require(not (folder/'run.lock').exists(),f'Active run lock: {folder}')
        m=read(folder/'manifest.json');require(m['phase']==a.phase and m['hashes']==hashes and m['rag_prompt_sha256']==rag_hash and m['data_status']==data_status,f'Manifest mismatch: {folder}')
        require(m['prompt_hashes']=={s:sha(v) for s,v in prompts.items()},'Prompt hash mismatch')
        expected_here=jobs
        require(m['data_variant']=='mean_before_rf' and m['version']==VERSION and m['script_sha256']==filehash(Path(__file__).with_name('benchmark_v2_aggregated.py')), 'Benchmark version/hash mismatch')
        require({j['job_id']:j for j in m['jobs']}=={j['job_id']:j for j in expected_here},f'Schedule mismatch: {folder}')
        require(m['openrouter_settings']['max_tokens']==MAX_TOKENS,'Unexpected token configuration')
        for j in m['jobs']:
            path=folder/(j['job_id']+'.json')
            if not path.exists():continue
            rec=read(path);require(rec['job']==j,'Job mismatch: '+str(path))
            for idx,e in enumerate(rec['attempts'],1):
                require(e['attempt']==idx and e['prompt_sha256']==m['prompt_hashes'][j['sample_id']],'Attempt mismatch: '+str(path))
                records[j['job_id']].append((folder.name,e));attempt_rows.append({**j,'run_folder':folder.name,'attempt':idx,'status':e['status'],'latency_seconds':e.get('latency_seconds'),'max_tokens':m['openrouter_settings']['max_tokens'] if j['provider']=='OpenRouter' else 'provider defaults','finish_reason':e.get('finish_reason'),'routed_provider':e.get('routed_provider'),'started_utc':e.get('started_utc')})
    rows=[];first_rows=[];outputs={};first_outputs={};audit=[];audit_key=[]
    for j in jobs:
        rec=records[j['job_id']];folder,e=rec[-1] if rec else ('',{})
        r,o=score(j,e,truth[j['sample_id']],ids);r['run_folder']=folder;r['attempt_count']=len(rec);rows.append(r)
        f,fe=rec[0] if rec else ('',{});fr,fo=score(j,fe,truth[j['sample_id']],ids);first_rows.append(fr)
        if fo:first_outputs[j['job_id']]=fo
        if o:
            outputs[j['job_id']]=o;aid='V21-'+hashlib.sha256(j['job_id'].encode()).hexdigest()[:12];audit.append({'audit_id':aid,'sample_id':j['sample_id'],'explanation':o['explanation'],'source_ids':json.dumps(o['source_ids']),'claim':'','label':'','evidence':'','reviewer':''});audit_key.append({'audit_id':aid,**j})
    out=root/'Evaluation'/('pilot_aggregated_v2' if a.phase=='pilot' else 'main_aggregated_v2');out.mkdir(parents=True,exist_ok=True)
    summary=summarize(rows,outputs,a.phase);first_summary=summarize(first_rows,first_outputs,a.phase)
    for name,data in [('responses',rows),('summary',summary),('first_attempt_summary',first_summary),('attempt_history',attempt_rows),('narrative_audit',sorted(audit,key=lambda x:x['audit_id'])),('audit_key_private',audit_key)]:csvout(out/(name+'.csv'),data)
    report={'phase':a.phase,'data_variant':'mean_before_rf','data_status':data_status,'scheduled':len(jobs),'observed_attempts':len(attempt_rows),'first_attempt_valid':sum(r['valid'] for r in first_rows),'final_valid':sum(r['valid'] for r in rows),'attempt_statuses':dict(Counter(x['status'] for x in attempt_rows)),'final_statuses':dict(Counter(r['status'] for r in rows)),'narrative_HR':None,'narrative_NC':None,'warning':'Diagnostic only; narrative segmentation, NC, independent audit and final eligibility not calculated. Mean-before-RF only; OpenRouter 8192, OpenCode provider defaults; do not mix with prior pilot. Main requires final protocol and validated ground truth. No definitive winner.'}
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2));print('Results:',out)
if __name__=='__main__':main()
