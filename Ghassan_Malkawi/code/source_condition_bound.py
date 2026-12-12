#!/usr/bin/env python3
"""G03: exact matched-command / hardware-blind finite-record bounds.

Read-only source: Marques V1 original ZIP, never redistribute the original MAT.
This is an evidence diagnostic, NOT a new theorem, independent fault validation,
or generalisation to arbitrary industrial valves.
"""
from __future__ import annotations
import argparse, hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io import loadmat
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

V1_SHA = '5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47'
PROTOCOLS = ('ident_wn', 'ident_S', 'assinatura', 'teste_min_max')
VALVES = ('grafite', 'teflon')
GRIDS = (101, 201, 401, 801, 1601)


def sha(b:bytes)->str:
    return hashlib.sha256(b).hexdigest()

def rms(a:np.ndarray)->float:
    return float(np.sqrt(np.mean(np.square(a))))

def source_mat(z:zipfile.ZipFile, valve:str, protocol:str):
    entry=f'Experimental Data/MA/{valve}_{protocol}.mat'
    raw=z.read(entry)
    obj=loadmat(io.BytesIO(raw),squeeze_me=True)
    u=np.asarray(obj['IP_'+valve],dtype=np.float64).reshape(-1)*10.0
    lvdt=np.asarray(obj['LVDT_'+valve],dtype=np.float64).reshape(-1)
    x=lvdt*2.9
    pt=np.asarray(obj['PT_'+valve],dtype=np.float64).reshape(-1)*25000
    assert len(u)==len(x)==len(pt)>10000
    assert np.all(np.isfinite(x)) and np.all(np.isfinite(pt)) and np.all(np.isfinite(u))
    assert abs(float(obj['dt'])-0.005)<1e-12
    assert rms(x-np.asarray(obj['x']).reshape(-1)*1000)<1e-9
    return {'u':u,'x':x,'p':pt,'raw':raw,'entry':entry, 'programme':np.asarray(obj['exc_valv'])}

def bound_record(xg,xt):
    delta=np.asarray(xg)-np.asarray(xt)
    mu=(xg+xt)/2
    M=float(np.mean(delta))
    v=float(np.mean((delta-M)**2))
    D2=float(np.mean(delta**2))
    floor=0.5*np.sqrt(D2)
    assert abs(D2-(v+M*M))<1e-10
    assert abs(rms(xg-mu)-floor)<1e-10
    assert abs(rms(xt-mu)-floor)<1e-10
    for f in (xg,xt,mu,np.full(len(mu),10.0),np.linspace(float(np.min(mu)),float(np.max(mu)),len(mu))):
        lhs=0.5*(float(np.mean((xg-f)**2))+float(np.mean((xt-f)**2)))
        rhs=floor**2+float(np.mean((f-mu)**2))
        assert abs(lhs-rhs)<1e-9, (lhs,rhs)
    return {'rms_hardware_difference_mm':np.sqrt(D2),
            'tight_blind_shared_input_RMSE_floor_mm':floor,
            'max_pointwise_half_separation_mm':float(np.max(np.abs(delta))*.5),
            'mean_pair_displacement_mm':M,
            'std_pair_displacement_mm':np.sqrt(v),
            'shape_fraction_of_pair_squared_difference':v/D2 if D2 else np.nan,
            'best_constant_shift_residual_mm':np.sqrt(v)}

def affine_oracle(src,target):
    # Entire target used: strictly a descriptive after-the-fact alignment, NOT predictive.
    Q=np.column_stack([np.ones(len(src)),src])
    c,_,_,_=np.linalg.lstsq(Q,target,rcond=None)
    resid=target-Q@c
    return {'oracle_offset_mm':float(c[0]),'oracle_gain':float(c[1]),
            'oracle_affine_target_RMSE_mm':rms(resid)}

def indices(n:int,m:int)->np.ndarray:
    if n==m: return np.arange(n)
    a=np.rint(np.linspace(0,n-1,m)).astype(np.int64)
    assert len(np.unique(a))==m
    return a

def run(v1:str, g02:str, outdir:str):
    out=Path(outdir);out.mkdir(parents=True,exist_ok=True)
    with open(v1,'rb') as fh: digest=hashlib.file_digest(fh,'sha256').hexdigest()
    assert digest==V1_SHA, f'wrong V1 source fingerprint {digest}'
    rows=[]; grids=[]; af=[]; scenario=[]; refs=[]
    with zipfile.ZipFile(v1) as z:
        assert z.testzip() is None
        for prot in PROTOCOLS:
            g=source_mat(z,'grafite',prot)
            t=source_mat(z,'teflon',prot)
            assert len(g['u'])==len(t['u'])
            assert np.array_equal(g['u'],t['u'])
            assert np.array_equal(g['programme'],t['programme'])
            n=len(g['u'])
            refs.append({'protocol':prot,'n_original_rows_each_valve':n,'nominal_step_s':0.005,
                'identical_programmed_u':True,'max_abs_u_difference_pct':float(np.max(np.abs(g['u']-t['u']))),
                'graphite_source_mat_sha256':sha(g['raw']),'teflon_source_mat_sha256':sha(t['raw']),
                'g_start_x_mm':float(g['x'][0]),'t_start_x_mm':float(t['x'][0]),
                'g_x_recorded_span_mm':float(np.ptp(g['x'])),'t_x_recorded_span_mm':float(np.ptp(t['x']))})
            for m in (401,n):
                ix=indices(n,m)
                b=bound_record(g['x'][ix],t['x'][ix])
                rows.append({'protocol':prot,'grid':'all_recorded' if m==n else '401_index_aligned','n_per_valve':m,**b})
            for m in GRIDS:
                ix=indices(n,m)
                b=bound_record(g['x'][ix],t['x'][ix])
                grids.append({'protocol':prot,'grid_n':m,**b})
            ix=indices(n,401)
            for src,tar,desc in [(g['x'][ix],t['x'][ix],'graphite_to_teflon'),(t['x'][ix],g['x'][ix],'teflon_to_graphite')]:
                af.append({'protocol':prot,'direction':desc,**affine_oracle(src,tar),
                  'source_target_RMSE_mm':rms(src-tar),'training_target_x_used_for_oracle':True})
            # Alternative scaling only sourced from V1 *comment* x_max Teflon=24.25 mm vs
            # 29 mm. It is NOT an authenticated LVDT sensor calibration and is NOT used in G02.
            for t_scale,lab in [(1.0,'recorded_V1_x_29mm_per_10V'),(24.25/29.0,'hypothetical_teflon_24p25_over_29_gain')]:
                b=bound_record(g['x'][ix],t['x'][ix]*t_scale)
                scenario.append({'protocol':prot,'scenario':lab,'teflon_scale':t_scale,
                      'NOT_a_validated_sensor_recalibration':(t_scale!=1.),**b})
    pd.DataFrame(refs).to_csv(out/'PRIMARY_PAIRED_SOURCE_REGISTER.csv',index=False,float_format='%.16g')
    pd.DataFrame(rows).to_csv(out/'EXACT_MATCHED_COMMAND_HARDWARE_BLIND_BOUNDS.csv',index=False,float_format='%.16g')
    pd.DataFrame(grids).to_csv(out/'GRID_SENSITIVITY.csv',index=False,float_format='%.16g')
    pd.DataFrame(af).to_csv(out/'FULL_TARGET_AFFINE_ORACLE_NOT_PREDICTIVE.csv',index=False,float_format='%.16g')
    pd.DataFrame(scenario).to_csv(out/'CALIBRATION_COMMENT_SCENARIO_NOT_ADMITTED.csv',index=False,float_format='%.16g')
    df_g02=pd.read_csv(g02)
    f=df_g02[(df_g02.is_fair_knot_budget_comparator==True)&(df_g02.anchor_protocol=='dense_201')].copy()
    assert len(f)==72 and f.groupby(['protocol','train_valve','test_valve']).size().eq(9).all()
    s=[]
    for _,r in f.iterrows():
        b=next(v for v in rows if v['protocol']==r.protocol and v['grid']=='401_index_aligned')
        base=b['rms_hardware_difference_mm']
        s.append({'protocol':r.protocol,'model':r.model,'training_valve':r.train_valve,'test_valve':r.test_valve,
            'source_fit_RMSE_mm':r.x_source_fit_rmse_mm,
            'cross_valve_test_RMSE_mm':r.x_test_rmse_mm,
            'raw_cross_valve_record_RMSE_mm':base,
            'test_RMSE_over_raw_pair_RMSE':float(r.x_test_rmse_mm)/base,
            'model_error_minus_raw_pair_RMSE_mm':float(r.x_test_rmse_mm)-base,
            'post_test_score_only':True})
    pd.DataFrame(s).to_csv(out/'G02_MODEL_FITS_VS_HARDWARE_DIFFERENCE.csv',index=False,float_format='%.16g')
    # A model is 'hardware-blind' only if forced to predict the SAME x(t) for both
    # devices with identical command history and no identity/extra target sensors.
    summary=pd.DataFrame(rows).query('grid=="401_index_aligned"').copy()
    labs=[str(p) for p in summary.protocol];xx=np.arange(len(summary))
    fig,ax=plt.subplots(figsize=(9.2,4.9))
    ax.bar(xx-.18,summary.tight_blind_shared_input_RMSE_floor_mm,width=.36,label='Tight common-output floor')
    ax.bar(xx+.18,summary.rms_hardware_difference_mm,width=.36,label='Raw source-to-target gap')
    ax.set_xticks(xx,labs);ax.set_ylabel('Stem position RMSE (mm)')
    ax.set_title('Identical programmed OP, different measured stem response')
    ax.legend(frameon=False);ax.grid(axis='y',alpha=.22)
    fig.text(.01,.01,'Source: Marques V1, two valves; 401 matched nominal-index rows per program. Not fault-event certification.',fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    fig.savefig(out/'HARDWARE_BLIND_EXACT_FLOORS.png',dpi=210)
    plt.close(fig)
    # Single accessible machine report/QA; all tests above are assertions
    qa={'source_zip_sha256':V1_SHA,'source_crc_pass':True,'n_physical_valves':2,
      'n_protocols':len(PROTOCOLS),'n_full_raw_input_pairs':int(sum(r['n_original_rows_each_valve'] for r in refs)),
      'n_g02_reused_derived_model_scores':len(s), 'positive_sensitivity':True,
      'bound_definition':'sqrt(mean((x_G-x_T)^2))/2',
      'information_set':'identical prescribed OP histories + sample index; shared predictor output; NO valve identity, target pressure or target stem',
      'tightness':'pointwise midpoint profile; simultaneous minimum pooled square loss on these TWO known records; oracle not executable without target x',
      'limitation':'not a novel theorem, not prediction guarantee, not friction-causality certification; under V1 recorded x-conversion only',
      'scenario_conversion_unvalidated':True,'G02_comparison_counts_per_valve_not_independent':True,
      'timestamp_from_reconstruction_only':False,'nominal_time_step_s':.005,
      'source_is_original_Mendeley_V1_user_copy':True}
    (out/'EXACT_CERTIFICATE_QA.json').write_text(json.dumps(qa,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf8')
    print('G03 SOURCE PASS, EXACT PROJECTION SELF-TEST PASS, G02 LINK PASS')
    print(pd.DataFrame(rows).query('grid=="401_index_aligned"')[['protocol','n_per_valve','tight_blind_shared_input_RMSE_floor_mm','std_pair_displacement_mm','shape_fraction_of_pair_squared_difference']].to_string(index=False))
    print('G02 linear fit on held valves:')
    print(pd.DataFrame(s).query('model=="Linear"')[['protocol','training_valve','source_fit_RMSE_mm','cross_valve_test_RMSE_mm','raw_cross_valve_record_RMSE_mm']].to_string(index=False))
    return qa

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--v1',required=True)
    ap.add_argument('--g02-results',required=True)
    ap.add_argument('--out',required=True)
    x=ap.parse_args()
    run(x.v1,x.g02_results,x.out)
