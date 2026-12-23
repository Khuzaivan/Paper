"""Post-main HY4 Flash supplement (15 new jobs). Original 75 jobs are read-only."""
import argparse
import tempfile
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path

import benchmark_v2_aggregated as b
import benchmark_v2_aggregated_main as m
import evaluate_v2_aggregated as e

MODEL = 'opencode/hy4-flash-free'
OLD = 'nvidia/nemotron-3-ultra-550b-a55b:free'
VERSION = '2.1-aggregated-hy4-supplement.1'
AMENDMENT = 'Evaluation/HY4_Supplement_Protocol_V2.md'


def schedule(snapshot):
    jobs = [{**j, 'provider': 'OpenCode', 'model': MODEL, 'job_id': 'hy4-flash-free__'+j['job_id'].split('__',1)[1]}
            for j in snapshot[5] if j['model']==OLD]
    b.require(len(jobs)==15 and len({(j['sample_id'],j['repeat']) for j in jobs})==15, 'Supplement schedule mismatch')
    return jobs


def original(snapshot, folder):
    b.require(not (folder/'run.lock').exists(), 'Original main is active')
    mf=folder/'manifest.json'
    orig=b.read(mf)
    expected=m.manifest_for(snapshot,orig['opencode_version'])
    b.require({k:v for k,v in orig.items() if k!='operator_accepted_utc'}==expected and bool(orig.get('operator_accepted_utc')), 'Original manifest mismatch')
    records={}; hashes={'manifest.json':b.filehash(mf)}
    for j in snapshot[5]:
        name=j['job_id']+'.json'; p=folder/name
        rec=m.load_record(p,j,b.sha(snapshot[1][j['sample_id']]))
        b.require(len(rec['attempts'])==1 and rec['attempts'][0]['status']!='running', 'Original main incomplete')
        records[j['job_id']]=rec['attempts'][0]
        hashes[name]=b.filehash(p)
    counts=dict(Counter(v['status'] for v in records.values()))
    b.require(counts=={'success':59,'provider_error':15,'tool_event_violation':1}, 'Original status totals differ from reported 59/15/1; inspect before continuing')
    b.require(all(records[j['job_id']]['status']=='provider_error' for j in snapshot[5] if j['model']==OLD), 'Nemotron status mismatch')
    return records,hashes,counts,orig


def audit_plan(snapshot,jobs):
    mapping={(j['sample_id'],j['repeat']):j for j in jobs}
    out=[]
    for x in snapshot[6]['audit_subset_private']:
        if x['model']!=OLD: out.append(dict(x));continue
        j=mapping[x['sample_id'],x['repeat']]
        out.append({**x,'model':MODEL,'job_id':j['job_id'],'audit_id':'V21H-'+b.sha(j['job_id'])[:12]})
    b.require(len(out)==25 and len({x['audit_id'] for x in out})==25 and len({(x['model'],x['sample_id']) for x in out})==25, 'Audit subset mismatch')
    second=[x for x in out if x['second_reviewer_planned']]
    b.require(len(second)==5 and len({x['model'] for x in second})==len({x['sample_id'] for x in second})==5, 'Second review mismatch')
    return out


def manifest_for(snapshot,root,source,jobs,screening):
    _, hashes, counts, orig=source
    return {
        'version':VERSION,'phase':'supplement_hy4','posthoc':True,'data_variant':'mean_before_rf','data_status':snapshot[4],
        'script_sha256':b.filehash(Path(__file__)), 'amendment_sha256':b.filehash(root/AMENDMENT),
        'source_main_file_hashes':hashes,'source_main_counts':counts,'source_main_model_unavailable':OLD,
        'source_main_protocol_sha256':m.PROTOCOL,'source_main_audit_sha256':m.AUDIT,
        'hashes':snapshot[2],'rag_prompt_sha256':snapshot[3],
        'prompt_hashes':{sid:b.sha(s) for sid,s in snapshot[1].items()},
        'jobs':jobs,'timeout_seconds':m.TIMEOUT,'pacing_seconds':b.PAUSE,'opencode_settings':orig['opencode_settings'],'opencode_version':orig['opencode_version'],
        'screening':screening,'excluded_prior_flint_supplement':'reported 2 success, 2 output_truncated, 1 interrupted, 10 not attempted; archive separate',
        'attempt_policy':'first_attempt_only_no_manual_retry_no_model_substitution',
        'pause_on_provider_error':True,'ack_data_and_audit':True,'ack_posthoc_supplement':True,
        'audit_subset_private':audit_plan(snapshot,jobs),
        'approval_scope':'operator acceptance of exploratory post-main extension, not supervisor approval',
    }


def screening_metadata(path):
    r=b.read(path)
    verified=b.assess({'status':r.get('status'),'raw_response':r.get('raw_response','')})
    latency=r.get('latency_seconds')
    b.require(r.get('status')=='success' and verified['schema_valid'] and not r.get('forbidden_events') and b.finite(latency) and latency>0,'Screening must have valid schema, no tool events and recorded latency')
    b.require(r.get('model',MODEL)==MODEL, 'Screening model differs')
    return {'sample_id':'PEONY','model':MODEL,'model_identity_source':'screening command/operator report (model field optional)','status':'success','latency_seconds':latency,'file_sha256':b.filehash(path)}


def run(out,manifest,snapshot,jobs,invoke,catalog,pause):
    # Stop on generic provider error as well, to avoid repeatedly sending rejected requests.
    # This is an explicitly documented difference from the original main runner.
    prior=b.BLOCK
    try:
        b.BLOCK=prior|{'provider_error'}
        return m.run_jobs(out,manifest,snapshot[1],jobs,invoke,catalog,pause)
    finally:
        b.BLOCK=prior


def evaluate(snapshot,root,source,jobs,manifest,folder,out):
    b.require(not (folder/'run.lock').exists(), 'Supplement is active')
    mf=b.read(folder/'manifest.json')
    b.require({k:v for k,v in mf.items() if k!='operator_accepted_utc'}==manifest and bool(mf.get('operator_accepted_utc')), 'Supplement manifest mismatch')
    data,prompts,_,_,status,original_jobs,_=snapshot
    truth={r['sample_id']:r for r in b.read(root/'Aggregation_Review/ground_truth_v2.json')}
    chunks=b.read(root/'RAG/rag_context_v2.json')['chunks']
    ids={x['id'] for x in chunks}
    original_entries=source[0]; all_rows=[]; outputs={}; attempts=[]
    for j in original_jobs+jobs:
        supplemental=j['model']==MODEL
        if supplemental:
            rec=m.load_record(folder/(j['job_id']+'.json'),j,b.sha(prompts[j['sample_id']]))
            entry=rec['attempts'][0] if rec['attempts'] else {}
        else: entry=original_entries[j['job_id']]
        b.require(entry.get('status')!='running','Unresolved running attempt')
        r,o=e.score(j,entry,truth[j['sample_id']],ids)
        r['cohort']='posthoc_supplement' if supplemental else 'original_main'
        r['attempt_count']=int(bool(entry));all_rows.append(r)
        if o is not None: outputs[j['job_id']]=o
        if entry: attempts.append({**j,'cohort':r['cohort'],'attempt':1,'status':entry['status'],'latency_seconds':entry.get('latency_seconds'),'started_utc':entry.get('started_utc'),'routed_provider':entry.get('routed_provider'),'finish_reason':entry.get('finish_reason')})
    hy4=[r for r in all_rows if r['model']==MODEL]
    compared=[r for r in all_rows if r['model']!=OLD]
    complete=sum(r['attempt_count'] for r in hy4)==15
    all_summary=e.summarize(all_rows,outputs,'main')
    exploratory=e.summarize(compared,outputs,'main')
    for row in all_summary+exploratory:
        row['cohort']='posthoc_supplement' if row['model']==MODEL else 'original_main'
        row['automatic_rank']=None
    prior=None;rank=0;n=0
    for row in exploratory:
        if complete and row['automatic_eligibility'] and row['structured_HR'] is not None:
            n+=1
            k=tuple(row[x] for x in ('structured_HR','Q','success_rate','CS','median_latency'))
            if k!=prior: rank=n
            prior=k;row['automatic_rank']=rank
    audit=[]
    key=manifest['audit_subset_private']
    for x in key:
        o=outputs.get(x['job_id'])
        audit.append({'audit_id':x['audit_id'],'sample_id':x['sample_id'],'response_available':o is not None,
                      'explanation':o['explanation'] if o else '', 'source_ids':b.dump(o['source_ids']) if o else '',
                      'claim':'','label':'','evidence':'','reviewer':'','NC_1':'','NC_2':'','NC_3':'','NC_4':'','NC_5':''})
    audit.sort(key=lambda x:x['audit_id'])
    out.mkdir(parents=True,exist_ok=True)
    for name,rows in [('responses_main_plus_hy4',all_rows),('summary_main_plus_hy4',all_summary),('exploratory_comparison_five',exploratory),
                      ('attempt_history_main_plus_hy4',attempts),('responses_hy4',hy4),('audit_key_private',key)]:
        e.csvout(out/(name+'.csv'),rows)
    if complete and not (out/'narrative_audit_template.csv').exists():
        e.csvout(out/'narrative_audit_template.csv',audit)
    b.save(out/'audit_subset_current.json',audit)
    b.save(out/'review_evidence.json',{'available_input_by_sample':data,'context':[{k:x[k] for k in ('id','document_name','chunk_index','chunk_content')} for x in chunks]})
    report={'phase':'supplement_hy4','data_status':status,'posthoc':True,'original_main_scheduled':75,
            'original_main_attempts':75,'original_main_statuses':source[2],
            'hy4_scheduled':15,'hy4_attempts':sum(r['attempt_count'] for r in hy4),'hy4_valid':sum(r['valid'] for r in hy4),
            'hy4_statuses':dict(Counter(r['status'] for r in hy4)),
            'main_plus_hy4_scheduled':90,'main_plus_hy4_attempts':len(attempts),'main_plus_hy4_valid':sum(r['valid'] for r in all_rows),
            'exploratory_comparison_scheduled':75,'exploratory_comparison_valid':sum(r['valid'] for r in compared),
            'all_hy4_jobs_attempted':complete,'automatic_ranking_available':complete and rank>0,
            'narrative_subset_scheduled':25,'narrative_subset_valid':sum(x['response_available'] for x in audit),
            'narrative_HR':None,'narrative_NC':None,
            'excluded_prior_flint_supplement':manifest['excluded_prior_flint_supplement'],
            'warning':'Posthoc comparison of 4 original configurations + HY4. Nemotron original failures retained in main-plus-HY4 files; abandoned Flint supplement archived separately, not counted in these denominators. No final winner; provisional data, narrative and independent review pending. Do not call this a preregistered five-model result.'}
    b.save(out/'report.json',report);print(b.dump(report));print('Results:',out)
    return report,exploratory


def fixture(j,g,prompt_hash,status='success'):
    obj={k:g[k] for k in ('sample_id','sensors','top_3_sensors','negative_sensors')}
    obj.update(g['prediction']);obj.pop('class_probabilities')
    obj.update(aroma_verification_status='not_verified',explanation='Synthetic fixture [ID 1394]',source_ids=[1394])
    return {'attempt':1,'status':status,'prompt_sha256':prompt_hash,'raw_response':b.dump(obj) if status=='success' else '', 'latency_seconds':1}


def self_test(snapshot,root):
    jobs=schedule(snapshot);truth={r['sample_id']:r for r in b.read(root/'Aggregation_Review/ground_truth_v2.json')}
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp); orig=base/'original';orig.mkdir()
        b.save(orig/'manifest.json',{**m.manifest_for(snapshot,'mock-only'),'operator_accepted_utc':b.now()})
        for j in snapshot[5]:
            status='provider_error' if j['model']==OLD else 'tool_event_violation' if j['job_id']=='mimo-v2.6-flash-free__GM_664__r2' else 'success'
            ent=fixture(j,truth[j['sample_id']],b.sha(snapshot[1][j['sample_id']]),status)
            b.save(orig/(j['job_id']+'.json'),{'job':j,'attempts':[ent]})
        src=original(snapshot,orig)
        screen=base/'screen.json'
        b.save(screen,fixture(jobs[0],truth['PEONY'],b.sha(snapshot[1]['PEONY'])))
        mf=manifest_for(snapshot,root,src,jobs,screening_metadata(screen))
        assert all(j['provider']=='OpenCode' and j['model']==MODEL for j in jobs)
        called=[]
        def fail(j,p): called.append(j['job_id']);return {'status':'provider_error','raw_response':''}
        def ok(j,p):
            called.append(j['job_id'])
            return {'status':'received','raw_response':fixture(j,truth[j['sample_id']],b.sha(p))['raw_response']}
        folder=base/'hy4';out=base/'eval'
        counts=run(folder,mf,snapshot,jobs,fail,lambda j:None,lambda n:None)
        assert counts=={'provider_error':1,'not_attempted':14}
        rep,_=evaluate(snapshot,root,src,jobs,mf,folder,out)
        assert rep['hy4_attempts']==1 and not rep['automatic_ranking_available']
        counts=run(folder,mf,snapshot,jobs,ok,lambda j:None,lambda n:None)
        assert counts=={'provider_error':1,'success':14} and len(called)==15 and len(set(called))==15
        rep,rows=evaluate(snapshot,root,src,jobs,mf,folder,out)
        assert rep['main_plus_hy4_attempts']==90 and rep['exploratory_comparison_valid']==73
        assert rep['automatic_ranking_available'] and len(rows)==5 and all(x['model']!=OLD for x in rows)
        assert original(snapshot,orig)[1]==src[1]
        assert rep['narrative_HR'] is None
    print('SELF-TEST OK: 15 matched jobs, first-attempt resume/stop, original 75 unchanged, posthoc evaluation and blind audit. No network calls.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    a=p.add_mutually_exclusive_group();a.add_argument('--run',action='store_true');a.add_argument('--self-test',action='store_true');a.add_argument('--evaluate',action='store_true')
    p.add_argument('--ack-data-and-audit',action='store_true');p.add_argument('--ack-posthoc-supplement',action='store_true')
    p.add_argument('--timeout',type=int,choices=[m.TIMEOUT],default=m.TIMEOUT);p.add_argument('--root',type=Path,default=b.ROOT)
    a=p.parse_args();root=a.root.resolve();snapshot=m.frozen(root);jobs=schedule(snapshot)
    if a.self_test: self_test(snapshot,root);return
    source=original(snapshot,root/'Results/main_aggregated')
    manifest=manifest_for(snapshot,root,source,jobs,screening_metadata(root/'Results/hy4_screening/PEONY.json'))
    print('HY4 posthoc supplement:',len(jobs),'jobs | model:',MODEL)
    print('RAG SHA256:',snapshot[3]);print('Original main preserved:',source[2])
    out=root/'Results/main_aggregated_hy4_supplement'
    if a.evaluate: evaluate(snapshot,root,source,jobs,manifest,out,root/'Evaluation/main_aggregated_hy4_supplement');return
    if not a.run: print('Dry run OK. No model calls.');return
    b.require(a.ack_data_and_audit and a.ack_posthoc_supplement,'Both acknowledgment flags required: data permission and posthoc design')
    exe=shutil.which('opencode');b.require(exe,'OpenCode not found in PATH')
    v=subprocess.run([exe,'--version'],capture_output=True,text=True,timeout=15)
    b.require(v.returncode==0 and (v.stdout.strip() or v.stderr.strip())==manifest['opencode_version'], 'OpenCode version differs from original main; stop and document before running')
    run(out,manifest,snapshot,jobs,lambda j,prompt:b.run_cli(exe,j['model'],prompt,m.TIMEOUT),lambda j:None,time.sleep)

if __name__=='__main__':
    try: main()
    except (ValueError,OSError,KeyError,subprocess.SubprocessError) as ex: raise SystemExit('ERROR: '+str(ex))
    except KeyboardInterrupt: raise SystemExit('\nInterrupted. Resume only unattempted supplement jobs with the same command.')
