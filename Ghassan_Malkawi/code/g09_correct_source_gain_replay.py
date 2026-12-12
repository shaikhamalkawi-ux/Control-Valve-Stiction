#!/usr/bin/env python3
"""56H7 G09: source-faithful correction of G08 pressure-gain reporting.

Reads the four already-admitted original archives from disk; neither edits nor
redistributes source recordings. Calls SciPy with the original recurrence and
an independent bounded variable-projection LS fit as an adversarial check.
This does NOT execute MATLAB, prove a new friction law, or certify physical stick.
"""
import argparse, csv, hashlib, io, json, platform, re, zipfile
from pathlib import Path
import numpy as np
import scipy
from scipy.io import loadmat
from scipy.optimize import minimize, minimize_scalar
from scipy.signal import lfilter

EXPECTED = {
    'Experimental Data.zip': '5c86f86d73cda63b2adee65d9ed4a7a38a217bd3e7b372ae0c6a805718be3c47',
    'Funcs.zip': '1088fc5116e8df3aac546933b54c8a41243781a2b7da130ebb0c846b493c2032',
    'Identificação com Dados Reais.zip': 'b543dacb6b53a4870603049f5b36201643f120df7ad72b6a2bdc159e96afbde5',
    'Identificação MF com Dados Experimentais.zip': '23cee37da200fb97bc57b7a0f23e3c89139262578daf0388045ffc34df44041e',
}
VALVES = {
    'grafite': ('Graphite', 1666.49, 23.718774311954462),
    'teflon': ('Teflon', 1726.54, 0.516156822550698),
}

def shafile(p):
    h=hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda:f.read(2**20),b''):
            h.update(b)
    return h.hexdigest()

def pressure_prediction(a,b,c,p0,op):
    return np.r_[p0, lfilter([1.0],[1.0,-a],b+c*op[:-1],zi=[a*p0])[0]]

def nelder_mead_fit(p,op,dt):
    start=np.array([np.exp(-dt), 5e4*dt, 2e3*dt],dtype=float)
    simplex=np.vstack([start,start+np.diag(start*.05)])
    def objective(theta):
        a,b,c=theta
        if not (0 < a < 1) or not np.isfinite(theta).all():return 1e20
        return float(np.linalg.norm(pressure_prediction(a,b,c,p[0],op)-p))
    res=minimize(objective,start,method='Nelder-Mead',options={
        'initial_simplex':simplex,'maxiter':1000,'xatol':1e-7,'fatol':1e-7})
    assert res.success,(res.message,res.x)
    return res.x, float(res.fun),int(res.nit),int(res.nfev)

def varpro_fit(p,op,dt):
    # For a fixed discrete pole a, recursively predict pressure as
    # P_k = a^k P_0 + b*(1-a^k)/(1-a) + c*sum_{j<k} a^(k-1-j)*OP_j.
    # Thus b,c are conditionally linear; solve via QR/SVD then one-dimensional a.
    k=np.arange(1,len(p),dtype=float)
    def solve_at_a(a,full=False):
        decay=np.exp(np.log(a)*k)
        g=-np.expm1(np.log(a)*k)/(1-a)
        h=lfilter([1.0],[1.0,-a],op[:-1])
        X=np.column_stack((g,h))
        coef,residual,rank,_=np.linalg.lstsq(X,p[1:]-decay*p[0],rcond=None)
        assert rank==2,'rank deficient pressure model'
        norm=float(np.linalg.norm(X@coef-(p[1:]-decay*p[0])))
        if full:return np.array([a,*coef],dtype=float),norm,rank
        return norm
    result=minimize_scalar(solve_at_a,bounds=(.980,.9999),method='bounded',
                          options={'xatol':1e-14,'maxiter':300})
    assert result.success
    theta,loss,rank=solve_at_a(float(result.x),full=True)
    return theta,loss,int(result.nfev)

def onset(pmat,source_name,wip,dt):
    x=np.asarray(pmat['LVDT_'+source_name],dtype=float).ravel()*2.9
    press=np.asarray(pmat['PT_'+source_name],dtype=float).ravel()*25000
    t=np.arange(len(x))*dt
    excitation=float(pmat['t_exc']); assert len(x)==50001 and abs(excitation-90)<1e-8
    basestart=max(80,60+5/wip)
    baseline=(t>=basestart)&(t<=90)
    baseline_mean=float(np.mean(x[baseline]))
    baseline_sd=float(np.std(x[baseline],ddof=1))
    i0=int(np.flatnonzero(t>=excitation)[0])
    first=int(np.flatnonzero((t>=excitation)&(np.abs(x-baseline_mean)>8*baseline_sd))[0])
    return {'first_index':first,'first_s':float(t[first]),'sd_mm':baseline_sd,
            'pressure_delta_Pa':float(press[i0]-press[first]),'baseline_n':int(baseline.sum()),
            'baseline_start_s':basestart}

def rowformat(rows,path):
    with path.open('w',newline='',encoding='utf-8') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)

def run(root,out):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    actual={name:shafile(root/name) for name in EXPECTED}
    assert actual==EXPECTED,'Original source SHA-256 mismatch'
    r=[]
    with zipfile.ZipFile(root/'Experimental Data.zip') as data,\
         zipfile.ZipFile(root/'Funcs.zip') as code,\
         zipfile.ZipFile(root/'Identificação com Dados Reais.zip') as callers:
        original=code.read('Funcs/estima_wn_alt.m').decode('latin1')
        model=code.read('Funcs/ipModel.m').decode('latin1')
        residues=code.read('Funcs/ipResidues.m').decode('latin1')
        sm=code.read('Funcs/estima_S.m').decode('latin1')
        assert 'Pg = theta(3)/dt/wn;' in original
        assert 'P0 = theta(2)/dt/wn;' in original
        assert 'wn = -log(theta(1))./dt;' in original
        assert 'theta(3)*OP(i-1)' in model
        assert 'P(1)' in residues and 'sqrt(sum((P-P_hat).^2))' in residues
        assert '8*s_dev' in sm and 'max(80,60+5/wc)' in sm
        for key,(valve,pg_ref,S_ref) in VALVES.items():
            caller=callers.read('Identificação com Dados Reais/identifica_parametros_'+key+'.m').decode('latin1')
            assert "estima_wn_alt(dados_wn.t, dados_wn.P, dados_wn.OP, [1, 5e4, 2e3])" in caller
            assert 'int64(40/dados_wn.dt:end)' in caller
            if key=='grafite':reference=callers.read('Identificação com Dados Reais/run_estimations_real.m').decode('latin1')
            assert str(S_ref) in reference
            mat=loadmat(io.BytesIO(data.read(f'Experimental Data/MA/{key}_ident_wn.mat')),squeeze_me=True)
            dt=float(mat['dt']); assert abs(dt-.005)<1e-12
            i0=int(round(40/dt))-1  # MATLAB int64(40/dt:end), 1-based
            p=np.asarray(mat['PT_'+key],dtype=float).ravel()[i0:]*25000
            op=np.asarray(mat['IP_'+key],dtype=float).ravel()[i0:]*10
            assert np.isfinite(p).all() and np.isfinite(op).all()
            th,sse,iterations,evals=nelder_mead_fit(p,op,dt)
            vth,vloss,vevals=varpro_fit(p,op,dt)
            a,b,c=th
            wn=float(-np.log(a)/dt)
            gamma=float(-np.expm1(-wn*dt)/(wn*dt))
            pg_steady=float(c/(1-a))  # G08's incorrect surrogate for SOURCE Pg
            p0_steady=float(b/(1-a))
            pg_source=float(c/(dt*wn)) # exact MATLAB source formula
            p0_source=float(b/(dt*wn))
            assert abs(pg_source-pg_steady*gamma)<3e-8
            assert abs(p0_source-p0_steady*gamma)<3e-8
            # Different optimizer class: conditional (b,c) linear least-squares plus 1D pole search
            av,bv,cv=vth
            vwn=float(-np.log(av)/dt)
            vpg_source=float(cv/(dt*vwn))
            assert abs(pg_source-vpg_source)<.0001,(valve,pg_source,vpg_source)
            assert abs(sse-vloss)<.05,(valve,sse,vloss)
            # The published reference Pg constants have 2 decimal places.
            assert round(pg_source,2)==round(pg_ref,2),(valve,pg_source,pg_ref)
            dS=loadmat(io.BytesIO(data.read(f'Experimental Data/MA/{key}_ident_S.mat')),squeeze_me=True)
            ev=onset(dS,key,wn,dt)
            S_correct=float(ev['pressure_delta_Pa']/pg_source)
            S_steady=float(ev['pressure_delta_Pa']/pg_steady)
            assert abs(S_correct-S_ref)<3e-7,(valve,S_correct,S_ref)
            assert abs(S_steady-S_ref)>.001 if key=='teflon' else abs(S_steady-S_ref)>.05
            # Source Table is rounded to two decimals; not independent hardware truth.
            r.append({
                'valve':valve,'n_ident_wn_fitted':len(p),'n_ident_S_original':len(np.asarray(dS['LVDT_'+key]).ravel()),
                'nominal_dt_seconds':f'{dt:.6f}',
                'discrete_pole_a':f'{a:.15f}',
                'discrete_intercept_b':f'{b:.12f}',
                'discrete_OP_gain_c':f'{c:.12f}',
                'source_wn_s_inverse':f'{wn:.12f}',
                'source_P0_Pa':f'{p0_source:.9f}',
                'G08_INCORRECT_Pg_steady_state_Pa_per_pct':f'{pg_steady:.9f}',
                'SOURCE_CORRECT_Pg_Pa_per_pct':f'{pg_source:.9f}',
                'SOURCE_table_Pg_rounded':f'{pg_ref:.2f}',
                'Pg_source_minus_table_Pa_per_pct':f'{pg_source-pg_ref:.9f}',
                'SOURCE_conversion_factor':f'{gamma:.12f}',
                'varpro_independent_correct_Pg':f'{vpg_source:.9f}',
                '8sigma_first_movement_nominal_s':f'{ev["first_s"]:.6f}',
                '8sigma_baseline_sd_mm':f'{ev["sd_mm"]:.10f}',
                '8sigma_pressure_delta_Pa':f'{ev["pressure_delta_Pa"]:.9f}',
                'S_correct_source_conversion':f'{S_correct:.12f}',
                'S_incorrect_G08_conversion':f'{S_steady:.12f}',
                'S_original_source_code_literal':f'{S_ref:.12f}',
                'absolute_S_gap_correct_vs_source':f'{abs(S_correct-S_ref):.12f}',
                'original_MATLAB_executed':False,
                'independent_event_labels_available':False
            })
            print(valve,'G08 steady Pg=',pg_steady,'correct Pg=',pg_source,'source table=',pg_ref,
                  'source S=',S_ref,'correct S=',S_correct,'varpro=',vpg_source)
    rowformat(r,out/'G09_CORRECTED_PRESSURE_GAIN_SOURCE_REPLAY.csv')
    qa={
        'source_sha256_match_all_four':True,
        'source_wn_Pg_P0_formulas_verified_literal':True,
        'source_input_call_chain_and_initialization_verified':True,
        'G08_discrete_vs_continuous_conversion_error_explains_difference':True,
        'corrected_Pg_matches_reference_rounded_2dp_both_valves':True,
        'independent_variable_projection_agrees_with_Nelder_Mead_both_valves_within_0_0001':True,
        'corrected_8sigma_S_matches_source_literal_both_valves_within_3e_7':True,
        'data_reparsed_from_original_MAT_file_in_zip':True,
        'original_MATLAB_executed':False,
        'original_source_optimization_bitwise_parity_claimed':False,
        'physical_stiction_event_labels_independent':False,
        'g09_scope':'Corrects G08 assistant-side parameter conversion; not a new algorithm or independent physical fault validation',
        'source_sha256':actual,
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},
    }
    (out/'G09_QA.json').write_text(json.dumps(qa,indent=2,sort_keys=True,ensure_ascii=False)+'\n',encoding='utf-8')
    return r,qa

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',required=True);ap.add_argument('--out',required=True);ns=ap.parse_args();run(ns.root,ns.out)
