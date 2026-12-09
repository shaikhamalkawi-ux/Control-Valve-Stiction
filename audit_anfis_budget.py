"""Diagnostic sensitivity to declared ANFIS iteration budgets; not a selected benchmark.
Usage: python audit_anfis_budget.py ORIGINAL_CSV OUTPUT_DIRECTORY
The three budgets are fixed before running: 90 (R1), 250, 1000.
All outcomes are retained; none is selected using held-out error.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import audit
raw=pd.read_csv(sys.argv[1])[['u_controller_pct','x_valve_pct']].to_numpy()[:201]
out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
xi=np.linspace(0,1,len(raw));minimize=audit.minimize
record={}
def observed_minimize(*args,**kwargs):
    result=minimize(*args,**kwargs)
    record.update(success=bool(result.success),status=int(result.status),message=str(result.message),
                  nit=int(result.nit),nfev=int(result.nfev),training_objective=float(result.fun))
    return result
audit.minimize=observed_minimize
rows=[]
for budget in (90,250,1000):
    for protocol,repeat,tr,te in audit.partitions(len(raw)):
        if protocol!='random':continue
        lo=raw[tr].min(0);span=np.ptp(raw[tr],axis=0);y=(raw-lo)/span
        pred=audit.fit_predict(xi[tr],y[tr],xi[te],'ANFIS9',maxiter=budget)
        rows.append(dict(budget=budget,repeat=repeat,**record,**audit.metrics(y[te],pred)))
runs=pd.DataFrame(rows);runs.to_csv(out/'anfis_budget_diagnostic_runs.csv',index=False)
summary=runs.groupby('budget').agg(n=('repeat','size'),successes=('success','sum'),
    mean_nrmse=('nrmse','mean'),sd_nrmse=('nrmse','std'),mean_x_nrmse=('x_nrmse','mean'),
    mean_objective=('training_objective','mean')).reset_index()
summary.to_csv(out/'anfis_budget_diagnostic_summary.csv',index=False)
print(summary.to_string(index=False))
print(runs.groupby(['budget','message']).size().to_string())
