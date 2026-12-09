"""Synthetic causal-scope probe. No measured data, fuzzy predictor, or new valve model.
Run: python causal_scope_probe.py [output_directory]
Requires only NumPy. Outputs a targeted threshold counterexample and a prefix check.
The state update below is the existing project implementation of the Choudhury
reference (DOI:10.1016/j.conengprac.2004.05.005), with declared lower-reversal
initialization. This is an explanatory computational audit, not physical validation.
"""
import csv
import json
import pathlib
import sys
import numpy as np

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

def calibrate_nominal():
    t = np.arange(201)*0.25
    u = 50-20*np.cos(2*np.pi*t/50)
    truth = generate(u, 3.0, 1.0)[0]
    refs = generate(u, 3.0, 1.0)[2]
    bounds = np.unique(np.r_[0.0, np.abs(u-refs), 100.0])
    fits = []
    for low, high in zip(bounds[:-1], bounds[1:]):
        if high-low <= 1e-10:
            continue
        s = (low+high)/2
        zero_offset = generate(u,s,s)[0]
        # J=s-2 is used only as an algebraic basis, not an admissible fitted pair.
        slope = generate(u,s,s-2)[0]-zero_offset
        d = float(np.clip(slope@(truth-zero_offset)/(slope@slope) if slope@slope else 0,0,s/2))
        pred = zero_offset+d*slope
        fits.append(dict(S_low=float(low), S_high_exclusive=float(high), S_mid=float(s),
                         D=d, J_mid=float(s-2*d), rmse=float(np.sqrt(np.mean((pred-truth)**2)))))
    return min(fits,key=lambda r:r['rmse'])

def write_csv(path, fieldnames, rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fieldnames)
        w.writeheader();w.writerows(rows)

def main():
    out=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'scope_probe_results')
    out.mkdir(parents=True,exist_ok=True)
    fitted=calibrate_nominal()
    # Deliberately chosen after calibration: 2.99 lies between fitted S and true S.
    u=np.array([30.0,32.99,40.0,30.0])
    true_x=generate(u,3.0,1.0)[0]
    mid_x=generate(u,fitted['S_mid'],fitted['J_mid'])[0]
    rows=[dict(time_s=k*.25,u_demand_pct=float(uu),x_true_pct=float(xx),
               x_midpoint_pct=float(pp),absolute_error_span_points=float(abs(xx-pp)))
          for k,(uu,xx,pp) in enumerate(zip(u,true_x,mid_x))]
    write_csv(out/'causal_threshold_counterexample.csv',list(rows[0]),rows)
    # Same past, two different futures: the state law does not use the future tail.
    ua=np.r_[u,42.0,41.0,36.0,30.0]
    ub=np.r_[u,50.0,45.0,32.0,30.0]
    xa=generate(ua,3.0,1.0)[0][:len(u)]
    xb=generate(ub,3.0,1.0)[0][:len(u)]
    prows=[dict(index=k,u_common_pct=float(u[k]),x_short_pct=float(true_x[k]),
                x_future_A_pct=float(xa[k]),x_future_B_pct=float(xb[k]),
                xi_short=float(k/(len(u)-1)),xi_extended=float(k/(len(ua)-1)))
           for k in range(len(u))]
    write_csv(out/'causal_prefix_and_phase_check.csv',list(prows[0]),prows)
    summary=dict(design='targeted synthetic scope audit; not blind validation',
                 true_S=3.0,true_J=1.0,calibration=fitted,
                 demand_probe=u.tolist(),future_A=ua.tolist(),future_B=ub.tolist(),
                 threshold_probe_max_error_span_points=float(np.max(abs(true_x-mid_x))),
                 threshold_probe_rmse_span_points=float(np.sqrt(np.mean((true_x-mid_x)**2))),
                 state_prefix_max_change=float(max(np.max(abs(xa-true_x)),np.max(abs(xb-true_x)))),
                 phase_coordinate_changed=bool(any(r['xi_short']!=r['xi_extended'] for r in prows)),
                 interpretation='Causal state updates can still be nonidentifiable from a nominal sample. Phase k/(N-1) depends on total record length.')
    (out/'causal_scope_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    main()
