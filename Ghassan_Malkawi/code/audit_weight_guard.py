"""Numerical guard audit, no change to fitted models or locked predictions."""
from pathlib import Path
import argparse,hashlib,sys,zipfile,io,json
import numpy as np,pandas as pd
from scipy.special import logsumexp
import R3_audit_unmodified as r3
import run_g02 as g02
root=Path(__file__).resolve().parents[1]; rows=[]
parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--out',required=True,type=Path);args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
with open(args.source,'rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==g02.SOURCE_SHA
def calc(label,fit_x,fit_y,eval_x,eval_y,model,maxiter=90,mm_scale=1):
    c,s,b=r3.fuzzy(fit_x,fit_y,model,maxiter=maxiter)
    a=-((eval_x[:,None]-c)/s)**2
    den=np.exp(a).sum(axis=1);w_sum=den/(den+r3.EPS)
    stable_w=np.exp(a-logsumexp(a,axis=1,keepdims=True));exact=np.stack([stable_w*eval_x[:,None],stable_w],axis=2).reshape(len(eval_x),-1)@b
    old=r3.design(eval_x,c,s)@b
    rows.append(dict(test=label,model=model,min_raw_activation_sum=float(den.min()),min_guarded_weight_sum=float(w_sum.min()),max_abs_normalized_channel_prediction_shift=float(np.max(abs(exact-old))*mm_scale),locked_joint_rmse=float(np.sqrt(np.mean((old-eval_y)**2))),same_coeff_exact_normalization_joint_rmse=float(np.sqrt(np.mean((exact-eval_y)**2)))))
raw=pd.read_csv(root/'evidence/nominal_generator.csv').iloc[:201][['u_controller_pct','x_valve_pct']].to_numpy();xi=np.linspace(0,1,201)
for prot,idx,tr,te in r3.partitions(201):
    lo=raw[tr].min(0);sc=np.ptp(raw[tr],axis=0); y=(raw-lo)/sc
    for m in r3.MODELS[:4]:calc(f'nominal_{prot}_{idx}',xi[tr],y[tr],xi[te],y[te],m)
with zipfile.ZipFile(args.source) as z:
    vals={(v,p):g02.read(z,v,p) for p in g02.PROTS for v in ['grafite','teflon']}
xi=np.linspace(0,1,401);anchors=np.arange(0,401,2)
for p in g02.PROTS:
 for s,t in [('grafite','teflon'),('teflon','grafite')]:
    src=vals[s,p];tar=vals[t,p];y=np.column_stack([src['op'],src['x']]);yy=np.column_stack([tar['op'],tar['x']]);peak=np.argmax(src['op'])
    for reg,a in [('dense',anchors),('gap',anchors[np.abs(xi[anchors]-xi[peak])>.10+1e-12])]:
        lo=y[a].min(0);sc=np.ptp(y[a],axis=0);z=(y-lo)/sc;zz=(yy-lo)/sc
        for m in r3.MODELS[:4]:calc(f'V1_{p}_{s}_{reg}',xi[a],z[a],xi,zz,m)
r=pd.DataFrame(rows);r.to_csv(args.out/'weight_guard_diagnostic.csv',index=False,float_format="%.17g");print(r.sort_values('min_guarded_weight_sum').head(12).to_string(index=False)); print('records',len(r),'sum_dev>1e-6',sum(r.min_guarded_weight_sum<1-1e-6),'max_shift',r.max_abs_normalized_channel_prediction_shift.max())
