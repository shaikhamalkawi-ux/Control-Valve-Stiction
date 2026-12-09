'''Supplementary numerical, source-admission and external trajectory audits. Run after audit.py.
Usage: python supplementary.py INPUT_DIRECTORY RESULT_DIRECTORY
INPUT_DIRECTORY contains original submission and the source archives; raw third-party data are not redistributed.
'''
import sys,os,re,io,zipfile,hashlib, pathlib
from pathlib import Path
import numpy as np,pandas as pd,h5py
from scipy.interpolate import LSQUnivariateSpline
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)
import audit
root=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
work=out/'_tmp';work.mkdir(exist_ok=True)
z=zipfile.ZipFile(root/'Control_Valve_Stiction_FINAL.zip')
df=pd.read_csv(io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith('/control_valve_stiction_choudhury_S3_J1.csv')))))
sums=z.read(next(n for n in z.namelist() if n.endswith('/SHA256SUMS.txt'))).decode()
with zipfile.ZipFile(root/'SISO_datasets.zip') as a:
    a.extract('SISO-SAMP.h5',work)

# Verify all acquired archives and original manifest before using content.
from pathlib import Path
manifest=[]
for pth in sorted(root.glob('*.zip')):
 with zipfile.ZipFile(pth) as a:
  bad=a.testzip()
  manifest.append(dict(name=pth.name,bytes=pth.stat().st_size,sha256=hashlib.sha256(pth.read_bytes()).hexdigest(),entries=len(a.infolist()),crc='PASS' if bad is None else f'FAIL:{bad}'))
print(pd.DataFrame(manifest).to_string(index=False))
pd.DataFrame(manifest).to_csv(out/'archive_integrity.csv',index=False)


checks=[]
prefix=z.namelist()[0].split('/')[0]+'/'
for line in sums.splitlines():
    m=re.match(r'([a-f0-9]{64})\s+(.+)$',line)
    if not m:continue
    h,n=m.groups()
    ok=(prefix+n in z.namelist() and hashlib.sha256(z.read(prefix+n)).hexdigest()==h)
    checks.append(dict(path=n,sha256=h,pass_check=ok))
pd.DataFrame(checks).to_csv(out/'original_manifest_verification.csv',index=False)

# Validate archived fixed-parameter reconstructions and numerical conditioning
x0=np.linspace(0,1,201)
raw=df[['u_controller_pct','x_valve_pct']].to_numpy()[:201]
# Preserve nominal scaling independently of per-window external scaling below.
nominal_lo=raw.min(0);nominal_span=np.ptp(raw,axis=0)
lo=nominal_lo;span=nominal_span;yy=(raw-nominal_lo)/nominal_span
saved=[]
savedpred=[]
prune=[]
for model,key in zip(audit.MODELS[:4],['Fig06_FCM6_Reconstruction.m','Fig10_SC9_Reconstruction.m','Fig08_SC16_Reconstruction.m','Fig13_ANFIS9_Reconstruction.m']):
 src=z.read(next(n for n in z.namelist() if n.endswith('/'+key))).decode()
 vals=lambda a: np.fromstring(a.replace(';',' ').replace('...',' '),sep=' ')
 c=vals(re.search(r'c\s*=\s*\[([^\]]+)\]',src).group(1));s=vals(re.search(r'\bs\s*=\s*\[([^\]]+)\]',src).group(1));B=vals(re.search(r'\bB\s*=\s*\[([^\]]+)\]',src).group(1)).reshape(-1,2)
 phi=audit.design(x0,c,s)
 pred=phi@B;pp=pred*span+lo
 m=audit.metrics(yy,pred)
 w=phi[:,1::2]
 W=np.exp(-.5*((x0[:,None]-c)/s)**2)
 off=np.linalg.norm(pred[0]-pred[-1])
 m.update(area_error_pct=100*abs(audit.area(*pp.T)-audit.area(*raw.T))/audit.area(*raw.T),closure_pct=100*off/np.sqrt(2),
          cond_design=np.linalg.cond(phi),cond_ridge=np.linalg.cond(phi.T@phi+1e-8*np.eye(phi.shape[1])),min_center_gap=np.diff(c).min(),max_abs_consequent=np.max(abs(B)),
          effective_rank=np.linalg.matrix_rank(phi),rule_count=len(c),endpoint_delta_u_span_points=(pp[-1,0]-pp[0,0]),endpoint_delta_x_span_points=(pp[-1,1]-pp[0,1]))
 saved.append(dict(model=model,**m))
 for i,val in enumerate(pp):savedpred.append(dict(model=model,index=i,u_pred=val[0],x_pred=val[1]))
 if model=='ANFIS9':
  print("ANFIS gaps",np.diff(c), 'w overlaps')
  for i in np.argsort(np.diff(c))[:3]:
   print(i+1,i+2,c[i],c[i+1],s[i],s[i+1],np.dot(W[:,i],W[:,i+1])/np.linalg.norm(W[:,i])/np.linalg.norm(W[:,i+1]))
  # descriptive sensitivity only: merge close neighboring pairs sequentially, refit consequents on full curve
  cs,ss=c.copy(),s.copy()
  for nr in (9,8,7,6):
   if nr<9:
    i=np.argmin(np.diff(cs));cs=np.r_[cs[:i],np.mean(cs[i:i+2]),cs[i+2:]];ss=np.r_[ss[:i],np.mean(ss[i:i+2]),ss[i+2:]]
   P=audit.design(x0,cs,ss);b=audit.fitcoef(x0,yy,cs,ss)
   prune.append(dict(model=model,rules=nr,condition=np.linalg.cond(P),**audit.metrics(yy,P@b)))
 # fixed premises ridge sensitivity not held-out
 for lam in (1e-10,1e-8,1e-6,1e-4):
  b=np.linalg.solve(phi.T@phi+lam*np.eye(phi.shape[1]),phi.T@yy)
  prune.append(dict(model=model,rules=len(c),ridge=lam,condition=np.linalg.cond(phi.T@phi+lam*np.eye(phi.shape[1])),**audit.metrics(yy,phi@b)))
pd.DataFrame(saved).to_csv(out/'archived_descriptive_replay.csv',index=False)
pd.DataFrame(savedpred).to_csv(out/'archived_descriptive_predictions.csv',index=False)
pd.DataFrame(prune).to_csv(out/'ridge_and_merge_sensitivity.csv',index=False)
print(pd.DataFrame(saved).to_string(index=False))
print(pd.DataFrame(prune).tail(8).to_string(index=False))
# Independent archive inventory and external-record admission.
# For actual validation use the first 201 samples of each supplied regular SISO fragment
# and the first 201 consecutive samples of every daily DAMADICS record/actuator.
# This is a deterministic transfer check, not a fault-diagnosis label.
from datetime import datetime
siso_cases=[]
with h5py.File(work/'SISO-SAMP.h5','r') as f:
 for k in sorted(f.keys()):
  if k in ('info','general_info'):continue
  g=f[k]; cols=[b.decode() for b in g['block0_items'][:]]
  a=g['block0_values']
  r=dict(source='SISO-SAMP',case=k,available_rows=a.shape[0],columns=';'.join(cols),label='not provided',status='HOLD')
  if a.shape[0]>=201 and all(t in cols for t in ['Time','OP','MV']):
   v=a[:201,:]; timev=v[:,cols.index('Time')]; y=v[:,[cols.index('OP'),cols.index('MV')]]
   r.update(sample_step_min=float(np.diff(timev).min()),sample_step_max=float(np.diff(timev).max()),finite_rows=int(np.isfinite(y).all(1).sum()),op_range=float(np.ptp(y[:,0])),mv_range=float(np.ptp(y[:,1])))
   if np.isfinite(y).all() and np.isfinite(timev).all() and np.all(np.diff(timev)>0) and np.all(np.ptp(y,axis=0)>0):
    r['status']='admitted for measured-derived geometric check';siso_cases.append((r,y))
  siso_cases.append((r,None)) if r['status']=='HOLD' else None
dam_cases=[]
for path in sorted(root.glob('Lublin_all_data_part*.zip')):
 with zipfile.ZipFile(path) as a:
  for n in sorted(a.namelist()):
   if not n.endswith('.txt'):continue
   # Read entire file to verify dimensions and missingness for all 3 paired signals.
   dd=pd.read_csv(a.open(n),sep='\t',header=None,usecols=[0,5,6,21,22,27,28],na_values=['NaN'],dtype=float)
   for i,(op,mv) in enumerate([(5,6),(21,22),(27,28)],1):
    yy=dd[[op,mv]].to_numpy(); tt=dd[0].to_numpy()
    r=dict(source='DAMADICS',case=Path(n).stem+'_act'+str(i),available_rows=len(dd),columns=f'1;{op+1};{mv+1}',label='no f4 event in documented index',full_finite_pairs=int(np.isfinite(yy).all(1).sum()),status='HOLD')
    y=yy[:201];t=tt[:201]
    r.update(sample_step_min=float(np.diff(t).min()),sample_step_max=float(np.diff(t).max()),finite_rows=int(np.isfinite(y).all(1).sum()),op_range=float(np.ptp(y[:,0])),mv_range=float(np.ptp(y[:,1])))
    if len(y)==201 and np.isfinite(y).all() and np.all(np.diff(t)==1) and np.all(np.ptp(y,axis=0)>0):
     r['status']='admitted for measured geometric check';dam_cases.append((r,y))
    else:dam_cases.append((r,None))
cases=siso_cases+dam_cases
inv=pd.DataFrame([r for r,y in cases]);inv.to_csv(out/'external_admission.csv',index=False)
print(inv.groupby(['source','status']).size())
print('total days',len(set(r['case'].split('_')[0] for r,y in dam_cases)),'full paired rows',sum(r['full_finite_pairs'] for r,y in dam_cases))
print('siso records',len(siso_cases),'DAM',len(dam_cases))
# Additional fit comparator required by reviewer 2: fixed cubic regression spline (not interpolation).
from scipy.interpolate import LSQUnivariateSpline
def ppoly(x,y,q):
    # 7 equally spaced internal knots in training domain: 11 spline basis functions/channel.
    # deterministic and no held-out outcomes used.
    knots=np.linspace(x.min(),x.max(),9)[1:-1]
    return np.column_stack([LSQUnivariateSpline(x,y[:,j],knots,k=3)(q) for j in range(2)])
# Use same normalization, splits and optimization for external data. For each fixed first-window
# only the single common random split and center 60-sample block are used.
ext=[]
for r,y in cases:
 if y is None: continue
 n=len(y);xi=np.linspace(0,1,n)
 for protocol,rep,tr,te in [p for p in audit.partitions(n) if (p[0]=='random' and p[1]==0) or (p[0]=='block60' and p[1]==2)]:
  lo=y[tr].min(0);span=np.ptp(y[tr],axis=0)
  if not np.all(span>0):
   ext.append(dict(source=r['source'],case=r['case'],protocol=protocol,status='HOLD: zero training span'))
   continue
  yy=(y-lo)/span
  for model in audit.MODELS+['CubicRegressionSpline']:
   try:
    p=ppoly(xi[tr],yy[tr],xi[te]) if model=='CubicRegressionSpline' else audit.fit_predict(xi[tr],yy[tr],xi[te],model)
    ext.append(dict(source=r['source'],case=r['case'],protocol=protocol,model=model,status='evaluated',**audit.metrics(yy[te],p)))
   except (ValueError,np.linalg.LinAlgError) as e:
    ext.append(dict(source=r['source'],case=r['case'],protocol=protocol,model=model,status='HOLD: '+str(e)[:120]))
extdf=pd.DataFrame(ext);extdf.to_csv(out/'external_reconstruction_runs.csv',index=False)
summary=extdf[extdf.status=='evaluated'].groupby(['source','protocol','model']).agg(n=('nrmse','size'),median_nrmse=('nrmse','median'),mean_nrmse=('nrmse','mean'),median_x_nrmse=('x_nrmse','median')).reset_index()
summary.to_csv(out/'external_reconstruction_summary.csv',index=False)
print(summary.to_string(index=False))
print("holds:",extdf[extdf.status!='evaluated'].groupby(['source','protocol','status']).size())
# Additional tests: sensitivity to excitation/severity (refit on each known trajectory, no unseen prediction claim).
# Use the original Choudhury generator and a small, one-factor-at-a-time grid centred on the source benchmark.
# Distinct excitation forms are also used only to evaluate a fixed known-path model's non-transferability.
# Note initial condition applies to a lower reversal. Triangle starts at the lower reversal too.
tt=np.linspace(0,50,201)
settings=[
 ('source_S3_J1',3,1,20,'cosine'),
 ('S1_J0.5',1,.5,20,'cosine'),
 ('S5_J1',5,1,20,'cosine'),
 ('S3_J2',3,2,20,'cosine'),
 ('A10',3,1,10,'cosine'),
 ('A30',3,1,30,'cosine'),
 ('triangle',3,1,20,'triangle')
]
scenarios=[]
# baseline fixed ANFIS not used as causal model; compare an unchanged offline model on different phase-aligned demands
base_tr=next(p[2] for p in audit.partitions(201) if p[0]=='random' and p[1]==0)
base_lo=raw[base_tr].min(0);base_span=np.ptp(raw[base_tr],axis=0);base_y=(raw-base_lo)/base_span
for case,S,J,A,wave in settings:
    u=50-A*np.cos(2*np.pi*tt/50) if wave=='cosine' else 50-A+2*A*(1-abs(2*tt/50-1))
    xx,*_=audit.generate(u,S,J,.25); y=np.c_[u,xx]
    for protocol,rep,tr,te in [p for p in audit.partitions(201) if (p[0]=='random' and p[1]==0) or (p[0]=='block60' and p[1]==2)]:
        l=y[tr].min(0);s=np.ptp(y[tr],axis=0);Y=(y-l)/s
        for model in audit.MODELS+['CubicRegressionSpline']:
            pred=ppoly(x0[tr],Y[tr],x0[te]) if model=='CubicRegressionSpline' else audit.fit_predict(x0[tr],Y[tr],x0[te],model)
            scenarios.append(dict(case=case,S=S,J=J,A=A,waveform=wave,protocol=protocol,model=model,fit_scope='refit within each known trajectory',**audit.metrics(Y[te],pred)))
    # A frozen phase-only fit has no input for a new demand or S,J. Its nominal prediction can be
    # scored against the new trajectory but this is a falsification diagnostic, not a forecasting exercise.
    for model in audit.MODELS[:4]:
        pred=audit.fit_predict(x0[base_tr],base_y[base_tr],x0,model)*base_span+base_lo
        scenarios.append(dict(case=case,S=S,J=J,A=A,waveform=wave,protocol='frozen_phase_transfer',model=model,fit_scope='fixed nominal path (no access to new inputs)',**audit.metrics((y-y.min(0))/np.ptp(y,axis=0),(pred-y.min(0))/np.ptp(y,axis=0))))
sc=pd.DataFrame(scenarios);sc.to_csv(out/'operating_conditions.csv',index=False)
print(sc[sc.protocol=='random'].pivot(index='case',columns='model',values='nrmse').round(5).to_string())
print(sc[sc.protocol=='frozen_phase_transfer'].pivot(index='case',columns='model',values='x_nrmse').round(4).to_string())
# piecewise regression for all already locked synthetic partitions
rr=[]
for prot,rep,tr,te in audit.partitions(201):
 l=raw[tr].min(0);s=np.ptp(raw[tr],axis=0);Y=(raw-l)/s
 pred=ppoly(x0[tr],Y[tr],x0[te]);m=audit.metrics(Y[te],pred)
 rr.append(dict(protocol=prot,repeat=rep,model='CubicRegressionSpline',n_train=len(tr),n_test=len(te),**m,x_rmse_span_points=m['x_nrmse']*s[1],x_mae_span_points=m['x_nmae']*s[1],x_max_span_points=m['x_nmax']*s[1]))
reg=pd.DataFrame(rr);reg.to_csv(out/'cubic_regression_runs.csv',index=False)
print(reg.groupby('protocol').mean(numeric_only=True).round(6).to_string())
# Causal reference calibration on the original complete nominal cycle.
# Parameter pairs (S,J) are identifiable only through a finite-sample threshold interval
# plus D=(S-J)/2. Fit the existing state model, not a new fuzzy algorithm.
u0=raw[:,0]; xobs=raw[:,1]
# sticking reference is determined by reversals and zero-slope history only (not output).
_,_,refs,_,_=audit.generate(u0,3,1,.25)
exc=np.abs(u0-refs);br=np.unique(np.r_[0,exc,100.])
fit=[]
for a,b in zip(br[:-1],br[1:]):
 if b-a<=1e-10:continue
 S=(a+b)/2
 base=audit.generate(u0,S,S,.25)[0]
 # D=1 is affine basis (allow negative J only for basis calculation, never admissible fit).
 slope=audit.generate(u0,S,S-2,.25)[0]-base
 D=float(np.clip(slope@(xobs-base)/(slope@slope) if slope@slope else 0,0,S/2))
 pred=base+D*slope
 fit.append(dict(S_low=a,S_high=b,S_mid=S,D=D,J_mid=S-2*D,rmse=float(np.sqrt(np.mean((pred-xobs)**2)))))
fits=pd.DataFrame(fit);fits.to_csv(out/'state_calibration_grid.csv',index=False)
best=fits.loc[fits.rmse.idxmin()];print(best.to_dict())
# test same physical generator with new input shapes/amplitudes/periods; not a field prediction validation
state_results=[]
for case,A,T,wave in [('nominal',20,50,'cosine'),('A10',10,50,'cosine'),('A30',30,50,'cosine'),('T25',20,25,'cosine'),('T100',20,100,'cosine'),('triangle',20,50,'triangle')]:
 t=np.arange(0,T+.125,.25);q=t/T
 u=50-A*np.cos(2*np.pi*q) if wave=='cosine' else 50-A+2*A*(1-abs(2*q-1))
 x=audit.generate(u,3,1,.25)[0];rs=np.ptp(x)
 for which,S in [('calibrated_midpoint',float(best.S_mid)),('interval_lower',float(best.S_low)),('interval_upper_limit',np.nextafter(float(best.S_high),float(best.S_low))),('known_parameter_oracle',3.)]:
  D=1. if which=='known_parameter_oracle' else float(best.D);J=S-2*D
  xp=audit.generate(u,S,J,.25)[0]
  state_results.append(dict(case=case,amplitude=A,period=T,profile=wave,model=which,S=S,J=J,x_rmse_span_points=np.sqrt(np.mean((x-xp)**2)),x_nrmse=np.sqrt(np.mean((x-xp)**2))/rs))
 for model in audit.MODELS[:4]:
  p=audit.fit_predict(x0,(raw-nominal_lo)/nominal_span,q,model,250 if model=='ANFIS9' else 120)
  xp=p[:,1]*nominal_span[1]+nominal_lo[1]
  state_results.append(dict(case=case,amplitude=A,period=T,profile=wave,model='frozen_'+model,S=np.nan,J=np.nan,x_rmse_span_points=np.sqrt(np.mean((x-xp)**2)),x_nrmse=np.sqrt(np.mean((x-xp)**2))/rs))
stres=pd.DataFrame(state_results);stres.to_csv(out/'causal_reference_test.csv',index=False)
print(stres.pivot(index='case',columns='model',values='x_nrmse').round(6).to_string())
# Additional protocol-consistent noise-only regression and test-noise-only assessments.
noisep=pd.read_csv(out/'noise_runs.csv')
more=[]
for prot,rep,tr,te in audit.partitions(201):
 if prot!='random':continue
 l=raw[tr].min(0);s=np.ptp(raw[tr],axis=0);Y=(raw-l)/s
 rng=np.random.default_rng(20262003+rep);e1=rng.normal(size=(len(tr),2));e2=rng.normal(size=(len(te),2))
 clean={m:(ppoly(x0[tr],Y[tr],x0[te]) if m=='CubicRegressionSpline' else audit.fit_predict(x0[tr],Y[tr],x0[te],m)) for m in audit.MODELS+['CubicRegressionSpline']}
 for sig in [0,.01,.03,.05]:
  for m,p in clean.items():more.append(dict(repeat=rep,model=m,sigma=sig,target='test_noise_only',**audit.metrics(Y[te]+sig*e2,p)))
  p=ppoly(x0[tr],Y[tr]+sig*e1,x0[te])
  for target,truth in [('clean_test',Y[te]),('noisy_test',Y[te]+sig*e2)]:more.append(dict(repeat=rep,model='CubicRegressionSpline',sigma=sig,target=target,**audit.metrics(truth,p)))
allnoise=pd.concat([noisep,pd.DataFrame(more)],ignore_index=True)
allnoise.to_csv(out/'all_noise_runs.csv',index=False)
agg=allnoise.groupby(['target','sigma','model']).mean(numeric_only=True).reset_index()
agg.to_csv(out/'all_noise_means.csv',index=False)
print(agg[agg.target=='clean_test'].pivot(index='model',columns='sigma',values='nrmse').round(6).to_string())
# rule density using exact stated parameters and same new random split registry
density=[]
for prot,rep,tr,te in audit.partitions(201):
 if prot!='random':continue
 l=raw[tr].min(0);s=np.ptp(raw[tr],axis=0);Y=(raw-l)/s
 for nr,ra in zip([4,6,9,12,16],[.72,.55,.42,.36,.31]):
  cc=audit.sc(x0[tr],Y[tr],nr,ra);ss=audit.width(cc,1,max(.012,.06/nr));bb=audit.fitcoef(x0[tr],Y[tr],cc,ss)
  p=audit.design(x0[te],cc,ss)@bb
  mm=audit.metrics(Y[te],p);e=Y[te]-p;point=np.sqrt(.5*np.sum(e**2,axis=1))
  mm.update(nmae=point.mean(),nmaxe=point.max(),r2x=1-np.sum(e[:,1]**2)/np.sum((Y[te,1]-Y[te,1].mean())**2))
  density.append(dict(repeat=rep,rules=nr,radius=ra,**mm))
den=pd.DataFrame(density);den.to_csv(out/'rule_density_runs.csv',index=False)
den.groupby('rules').mean(numeric_only=True).to_csv(out/'rule_density_means.csv')
print(den.groupby('rules').mean(numeric_only=True).round(6).to_string())

# Table 9 recomputation under one normalization and full descriptive fits, including all four models.
q=(raw[:,0]-nominal_lo[0])/nominal_span[0]; yy=(raw-nominal_lo)/nominal_span
static=[]
truearea=audit.area(*raw.T)
for m in ('Poly5_static','TS16_static'):
 if m=='Poly5_static':yp=np.polyval(np.polyfit(q,yy[:,1],5),q)
 else:
  cc=np.linspace(0,1,16);ss=np.full(16,.08);B=audit.fitcoef(q,yy[:,1:],cc,ss);yp=(audit.design(q,cc,ss)@B).ravel()
 xp=nominal_lo[1]+nominal_span[1]*yp
 static.append(dict(model=m,x_nrmse=float(np.sqrt(np.mean((yp-yy[:,1])**2))),area_error_pct=100*abs(audit.area(raw[:,0],xp)-truearea)/truearea))
print(static)
pd.DataFrame(static).to_csv(out/'direct_static_comparison.csv',index=False)

