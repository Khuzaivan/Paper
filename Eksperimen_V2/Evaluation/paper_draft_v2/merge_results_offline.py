"""Append unblinded, provisional narrative metrics without modifying structured CSV.
Usage:
python merge_results_offline.py structured.csv narrative_draft.zip key.csv --out output_folder
No model calls. Do not send these unblinded outputs to a blind reviewer.
"""
import argparse, csv, hashlib, io, json, math, statistics, zipfile
from collections import Counter, defaultdict
from pathlib import Path

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def pct(n,d):
    return 100*n/d if d else None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("structured",type=Path)
    p.add_argument("narrative_zip",type=Path)
    p.add_argument("key",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    with a.structured.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f); original_cols=reader.fieldnames; structured=list(reader)
    with a.key.open(encoding="utf-8-sig",newline="") as f: key=list(csv.DictReader(f))
    with zipfile.ZipFile(a.narrative_zip) as z:
        scores=list(csv.DictReader(io.StringIO(z.read("draft/narrative_scores_draft.csv").decode("utf-8-sig"))))
        claims=list(csv.DictReader(io.StringIO(z.read("draft/narrative_claims_draft.csv").decode("utf-8-sig"))))
        report=json.loads(z.read("draft/audit_report_draft.json"))
        for path,expected in report["source_sha256"].items():
            require(hashlib.sha256(z.read(path)).hexdigest()==expected,"Evidence hash mismatch: "+path)
    require(len(structured)==5 and len({r["model"] for r in structured})==5,"Expected 5 distinct models")
    require(len(key)==len(scores)==25 and len({r["audit_id"] for r in key})==len({r["audit_id"] for r in scores})==25,"Expected 25 distinct matched slots")
    require(len({r["job_id"] for r in key})==25,"Duplicate job")
    require({r["model"] for r in key}=={r["model"] for r in structured},"Model set mismatch")
    require({r["audit_id"] for r in key}=={r["audit_id"] for r in scores},"Audit ID mismatch")
    require(all(len({r["repeat"] for r in key if r["sample_id"]==s})==1 for s in {r["sample_id"] for r in key}),"Repeat imbalance")
    require(len({r["sample_id"] for r in key})==5,"Sample imbalance")
    k={r["audit_id"]:r for r in key}
    count=defaultdict(Counter)
    require(len({r["claim_id"] for r in claims})==len(claims),"Duplicate claim")
    for c in claims:
        require(c["audit_id"] in k and c["draft_label"] in "SCUX" and c["sample_id"]==k[c["audit_id"]]["sample_id"],"Invalid claim mapping")
        require(not c["human_label"].strip(),"Human labels present: use separate validated evaluator")
        count[c["audit_id"]][c["draft_label"]]+=1
    groups=defaultdict(list)
    for r in scores:
        kid=k[r["audit_id"]]
        require(r["sample_id"]==kid["sample_id"],"Sample mismatch")
        require(r["human_reviewed"]=="False","Human-reviewed rows not handled by draft merge")
        require(all(count[r["audit_id"]][lab]==int(r[lab]) for lab in "SCUX"),"Claim count mismatch")
        factual=sum(int(r[lab]) for lab in "SCU")
        require(int(r["factual_claims"])==factual,"Fact denominator mismatch")
        require((r["response_available"]=="True") or (factual==0 and float(r["provisional_NC"])==0),"Failed slot got credit")
        groups[kid["model"]].append(r)
    total=Counter()
    additional_cols=[]
    results=[]
    for row in sorted(structured,key=lambda r:int(r["automatic_rank"])):
        rs=groups[row["model"]]
        require(len(rs)==5 and len({r["sample_id"] for r in rs})==5,"Unbalanced audit group")
        require(int(row["scheduled"])==15 and 0<=int(row["valid"])<=15,"Structured denominator mismatch")
        s,c,u=(int(row[x]) for x in "SCU")
        require(math.isclose(float(row["structured_HR"]),pct(c+u,s+c+u),abs_tol=1e-10),"Structured HR mismatch")
        require(math.isclose(float(row["success_rate"]),pct(int(row["valid"]),15),abs_tol=1e-10),"Success rate mismatch")
        require(not row["narrative_HR"] and not row["narrative_NC"],"Original validated narrative columns should be blank")
        n=sum(r["response_available"]=="True" for r in rs)
        require(5-n<=15-int(row["valid"]),"Narrative failure count inconsistent")
        d=Counter({lab:sum(int(r[lab]) for r in rs) for lab in "SCUX"})
        factual=sum(d[lab] for lab in "SCU")
        nc=sum(float(r["provisional_NC"]) for r in rs)
        strict=sum(float(r["NC_strict_citation_sensitivity"]) for r in rs)
        hr_by_sample=[pct(int(r["C"])+int(r["U"]),int(r["factual_claims"])) for r in rs if int(r["factual_claims"])]
        ext={"audit_status":"AI_assisted_provisional_not_human_validated",
             "audit_subset_scheduled":5,"audit_subset_valid":n,
             **{"narrative_draft_"+lab:d[lab] for lab in "SCUX"},
             "narrative_draft_factual_claims":factual,
             "narrative_HR_draft_micro":pct(d["C"]+d["U"],factual),
             "narrative_HR_draft_macro_defined_samples":statistics.mean(hr_by_sample) if hr_by_sample else None,
             "narrative_HR_draft_samples_defined":len(hr_by_sample),
             "narrative_NC_draft_end_to_end":nc/5,
             "narrative_NC_draft_valid_only":nc/n if n else None,
             "narrative_NC_draft_strict_citation_end_to_end":strict/5}
        require(not (set(ext)&set(original_cols)),"Unexpected column collision")
        additional_cols=list(ext)
        results.append({**row,**ext})
        total.update(d)
    require(dict(total)==report["claim_counts"],"Aggregate audit count mismatch")
    require(sum(int(r["audit_subset_valid"]) for r in results)==report["valid_narratives"],"Audit validity total mismatch")
    require(math.isclose(statistics.mean(r["narrative_NC_draft_end_to_end"] for r in results),report["provisional_NC_end_to_end"]),"NC aggregate mismatch")
    require(math.isclose(statistics.mean(r["narrative_NC_draft_strict_citation_end_to_end"] for r in results),report["NC_strict_citation_sensitivity_end_to_end"]),"Strict NC aggregate mismatch")
    require(math.isclose(pct(total["C"]+total["U"],sum(total[x] for x in "SCU")),report["provisional_HR_micro"]),"HR aggregate mismatch")
    prior_rank=sorted(results,key=lambda r:(float(r["structured_HR"]),-float(r["Q"]),-float(r["success_rate"]),-float(r["CS"]),float(r["median_latency"])))
    require(all(r["automatic_eligibility"]=="True" for r in results) and [r["model"] for r in prior_rank]==[r["model"] for r in results] and [int(r["automatic_rank"]) for r in results]==[1,2,3,4,5],"Ranking mismatch")
    a.out.mkdir(parents=True,exist_ok=True)
    output=a.out/"combined_model_metrics.csv"
    provenance=a.out/"merge_provenance.json"
    require(not output.exists() and not provenance.exists(),"Use new output folder; do not overwrite results")
    with output.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=original_cols+additional_cols);w.writeheader();w.writerows(results)
    with output.open(encoding="utf-8-sig",newline="") as f: actual=list(csv.DictReader(f))
    original_by_model={r["model"]:r for r in structured}
    require(all({k:r[k] for k in original_cols}==original_by_model[r["model"]] for r in actual),"Original data were changed")
    provenance.write_text(json.dumps({
        "status":"exploratory_posthoc; provisional_mean_before_rf; draft narrative; not human validated",
        "source_sha256":{x.name:sha(x) for x in [a.structured,a.narrative_zip,a.key]},
        "output_sha256":sha(output),
        "structured_total_scheduled":sum(int(r["scheduled"]) for r in results),
        "structured_total_valid":sum(int(r["valid"]) for r in results),
        "narrative_scheduled":25,"narrative_valid":sum(r["audit_subset_valid"] for r in results),
        "narrative_claim_counts":dict(total),
        "checks":["one-to-one exact audit IDs, samples, models, repeats","claim counts match frozen draft","source evidence hashes match","structured HR and success rate arithmetic","automatic ranking preserved","original CSV values unchanged","narrative draft columns separate; validated HR/NC remain empty"],
        "scope":"Summary-CSV and frozen audit validation, not raw-output re-evaluation. Do not share with blind reviewers.",
        "script_sha256":sha(Path(__file__)),
    },indent=2),encoding="utf-8")
    print("Merge OK:",output)
if __name__=="__main__":
    main()
