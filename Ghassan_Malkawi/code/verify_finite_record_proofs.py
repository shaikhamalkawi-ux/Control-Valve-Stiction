"""Finite-record proof verification. No third-party raw observations are exported.
Run using the local source archives and outputs listed in the public README.
The separate run_g02.py reconstructs the 160 original model/control rows before this verification.
"""
from pathlib import Path
import argparse, csv, hashlib, io, json, math, zipfile
import numpy as np
import pandas as pd
from scipy.io import loadmat
from R3_audit_unmodified import generate
ROOT=Path(__file__).resolve().parents[1]
SHA='5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47'
PROTS=('ident_wn','ident_S','assinatura','teste_min_max')
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rms(x):return float(np.sqrt(np.mean(np.square(x))))
def main(a):
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    assert sha(a.v1)==SHA
    floors=[]; errors=[]
    archived=pd.read_csv(a.bounds)
    with zipfile.ZipFile(a.v1) as z:
        assert z.testzip() is None
        for p in PROTS:
            d={}
            for v in ['grafite','teflon']:
                q=loadmat(io.BytesIO(z.read(f'Experimental Data/MA/{v}_{p}.mat')),squeeze_me=True)
                x=np.ravel(q['LVDT_'+v])*2.9
                assert np.max(abs(x-np.ravel(q['x'])*1000))<1e-9
                d[v]=(np.ravel(q['IP_'+v]),np.asarray(q['exc_valv']),x)
            g,t=d['grafite'],d['teflon'];assert np.array_equal(g[0],t[0]) and np.array_equal(g[1],t[1]);n=len(g[2]);assert n==len(t[2])
            for grid,ix in [('401_index_aligned',np.rint(np.linspace(0,n-1,401)).astype(int)),('all_recorded',np.arange(n))]:
                x,y=g[2][ix],t[2][ix];mu=(x+y)/2;dist=rms(x-y);floor=dist/2
                witness=max(abs(rms(mu-x)-floor),abs(rms(mu-y)-floor));assert witness<1e-10
                identity=[]
                for f in (x,y,mu,np.full(len(mu),10.0),np.linspace(np.min(mu),np.max(mu),len(mu))):
                    lhs=(rms(f-x)**2+rms(f-y)**2)/2;rhs=rms(f-mu)**2+floor**2
                    identity.append(abs(lhs-rhs))
                assert max(identity)<1e-9
                old=archived[(archived.protocol==p)&(archived.grid==grid)].iloc[0]
                err=abs(floor-old.tight_blind_shared_input_RMSE_floor_mm);assert err<1e-10
                floors.append(dict(protocol=p,grid=grid,n_per_valve=len(ix),pair_rmse_mm=dist,pooled_floor_mm=floor,midpoint_witness_residual=witness,max_identity_residual=max(identity),archived_floor_difference_mm=err))
    fd=pd.DataFrame(floors);fd.to_csv(out/'V1_shared_output_floor_raw_recheck.csv',index=False,float_format='%.17g')
    # Score replay vs archived 160-row ledger, no refit or re-selection for the new inequality.
    keys=['protocol','train_valve','test_valve','anchor_protocol','model']
    old=pd.read_csv(ROOT/'evidence/transfer_scores_160.csv').sort_values(keys).reset_index(drop=True)
    new=pd.read_csv(a.replay).sort_values(keys).reset_index(drop=True)
    new=new[old.columns]
    assert len(new)==len(old)==160 and new[keys].equals(old[keys])
    numeric=[c for c in old.columns if c not in keys and pd.api.types.is_numeric_dtype(old[c]) and not pd.api.types.is_bool_dtype(old[c])]
    delta={c:float(np.max(abs(new[c]-old[c]))) for c in numeric};assert max(delta.values())<1e-8
    for c in old.columns:
        if c not in numeric and c not in keys:assert old[c].equals(new[c]),c
    fair=new[new.is_fair_knot_budget_comparator].copy();assert len(fair)==144 and not fair.target_x_in_training.any()
    dd=fd[fd.grid=='401_index_aligned'].set_index('protocol').pair_rmse_mm
    fair['pair_rmse_mm']=fair.protocol.map(dd)
    fair['directed_lower_mm']=abs(fair.pair_rmse_mm-fair.x_source_fit_rmse_mm)
    fair['directed_upper_mm']=fair.pair_rmse_mm+fair.x_source_fit_rmse_mm
    fair['abs_target_minus_pair_mm']=abs(fair.x_test_rmse_mm-fair.pair_rmse_mm)
    fair['reverse_triangle_slack_mm']=fair.x_source_fit_rmse_mm-fair.abs_target_minus_pair_mm
    assert (fair.x_test_rmse_mm>=fair.directed_lower_mm-1e-10).all() and (fair.x_test_rmse_mm<=fair.directed_upper_mm+1e-10).all()
    fair[keys+['n_train_anchors','n_test_rows','x_source_fit_rmse_mm','x_test_rmse_mm','pair_rmse_mm','directed_lower_mm','directed_upper_mm','abs_target_minus_pair_mm','reverse_triangle_slack_mm']].to_csv(out/'directed_triangle_144.csv',index=False,float_format='%.17g')
    l=fair[(fair.anchor_protocol=='dense_201')&(fair.model=='Linear')];assert len(l)==8
    # V4 raw observation identity from stored R30 prediction ledger: only unique original target readings.
    obs=pd.read_csv(a.v4_predictions,usecols=['test_excitation','held_cycle','phase_coordinate','raw_obs_stem_mm'])
    obs=obs.drop_duplicates();assert len(obs)==4812 and obs.groupby('phase_coordinate').size().eq(12).all()
    spans=obs.groupby('phase_coordinate').raw_obs_stem_mm.agg(['min','max']);spans['diameter']=spans['max']-spans['min'];xi=float(spans.diameter.idxmax());r=spans.loc[xi];lo,hi=float(r['min']),float(r['max']);half=(hi-lo)/2;mid=(hi+lo)/2
    assert abs(xi-.5675)<1e-12 and abs(half-13.1236412)<1e-10
    witness=rms(np.array([mid-lo,mid-hi]));assert abs(witness-half)<1e-10
    pd.DataFrame([dict(phase=xi,n_cycles=12,n_grid=401,min_stem_mm=lo,max_stem_mm=hi,diameter_mm=hi-lo,minimax_abs_error_mm=half,midpoint_oracle_mm=mid)]).to_csv(out/'V4_pointwise_minimax.csv',index=False,float_format='%.17g')
    # Exact finite-grid S/J identification within the supplied state law and initialization.
    p=ROOT/'evidence/nominal_generator.csv';assert sha(p)=='d508041201b0602f3d141ec8706b846d59cd1c0db595f83173b378493810cc3f'
    nominal=pd.read_csv(p).iloc[:201];u=nominal.u_controller_pct.to_numpy();x=nominal.x_valve_pct.to_numpy();Slo=float(nominal.loc[nominal.state=='STUCK','delta_u_since_stick_pct'].max());Shi=float(nominal.loc[nominal.transition=='slip jump / release','delta_u_since_stick_pct'].min());D=float(x[0]-u[0]);assert D==1 and Slo>2*D
    # Check both sides of the first release. Exact CSV-derived thresholds evaluated with the same arithmetic used in the model.
    hold=17;release=18;assert abs((u[hold]-u[0])-Slo)<1e-12 and abs((u[release]-u[0])-Shi)<1e-12
    assert abs(x[hold]-x[0])<1e-12 and abs(x[hold]-(u[hold]-D))>1e-3
    assert abs(x[release]-(u[release]-D))<1e-12 and abs(x[release]-x[0])>1e-3
    checks=[]
    for ss in np.linspace(Slo+1e-10,Shi-1e-10,101):
        xx,st,*_=generate(u,ss,ss-2*D);err=float(np.max(abs(xx-x)));assert err<1e-10 and np.array_equal(st,nominal.state.eq('STUCK').to_numpy());checks.append(err)
    below,above=generate(u,Slo-1e-8,Slo-1e-8-2*D)[0],generate(u,Shi+1e-8,Shi+1e-8-2*D)[0]
    assert max(abs(below-x))>1e-3 and max(abs(above-x))>1e-3
    midpoint=(Slo+Shi)/2;probe=np.array([30,32.99,40,30]);true=generate(probe,3,1)[0];fit=generate(probe,midpoint,midpoint-2)[0]
    assert np.allclose(true,[31,31,39,39]) and np.allclose(fit,[31,31.99,39,39]);
    time=np.arange(201)*.25;ua=50-20*np.cos(2*np.pi*time/50);ub=ua+4*np.sin(np.pi*time/50)**2;xa=generate(ua)[0];xb=generate(ub)[0];assert abs(xa[100]-69)<1e-10 and abs(xb[100]-73)<1e-10
    q=dict(status='PASS',raw_v1_sha256=sha(a.v1),g02_replay_rows=160,g02_matched_model_scores=144,max_g02_target_RMSE_diff_mm=delta['x_test_rmse_mm'],max_g02_source_RMSE_diff_mm=delta['x_source_fit_rmse_mm'],max_released_aggregate_numeric_field_diff=max(delta.values()),matched_pairs=4,raw_paired_rows=int(fd[fd.grid=='all_recorded'].n_per_valve.sum()),shared_floor_checks=8,triangle_checks=144,min_reverse_triangle_slack_mm=float(fair.reverse_triangle_slack_mm.min()),dense_linear_median_source_rmse_mm=float(l.x_source_fit_rmse_mm.median()),dense_linear_median_target_rmse_mm=float(l.x_test_rmse_mm.median()),dense_linear_max_abs_target_minus_pair_mm=float(l.abs_target_minus_pair_mm.max()),dense_linear_max_source_rmse_mm=float(l.x_source_fit_rmse_mm.max()),V4_phase=xi,V4_diameter_mm=hi-lo,V4_minimax_mm=half,V4_oracle_midpoint_mm=mid,V4_observations=4812,S_lower=Slo,S_upper=Shi,S_upper_open=True,D=D,interval_interior_replays=101,max_nominal_replay_abs_error_pp=max(checks),below_interval_max_error_pp=float(max(abs(below-x))),above_interval_max_error_pp=float(max(abs(above-x))),probe_difference_pp=float(max(abs(fit-true))),same_phase_values_pp=[float(xa[100]),float(xb[100])],limitations='Standard identities and source-conditioned diagnostics only. V4 checked from supplied locally regenerated prediction ledger; it is not a new physical experiment. No new physical event labels or calibration. G02 refits are numerical reexecution on original V1 archive, not new physical experiments.')
    (out/'proof_verification.json').write_text(json.dumps(q,indent=2)+'\n');print(json.dumps(q,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--v1',required=True);p.add_argument('--v4-predictions',required=True);p.add_argument('--bounds',required=True);p.add_argument('--replay',required=True);p.add_argument('--out',required=True);main(p.parse_args())
