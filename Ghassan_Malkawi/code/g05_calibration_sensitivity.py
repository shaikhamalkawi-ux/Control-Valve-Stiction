#!/usr/bin/env python3
"""56H7 G05: re-evaluate finite-record two-valve diagnostic under explicit scale scenarios.

Use: python g05_calibration_sensitivity.py --v1 "Experimental Data.zip" --out OUT
The original archive is NOT modified or re-distributed.
The scale scenarios are NOT sensor calibration certificates.
"""
from __future__ import annotations
import argparse, hashlib, io, json, re, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.io import loadmat

ORIGINAL_SHA256 = '5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47'
PROTOCOLS = ('ident_wn','ident_S','assinatura','teste_min_max')
G_RATIO=28.58/29.0
T_RATIO=24.25/29.0
SCENARIOS = (
    ('A_V1_recorded', 1.0, 1.0),
    ('B_graphite_published_stroke_AS_SCALE_PROXY',G_RATIO,1.0),
    ('C_teflon_comment_AS_SCALE_PROXY',1.0,T_RATIO),
    ('D_both_UNVERIFIED_scale_proxies',G_RATIO,T_RATIO),
)

def sha256_file(file:Path)->str:
    h=hashlib.sha256()
    with open(file,'rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):
            h.update(chunk)
    return h.hexdigest()

def read_original(z:zipfile.ZipFile, valve:str, protocol:str):
    entry=f'Experimental Data/MA/{valve}_{protocol}.mat'
    mat=loadmat(io.BytesIO(z.read(entry)),squeeze_me=True)
    raw=np.asarray(mat[f'LVDT_{valve}'],dtype=float).ravel()
    ip=np.asarray(mat[f'IP_{valve}'],dtype=float).ravel()*10
    recorded_x=np.asarray(mat['x'],dtype=float).ravel()*1000
    assert len(raw)==len(ip)==len(recorded_x)
    assert np.all(np.isfinite(raw)) and np.all(np.isfinite(recorded_x))
    assert np.allclose(raw*2.9,recorded_x,atol=2e-10,rtol=0)
    assert abs(float(mat['dt'])-0.005)<1e-12
    return raw*2.9,ip

def bound_and_diagnostics(xg:np.ndarray,xt:np.ndarray):
    delta=xg-xt;mid=(xg+xt)/2
    diff2=float(np.mean(delta**2))
    meanD=float(np.mean(delta))
    varD=float(np.mean((delta-meanD)**2))
    oracle_mean_loss=float(0.5*(np.mean((mid-xg)**2)+np.mean((mid-xt)**2)))
    oracle_floor=float(np.sqrt(oracle_mean_loss))
    assert abs(diff2-(meanD**2+varD))<1e-8
    assert abs(oracle_mean_loss-diff2/4)<1e-9
    # Independent check for nonoptimal functions of sample index:
    for f in (np.zeros_like(xg),xg,np.linspace(np.min(mid),np.max(mid),len(mid))):
        lhs=float((np.mean((f-xg)**2)+np.mean((f-xt)**2))/2)
        rhs=diff2/4+float(np.mean((f-mid)**2))
        assert abs(lhs-rhs)<1e-8
    return {
        'hardware_pair_RMSE_mm':float(np.sqrt(diff2)),
        'tight_shared_output_floor_RMSE_mm':oracle_floor,
        'mean_gap_mm':meanD,
        'varying_gap_standard_deviation_mm':float(np.sqrt(varD)),
        'varying_gap_share_squared_percent':float(100*varD/diff2),
        'constant_offset_share_squared_percent':float(100*meanD**2/diff2),
    }

def run(v1:Path,out:Path):
    assert sha256_file(v1)==ORIGINAL_SHA256,'Incorrect original ZIP'
    out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(v1,'r') as z:
        assert z.testzip() is None
        ma=z.read('Experimental Data/MA/init_data.m').decode('latin-1')
        an=z.read('Experimental Data/MA/analyze_data.m').decode('latin-1')
        assert 'x_max = 29e-3; %grafite' in ma
        assert '% x_max = 24.25e-3; %teflon' in ma
        assert 'LVDT_grafite*29e-3/10' in an
        assert 'LVDT_teflon*29e-3/10' in an
        rows=[]
        for protocol in PROTOCOLS:
            xg,uG=read_original(z,'grafite',protocol)
            xt,uT=read_original(z,'teflon',protocol)
            assert len(xg)==len(xt) and np.array_equal(uG,uT)
            idx=np.rint(np.linspace(0,len(xg)-1,401)).astype(int)
            assert len(np.unique(idx))==401
            for scenario,rg,rt in SCENARIOS:
                diag=bound_and_diagnostics(xg[idx]*rg,xt[idx]*rt)
                rows.append(dict(protocol=protocol,scenario=scenario,n_original_per_valve=len(xg),
                                 n_evaluated_per_valve=401,graphite_gain_ratio=rg,
                                 teflon_gain_ratio=rt,source_LVDT_gain_mm_per_volt=2.9,
                                 scenarios_NOT_certified_sensor_calibration=(scenario!='A_V1_recorded'),
                                 publisher_confirms_graphite_max_stroke_28p58mm=(rg==G_RATIO),
                                 teflon_24p25_from_source_comment_only=(rt==T_RATIO),
                                 **diag))
    df=pd.DataFrame(rows)
    df.to_csv(out/'FOUR_SCENARIO_MATCHED_COMMAND_SENSITIVITY.csv',index=False,float_format='%.16g')
    baseline=df[df.scenario=='A_V1_recorded'].set_index('protocol')
    changes=[]
    for r in rows:
        a=baseline.loc[r['protocol']]
        changes.append({
            'protocol':r['protocol'],'scenario':r['scenario'],
            'baseline_floor_mm':a['tight_shared_output_floor_RMSE_mm'],
            'scenario_floor_mm':r['tight_shared_output_floor_RMSE_mm'],
            'floor_relative_change_percent':100*(r['tight_shared_output_floor_RMSE_mm']/a['tight_shared_output_floor_RMSE_mm']-1),
            'baseline_varying_gap_share_pct':a['varying_gap_share_squared_percent'],
            'scenario_varying_gap_share_pct':r['varying_gap_share_squared_percent'],
            'meaning':'calibration sensitivity only; no event-label or causal identification'
        })
    pd.DataFrame(changes).to_csv(out/'BASELINE_COMPARISON_AND_SHAPE_SHARE_SENSITIVITY.csv',index=False,float_format='%.16g')
    sources=[
      {'claim':'G source V1 conversion','evidence':'Original V1 MATLAB MA/analyze_data.m','record':'x_G=LVDT×29e−3/10 m','status':'source verified'},
      {'claim':'T source V1 conversion','evidence':'Original V1 MATLAB MA/analyze_data.m','record':'x_T=LVDT×29e−3/10 m','status':'source verified'},
      {'claim':'Graphite max physical stroke 28.58 mm','evidence':'Marques and Garcia 2020 publisher article experimental setup','record':'x_min=0 mm; x_max=28.58 mm; graphite-packed Fisher valve','status':'publisher verifies reported stroke; not independent LVDT gain certificate'},
      {'claim':'T source x_max 24.25 mm','evidence':'Original V1 MA/init_data.m commented line','record':'% x_max = 24.25e-3; %teflon','status':'unvalidated note, not a calibration'},
      {'claim':'Original V4 graphite position scale','evidence':'Previous R30/G01 source-to-file trace','record':'LVDT×0.002858 m/V','status':'agrees numerically with 28.58-mm physical travel at 10 V; independence not established'},
    ]
    pd.DataFrame(sources).to_csv(out/'SOURCE_CALIBRATION_PROVENANCE_REGISTER.csv',index=False)
    qa={
      'source_sha256':ORIGINAL_SHA256,'source_zip_crc':'PASS',
      'n_valves':2,'n_protocols':4,'n_scaling_scenarios':4,
      'n_scenario_records':len(df),'command_history_identical':True,
      'all_bounds_positive':bool((df.tight_shared_output_floor_RMSE_mm>0).all()),
      'all_quadratic_projection_assertions_pass':True,
      'MANY_COMPARED_RECORDS_NOT_INDEPENDENT_EXPERIMENTS':True,
      'stiction_event_ground_truth_available':False,
      'certified_logger_sampling_metadata':False,
      'both_scale_proxies_unverified_sensor_calibration':True,
      'R1_1_novelty':'HOLD','R1_5_independent_event_certification':'HOLD',
      'main_manuscript_modified':False
    }
    (out/'SOURCE_CALIBRATION_QA.json').write_text(json.dumps(qa,indent=2,sort_keys=True)+'\n',encoding='utf8')
    print(json.dumps({'rows':len(df),'floors_baseline':baseline.tight_shared_output_floor_RMSE_mm.to_dict(),
                      'max_floor_change_pct':max(abs(x['floor_relative_change_percent']) for x in changes)}))

if __name__=='__main__':
    pa=argparse.ArgumentParser()
    pa.add_argument('--v1',type=Path,required=True)
    pa.add_argument('--out',type=Path,required=True)
    args=pa.parse_args()
    run(args.v1,args.out)
