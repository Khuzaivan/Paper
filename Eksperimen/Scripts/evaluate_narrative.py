"""Offline semi-automatic narrative audit. No LLM calls; no automatic human labels."""
import argparse, csv, json, re, hashlib, math
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[2]
SENSOR=r'(MQ\d+|TGS\d+)'
NUMBER=r'([+-]?\d+(?:[.,]\d+)?)'

def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def readcsv(p):
    with p.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
def writecsv(p,rows):
    if not rows: return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r))); w.writeheader(); w.writerows(rows)
def sha(x): return hashlib.sha256(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False).encode()).hexdigest()
def numeric(text, expected):
    t=text.replace(',','.'); v=float(t); places=len(t.partition('.')[2]); tol=.5*10**(-places)
    return abs(v-expected)<=tol+1e-12

def rule(claim, sample):
    """Only exact, recognized atomic claim forms. Never infer hidden SHAP."""
    c=claim.strip().rstrip('.'); pred=sample['prediction']; sensors={x['sensor']:x for x in sample['sensors']}
    visible='shap_metadata' in sample
    ranks={n:i for i,n in enumerate(sorted(sensors,key=lambda n:(-abs(sensors[n]['shap_value']),n)),1)} if visible else {}
    def result(ok,e): return ('S' if ok else 'C',e)
    def hidden(): return 'U','SHAP not supplied in this scenario.'
    def match(p): return re.fullmatch(p,c,re.I)
    m=match(r'Kategori prediksi\s*=\s*([A-Z])')
    if m: return result(m[1].upper()==pred['predicted_category'],f"prediction.predicted_category = {pred['predicted_category']}")
    m=match(r'Probabilitas agregat\s*=\s*'+NUMBER)
    if m: return result(numeric(m[1],pred['aggregated_probability']),f"prediction.aggregated_probability = {pred['aggregated_probability']}")
    m=match(r'Probabilitas kelas ([A-Z])\s*=\s*'+NUMBER)
    if m and m[1].upper() in pred['class_probabilities']:
        v=pred['class_probabilities'][m[1].upper()]; return result(numeric(m[2],v),f'class_probabilities.{m[1]} = {v}')
    m=match(SENSOR+r' merupakan kontributor absolut peringkat (\d+)')
    if m and m[1].upper() in sensors:
        if not visible: return hidden()
        v=ranks[m[1].upper()]; return result(int(m[2])==v,f'Absolute SHAP rank = {v}')
    m=match(r'Nilai SHAP '+SENSOR+r'\s*=\s*'+NUMBER+r'(?: \((positif|negatif|netral)\))?') or match(r'Angka SHAP '+SENSOR+r' dalam narasi\s*=\s*'+NUMBER)
    if m and m[1].upper() in sensors:
        if not visible: return hidden()
        v=sensors[m[1].upper()]['shap_value']; sign='positif' if v>0 else 'negatif' if v<0 else 'netral'
        suffix=m[3] if len(m.groups())==3 else None
        return result(numeric(m[2],v) and (not suffix or suffix.lower()==sign),f'SHAP {m[1]} = {v}; sign = {sign}')
    m=match(SENSOR+r' mendukung kelas (prediksi|[A-Z])')
    if m and m[1].upper() in sensors:
        if not visible: return hidden()
        v=sensors[m[1].upper()]['shap_value']; return result(v>0 and (m[2].lower()=='prediksi' or m[2].upper()==pred['predicted_category']),f'SHAP {m[1]} = {v}; explained class = {pred["predicted_category"]}')
    m=match(SENSOR+r' berkontribusi negatif/mengurangi kelas prediksi')
    if m and m[1].upper() in sensors:
        if not visible: return hidden()
        v=sensors[m[1].upper()]['shap_value']; return result(v<0,f'SHAP {m[1]} = {v}')
    m=match(r'Ada (\d+) pembacaan sensor pada level sampel')
    if m: return result(int(m[1])==sample['number_of_readings'],f"number_of_readings = {sample['number_of_readings']}")
    m=match(r'Terdapat (\d+) sensor dengan nilai rata-rata')
    if m: return result(int(m[1])==len(sensors),f'Sensor count = {len(sensors)}')
    return '', 'Requires semantic review; no automatic label.'

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--phase',choices=['pilot','main'],default='pilot'); p.add_argument('--root',type=Path,default=ROOT); p.add_argument('--claims',type=Path,help='Normalized atomic claim CSV. If omitted, look for narrative_claims_draft.csv.'); a=p.parse_args()
    root=a.root; exp=root/'Eksperimen'; out=exp/'Evaluation'/a.phase; dest=out/'narrative_semiauto'; dest.mkdir(parents=True,exist_ok=True)
    manifest=load(exp/'Results'/a.phase/'manifest.json'); inputs={s:{r['sample_id']:r for r in load(root/'Dataset'/f'input_{s}.json')} for s in ['with_shap','without_shap']}
    for s,d in inputs.items():
        if sha(d)!=manifest['data_sha256'][s]: raise SystemExit('Input hash mismatch: '+s)
    rag=load(exp/'RAG'/'rag_context.json'); context=[{k:c[k] for k in ('id','document_name','chunk_index','chunk_content')} for c in rag['chunks']]
    if sha(context)!=manifest['context_sha256']: raise SystemExit('RAG hash mismatch')
    audits={r['audit_id']:r for r in readcsv(out/'narrative_audit.csv')}; key={r['audit_id']:r['job'] for r in readcsv(out/'audit_key_private.csv')}
    if set(audits)!=set(key): raise SystemExit('Audit key mismatch')
    for aid,r in audits.items():
        z=load(exp/'Results'/a.phase/(key[aid]+'.json'))
        if z['status']!='ok' or z['sample_id']!=r['sample_id'] or z['scenario']!=r['scenario'] or z['parsed_response']['explanation']!=r['explanation']: raise SystemExit('Narrative mismatch: '+aid)
    source=a.claims or out/'narrative_claims_draft.csv'
    if not source.exists():
        # Sentence candidates only, NOT atomic claims. Keep original full narrative.
        rows=[]
        for aid,r in audits.items():
            for i,s in enumerate(re.split(r'(?<=[.!?])\s+(?=[A-Z])',r['explanation'].strip()),1):
                rows.append(dict(audit_id=aid,scenario=r['scenario'],sample_id=r['sample_id'],candidate_id=f'{aid}-{i:03}',sentence=s,explanation=r['explanation']))
        writecsv(dest/'sentence_candidates.csv',rows)
        print(f'{len(audits)} narratives, {len(rows)} sentence candidates. Atomic claim segmentation required; no HR calculated.'); return
    claims=readcsv(source); seen=set(); scored=[]
    for r in claims:
        aid=r['audit_id']; base=audits[aid]; cid=r['claim_id']; claim=r['claim'].strip()
        if cid in seen or not claim or r['scenario']!=base['scenario'] or r['sample_id']!=base['sample_id']: raise SystemExit('Invalid claim row '+cid)
        seen.add(cid); auto,e=rule(claim,inputs[base['scenario']][base['sample_id']]); draft=r.get('ai_label','').strip().upper()
        if draft not in ('','S','C','U','X'): raise SystemExit('Invalid draft label '+cid)
        human=r.get('reviewer_label','').strip().upper()
        if human not in ('','S','C','U','X') or (human and not r.get('reviewer','').strip()): raise SystemExit('Invalid reviewer annotation '+cid)
        provisional=auto or draft
        priority='HIGH' if not provisional or provisional in ('C','U') or (auto and draft and auto!=draft) or r.get('review_note','').strip() else 'SAMPLE_CHECK'
        scored.append(dict(**r,rule_label=auto,rule_evidence=e,provisional_label=provisional,review_priority=priority,final_label=human))
    if set(r['audit_id'] for r in scored)!=set(audits): raise SystemExit('Claim coverage incomplete; explicit no-claim handling requires protocol review.')
    # Preserve human annotations separately; never turn draft into a human verdict.
    writecsv(dest/'claims_scored.csv',scored); writecsv(dest/'priority_review.csv',[r for r in scored if r['review_priority']=='HIGH'])
    counts=Counter(r['provisional_label'] for r in scored); final=Counter(r['final_label'] for r in scored); n=sum(counts[x] for x in 'SCU')
    report=dict(narratives=len(audits),claims=len(scored),rule_checked=sum(bool(r['rule_label']) for r in scored),priority_review=sum(r['review_priority']=='HIGH' for r in scored),provisional_counts=dict(counts),provisional_HR=100*(counts['C']+counts['U'])/n if n and not counts[''] else None,human_reviewed=len(scored)-final[''],final_HR=100*(final['C']+final['U'])/sum(final[x] for x in 'SCU') if not final[''] and sum(final[x] for x in 'SCU') else None,warning='Provisional labels and segmentation are AI-assisted, not independently validated. Rule matches verify normalized claims, not completeness of original narrative. Manual review of segmentation and independent review required for final reporting.')
    (dest/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8'); print(json.dumps(report,indent=2,ensure_ascii=False)); print('Results:',dest)
if __name__=='__main__': main()
