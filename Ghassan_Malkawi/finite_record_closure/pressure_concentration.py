"""Post-hoc descriptive aggregation of the locked R47 40-case score table.
No fitting, raw measurement ingestion, tuning, or case exclusion from primary result.
Usage: python pressure_concentration.py path/to/matched_case_scores_40.csv output_dir
"""
import csv, json, hashlib, sys, math
from pathlib import Path
from statistics import mean
from collections import defaultdict
source=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
rows=list(csv.DictReader(source.open()))
methods=['Linear interpolation','RBF: Phase','RBF: + Command summary','RBF: + Command history','RBF: + Measured pressure']
key=lambda r:(r['protocol'],r['source'],r['target'])
s='source_held_rmse_mm'; t='target_matched_held_rmse_mm'; h=methods[3]; p=methods[4]
cases=defaultdict(dict)
for r in rows:
    k=key(r); m=r['method']; assert m in methods and m not in cases[k]
    vals=(float(r[s]),float(r[t])); assert all(math.isfinite(v) and v>=0 for v in vals)
    cases[k][m]=vals
assert len(rows)==40 and len(cases)==8 and all(set(d)==set(methods) for d in cases.values())
assert set(k[0] for k in cases)=={'ident_wn','ident_S','assinatura','teste_min_max'}
assert all({(k[1],k[2]) for k in cases if k[0]==q}=={('grafite','teflon'),('teflon','grafite')} for q in set(k[0] for k in cases))
result=[]
for k,d in sorted(cases.items()):
    bests=min(d[m][0] for m in methods); bestt=min(d[m][1] for m in methods)
    result.append(dict(program=k[0],source=k[1],target=k[2],source_history_rmse_mm=d[h][0],source_pressure_rmse_mm=d[p][0],source_reduction_mm=d[h][0]-d[p][0],target_history_rmse_mm=d[h][1],target_pressure_rmse_mm=d[p][1],target_reduction_mm=d[h][1]-d[p][1],source_minimum=';'.join(m for m in methods if d[m][0]==bests),target_minimum=';'.join(m for m in methods if d[m][1]==bestt)))
wn=[r for r in result if r['program']=='ident_wn']; rest=[r for r in result if r['program']!='ident_wn']; a=sum(r['source_reduction_mm'] for r in result); b=sum(r['source_reduction_mm'] for r in wn); assert a>0
m0=mean(r['source_history_rmse_mm'] for r in rest); m1=mean(r['source_pressure_rmse_mm'] for r in rest)
q=dict(input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),rows=40,directed_cases=8,source_net_sum_reduction_mm=a,ident_wn_net_sum_reduction_mm=b,ident_wn_share_percent=100*b/a,all_source_history_mean_mm=mean(r['source_history_rmse_mm'] for r in result),all_source_pressure_mean_mm=mean(r['source_pressure_rmse_mm'] for r in result),all_source_reduction_percent=100*a/sum(r['source_history_rmse_mm'] for r in result),other_six_history_mean_mm=m0,other_six_pressure_mean_mm=m1,other_six_relative_reduction_percent=100*(1-m1/m0),source_improved=sum(r['source_reduction_mm']>0 for r in result),target_improved=sum(r['target_reduction_mm']>0 for r in result),target_mean_change_mm=-mean(r['target_reduction_mm'] for r in result),linear_source_minima=sum(r['source_minimum']=='Linear interpolation' for r in result),linear_target_minima=sum(r['target_minimum']=='Linear interpolation' for r in result),linear_minimum_scope='Five methods in matched information diagnostic; not the nine-model benchmark.',note='Net sum of within-case RMSE reductions, not an allocation of squared error. Six-case calculation is a post-hoc sensitivity; all eight primary cases retained; correlated records of two devices.')
assert q['source_improved']==7 and q['target_improved']==4 and q['linear_source_minima']==7 and q['linear_target_minima']==2
assert wn[0]['target_reduction_mm']<0 and wn[1]['target_reduction_mm']>0
with (out/'pressure_by_case.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
(out/'pressure_summary.json').write_text(json.dumps(q,indent=2)+'\n')
print(json.dumps(q,indent=2))
