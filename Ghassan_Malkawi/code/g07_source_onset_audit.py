#!/usr/bin/env python3
"""56H7 G07: Independent open-loop source-onset provenance audit.

Reconstruct the SOURCE-DEFINED eight-sigma onset and the pressure-derived
S proxy from original Marques V1 MAT signals.  Do not conflate this proxy
with independently certified friction events, direct force, or causal prediction.
No third-party raw signals are copied into generated results.
"""
import argparse
import csv
import hashlib
import io
import json
import platform
import re
import zipfile
from pathlib import Path

import numpy as np
import scipy
from scipy.io import loadmat

EXPECTED = {
  'Experimental Data.zip': '5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47',
  'Funcs.zip': '1088fc5116e8df3aac546933b54c8a41243781a2b7da130ebb0c846b493c2032',
  'Identificação com Dados Reais.zip': 'b543dacb6b53a4870603049f5b36201643f120df7ad72b6a2bdc159e96afbde5',
  'Identificação MF com Dados Experimentais.zip': '23cee37da200fb97bc57b7a0f23e3c89139262578daf0388045ffc34df44041e',
}
CONFIG = {
  'grafite': {'name':'Graphite','Pg_rounded':1666.49,'S_fullprecision':23.718774311954462,'S_printed':23.72,'S_CL_fit':26.2189,'Pg_CL_fit':1616.8658},
  'teflon': {'name':'Teflon','Pg_rounded':1726.54,'S_fullprecision':0.516156822550698,'S_printed':0.52,'S_CL_fit':0.3520,'Pg_CL_fit':1898.4775},
}

def shafile(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  while True:
   b=f.read(2**20)
   if not b: break
   h.update(b)
 return h.hexdigest()

def dump_csv(path, rows, headers):
 with Path(path).open('w',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=headers,lineterminator='\n');writer.writeheader();writer.writerows(rows)

def run(root, out):
 root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
 got={k:shafile(root/k) for k in EXPECTED}
 assert got==EXPECTED, 'Raw archives changed'
 with zipfile.ZipFile(root/'Experimental Data.zip') as raw, zipfile.ZipFile(root/'Funcs.zip') as funcs, \
     zipfile.ZipFile(root/'Identificação com Dados Reais.zip') as real, \
     zipfile.ZipFile(root/'Identificação MF com Dados Experimentais.zip') as cl:
  source_O=funcs.read('Funcs/estima_S.m').decode('latin1')
  source_C=funcs.read('Funcs/estima_S_mf.m').decode('latin1')
  assert '8*s_dev' in source_O and '5*s_dev' in source_C
  assert 'S = exc_init - exc_final' in source_O and 'S = abs(exc_final - exc_init)' in source_C
  assert 'max(80,60+5/wc)' in source_O
  original_run=real.read('Identificação com Dados Reais/run_estimations_real.m').decode('latin1')
  original_clrun=cl.read('Identificação MF com Dados Experimentais/run_estimationsMF_exp.m').decode('latin1')
  for c in CONFIG.values():
   s=str(c['S_fullprecision'])
   assert s in original_run and s in original_clrun
  print('Verified original MATLAB two-mode source and full-precision reference literals.')
  main=[];sensitivity=[];registry=[]
  for key,c in CONFIG.items():
   matpath=f'Experimental Data/MA/{key}_ident_S.mat'
   b=raw.read(matpath)
   d=loadmat(io.BytesIO(b),squeeze_me=True)
   x=np.asarray(d['LVDT_'+key],dtype=float).ravel()*2.9 # mm, original V1 signal 29mm/10V
   pt=np.asarray(d['PT_'+key],dtype=float).ravel()
   ip=np.asarray(d['IP_'+key],dtype=float).ravel()
   dt=float(d['dt']);exc=float(d['t_exc'])
   assert abs(exc-90)<1e-8 and abs(dt-0.005)<1e-10
   assert len(x)==len(pt)==len(ip)==50001
   assert np.isfinite(x).all() and np.isfinite(pt).all() and np.isfinite(ip).all()
   t=np.arange(len(x))*dt
   # original source estimates w_ip from ident_wn; source's baseline = [max(80,60+5/w_ip),90].
   # w_ip values quoted in CL source about 2.3/s, hence selected range [80,90] for each.
   # Use original source's recorded data and the parameter boundary consistent with source code.
   baseline=(t>=80)&(t<=90)
   mu=float(x[baseline].mean());sd=float(x[baseline].std(ddof=1))
   i_exc=int(np.flatnonzero(t>=exc)[0])
   P=pt*25_000
   # Original source computes OP/P normalized percent from P and source Pg and P0;
   # the difference S removes P0 identically: ((P_exc-P0)-(P_onset-P0))/Pg.
   pg=c['Pg_rounded'];target=c['S_fullprecision']
   indexes={}
   for n_sigma in (3,5,6,7,8,9,10):
    passed=(t>=exc) & (np.abs(x-mu)>n_sigma*sd)
    ix=int(np.flatnonzero(passed)[0]);indexes[n_sigma]=ix
    S=(P[i_exc]-P[ix])/pg
    sensitivity.append(dict(material=c['name'],criterion=f'{n_sigma} x baseline SD',sigma=n_sigma,
        nominal_onset_s=f'{t[ix]:.6f}',delay_from_exc_s=f'{t[ix]-exc:.6f}',
        baseline_std_x_mm=f'{sd:.12f}',nominal_control_exc_pct=f'{ip[i_exc]*10:.12f}',
        nominal_control_onset_pct=f'{ip[ix]*10:.12f}',S_from_OP_pct=f'{(ip[i_exc]-ip[ix])*10:.12f}',
        S_from_pressure_normalized_pct=f'{S:.12f}',pressure_onset_Pa=f'{P[ix]:.12f}',
        source_mat_sha256=hashlib.sha256(b).hexdigest()))
   ix=indexes[8]
   S=(P[i_exc]-P[ix])/pg
   implied_pg=(P[i_exc]-P[ix])/target
   assert round(implied_pg,2)==round(pg,2), 'implied source pressure scale rounds differently'
   # 8-sigma source proxy is reproduced within the precision of the rounded Pg shown in the source.
   assert abs(S-target)<1.3e-5, 'open-loop 8σ replay does not match source full-precision literal'
   assert round(S,2)==round(c['S_printed'],2)
   for name,ixx in [('baseline_window',i_exc),('onset_8_sigma',ix)]:
    registry.append({'material':c['name'],'role':name,'mat_relative_path':matpath,'source_member_sha256':hashlib.sha256(b).hexdigest(),
       'index_zero_based':ixx,'nominal_time_s':f'{t[ixx]:.6f}','nominal_OP_pct':f'{ip[ixx]*10:.12f}',
       'PT_raw_V':f'{pt[ixx]:.12f}','LVDT_raw_V':f'{(x[ixx]/2.9):.12f}'})
   main.append(dict(material=c['name'],mat_relative_path=matpath,source_mat_sha256=hashlib.sha256(b).hexdigest(),
       n_raw_rows=len(x),nominal_dt_s=f'{dt:.6f}',excitation_start_s=f'{exc:.6f}',
       baseline_start_s='80.000000',baseline_end_s='90.000000',baseline_count=int(baseline.sum()),
       baseline_x_mean_mm=f'{mu:.12f}',baseline_x_std_mm=f'{sd:.12f}',source_movement_threshold_sigma=8,
       first_threshold_cross_index=ix,first_threshold_cross_time_s=f'{t[ix]:.6f}',
       nominal_delay_s=f'{t[ix]-exc:.6f}',
       OP_difference_pct=f'{(ip[i_exc]-ip[ix])*10:.12f}',
       pressure_difference_Pa=f'{P[i_exc]-P[ix]:.12f}',
       Pg_rounded_source_Pa_per_OP_pct=f'{pg:.6f}',S_8sigma_pressure_pct=f'{S:.12f}',
       S_source_fullprecision_literal_pct=f'{target:.15f}',
       S_abs_rounding_residual_pct=f'{abs(S-target):.12f}',
       Pg_implied_by_source_fullprecision=f'{implied_pg:.12f}',
       implied_pg_rounds_to_source_table_2decimals=True,
       CL_source_separate_S_estimate=f'{c["S_CL_fit"]:.4f}',
       independent_physical_stiction_label=False))
  dump_csv(out/'V1_OPEN_LOOP_EIGHT_SIGMA_SOURCE_REPLAY.csv',main,list(main[0]))
  dump_csv(out/'SOURCE_SENSITIVITY_TO_THRESHOLD.csv',sensitivity,list(sensitivity[0]))
  dump_csv(out/'SOURCE_SAMPLE_INDEX_PROVENANCE.csv',registry,list(registry[0]))
  qa={'status':'PASS_SOURCE_CONSISTENT','original_source_hashes':got,
      'n_materials':2,'n_source_8sigma_records':len(main),'n_threshold_scenarios':len(sensitivity),
      'threshold_source':'Funcs/estima_S.m = 8*s_dev, raw Open Loop MA',
      'distinct_cl_threshold':'Funcs/estima_S_mf.m = 5*s_dev, separately filtered MF',
      'full_precision_values_found_in_two_source_scripts':True,
      'source_MA_S_matches_full_precision_with_rounded_Pg':True,
      'baseline_wn_parameter_not_reexecuted_from_MATLAB':True,
      'Pg_fullprecision_not_observed_directly':True,
      'Pg_source_table_rounded_only':True,
      'original_MATLAB_reexecuted':False,
      'source_thesis_or_hardware_event_log_admitted':False,
      'independent_events_certified':False,
      'prior_2013_high_low_stiction_same_hardware_identity_verified':False,
      'physical_source_reference_high_low': 'Hidalgo & Garcia, COBEM 2013, describes graphite high stiction and Teflon low friction; same recording hardware as V1 not independently proven',
      'interpretation':'Open-loop operational onset proxy matches 2019 source literals at rounding precision, not ground truth. The closed-loop 5σ routine has different source signal and preprocessing.'}
  (out/'QA_GATE.json').write_text(json.dumps(qa,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
  for row in main:print(row['material'], 'onset',row['first_threshold_cross_time_s'],'S_hat',row['S_8sigma_pressure_pct'], 'source',row['S_source_fullprecision_literal_pct'],'abs err',row['S_abs_rounding_residual_pct'],'implied Pg',row['Pg_implied_by_source_fullprecision'])
  return qa

if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('--root',required=True)
 ap.add_argument('--out',required=True)
 args=ap.parse_args()
 run(args.root,args.out)
