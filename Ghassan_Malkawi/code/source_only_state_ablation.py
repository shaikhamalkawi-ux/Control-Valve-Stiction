#!/usr/bin/env python3
"""Exploratory, source-only, held-material OP/pressure/branch ablation.
Separate information sets; not a causal/real-time fuzzy method or a primary benchmark.
Same training pool: 4 source protocol records, sampled uniformly to 801 raw rows
from each for tractability; separate 401 raw target rows per protocol.
No target x used for training, scaling, decisions or hyperparameters.
"""
import argparse,zipfile,hashlib,io,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.io import loadmat
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)
parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--out',required=True);args=parser.parse_args()
SOURCE=args.source; DIR=Path(args.out);DIR.mkdir(parents=True,exist_ok=True)
with open(SOURCE,'rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()=='5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47'
PROTS=['ident_wn','ident_S','assinatura','teste_min_max']
FEAT={'OP':['op'], 'OP_direction':['op','direction'], 'OP_PT':['op','pressure'], 'OP_PT_direction':['op','pressure','direction']}

def mkd(d,k):
 op=np.asarray(d['IP_'+k]).ravel()*10
 x=np.asarray(d['LVDT_'+k]).ravel()*2.9
 p=np.asarray(d['PT_'+k]).ravel()*25000
 sign=np.sign(np.r_[0.,np.diff(op)])
 return {'op':op, 'pressure':p, 'direction':sign, 'x':x}

def data(d,indices,keys):return np.column_stack([d[k][indices] for k in keys])
with zipfile.ZipFile(SOURCE) as z:
 S={}
 for mat in ['grafite','teflon']:
  for prot in PROTS:
   d=loadmat(io.BytesIO(z.read(f'Experimental Data/MA/{mat}_{prot}.mat')),squeeze_me=True)
   S[(mat,prot)]=mkd(d,mat)
   assert np.all(np.isfinite(S[(mat,prot)]['x']))
for proto in PROTS:
 assert np.array_equal(S[('grafite',proto)]['op'],S[('teflon',proto)]['op'])
results=[];warnings=[]
for origin,dest in [('grafite','teflon'),('teflon','grafite')]:
 for features,keys in FEAT.items():
  xtrain=[];ytrain=[]
  for prot in PROTS:
   s=S[(origin,prot)];idx=np.rint(np.linspace(0,len(s['x'])-1,801)).astype(int)
   assert len(np.unique(idx))==801
   xtrain.append(data(s,idx,keys));ytrain.append(s['x'][idx]);
  X=np.vstack(xtrain);y=np.hstack(ytrain)
  for modelname in ['ridge_1p0','HGB_15leaf_120iter']:
   if modelname=='ridge_1p0':m=make_pipeline(StandardScaler(),Ridge(alpha=1.0))
   else:m=HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=15,learning_rate=.08,l2_regularization=1.0,random_state=20261211)
   m.fit(X,y)
   # no target x used even to select hyperparameters
   for prot in PROTS:
    s=S[(dest,prot)];ix=np.rint(np.linspace(0,len(s['x'])-1,401)).astype(int)
    ytest=s['x'][ix];p=m.predict(data(s,ix,keys));
    results.append({'train_valve':origin,'test_valve':dest,'protocol':prot,'training_rows':len(y),'target_rows':len(ix),
      'features':features,'model':modelname,'stem_rmse_mm':float(np.sqrt(np.mean((ytest-p)**2))),
      'stem_mae_mm':float(np.mean(np.abs(ytest-p))),'test_x_in_training':False,'target_pressure_available':('pressure' in keys),
      'not_causal_diagnostic':True})
df=pd.DataFrame(results)
df.to_csv(DIR/'EXPLORATORY_EQUAL_INFO_ABLATION_PER_PROTOCOL.csv',index=False)
agg=(df.groupby(['train_valve','test_valve','features','model']).stem_rmse_mm.agg(['mean','median','min','max']).reset_index())
agg.to_csv(DIR/'EXPLORATORY_EQUAL_INFO_ABLATION_SUMMARY.csv',index=False)
print(df.pivot_table(index=['train_valve','test_valve','model'],columns='features',values='stem_rmse_mm',aggfunc='mean').to_string())
print('WARN: information sets differ; no target-stem labels; nominal recorder lag unknown; pressure may be downstream feedback')
