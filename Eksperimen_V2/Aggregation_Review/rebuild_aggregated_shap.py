"""Rebuild provisional RF + SHAP after averaging 60 sensor readings per session.
No API calls. Never overwrite the original V2 data or pilot results.
Example: python rebuild_aggregated_shap.py --dataset "path/to/dataset.xlsx" --selection "path/to/sample_selection_v2.json" --prompt "path/to/prompt_with_shap_v2.txt" --out Aggregation_Review
"""
import argparse, hashlib, json, platform
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn, shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix

SENSORS=['MQ6','MQ4','TGS2620','MQ5','MQ2','TGS2602','MQ7','MQ3','MQ135','MQ138']
CLASSES=['A','C','D','E','F']
PARAMS=dict(n_estimators=200,criterion='entropy',max_depth=None,min_samples_leaf=1,min_samples_split=2,random_state=42,n_jobs=1)
METHOD='shap_on_mean_sensor_row'
STATUS='provisional_mean_before_rf_pending_session_and_classifier_confirmation'
def req(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d): p.write_text(json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def aggregate(path,sheet,header,training):
    d=pd.read_excel(path,sheet_name=sheet,header=header)
    d.columns=d.columns.str.strip()
    cols=['Kode Teh','Kategori',*SENSORS]
    d=d[cols].copy()
    for c in ['Kode Teh','Kategori']: d[c]=d[c].astype('string').str.strip().str.upper()
    d[SENSORS]=d[SENSORS].apply(pd.to_numeric,errors='coerce')
    req(d[cols].notna().all().all() and np.isfinite(d[SENSORS].to_numpy()).all(),'Missing/nonfinite data')
    req(set(d['Kategori'])==set(CLASSES),'Unexpected classes')
    req(d['Kode Teh'].nunique()==27,'Unexpected sample count')
    req((d.groupby('Kode Teh')['Kategori'].nunique()==1).all(),'Conflicting labels')
    req((d.groupby('Kode Teh').size()==(120 if training else 60)).all(),'Unexpected number of readings')
    # Match notebook's assumption: order within each code identifies the two sessions.
    d['Sampling_ID']=d.groupby('Kode Teh',sort=False).cumcount()//60+1 if training else 3
    grouped=d.groupby(['Kode Teh','Sampling_ID'],sort=True)
    req((grouped.size()==60).all(),'Session must have exactly 60 readings')
    a=grouped[SENSORS].mean().reset_index()
    a['Kategori']=grouped['Kategori'].first().to_numpy()
    a['number_of_readings']=grouped.size().to_numpy()
    return a,len(d)
def run(a):
    train,ntr=aggregate(a.dataset,'2training',0,True)
    test,nte=aggregate(a.dataset,'Main',1,False)
    train_labels=train.groupby('Kode Teh')['Kategori'].first().to_dict(); test_labels=test.set_index('Kode Teh')['Kategori'].to_dict()
    req(train_labels==test_labels,'Train/test code or label mismatch')
    sel=load(a.selection)['selected_samples']; selected=[r['sample_id'] for r in sel]
    req(len(selected)==len(set(selected))==5 and {test_labels[s] for s in selected}==set(CLASSES),'Invalid selected samples')
    rf=RandomForestClassifier(**PARAMS).fit(train[SENSORS],train['Kategori'])
    probs=rf.predict_proba(test[SENSORS]); classes=list(rf.classes_); pred=rf.predict(test[SENSORS]); e=shap.TreeExplainer(rf)(test[SENSORS]); v=np.asarray(e.values); b=np.asarray(e.base_values)
    req(v.shape==(27,10,5) and b.shape==(27,5),'Unexpected SHAP dimensions; use SHAP >= 0.45')
    errs=np.abs(b+v.sum(axis=1)-probs); req(np.max(errs)<1e-8,'SHAP additivity failed')
    rows={}; inputs={}
    for i,r in test.iterrows():
        sid=str(r['Kode Teh']); k=classes.index(pred[i]); pv=float(probs[i,k]); base=float(b[i,k]); vals=v[i,:,k]
        sensors=[{'sensor':s,'mean_sensor_value':float(r[s]),'shap_value':float(vals[j])} for j,s in enumerate(SENSORS)]
        core={'sample_id':sid,'analysis_level':'sample','number_of_readings':60,'model':'RandomForestClassifier','prediction':{'predicted_category':str(pred[i]),'aggregated_probability':pv,'class_probabilities':{str(c):float(x) for c,x in zip(classes,probs[i])}},'aroma_verification':{'status':'not_verified'}}
        ranked=sorted(sensors,key=lambda x:(-abs(x['shap_value']),x['sensor']))
        gt_s=[{**s,'direction':'mendukung' if s['shap_value']>0 else 'mengurangi' if s['shap_value']<0 else 'netral','rank_abs_shap':j+1} for j,s in enumerate(ranked)]
        rows[sid]={**core,'actual_category':str(r['Kategori']),'is_correct':bool(pred[i]==r['Kategori']),'explained_class':str(pred[i]),'aggregation':METHOD,'base_value':base,'reconstructed_probability':float(base+vals.sum()),'additivity_valid':True,'sensors':gt_s,'top_3_sensors':[s['sensor'] for s in ranked[:3]],'negative_sensors':sorted(s['sensor'] for s in sensors if s['shap_value']<0)}
        inputs[sid]={**core,'sensors':sorted(sensors,key=lambda s:s['sensor']),'shap_metadata':{'method':'SHAP','explained_class':str(pred[i]),'aggregation':METHOD,'base_value':base}}
    out=a.out; req(not out.exists() or not any(out.iterdir()),'Output folder not empty; choose a new --out to avoid overwriting')
    out.mkdir(parents=True,exist_ok=True)
    train.to_csv(out/'aggregated_train.csv',index=False); test.to_csv(out/'aggregated_test.csv',index=False)
    save(out/'ground_truth_all27_aggregated.json',list(rows.values()))
    save(out/'ground_truth_v2.json',[rows[s] for s in selected]); save(out/'input_with_shap_v2.json',[inputs[s] for s in selected])
    p=a.prompt.read_text(encoding='utf-8-sig'); old='untuk data agregasi mean_shap_across_readings, kontribusi adalah rata-rata SHAP lintas pembacaan untuk kelas yang dijelaskan, bukan SHAP yang dihitung dari satu baris rata-rata sensor.'
    new='untuk metadata shap_on_mean_sensor_row, setiap fitur merupakan rata-rata 60 pembacaan dalam satu sesi sebelum klasifikasi; SHAP dihitung langsung pada satu baris agregat tersebut untuk kelas prediksi, bukan rata-rata SHAP lintas pembacaan. Field aggregated_probability adalah probabilitas RF pada satu baris agregat, bukan rata-rata probabilitas dari 60 prediksi.'
    req(p.count(old)==1,'Unexpected prompt text: review rule 6 manually')
    (out/'prompt_with_shap_v2.txt').write_text(p.replace(old,new),encoding='utf-8')
    report={'status':STATUS,'aggregation':'arithmetic mean of each sensor within tea code and sampling session before RF training/inference','session_assumption':'2training first 60 and next 60 rows within each tea code are sessions 1 and 2 (not explicit session labels); Main is session 3, per original notebook; confirm with Noval','raw_rows':{'train':ntr,'test':nte},'aggregated_rows':{'train':len(train),'test':len(test)},'shared_tea_codes':len(set(train['Kode Teh'])&set(test['Kode Teh'])),'evaluation_scope':'held-out measurement session of known tea codes, not generalization to unseen tea codes','rf_parameters':PARAMS,'rf_parameter_policy':'reuse original notebook best parameters, retrain on aggregated rows; not retuned or compared with other classifiers','accuracy':float(accuracy_score(test['Kategori'],pred)),'f1_macro':float(f1_score(test['Kategori'],pred,labels=CLASSES,average='macro',zero_division=0)),'confusion_matrix':confusion_matrix(test['Kategori'],pred,labels=CLASSES).tolist(),'class_order':CLASSES,'shap_additivity_max_abs_error_all_rows_classes':float(errs.max()),'selected_samples':[{'sample_id':s,'actual_category':rows[s]['actual_category'],'predicted_category':rows[s]['prediction']['predicted_category'],'probability':rows[s]['prediction']['aggregated_probability'],'top_3_sensors':rows[s]['top_3_sensors'],'negative_sensors':rows[s]['negative_sensors']} for s in selected],'versions':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'shap':shap.__version__},'limitations':['Mean aggregation discards within-session dynamics; confirm aggregation rule with supervisor/Noval.','Only 27 tea codes, all overlap across sessions.','RF is provisional baseline; selected samples remain unchanged to avoid post-hoc selection by performance.','No chemical verification; no API or LLM experiment performed.','Old pilot is not comparable with these inputs; keep separate.']}
    save(out/'aggregation_report.json',report)
    manifest={'status':STATUS,'source_hashes_sha256':{x.name:sha(x) for x in (a.dataset,a.selection,a.prompt)},'output_hashes_sha256':{x.name:sha(x) for x in out.iterdir() if x.is_file()},'sample_count':5,'sensor_count_per_sample':10,'readings_total':300,'aggregation':METHOD,'validation':{'additivity_checks_all_samples_all_classes':135,'max_additivity_absolute_error':float(errs.max()),'negative_shap_count_selected':sum(len(rows[s]['negative_sensors']) for s in selected)},'limitations':report['limitations']}
    save(out/'validation_manifest_v2.json',manifest); print(json.dumps(report,indent=2)); print('Results:',out)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--dataset',type=Path,required=True); p.add_argument('--selection',type=Path,required=True);p.add_argument('--prompt',type=Path,required=True);p.add_argument('--out',type=Path,required=True);run(p.parse_args())
