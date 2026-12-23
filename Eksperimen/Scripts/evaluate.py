"""T-Nose evaluation v0.1. Offline only; no model calls."""
import argparse, csv, json, math, statistics as st
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
EXP=ROOT/'Eksperimen'
FIELDS={'RA':('rank_abs_shap',0),'SA':('direction',0),'VA':('mean_sensor_value',.005),'SVA':('shap_value',.00005)}
CORE=['sample_id','predicted_category','aggregated_probability','aroma_verification_status']
KEYS=set(CORE+['sensors','top_3_sensors','negative_sensors','explanation','source_ids'])
SKEYS={'sensor'}|{v[0] for v in FIELDS.values()}
def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def num(x): return type(x) in (int,float) and math.isfinite(x)
def match(a,b,t=0):
    if num(b): return num(a) and abs(a-b)<=t+1e-12 and (type(a)==int if t==0 and type(b)==int else True)
    return type(a)==type(b) and a==b
def pct(c,n): return 100*c/n if n else None
def avg(xs):
    xs=[x for x in xs if x is not None]; return st.mean(xs) if xs else None
def write(p,rows):
    if not rows: return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r))); w.writeheader(); w.writerows(rows)
def score(o,g,scenario,ids):
    ref={s['sensor']:s for s in g['sensors']}; names=set(ref); errors=[]; claims=Counter()
    def claim(a,correct,hidden=False):
        if a is not None: claims['U' if hidden else 'S' if correct else 'C']+=1
    if set(o)!=KEYS: errors.append('top_level_fields')
    ss=o.get('sensors'); ss=ss if isinstance(ss,list) else []
    counts=Counter(s.get('sensor') for s in ss if isinstance(s,dict) and isinstance(s.get('sensor'),str))
    sm={s['sensor']:s for s in ss if isinstance(s,dict) and isinstance(s.get('sensor'),str) and s['sensor'] in names and counts[s['sensor']]==1}
    if len(ss)!=10 or set(sm)!=names: errors.append('sensor_names_or_count')
    for s in ss:
        if not isinstance(s,dict) or set(s)!=SKEYS: errors.append('sensor_fields'); continue
        for k in SKEYS-{'sensor'}:
            v=s[k]
            if v is None: continue
            valid=(type(v)==int and 1<=v<=10) if k=='rank_abs_shap' else (v in ['mendukung','mengurangi','netral']) if k=='direction' else num(v)
            if not valid: errors.append('sensor_type_'+k)
    r={}; hidden=scenario=='without_shap'
    for metric,(k,t) in FIELDS.items():
        a=c=0
        for n,s in sm.items():
            v=s.get(k)
            if v is not None:
                a+=1; ok=match(v,ref[n][k],t); c+=ok; claim(v,ok,hidden and metric!='VA')
        r.update({metric:pct(c,a),metric+'_coverage':pct(a,10),metric+'_fixed':pct(c,10)})
    # Unknown and duplicate sensor entries have no credit; mark their non-null claims unsupported.
    for s in ss:
        if isinstance(s,dict) and (not isinstance(s.get('sensor'),str) or s.get('sensor') not in sm):
            claims['U']+=sum(s.get(k) is not None for k in SKEYS)
    core=[g['sample_id'],g['prediction']['predicted_category'],g['prediction']['aggregated_probability'],g['aroma_verification']['status']]
    c=a=0
    for k,b in zip(CORE,core):
        v=o.get(k); ok=match(v,b,.00005 if k=='aggregated_probability' else 0); c+=ok; a+=v is not None; claim(v,ok)
        if v is not None and (not num(v) if k=='aggregated_probability' else not isinstance(v,str)): errors.append('core_type_'+k)
    r.update(FA=pct(c,4),FA_coverage=pct(a,4))
    for k,label in [('top_3_sensors','top3'),('negative_sensors','negative_set')]:
        v=o.get(k); b=g[k]; valid=isinstance(v,list) and all(isinstance(x,str) and x in names for x in v) and len(set(v))==len(v) and (k!='top_3_sensors' or len(v)==3)
        if v is not None and not valid: errors.append(k)
        ok=(sum(x==y for x,y in zip(v,b))/3 if k=='top_3_sensors' else int(set(v)==set(b))) if valid else 0
        r[label]=100*ok if v is not None else None; r[label+'_fixed']=100*ok; r[label+'_coverage']=100 if v is not None else 0
        if valid:
            if not v: claim(v,not b,hidden)
            for i,x in enumerate(v): claim(x,x==b[i] if k=='top_3_sensors' else x in b,hidden)
        elif v is not None: claim(v,False,hidden)
    neg=[n for n in ref if ref[n]['direction']=='mengurangi']; r['negative_correct']=sum(sm.get(n,{}).get('direction')=='mengurangi' for n in neg); r['negative_total']=len(neg); r['negative_recall']=pct(r['negative_correct'],len(neg))
    src=o.get('source_ids'); valid=isinstance(src,list) and all(type(x)==int for x in src)
    if not valid: errors.append('source_ids')
    if valid:
        for x in src: claim(x,x in ids)
    if not isinstance(o.get('explanation'),str) or not o['explanation'].strip(): errors.append('explanation')
    issues=[]
    for n,s in sm.items():
        v=s.get('shap_value'); d=s.get('direction')
        if num(v) and d is not None and d!=('mendukung' if v>0 else 'mengurangi' if v<0 else 'netral'): issues.append(n+':sign')
    ranks=[s.get('rank_abs_shap') for s in sm.values() if type(s.get('rank_abs_shap'))==int]
    if len(ranks)!=len(set(ranks)): issues.append('duplicate_rank')
    if isinstance(o.get('top_3_sensors'),list) and all(isinstance(x,str) for x in o['top_3_sensors']):
        for i,n in enumerate(o['top_3_sensors'],1):
            rank=sm.get(n,{}).get('rank_abs_shap')
            if rank is not None and rank!=i: issues.append('top3_rank')
    if isinstance(o.get('negative_sensors'),list):
        for n,s in sm.items():
            if s.get('direction') in ['mendukung','mengurangi','netral'] and (n in o['negative_sensors'])!=(s['direction']=='mengurangi'): issues.append('negative_direction')
    r.update({f'HR_{k}':claims[k] for k in 'SCU'}); r['HR_structured']=pct(claims['C']+claims['U'],sum(claims.values())); r['schema_errors']=';'.join(sorted(set(errors))); r['internal_issues']=';'.join(sorted(set(issues)))
    return r,sm

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--phase',choices=['pilot','main'],default='pilot'); ap.add_argument('--self-test',action='store_true'); a=ap.parse_args()
    gt={g['sample_id']:g for g in load(ROOT/'Dataset'/'ground_truth.json')}; ids={c['id'] for c in load(EXP/'RAG'/'rag_context.json')['chunks']}
    if a.self_test:
        g=gt['GM 646']; o=dict(sample_id=g['sample_id'],predicted_category=g['prediction']['predicted_category'],aggregated_probability=g['prediction']['aggregated_probability'],aroma_verification_status='not_verified',sensors=g['sensors'],top_3_sensors=g['top_3_sensors'],negative_sensors=g['negative_sensors'],explanation='Test only',source_ids=[])
        r,_=score(o,g,'with_shap',ids); assert not r['schema_errors'] and all(r[k]==100 for k in ['RA','SA','VA','SVA','FA','top3','negative_set']) and r['HR_structured']==0
        o=json.loads(json.dumps(o)); o['top_3_sensors']=o['negative_sensors']=None
        for s in o['sensors']:
            for k in ['rank_abs_shap','direction','shap_value']: s[k]=None
        r,_=score(o,g,'without_shap',ids); assert r['RA'] is None and r['RA_fixed']==0 and r['VA']==100 and r['HR_structured']==0
        o['sensors'][0]['rank_abs_shap']=1; r,_=score(o,g,'without_shap',ids); assert r['RA']==100 and r['HR_U']==1
        print('Self-test OK. No model calls.'); return
    src=EXP/'Results'/a.phase; mf=src/'manifest.json'
    if not mf.exists(): raise SystemExit('No experiment manifest yet. Run benchmark first, or use --self-test.')
    out=EXP/'Evaluation'/a.phase; out.mkdir(parents=True,exist_ok=True)
    rows=[]; audit=[]; vectors={}; blind=[]
    for m,s,i,r in load(mf)['jobs']:
        key=f'{m.split("/")[1]}__{s}__{i.replace(" ","_")}__r{r}'; p=src/(key+'.json'); row=dict(job=key,model=m,scenario=s,sample_id=i,repeat=r,status='not_run',valid=0)
        if p.exists():
            z=load(p); row.update(status=z['status'],latency_seconds=z.get('latency_seconds')); o=z.get('parsed_response')
            if z['status']=='ok' and isinstance(o,dict):
                q,sm=score(o,gt[i],s,ids); row.update(q); row['valid']=int(not q['schema_errors']); row['status']='success' if row['valid'] else 'schema_error'
                if row['valid']:
                    vectors[m,s,i,r]=(o,sm); blind.append((key,s,i,o.get('explanation','')))
        rows.append(row)
    import random
    random.Random(42).shuffle(blind); mapping=[]
    for j,(key,s,i,ex) in enumerate(blind,1):
        aid=f'A{j:04d}'; mapping.append(dict(audit_id=aid,job=key)); audit.append(dict(audit_id=aid,scenario=s,sample_id=i,explanation=ex,claim='',label='',evidence='',reviewer=''))
    write(out/'responses.csv',rows); write(out/'narrative_audit.csv',audit); write(out/'audit_key_private.csv',mapping)
    groups=defaultdict(list)
    for r in rows: groups[r['model'],r['scenario']].append(r)
    summary=[]; metrics=[k for x in FIELDS for k in [x,x+'_coverage',x+'_fixed']]+['FA','FA_coverage','top3','top3_fixed','top3_coverage','negative_set','negative_set_fixed','negative_set_coverage','HR_structured']
    for (m,s),rs in groups.items():
        done=[r for r in rs if r['status']!='not_run']; valid=[r for r in rs if r['valid']]; q=dict(model=m,scenario=s,scheduled=len(rs),attempted=len(done),valid=len(valid),valid_rate=pct(len(valid),len(rs)))
        by=defaultdict(list)
        for r in rs: by[r['sample_id']].append(r)
        for k in metrics:
            fixed=k.endswith('_fixed') or k.endswith('_coverage') or k=='FA'
            q[k]=avg([avg([r.get(k) if r['valid'] else (0 if fixed else None) for r in vs]) for vs in by.values()]); q[k+'_defined_responses']=sum(r.get(k) is not None for r in valid)
        q['negative_recall']=pct(sum(r.get('negative_correct',0) for r in valid),sum(sum(x['direction']=='mengurangi' for x in gt[r['sample_id']]['sensors']) for r in rs))
        for k in 'SCU': q['HR_'+k]=sum(r.get('HR_'+k,0) for r in valid)
        q['HR_micro']=pct(q['HR_C']+q['HR_U'],sum(q['HR_'+k] for k in 'SCU'))
        lat=sorted(r['latency_seconds'] for r in valid if num(r.get('latency_seconds'))); q['latency_mean']=avg(lat); q['latency_median']=st.median(lat) if lat else None
        if lat:
            pos=.95*(len(lat)-1); lo=int(pos); q['latency_p95']=lat[lo]+(lat[min(lo+1,len(lat)-1)]-lat[lo])*(pos-lo)
        q['failed_latency_mean']=avg([r.get('latency_seconds') for r in done if not r['valid']]); summary.append(q)
    write(out/'summary.csv',summary)
    cs=[]
    if a.phase=='main':
        for m,s in groups:
            for i in gt:
                row=dict(model=m,scenario=s,sample_id=i); scores=[]
                for label,k,t in [('category','predicted_category',0),('rank','rank_abs_shap',0),('direction','direction',0),('shap','shap_value',.00005)]:
                    c=n=0; slots=3*(1 if label=='category' else 10)
                    for x,y in combinations([1,2,3],2):
                        v=vectors.get((m,s,i,x)); w=vectors.get((m,s,i,y))
                        if not v or not w: continue
                        pairs=[(v[0].get(k),w[0].get(k))] if label=='category' else [(v[1].get(sn,{}).get(k),w[1].get(sn,{}).get(k)) for sn in [z['sensor'] for z in gt[i]['sensors']]]
                        for u,b in pairs:
                            if u is not None and b is not None: n+=1; c+=match(u,b,t)
                    row[label]=pct(c,n); row[label+'_coverage']=pct(n,slots); row[label+'_fixed']=pct(c,slots); scores.append(row[label])
                row['CS']=avg(scores); row['CS_NA_groups']=scores.count(None); cs.append(row)
        write(out/'consistency.csv',cs)
    print(f'{a.phase}: {sum(r["valid"] for r in rows)}/{len(rows)} valid | {sum(r["status"]!="not_run" for r in rows)} attempted')
    print('Results:',out); print('Narrative HR requires manual claim annotation; not calculated automatically.')
if __name__=='__main__': main()
