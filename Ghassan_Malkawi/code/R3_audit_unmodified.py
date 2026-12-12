"""Independent Python implementation for numerical trajectory reconstruction; not a MATLAB runtime replay.
Run: python audit.py original.csv out_dir
NumPy PCG64 partitions are newly declared; no claim of identical MATLAB seeds.
"""
import sys, pathlib, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.interpolate import interp1d, CubicSpline, PchipInterpolator
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)
EPS=np.finfo(float).eps
MODELS=['FCM6','SC9','SC16','ANFIS9','Linear','CubicSpline','PCHIP','Poly5']
def generate(u,S=3.,J=1.,dt=.25):
    u=np.asarray(u,float); n=len(u); x=np.zeros(n); state=np.zeros(n,dtype=bool); ref=np.zeros(n); direction=np.zeros(n); event=np.full(n,'',object)
    x[0]=u[0]+(S-J)/2; xss=u[0]; ref[0]=xss; state[0]=True; event[0]='initial lower reversal (steady-cycle)'
    vold=0.; zero=0
    for k in range(1,n):
        uk,up=np.clip(u[k],0,100),np.clip(u[k-1],0,100)
        v=(uk-up)/dt; sn=0 if abs(v)<1e-12 else np.sign(v); so=0 if abs(vold)<1e-12 else np.sign(vold);direction[k]=sn
        if u[k]>=100 or u[k]<=0:
            x[k]=np.clip(u[k],0,100);xss=uk
        else:
            changed=sn!=0 and so!=0 and sn!=so
            zero=zero+1 if sn==0 else 0
            if changed:
                xss=up;x[k]=x[k-1];state[k]=True;event[k]='direction reversal -> stick'
            elif zero>=2:
                xss=uk;x[k]=x[k-1];state[k]=True;event[k]='zero slope -> stick'
            elif sn==0:
                x[k]=x[k-1];state[k]=state[k-1];event[k]='zero slope hold'
            elif abs(uk-xss)>S:
                x[k]=np.clip(uk-sn*(S-J)/2,0,100)
                if state[k-1]:event[k]='slip jump / release'
            else:
                x[k]=x[k-1];state[k]=True
        ref[k]=xss
        if sn!=0:vold=v
    return x,state,ref,direction,event
def fcm(x,n=6):
    c=np.linspace(x.min()+.05,x.max()-.05,n)
    for _ in range(300):
        u=(np.abs(x[:,None]-c)+1e-12)**-2;u/=u.sum(axis=1,keepdims=True);w=u*u
        nc=np.sort(w.T@x/(w.sum(axis=0)+EPS))
        if np.max(abs(nc-c))<1e-10:return nc
        c=nc
    return c
def sc(x,y,n,r):
    a=np.column_stack([x,y]);a=(a-a.min(axis=0))/np.where(np.ptp(a,axis=0)<1e-12,1,np.ptp(a,axis=0))
    D=((a[:,None,:]-a[None,:,:])**2).sum(2)
    pot=np.exp(-4*D/r**2).sum(1);ix=[]
    for _ in range(n):
        i=np.argmax(pot);ix.append(i);pot=np.maximum(0,pot-pot[i]*np.exp(-4*D[i]/(1.25*r)**2));pot[i]=0
    return np.sort(x[ix])
def width(c,factor,minimum):
    g=np.diff(c);return np.maximum(minimum,factor*np.r_[g[0],(g[1:]+g[:-1])/2,g[-1]])
def design(x,c,s):
    w=np.exp(-((x[:,None]-c)/s)**2);w/=w.sum(1,keepdims=True)+EPS
    return np.stack([w*x[:,None],w],axis=2).reshape(len(x),-1)
def fitcoef(x,y,c,s):
    a=design(x,c,s);return np.linalg.solve(a.T@a+1e-8*np.eye(a.shape[1]),a.T@y)
def fuzzy(x,y,model,maxiter=90):
    if model=='FCM6':c=fcm(x);s=width(c,.58,.05)
    else:
        n,r,minimum=(16,.31,.012) if model=='SC16' else (9,.42,.025)
        c=sc(x,y,n,r);s=width(c,1.,minimum)
    if model=='ANFIS9':
        p0=np.r_[c,np.log(s)];n=len(c)
        def obj(p):
            c,s=p[:n],np.exp(p[n:])
            if np.any(c<0) or np.any(c>1) or np.any(s<.008) or np.any(s>.35):return 1e3+np.sum((p-p0)**2)
            a=design(x,c,s);b=fitcoef(x,y,c,s)
            return np.mean((a@b-y)**2)+5*np.sum(np.maximum(0,.008-np.diff(np.sort(c)))**2)+1e-6*np.mean((p-p0)**2)
        res=minimize(obj,p0,method='Nelder-Mead',options={'maxiter':maxiter,'maxfev':max(1000,40*maxiter),'xatol':1e-8,'fatol':1e-10})
        c=np.clip(res.x[:n],0,1);s=np.clip(np.exp(res.x[n:]),.008,.35);i=np.argsort(c);c,s=c[i],s[i]
    return c,s,fitcoef(x,y,c,s)
def fit_predict(x,y,q,model,maxiter=90):
    if model in MODELS[:4]:
        c,s,b=fuzzy(x,y,model,maxiter);return design(q,c,s)@b
    if model=='Linear':return interp1d(x,y,axis=0,fill_value='extrapolate')(q)
    if model=='CubicSpline':return CubicSpline(x,y,axis=0)(q)
    if model=='PCHIP':return PchipInterpolator(x,y,axis=0)(q)
    return np.polynomial.polynomial.polyval(q,np.polynomial.polynomial.polyfit(x,y,5)).T
def metrics(actual,pred):
    e=actual-pred
    return dict(nrmse=np.sqrt(np.mean(e*e)),u_nrmse=np.sqrt(np.mean(e[:,0]**2)),x_nrmse=np.sqrt(np.mean(e[:,1]**2)),x_nmae=np.mean(abs(e[:,1])),x_nmax=np.max(abs(e[:,1])))
def partitions(n):
    for i in range(10):
        p=np.random.default_rng(20261003+i).permutation(n);k=round(.7*n)
        yield 'random',i,np.sort(p[:k]),np.sort(p[k:])
    # Each contiguous test block has the same 60-sample size as random testing.
    for i,start in enumerate([0,35,70,105,n-60]):
        te=np.arange(start,start+60);tr=np.setdiff1d(np.arange(n),te);yield 'block60',i,tr,te
    # Entire sticking/release regions at lower (start/end) and upper reversal.
    for name,te in [('lower_reversal',np.r_[np.arange(0,19),np.arange(n-1,n)]),('upper_reversal',np.arange(100,119))]:
        yield name,0,np.setdiff1d(np.arange(n),te),te
def area(u,x):return .5*abs(np.sum(u*np.roll(x,-1)-x*np.roll(u,-1)))
def evaluate(d,out):
    t=d.t_s.to_numpy();u=d.u_controller_pct.to_numpy();x=d.x_valve_pct.to_numpy()
    ux=50-20*np.cos(2*np.pi*t/50);xx,st,ref,di,ev=generate(ux)
    audit=dict(n=len(d),u_max_abs=float(np.max(abs(u-ux))),x_max_abs=float(np.max(abs(x-xx))),state_mismatches=int(np.sum(st!=(d.state=='STUCK'))),reference_max_abs=float(np.max(abs(ref-d.u_stick_reference_pct))),direction_mismatches=int(np.sum(di!=d.direction)),transition_mismatches=int(np.sum(ev!=d.transition.fillna(''))))
    pd.DataFrame([audit]).to_csv(out/'generator_audit.csv',index=False)
    y=np.c_[u[:201],x[:201]];xi=np.linspace(0,1,len(y));rows=[];splits=[];preds=[]
    for protocol,rep,tr,te in partitions(len(y)):
        # Scaling is derived exclusively from the training samples; no held-out extrema.
        lo=y[tr].min(0);span=np.ptp(y[tr],axis=0)
        yy=(y-lo)/span
        splits.extend(dict(protocol=protocol,repeat=rep,index=int(i),split='train' if i in tr else 'test') for i in range(len(y)))
        for model in MODELS:
            pred=fit_predict(xi[tr],yy[tr],xi[te],model)
            m=metrics(yy[te],pred);m.update(x_rmse_span_points=m['x_nrmse']*span[1],x_mae_span_points=m['x_nmae']*span[1],x_max_span_points=m['x_nmax']*span[1])
            rows.append(dict(protocol=protocol,repeat=rep,model=model,n_train=len(tr),n_test=len(te),**m))
            for i,val in zip(te,pred*span+lo):preds.append(dict(protocol=protocol,repeat=rep,model=model,index=int(i),u_pred=val[0],x_pred=val[1]))
    pd.DataFrame(rows).to_csv(out/'validation_runs.csv',index=False);pd.DataFrame(splits).to_csv(out/'split_registry.csv',index=False);pd.DataFrame(preds).to_csv(out/'predictions.csv',index=False)
    pd.DataFrame(rows).groupby(['protocol','model'],sort=False).mean(numeric_only=True).to_csv(out/'validation_means.csv')
    # Re-use the exact clean models/splits across noise levels; report independent test-noise stress separately.
    noise=[]
    for protocol,rep,tr,te in partitions(len(y)):
        if protocol!='random':continue
        lo=y[tr].min(0);span=np.ptp(y[tr],axis=0);yy=(y-lo)/span
        rng=np.random.default_rng(20262003+rep);e1=rng.normal(size=(len(tr),2));e2=rng.normal(size=(len(te),2))
        for sd in (0,.01,.03,.05):
            for model in MODELS:
                pred=fit_predict(xi[tr],yy[tr]+sd*e1,xi[te],model)
                for target,a in [('clean_test',yy[te]),('noisy_test',yy[te]+sd*e2)]:
                    noise.append(dict(repeat=rep,model=model,sigma=sd,target=target,**metrics(a,pred)))
    pd.DataFrame(noise).to_csv(out/'noise_runs.csv',index=False)
    pd.DataFrame(noise).groupby(['target','sigma','model'],sort=False).mean(numeric_only=True).to_csv(out/'noise_means.csv')
    # Full descriptive fits, not held-out evidence.
    lo=y.min(0);span=np.ptp(y,axis=0);yy=(y-lo)/span
    full=[];pfull=[]
    for model in MODELS:
        q=fit_predict(xi,yy,xi,model,250 if model=='ANFIS9' else 120);ph=q*span+lo;m=metrics(yy,q);a=area(*ph.T);aa=area(*y.T);m.update(area_error_pct=100*abs(a-aa)/aa,closure_pct=100*np.linalg.norm(q[0]-q[-1])/np.sqrt(2))
        if model in MODELS[:4]:
            c,s,b=fuzzy(xi,yy,model,250 if model=='ANFIS9' else 120);phi=design(xi,c,s);m.update(cond_design=np.linalg.cond(phi),cond_ridge=np.linalg.cond(phi.T@phi+1e-8*np.eye(phi.shape[1])),min_center_gap=np.diff(c).min())
        full.append(dict(model=model,**m))
        for i,val in enumerate(ph):pfull.append(dict(model=model,index=i,u_pred=val[0],x_pred=val[1]))
    pd.DataFrame(full).to_csv(out/'descriptive_full_fits.csv',index=False);pd.DataFrame(pfull).to_csv(out/'descriptive_predictions.csv',index=False)
if __name__=='__main__':
    out=pathlib.Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True);evaluate(pd.read_csv(sys.argv[1]),out)
