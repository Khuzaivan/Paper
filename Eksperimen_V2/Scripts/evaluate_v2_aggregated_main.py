"""Offline first-attempt main evaluator. Numeric scores only; narrative review remains pending."""
import argparse
from collections import Counter
from pathlib import Path

import benchmark_v2_aggregated as b
import benchmark_v2_aggregated_main as m
import evaluate_v2_aggregated as e

def evaluate(snapshot,root,folder,out):
    data,prompts,_,_,status,jobs,plan=snapshot
    b.require(not (folder/'run.lock').exists(), 'Main run is active')
    mf=b.read(folder/'manifest.json')
    expected=m.manifest_for(snapshot,mf['opencode_version'])
    b.require({k:v for k,v in mf.items() if k!='operator_accepted_utc'}==expected and bool(mf.get('operator_accepted_utc')), 'Manifest mismatch')
    truth={r['sample_id']:r for r in b.read(root/'Aggregation_Review/ground_truth_v2.json')}
    chunks=b.read(root/'RAG/rag_context_v2.json')['chunks']
    ids={x['id'] for x in chunks}
    rows=[];outputs={};attempt_rows=[]
    for j in jobs:
        r=m.load_record(folder/(j['job_id']+'.json'),j,b.sha(prompts[j['sample_id']]))
        entry=r['attempts'][0] if r['attempts'] else {}
        b.require(entry.get('status')!='running','Unresolved running attempt; resume runner first')
        s,o=e.score(j,entry,truth[j['sample_id']],ids)
        s['attempt_count']=len(r['attempts']);rows.append(s)
        if o is not None: outputs[j['job_id']]=o
        if r['attempts']:
            attempt_rows.append({**j,'attempt':1,'status':entry['status'],'latency_seconds':entry.get('latency_seconds'),'started_utc':entry.get('started_utc'),'routed_provider':entry.get('routed_provider'),'finish_reason':entry.get('finish_reason')})
    summary=e.summarize(rows,outputs,'main')
    complete=len(attempt_rows)==75
    # Eligibility-gated; no definitive winner, even after all jobs have been attempted.
    rank=0; eligible_count=0; prior=None
    for d in summary:
        d['automatic_rank']=None
        if complete and d['automatic_eligibility'] and d['structured_HR'] is not None:
            eligible_count+=1
            key_score=(d['structured_HR'],d['Q'],d['success_rate'],d['CS'],d['median_latency'])
            if key_score!=prior: rank=eligible_count
            prior=key_score;d['automatic_rank']=rank
    audit=[];key=[]
    for x in plan['audit_subset_private']:
        o=outputs.get(x['job_id'])
        audit.append({'audit_id':x['audit_id'],'sample_id':x['sample_id'],'response_available':o is not None,'explanation':o['explanation'] if o else '', 'source_ids':b.dump(o['source_ids']) if o else '', 'claim':'','label':'','evidence':'','reviewer':'','NC_1':'','NC_2':'','NC_3':'','NC_4':'','NC_5':''})
        key.append(x)
    out.mkdir(parents=True,exist_ok=True)
    for name,records in [('responses',rows),('summary',summary),('first_attempt_summary',summary),('attempt_history',attempt_rows),('narrative_audit_template',sorted(audit,key=lambda x:x['audit_id'])),('audit_key_private',key)]:
        # Avoid overwriting annotation work; a template is immutable after initial export.
        path=out/(name+'.csv')
        if name=='narrative_audit_template' and (not complete or path.exists()): continue
        e.csvout(path,records)
    # Export the current blind reference separately. Only share after the main run is complete.
    b.save(out/'review_evidence.json',{'available_input_by_sample':data,'context':[{k:x[k] for k in ('id','document_name','chunk_index','chunk_content')} for x in chunks]})
    b.save(out/'audit_subset_current.json',sorted(audit,key=lambda x:x['audit_id']))
    report={'phase':'main','data_variant':'mean_before_rf','data_status':status,'scheduled':75,'observed_attempts':len(attempt_rows),
            'first_attempt_valid':sum(r['valid'] for r in rows),'statuses':dict(Counter(r['status'] for r in rows)),
            'all_jobs_attempted':complete,'automatic_ranking_available':complete and rank>0,
            'narrative_subset_scheduled':25,'narrative_subset_valid':sum(x['response_available'] for x in audit),
            'narrative_HR':None,'narrative_NC':None,'warning':'Exploratory only. No final model winner; narrative claims, NC and independent review not completed; data session/classifier confirmation pending. Do not merge pilot or retry results. For review use audit_subset_current.json after all attempts, never audit_key_private.csv.'}
    b.save(out/'report.json',report);print(b.dump(report));print('Results:',out)
    return report,summary

def self_test(snapshot,root):
    import tempfile
    _,prompts,_,_,_,jobs,_=snapshot
    truth={r['sample_id']:r for r in b.read(root/'Aggregation_Review/ground_truth_v2.json')}
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/'results';out=Path(tmp)/'eval';folder.mkdir()
        mf=m.manifest_for(snapshot,'mock-only');b.save(folder/'manifest.json',{**mf,'operator_accepted_utc':b.now()})
        j=jobs[0];g=truth[j['sample_id']]
        obj={k:g[k] for k in ['sample_id','sensors','top_3_sensors','negative_sensors']}
        obj.update(g['prediction']);obj.pop('class_probabilities');obj.update(aroma_verification_status='not_verified',explanation='[ID 1394]',source_ids=[1394])
        b.save(folder/(j['job_id']+'.json'),{'job':j,'attempts':[{'attempt':1,'status':'success','raw_response':b.dump(obj),'prompt_sha256':b.sha(prompts[j['sample_id']]),'latency_seconds':1}]})
        k=jobs[1];b.save(folder/(k['job_id']+'.json'),{'job':k,'attempts':[{'attempt':1,'status':'timeout','prompt_sha256':b.sha(prompts[k['sample_id']]),'latency_seconds':300}]})
        report,summary=evaluate(snapshot,root,folder,out)
        assert report['observed_attempts']==2 and report['first_attempt_valid']==1 and report['statuses']=={'success':1,'timeout':1,'not_attempted':73}
        assert all(r['automatic_rank'] is None for r in summary) and len(summary)==5 and report['narrative_HR'] is None
        assert sum(r['scheduled'] for r in summary)==75
        # Complete balanced synthetic fixture; one model all timeout, others correct.
        for job in jobs:
            g=truth[job['sample_id']]; obj={k:g[k] for k in ['sample_id','sensors','top_3_sensors','negative_sensors']}
            obj.update(g['prediction']);obj.pop('class_probabilities');obj.update(aroma_verification_status='not_verified',explanation='Synthetic test [ID 1394]',source_ids=[1394])
            good=job['model']!=b.MODELS[0][1]
            entry={'attempt':1,'status':'success' if good else 'timeout','raw_response':b.dump(obj) if good else '', 'prompt_sha256':b.sha(prompts[job['sample_id']]),'latency_seconds':1 if good else 300}
            b.save(folder/(job['job_id']+'.json'),{'job':job,'attempts':[entry]})
        report,summary=evaluate(snapshot,root,folder,out)
        assert report['first_attempt_valid']==60 and report['narrative_subset_valid']==20 and report['all_jobs_attempted']
        assert sorted(r['automatic_rank'] for r in summary if r['automatic_rank'] is not None)==[1,1,1,1]
        bad=next(r for r in summary if r['model']==b.MODELS[0][1])
        assert bad['Q']==0 and bad['structured_HR'] is None and bad['automatic_rank'] is None
    print('SELF-TEST OK: partial and complete first-attempt fixtures, denominators, eligibility/ranking, failed HR undefined, blind subset. No network calls.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=['main'],default='main');p.add_argument('--root',type=Path,default=b.ROOT);p.add_argument('--self-test',action='store_true')
    a=p.parse_args();root=a.root.resolve();snapshot=m.frozen(root)
    if a.self_test:
        self_test(snapshot,root);return
    evaluate(snapshot,root,root/'Results/main_aggregated',root/'Evaluation/main_aggregated_v2')
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError) as exc: raise SystemExit('ERROR: '+str(exc))
