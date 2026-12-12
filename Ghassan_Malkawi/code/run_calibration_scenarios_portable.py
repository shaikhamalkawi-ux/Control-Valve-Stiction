#!/usr/bin/env python3
"""Portable, source-gated exploratory LVDT-scale sensitivity audit for 56H7 R32.
Do not interpret 24.25/29 as an authorized PTFE sensor calibration.
The only recorded/raw-score baseline uses source V1 29 mm / 10 V for both valves.
"""
import argparse, os,sys,csv,hashlib,json,zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)

SOURCE_SHA='5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47'
SCEN={
 'V1_source_as_published':{'grafite':1.,'teflon':1.},
 'Graphite_28p58_over_29_ONLY':{'grafite':28.58/29.,'teflon':1.},
 'PTFE_24p25_over_29_ONLY_NOT_CALIBRATED':{'grafite':1.,'teflon':24.25/29.},
 'Both_source_range_hypotheses_NOT_CALIBRATED':{'grafite':28.58/29.,'teflon':24.25/29.}}
C={'Linear','CubicSpline','PCHIP','Poly5','CubicRegressionSpline'}

def run(args):
 sys.path.insert(0,str(Path(args.code_dir).resolve()))
 import run_g02 as g02
 path=Path(args.source); dest=Path(args.out);dest.mkdir(parents=True,exist_ok=True)
 assert hashlib.sha256(path.read_bytes()).hexdigest()==SOURCE_SHA,'Original V1 source ZIP SHA mismatch'
 assert g02.SOURCE_SHA==SOURCE_SHA and len(g02.NAMES)==9,'G02 model or source identity mismatch'
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  data={(p,k):g02.read(z,p,k) for p in ['grafite','teflon'] for k in g02.PROTS}
 assert all(np.array_equal(data[('grafite',p)]['op'],data[('teflon',p)]['op']) for p in g02.PROTS)
 ref=pd.read_csv(args.baseline)
 rows=[]; max_err=0.; n=0
 for prot in g02.PROTS:
  for train,test in [('grafite','teflon'),('teflon','grafite')]:
   tr=data[(train,prot)];te=data[(test,prot)]
   inp=np.column_stack((tr['op'],tr['x']))
   for model in g02.NAMES:
    pred=g02.fit_pred(inp,np.arange(0,401,2),model)[:,1]
    err=np.sqrt(np.mean((pred-te['x'])**2))
    subset=ref[(ref.protocol==prot)&(ref.train_valve==train)&(ref.test_valve==test)&(ref.anchor_protocol=='dense_201')&(ref.model==model)]
    assert len(subset)==1,(prot,train,test,model)
    diff=abs(err-float(subset.x_test_rmse_mm.iloc[0]));max_err=max(max_err,diff)
    assert diff<5e-7,(model,prot,diff)
    for name,fac in SCEN.items():
     val=float(np.sqrt(np.mean((pred*fac[train]-te['x']*fac[test])**2)))
     rows.append({'scenario':name,'protocol':prot,'direction':'Graphite→PTFE' if train=='grafite' else 'PTFE→Graphite',
      'train_valve':train,'test_valve':test,'model':model,'rmse_mm':val})
    n+=1
 assert n==72 and len(rows)==288
 df=pd.DataFrame(rows)
 df.to_csv(dest/'DENSE_CALIBRATION_SCENARIO_288_MODEL_SCORES.csv',index=False,float_format='%.15g')
 winners=[]
 for (scenario,prot,direction),group in df.groupby(['scenario','protocol','direction']):
  conv=group[group.model.isin(C)].sort_values(['rmse_mm','model']).iloc[0]
  fuzzy=group[~group.model.isin(C)].sort_values(['rmse_mm','model']).iloc[0]
  winners.append({'scenario':scenario,'protocol':prot,'direction':direction,
    'best_conventional':conv.model,'conventional_rmse_mm':conv.rmse_mm,
    'best_fuzzy':fuzzy.model,'fuzzy_rmse_mm':fuzzy.rmse_mm,
    'fuzzy_minus_conventional_mm':fuzzy.rmse_mm-conv.rmse_mm,'fuzzy_win':bool(fuzzy.rmse_mm<conv.rmse_mm)})
 w=pd.DataFrame(winners).sort_values(['scenario','protocol','direction'])
 w.to_csv(dest/'DENSE_CALIBRATION_SCENARIO_32_GROUP_WINNERS.csv',index=False,float_format='%.15g')
 qa={'replayed_baseline_dense_scores':72,'maximum_abs_reproduction_error_mm':float(max_err),
  'scenario_scores':len(df),'scenario_groups':len(w),
  'winner_counts':{k:{'conventional':int((~g.fuzzy_win).sum()),'fuzzy':int(g.fuzzy_win.sum())} for k,g in w.groupby('scenario')},
  'original_source_verified_SHA256':SOURCE_SHA,
  'meaning':'Hypothetical sensor-scale tests only; PTFE calibration and independent stick/release labels are NOT verified.',
  'target_stem_in_training':False,'n_independent_physical_valves':2}
 assert sorted((x['conventional'],x['fuzzy']) for x in qa['winner_counts'].values())==[(7,1),(7,1),(8,0),(8,0)]
 (dest/'CALIBRATION_SCENARIO_QA.json').write_text(json.dumps(qa,indent=2)+'\n')
 print(json.dumps(qa,indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('--source',required=True,help='Original Marques Experimental Data.zip V1')
 p.add_argument('--code-dir',required=True,help='Directory containing original G02 run_g02.py and R3_audit_unmodified.py')
 p.add_argument('--baseline',required=True,help='Original G02 160-score CSV (not R32 output)')
 p.add_argument('--out',required=True)
 run(p.parse_args())
