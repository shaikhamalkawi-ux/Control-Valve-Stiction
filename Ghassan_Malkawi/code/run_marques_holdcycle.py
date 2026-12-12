#!/usr/bin/env python3
"""Bounded experimental data transfer gate, not an analysis of certified stiction.
DO NOT RUN source C++ binaries from the Marques release. Pure NumPy/Scipy plus the exact
R3 source translation for nine matched trajectory reconstruction comparators.

Usage: python run_marques_holdcycle.py --data /path/to/graphite_CSVs --output DIR
Outputs are diagnostic only. One experimental valve & two excitation recordings.
"""
import argparse, os, sys, json, hashlib, csv, platform
from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.interpolate import LSQUnivariateSpline
from threadpoolctl import threadpool_limits
threadpool_limits(limits=1)
from scipy.signal import find_peaks
sys.path.insert(0, str(Path(__file__).resolve().parent))
import R3_audit_unmodified as audit

SRC = {
  'ramps': ('graphite_data_ol_ramps.csv', '2026893d8c771e93cc0ef1381bedaadd063b828bfa20a52f3412c1e864ca1ec0'),
  'sinusoidal': ('graphite_data_ol_sinusoidal.csv', '72e73d8adee8192399ae841c8ca2226a1d49b1a9ded38f69a5b1b0b14879ebdd')
}
N_PHASE=401; N_ANCHORS=201; TEST_GAP_WIDTH=.20
MODELS= list(audit.MODELS)+['CubicRegressionSpline']
# Include one *non-fitted*, train-only average-template benchmark as a reference, not a competing model.
REF='TrainingCycleMean'
SAMPLE_STEP=50; CROSSING_THRESHOLD=50.; MIN_SEPARATION_ROWS=5000


def sha(path):
 h=hashlib.sha256();
 with open(path,'rb') as fh:
  for b in iter(lambda:fh.read(1<<20),b''):h.update(b)
 return h.hexdigest()


def extract_cycles(arr, source):
    op=arr[:,0]
    sparse=op[::SAMPLE_STEP]
    candidates=np.where((sparse[:-1]<CROSSING_THRESHOLD)&(sparse[1:]>=CROSSING_THRESHOLD))[0]*SAMPLE_STEP
    coarse=[]
    for cand in candidates:
        if not coarse or cand-coarse[-1]>MIN_SEPARATION_ROWS:
            coarse.append(int(cand))
    # Refine each coarsely detected crossing to first exact crossing within a bounded source-only neighborhood.
    edges=[]
    for k in coarse:
        left=max(1,k-4*SAMPLE_STEP);right=min(len(op)-1,k+4*SAMPLE_STEP)
        cand=np.flatnonzero((op[left-1:right]<CROSSING_THRESHOLD)&(op[left:right+1]>=CROSSING_THRESHOLD))
        if not len(cand): raise AssertionError('crossing refinement missing: %s:%d'%(source,k))
        exact=int(left+cand[np.argmin(np.abs((left+cand)-k))])
        if edges and exact-edges[-1]<MIN_SEPARATION_ROWS:raise AssertionError('duplicated edge')
        edges.append(exact)
    rows=[]; cycles=[]
    for i,(l,r) in enumerate(zip(edges[:-1],edges[1:])):
        block=arr[l:r,:]
        assert len(block)>=5000, (source,i,len(block))
        assert block[:,0].min()<2 and block[:,0].max()>98,(source,i,block[:,0].min(),block[:,0].max())
        # Reuse only ORIGINAL measured rows: nearest selection, not interpolation or signal smoothing.
        selected=np.rint(np.linspace(l,r-1,N_PHASE)).astype(int)
        assert len(np.unique(selected))==N_PHASE
        v=arr[selected,:]; y=np.stack([v[:,0],v[:,2]],axis=1)
        cycles.append(y)
        rows.append({'source':source,'cycle':i,'start_source_row_zero_based':l,'end_source_row_exclusive':r,
            'n_source_rows':r-l,'selected_physical_rows':N_PHASE,
            'u_min_pct':float(block[:,0].min()),'u_max_pct':float(block[:,0].max()),
            'stem_min_mm':float(block[:,2].min()*1e3),'stem_max_mm':float(block[:,2].max()*1e3),
            'p_min_Pa':float(block[:,1].min()),'p_max_Pa':float(block[:,1].max()),
            'source_logger_interval_seconds':'NOT_VERIFIED', 'source_experiment_id':'one graphite valve; cycles inferred from OP only'})
    return np.asarray(cycles),rows,edges


def fit_and_predict(train_cycles, anchor_idx, xi, model):
    ytemplate=np.mean(train_cycles,axis=0)
    tx=xi[anchor_idx]; raw=ytemplate[anchor_idx]
    lo=raw.min(0); span=np.ptp(raw,axis=0)
    if min(span)<=0:raise ValueError('zero training range')
    yn=(raw-lo)/span
    if model==REF:
        # Dense mean template from training cycles only; an explicit descriptive reference,
        # not an interpolator fitted on hidden test observations.
        pred = ytemplate.copy()
    elif model=='CubicRegressionSpline':
        knots=np.linspace(tx.min(),tx.max(),9)[1:-1]
        pred=np.column_stack([LSQUnivariateSpline(tx,yn[:,j],knots,k=3)(xi) for j in range(2)])*span+lo
    else:
        pred=audit.fit_predict(tx,yn,xi,model,maxiter=90)*span+lo
    assert np.isfinite(pred).all()
    return pred,lo,span


def run(data_dir, output):
    output.mkdir(parents=True,exist_ok=True)
    xi=np.linspace(0,1,N_PHASE)
    arrs={}; cycles={}; idx=[]; files=[]
    for src,(f,expected) in SRC.items():
        p=data_dir/f
        actual=sha(p)
        if actual!=expected:raise RuntimeError('ORIGINAL CSV HASH FAILED '+f+':'+actual)
        arr=np.loadtxt(p,delimiter=',')
        if arr.ndim!=2 or arr.shape[1]!=3 or not np.isfinite(arr).all():raise RuntimeError('invalid source')
        if (arr[:,0].min()<-.01 or arr[:,0].max()>100.01 or arr[:,2].min()<0):raise RuntimeError('out of range')
        arrs[src]=arr
        c,rows,edges=extract_cycles(arr,src);cycles[src]=c;idx.extend(rows)
        files.append({'source':src,'file':f,'sha256':actual,'n_raw_rows':len(arr),'n_derived_complete_cycles':len(c),'OP_rising_halfspan_crossing_rows':edges})
    pd.DataFrame(idx).to_csv(output/'source_cycle_registry.csv',index=False)
    anchors=np.arange(0,N_PHASE,2)
    assert len(anchors)==N_ANCHORS
    models=MODELS+[REF]
    detailed=[]; preds=[]; ksets=[]
    conds=['same_excitation_cycle_heldout','other_excitation_source_heldout']
    protocols=['dense_201_phase_knots','upper_reversal_gap_20pct']
    for cond in conds:
        for train_src in ('ramps','sinusoidal'):
            test_src=train_src if cond=='same_excitation_cycle_heldout' else ('sinusoidal' if train_src=='ramps' else 'ramps')
            test_cs=cycles[test_src]
            test_indices=range(len(test_cs))
            for test_i in test_indices:
                if cond=='same_excitation_cycle_heldout':
                    tra=np.delete(cycles[train_src],test_i,axis=0)
                else:tra=cycles[train_src]
                assert len(tra)>=2
                # Cut around the training template's upper turning-point, with no access to target x.
                mean_op=tra[:,:,0].mean(axis=0)
                peak=int(np.argmax(mean_op))
                qpeak=xi[peak]
                for prot in protocols:
                    if prot=='dense_201_phase_knots': keep=anchors.copy()
                    else:keep=anchors[np.abs(xi[anchors]-qpeak)>.10+1e-12]
                    if len(keep)<100:raise RuntimeError('too few anchors')
                    gap=(np.abs(xi-qpeak)<=.10+1e-12) if prot!='dense_201_phase_knots' else np.zeros(len(xi),bool)
                    expected=tra.mean(axis=0)
                    for model in models:
                        try:
                            pred,lo,sp=fit_and_predict(tra,keep,xi,model)
                            target=test_cs[test_i]
                            en=(target-pred)/sp
                            mm={'joint_nrmse':float(np.sqrt(np.mean(en**2))),
                              'u_nrmse':float(np.sqrt(np.mean(en[:,0]**2))),
                              'x_nrmse':float(np.sqrt(np.mean(en[:,1]**2))),
                              'u_rmse_percentage_points':float(np.sqrt(np.mean((target[:,0]-pred[:,0])**2))),
                              'x_rmse_mm':float(np.sqrt(np.mean((target[:,1]-pred[:,1])**2))*1000),
                              'x_mae_mm':float(np.mean(np.abs(target[:,1]-pred[:,1]))*1000),
                              'x_max_abs_mm':float(np.max(np.abs(target[:,1]-pred[:,1]))*1000),
                              'gap_x_rmse_mm':float(np.sqrt(np.mean((target[gap,1]-pred[gap,1])**2))*1000) if gap.any() else None,
                              'train_span_u_pp':float(sp[0]),'train_span_x_mm':float(sp[1]*1000)}
                            result='PASS'
                        except Exception as e:
                            result='ERROR:'+str(e)[:200]
                            mm={key:None for key in ['joint_nrmse','u_nrmse','x_nrmse','u_rmse_percentage_points','x_rmse_mm','x_mae_mm','x_max_abs_mm','gap_x_rmse_mm','train_span_u_pp','train_span_x_mm']}
                            pred=None
                        detail=dict(train_excitation=train_src,test_excitation=test_src,held_cycle=test_i,
                            test_type=cond,protocol=prot,model=model,n_train_cycles=len(tra),n_test_cycles=1,
                            n_train_phase_anchors=len(keep),n_test_raw_sample_points=N_PHASE,
                            upper_turning_point_xi_training_only=float(qpeak),status=result,**mm)
                        detailed.append(detail)
                        if result=='PASS':
                            for j in range(N_PHASE):
                                preds.append({'train_excitation':train_src,'test_excitation':test_src,
                                 'held_cycle':test_i,'test_type':cond,'protocol':prot,'model':model,
                                 'phase_coordinate':xi[j], 'raw_obs_OP_pct':target[j,0],
                                 'raw_obs_stem_mm':target[j,1]*1e3,'pred_OP_pct':pred[j,0],
                                 'pred_stem_mm':pred[j,1]*1e3})
    d=pd.DataFrame(detailed)
    d.to_csv(output/'model_cycle_evaluations.csv',index=False)
    pd.DataFrame(preds).to_csv(output/'model_cycle_predictions.csv',index=False)
    if not (d.status=='PASS').all():raise RuntimeError('model computations failed:'+d.loc[d.status!='PASS'].to_string(index=False))
    dd=d[d.model!=REF]
    summary=dd.groupby(['test_type','protocol','test_excitation','model'],sort=True).agg(
     n_cycles=('held_cycle','size'),median_x_rmse_mm=('x_rmse_mm','median'),
     mean_x_rmse_mm=('x_rmse_mm','mean'),median_joint_nrmse=('joint_nrmse','median'),
     mean_joint_nrmse=('joint_nrmse','mean'),median_u_rmse_pp=('u_rmse_percentage_points','median'),
     median_gap_x_rmse_mm=('gap_x_rmse_mm','median')).reset_index()
    summary.to_csv(output/'model_summary.csv',index=False)
    # Paired, observable phase-index path incompatibility certificate: deterministic aligned curves only.
    diameter=[]
    combined=np.concatenate([cycles['ramps'],cycles['sinusoidal']],axis=0)
    for src,a in [('ramps',cycles['ramps']),('sinusoidal',cycles['sinusoidal']),('both',combined)]:
        for ch,chname,unit in [(0,'OP','percentage-points'),(1,'stem','mm')]:
            v=a[:,:,ch].copy(); v*=1e3 if ch else 1.
            widths=np.ptp(v,axis=0)
            # For ANY fixed phase-only predictor, the maximum absolute error at a phase over this
            # finite group is at least half its observed response range at that phase.
            diameter.append({'group':src,'channel':chname,'unit':unit,'n_cycles':len(a),
             'peak_phase_diameter':float(widths.max()),'peak_minimax_abs_error_lower_bound':float(.5*widths.max()),
             'median_phase_diameter':float(np.median(widths)),
             'median_phase_minimax_lb':float(np.median(widths)/2),
             'peak_phase_xi':float(xi[widths.argmax()])})
    pd.DataFrame(diameter).to_csv(output/'path_information_limits.csv',index=False)
    # Rank profiles on paired cycles; a result is not a confidence interval or causal test.
    wins=[]
    for (test,prot,te,i),g in dd.groupby(['test_type','protocol','test_excitation','held_cycle']):
        m=g.sort_values(['x_rmse_mm','model'],kind='stable').iloc[0]
        wins.append({'test_type':test,'protocol':prot,'test_excitation':te,'cycle':int(i),'winner_by_stem_rmse':m.model,'x_rmse_mm':float(m.x_rmse_mm)})
    pd.DataFrame(wins).to_csv(output/'per_cycle_winners.csv',index=False)
    manifest={'source':[x for x in files], 'note':'No physical stiction event labels, sample logger time, independent valve counts, or causal online prediction are inferred.',
      'cycle_definition':'Two adjacent observed UPWARD crossings of OP=50 percent (raw index), full 0 to 100 excursion required.',
      'downsample':'401 nearest original measured rows evenly spaced by recorded INDEX per complete cycle; NO interpolation or smoothing.',
      'phase_coordinate':'index / 400 within extracted complete cycle; requires known full-cycle boundaries, so offline.',
      'training':'Training-only across-cycle MEAN template at selected 201 phase knots; no held test cycle x or OP used in construction.',
      'protocols':{'dense':'201 knots at every other phase grid point','peak_gap':'omit 20 percent of phase around train-only mean OP peak from same 201 knots'},
      'grouping':'Leave-one-OP-cycle-out within each original file; cross-excitation train on all cycles of one source file test all cycles of the other.',
      'limitations':['No verified experimental sample interval; code set_sampling_time(5e-3) is simulator setting, not authenticated logger metadata.',
       'The 2 source files refer to one graphite-packing valve, not two independent valves.','Test-point samples are raw observed points, but training mean across phase-index-aligned cycles is a derived series.',
       'Interpolation on template anchors is advantaged by the task design; conventional and fuzzy comparisons are matched but not a field causality benchmark.',
       'No model optimized using held-cycle errors; 90 iteration cap may prevent ANFIS convergence.',
       'No independent certification of physical stick/release episodes; not independent physical-event validation.',
       'Comparisons are about retrospective phase-index reconstruction with known cycle bounds, not demand-conditioned causal prediction.'],
      'model_lineage':'Exact R3/public/audit.py numerical translation unmodified, with R3 supplementary cubic regression spline seven knots.',
      'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sample_step':SAMPLE_STEP,
      'n_phase':N_PHASE, 'n_anchor_nominal':N_ANCHORS,'n_cycles_total':int(len(combined)),
      'n_model_cycle_evaluations':len(dd),'n_automatic_mean_template_reference':len(d)-len(dd),
      'n_predictions':len(preds),
      'n_finite_model_cells':int(dd.joint_nrmse.notna().sum())}
    (output/'METHOD_AND_QA.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print('\nCYCLES',[(x,len(cycles[x])) for x in cycles], 'n evals',len(dd),'pred',len(preds))
    for (t,p,src),g in summary.groupby(['test_type','protocol','test_excitation']):
        print('\n',t,p,src,'\n',g.sort_values('median_x_rmse_mm')[['model','median_x_rmse_mm','median_joint_nrmse','n_cycles']].to_string(index=False))
    print('\n DIAMETER\n',pd.DataFrame(diameter).to_string(index=False))
    return manifest

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--data',required=True);ap.add_argument('--output',required=True)
    x=ap.parse_args();run(Path(x.data),Path(x.output))
