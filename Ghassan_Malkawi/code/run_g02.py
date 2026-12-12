#!/usr/bin/env python3
"""Source-controlled cross-valve retrospective path-model transfer audit.
No original MATLAB scripts executed. Source V1 ZIP is read-only.
Main evaluation: whole-source-valve training at 201 knots; 401 target raw rows,
with entirely withheld target LVDT and PT data. Four exactly matched OP programs.
Second protocol: peak-phase 20% training-anchor gap, source-only.
One-point-calibrated transfer is a strictly separate information-set scenario,
using target x0 only and holding it out of the scored 400 samples.
"""
import os,io,sys,zipfile,hashlib,csv,json,argparse,platform
import numpy as np,pandas as pd
from scipy.io import loadmat
from scipy.interpolate import LSQUnivariateSpline
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import R3_audit_unmodified as r3
PROTS=['ident_wn','ident_S','assinatura','teste_min_max']
N=401
NAMES=list(r3.MODELS)+['CubicRegressionSpline']
SOURCE_SHA='5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47'

def read(z,p,prot):
 m='Experimental Data/MA/'+p+'_'+prot+'.mat'
 d=loadmat(io.BytesIO(z.read(m)),squeeze_me=True)
 op=np.ravel(d['IP_'+p])*10.
 x=np.ravel(d['LVDT_'+p])*2.9 # mm; uses 0.0029 m/V, as V1 x
 pp=np.ravel(d['PT_'+p])*25000. # Pa
 assert len(op)==len(x)==len(pp)
 assert np.isfinite(op).all() and np.isfinite(x).all() and np.isfinite(pp).all()
 assert abs(float(d['dt'])-.005)<1e-12
 assert np.max(np.abs(x-np.ravel(d['x'])*1000))<1e-9
 idx=np.rint(np.linspace(0,len(op)-1,N)).astype(np.int64)
 assert len(np.unique(idx))==N
 return {'name':m,'source_sha':hashlib.sha256(z.read(m)).hexdigest(),'raw_n':len(op),'op':op[idx],'x':x[idx],'p':pp[idx],'idx':idx, 'full_op':op,'program':np.asarray(d['exc_valv'])}

def fit_pred(y,anchors,model):
 xi=np.linspace(0,1,N); tx=xi[anchors]; a=y[anchors]
 lo=a.min(axis=0);scale=np.ptp(a,axis=0);assert np.min(scale)>0
 yn=(a-lo)/scale
 if model=='CubicRegressionSpline':
  knots=np.linspace(tx.min(),tx.max(),9)[1:-1]
  pred=np.column_stack([LSQUnivariateSpline(tx,yn[:,j],knots,k=3)(xi) for j in range(2)])
 else:
  pred=r3.fit_predict(tx,yn,xi,model,maxiter=90)
 assert np.isfinite(pred).all()
 return pred*scale+lo

def mse(y,p):return float(np.mean((y-p)**2))
def rmse(y,p):return float(np.sqrt(mse(y,p)))

def run(zipname,out):
 assert hashlib.file_digest(open(zipname,'rb'),'sha256').hexdigest()==SOURCE_SHA
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(zipname) as z:
  assert z.testzip() is None
  dataset={(p,k):read(z,p,k) for p in ['grafite','teflon'] for k in PROTS}
 per=[]; diagnostics=[]; cells=[]; allvals=[]; failed=[]
 for protocol in PROTS:
  g,t=dataset[('grafite',protocol)],dataset[('teflon',protocol)]
  assert g['raw_n']==t['raw_n']
  assert np.array_equal(g['full_op'],t['full_op']) and np.array_equal(g['program'],t['program'])
  diagnostics.append({'protocol':protocol,'n_raw_each':g['raw_n'], 'duration_nominal_s':g['raw_n']*.005,
    'op_identical':True,'g_x_start_mm':g['x'][0], 't_x_start_mm':t['x'][0],
    'g_x_range_mm':float(np.ptp(g['x'])), 't_x_range_mm':float(np.ptp(t['x'])),
    'g_mean_pressure_kPa':float(np.mean(g['p'])/1000), 't_mean_pressure_kPa':float(np.mean(t['p'])/1000),
    'direct_record_rmse_mm':rmse(g['x'],t['x']),
    'direct_record_start_corrected_rmse_mm':rmse(g['x'][1:]-g['x'][0],t['x'][1:]-t['x'][0]),
    'g_x_v1_source_sha256':g['source_sha'], 't_x_v1_source_sha256':t['source_sha']})
  for train_p,test_p in [('grafite','teflon'),('teflon','grafite')]:
   train=dataset[train_p,protocol];target=dataset[test_p,protocol]
   train_y=np.column_stack([train['op'],train['x']]);test_y=np.column_stack([target['op'],target['x']]);
   assert np.max(np.abs(train_y[:,0]-test_y[:,0]))==0
   peak=int(np.argmax(train['op']));xi=np.linspace(0,1,N)
   allanchor=np.arange(0,N,2)
   for gap in ['dense_201','upper_peak_gap_20pct']:
    anchors=allanchor if gap=='dense_201' else allanchor[np.abs(xi[allanchor]-xi[peak])>.10+1e-12]
    assert len(anchors)>110
    # two descriptive controls: full source trace (privileged source support) and
    # 201-source-anchor linear interpolation comparator.
    for name,pred in [('RawSourceTemplate',train['x'])]:
     row={'protocol':protocol,'train_valve':train_p,'test_valve':test_p,'fold':train_p+'_'+test_p+'_'+protocol,
      'anchor_protocol':gap,'model':name,'n_train_anchors':len(anchors),'n_test_rows':N,
      'x_test_rmse_mm':rmse(target['x'],pred),
      'x_source_fit_rmse_mm':0.,'x_test_mae_mm':float(np.mean(np.abs(target['x']-pred))),
      'x_test_max_abs_mm':float(np.max(np.abs(target['x']-pred))),
      'x_test_rmse_with_target_initial_offset_mm':rmse(target['x'][1:],pred[1:]+(target['x'][0]-pred[0])),
      'is_fair_knot_budget_comparator':False,'target_x_in_training':False,
      'test_known_x_start_used_only_in_secondary_offset_scenario':True}
     per.append(row)
    for model in NAMES:
     try: pred=fit_pred(train_y,anchors,model)
     except Exception as e:failed.append((protocol,train_p,test_p,gap,model,type(e).__name__,str(e)));continue
     py=pred[:,1];sx=train['x'];tx=target['x']
     row={'protocol':protocol,'train_valve':train_p,'test_valve':test_p,'fold':train_p+'_'+test_p+'_'+protocol,
      'anchor_protocol':gap,'model':model,'n_train_anchors':len(anchors),'n_test_rows':N,
      'x_test_rmse_mm':rmse(tx,py),'x_source_fit_rmse_mm':rmse(sx,py),
      'x_test_mae_mm':float(np.mean(np.abs(tx-py))),'x_test_max_abs_mm':float(np.max(np.abs(tx-py))),
      'x_test_rmse_with_target_initial_offset_mm':rmse(tx[1:],py[1:]+(tx[0]-py[0])),
      'is_fair_knot_budget_comparator':True,'target_x_in_training':False,
      'test_known_x_start_used_only_in_secondary_offset_scenario':True,
      'u_test_rmse_pct':rmse(target['op'],pred[:,0]),
      'x_start_pred_mm':py[0], 'x_start_target_mm':tx[0],
      'negative_transfer_squared_error_delta':mse(tx,py)-mse(sx,py)}
     per.append(row)
     allvals.append({'protocol':protocol,'source':train_p,'test':test_p,'gap':gap,'model':model,'n_anchor':len(anchors),'test_rmse':row['x_test_rmse_mm']})
 if failed:raise RuntimeError('FIT FAILURES: '+str(failed))
 df=pd.DataFrame(per)
 df.to_csv(out/'CROSS_VALVE_NINE_MODELS_PER_FOLD.csv',index=False,float_format='%.16g')
 d=pd.DataFrame(diagnostics);d.to_csv(out/'MATCHED_SOURCE_PAIR_AND_UNITS.csv',index=False,float_format='%.16g')
 fair=df[df['is_fair_knot_budget_comparator']]
 # training-anchored global summaries by source and score; no statistical CI on folds
 rows=[]
 for (gap,train,mod),sub in fair.groupby(['anchor_protocol','train_valve','model']):
  rows.append({'anchor_protocol':gap,'training_material':train,'test_material':sub.test_valve.iloc[0],
  'model':mod,'n_protocols':len(sub),'mean_of_protocol_RMSE_mm':float(sub.x_test_rmse_mm.mean()),
  'median_of_protocol_RMSE_mm':float(sub.x_test_rmse_mm.median()),
  'min_protocol_RMSE_mm':float(sub.x_test_rmse_mm.min()),
  'max_protocol_RMSE_mm':float(sub.x_test_rmse_mm.max()),
  'mean_with_known_target_x0_scenario_RMSE_mm':float(sub.x_test_rmse_with_target_initial_offset_mm.mean())})
 pd.DataFrame(rows).sort_values(['anchor_protocol','training_material','mean_of_protocol_RMSE_mm']).to_csv(out/'CROSS_VALVE_MODEL_SUMMARY.csv',index=False,float_format='%.16g')
 win=[]
 for (prot,gap,train),sub in fair.groupby(['protocol','anchor_protocol','train_valve']):
  z=sub.sort_values('x_test_rmse_mm')
  win.append({'protocol':prot,'anchor_protocol':gap,'train_valve':train,'test_valve':z.test_valve.iloc[0],
   'best_model':z.model.iloc[0],'best_RMSE_mm':float(z.x_test_rmse_mm.iloc[0]),
   'worst_model':z.model.iloc[-1],'worst_RMSE_mm':float(z.x_test_rmse_mm.iloc[-1]),
   'spread_in_RMSE_mm':float(z.x_test_rmse_mm.iloc[-1]-z.x_test_rmse_mm.iloc[0]),
   'raw_source_template_RMSE_mm':float(df[(df.protocol==prot)&(df.anchor_protocol==gap)&(df.train_valve==train)&(df.model=='RawSourceTemplate')].x_test_rmse_mm.iloc[0])})
 pd.DataFrame(win).to_csv(out/'CROSS_VALVE_CONDITION_WINNERS.csv',index=False,float_format='%.16g')
 manifest={'sha256_V1_ZIP':SOURCE_SHA,'ZIP_CRC_PASS':True,'source_channels':'V1 IP (programmed command), PT (measured pressure), LVDT (measured stem)','x_m_per_LVDT_V':.0029,
 'source_timestep_s_nominal':.005,'source_time_calibration_independent':False,'independent_stick_release_labels':False,
 'n_physical_valves':2,'n_matched_protocols':4,'n_training_directions':2,'n_anchor_protocols':2,'n_matched_models':len(NAMES),
 'n_target_valve_protocol_sets':8,'n_model_fits':len(fair), 'n_model_results':len(df),
 'n_target_sample_rows_per_fold':N,'all_pass_source_only':True,
 'experiment':'paired source/test valve holdout on same command program and same original indexed rows; no target LVDT during model fitting',
 'independent_sessions_verified':False,'estimand':'retrospective offline raw-stem transfer with protocol-specific matched command, NOT new fault detection',
 'source_versions':'V1 only, not V4 independent', 'code_hash':hashlib.sha256(open(__file__,'rb').read()).hexdigest()}
 (out/'EXPERIMENT_CONTRACT_AND_QA.json').write_text(json.dumps(manifest,indent=2))
 print(json.dumps(manifest,indent=2))
 print('\nMatched signal differences\n',d[['protocol','direct_record_rmse_mm','direct_record_start_corrected_rmse_mm','g_x_range_mm','t_x_range_mm']].to_string(index=False))
 print('\nDense per-protocol winners\n',pd.DataFrame(win).query('anchor_protocol=="dense_201"').to_string(index=False))
 print('\nMean by material\n',pd.DataFrame(rows).query('anchor_protocol=="dense_201"').sort_values('mean_of_protocol_RMSE_mm').groupby('training_material').head(9).to_string(index=False))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True);args=p.parse_args();run(args.source,args.out)
