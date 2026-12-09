"""Export same-input, same-split JS/Python checks for the bundled synthetic demo.
Run: python verify_browser_engine.py OUTPUT_CSV
This is a numerical implementation check, not external scientific validation.
"""
import json,subprocess,sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.interpolate import LSQUnivariateSpline
import audit

HERE=Path(__file__).resolve().parent
rows=[]
for protocol in ('random','gap','start','end'):
    js='const a=require("./engine.js");console.log(JSON.stringify(a.analyze(a.synthetic(),'+json.dumps(protocol)+')));'
    r=json.loads(subprocess.check_output(['node','-e',js],cwd=HERE,text=True))
    y=np.asarray(r['observed'])[:,1:];tr=np.asarray(r['train']);te=np.asarray(r['test'])
    q=np.linspace(0,1,len(y));z=(y-y[tr].min(0))/np.ptp(y[tr],axis=0)
    for item in r['metrics']:
        assert item['status']=='OK',item
        name=item['model']
        if name=='CubicRegressionSpline':
            pred=np.column_stack([LSQUnivariateSpline(q[tr],z[tr,j],np.linspace(q[tr].min(),q[tr].max(),9)[1:-1],k=3)(q[te]) for j in range(2)])
        else:pred=audit.fit_predict(q[tr],z[tr],q[te],name)
        ref=audit.metrics(z[te],pred)
        rows.append(dict(protocol=protocol,model=name,js_nrmse=item['nrmse'],python_nrmse=ref['nrmse'],abs_difference=abs(item['nrmse']-ref['nrmse']),tolerance=1e-6))
frame=pd.DataFrame(rows)
frame['pass']=frame.abs_difference<=frame.tolerance
output=Path(sys.argv[1] if len(sys.argv)>1 else 'browser_reference_comparison.csv')
frame.to_csv(output,index=False)
print(frame.groupby('protocol').abs_difference.max().to_string())
print('All',len(frame),'passed:',bool(frame['pass'].all()))
assert frame['pass'].all()
