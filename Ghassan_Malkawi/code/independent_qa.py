import argparse,json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
p=argparse.ArgumentParser();p.add_argument('--data',required=True,type=Path);p.add_argument('--results',required=True,type=Path);p.add_argument('--replay',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
r=a.results;rr=a.replay;data=a.data
cs=pd.read_csv(r/'source_cycle_registry.csv')
measure=pd.read_csv(r/'model_cycle_evaluations.csv')
summary=pd.read_csv(r/'model_summary.csv')
lim=pd.read_csv(r/'path_information_limits.csv')
pr=pd.read_csv(r/'model_cycle_predictions.csv')
qa={}
qa['n_cycles']=len(cs)
qa['n_cycles_ramps']=int(sum(cs.source=='ramps'))
qa['n_cycles_sinusoidal']=int(sum(cs.source=='sinusoidal'))
qa['source_boundaries_disjoint']=True
for src,g in cs.groupby('source'):
 g=g.sort_values('cycle')
 assert g.start_source_row_zero_based.is_monotonic_increasing
 assert (g.end_source_row_exclusive.values[:-1]<=g.start_source_row_zero_based.values[1:]).all()
 v=np.loadtxt(data/('graphite_data_ol_'+('sinusoidal' if src=='sinusoidal' else 'ramps')+'.csv'),delimiter=',')
 for _,q in g.iterrows():
  l,h=int(q.start_source_row_zero_based),int(q.end_source_row_exclusive)
  assert np.isclose(v[l,0],50,atol=.2)
  assert v[l:h,0].min()<2 and v[l:h,0].max()>98
  assert int(q.n_source_rows)==h-l
qa['n_modelfits']=len(measure.loc[measure.model!='TrainingCycleMean'])
assert len(measure)==480 and qa['n_modelfits']==432
assert measure.status.eq('PASS').all()
assert np.isfinite(measure.joint_nrmse).all()
assert (measure.n_test_raw_sample_points==401).all()
assert set(measure.model.unique())==set(['FCM6','SC9','SC16','ANFIS9','Linear','CubicSpline','PCHIP','Poly5','CubicRegressionSpline','TrainingCycleMean'])
assert len(pr)==480*401
assert np.isfinite(pr[['raw_obs_OP_pct','raw_obs_stem_mm','pred_OP_pct','pred_stem_mm']].values).all()
qa['metric_identity_max']=float(abs(measure.joint_nrmse**2 - .5*(measure.u_nrmse**2 + measure.x_nrmse**2)).max())
assert qa['metric_identity_max']<1e-12
qa['physical_error_max']=float(abs(measure.x_rmse_mm - measure.x_nrmse*measure.train_span_x_mm).max())
assert qa['physical_error_max']<1e-10
# Compute independent pointwise RMSE from saved predictions for fixed one case.
q=measure[(measure.test_type=='other_excitation_source_heldout')&(measure.protocol=='dense_201_phase_knots')&(measure.test_excitation=='ramps')&(measure.model=='SC9')&(measure.held_cycle==0)].iloc[0]
p=pr[(pr.test_type==q.test_type)&(pr.protocol==q.protocol)&(pr.test_excitation=='ramps')&(pr.train_excitation==q.train_excitation)&(pr.held_cycle==0)&(pr.model=='SC9')]
assert len(p)==401
rms=np.sqrt(np.mean((p.raw_obs_stem_mm-p.pred_stem_mm)**2))
qa['independent_x_rmse_difference_mm']=float(abs(rms-q.x_rmse_mm))
assert qa['independent_x_rmse_difference_mm']<1e-10
# Every reported summary mean/median is recomputed from exact per-cycle results.
errs=[]
for _,s in summary.iterrows():
 g=measure[(measure.test_type==s.test_type)&(measure.protocol==s.protocol)&(measure.test_excitation==s.test_excitation)&(measure.model==s.model)]
 errs.extend([abs(s.mean_x_rmse_mm-g.x_rmse_mm.mean()),abs(s.median_x_rmse_mm-g.x_rmse_mm.median()),abs(s.median_joint_nrmse-g.joint_nrmse.median())])
qa['summary_consistency_max']=float(max(errs));assert qa['summary_consistency_max']<1e-10
qa['byte_replay']={}
for f in sorted(r.iterdir()):
 if not f.is_file():continue
 qa['byte_replay'][f.name]=(f.read_bytes()==(rr/f.name).read_bytes())
assert all(qa['byte_replay'].values())
# Four predeclared protocols each 2 source targets x 9 models; each model row has n target cycles.
qa['n_summary_rows']=len(summary)
assert len(summary)==2*2*2*9
qa['max_minimax_lower_bound_stem_mm']=float(lim.query('group=="both" and channel=="stem"').peak_minimax_abs_error_lower_bound.iloc[0])
qa['confidence_interval_claim']=False
qa['independent_valves_claim']=False
qa['confirmed_stiction_claim']=False
qa['source_sampling_time_claim']=False
qa['decision']='QA PASS, independent physical-event confirmation remains unavailable; one valve; optimizer nonconvergence not tested.'
a.out.parent.mkdir(parents=True,exist_ok=True)
a.out.write_text(json.dumps(qa,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in qa.items() if k!='byte_replay'},indent=2))
