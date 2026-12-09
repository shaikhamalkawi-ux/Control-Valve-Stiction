"""Compare the browser numerical engine and the independent Python reference on the same splits.
This tests implementation agreement on the synthetic demo, not external validation.
"""
import json, subprocess, unittest
from pathlib import Path
import numpy as np
from scipy.interpolate import LSQUnivariateSpline
import audit

HERE=Path(__file__).resolve().parent
class TestBrowserEngine(unittest.TestCase):
    def test_same_split_metrics(self):
        for protocol in ('random','gap','start','end'):
            script='const a=require("./engine.js");console.log(JSON.stringify(a.analyze(a.synthetic(),'+json.dumps(protocol)+')));'
            r=json.loads(subprocess.check_output(['node','-e',script],cwd=HERE,text=True))
            y=np.asarray(r['observed'])[:,1:];tr=np.asarray(r['train']);te=np.asarray(r['test'])
            self.assertEqual(len(set(tr)&set(te)),0);self.assertEqual(len(tr)+len(te),len(y))
            self.assertEqual(len(r['metrics']),9)
            q=np.linspace(0,1,len(y));z=(y-y[tr].min(0))/np.ptp(y[tr],axis=0)
            for row in r['metrics']:
                self.assertEqual(row['status'],'OK')
                m=row['model']
                if m=='CubicRegressionSpline':
                    pred=np.column_stack([LSQUnivariateSpline(q[tr],z[tr,j],np.linspace(q[tr].min(),q[tr].max(),9)[1:-1],k=3)(q[te]) for j in range(2)])
                else:
                    pred=audit.fit_predict(q[tr],z[tr],q[te],m)
                err=abs(row['nrmse']-audit.metrics(z[te],pred)['nrmse'])
                # Fixed tolerances are acceptance thresholds for this implementation check only.
                tol=1e-6 if protocol in ('random','gap') else 1e-3
                self.assertLessEqual(err,tol,(protocol,m,err))
    def test_invalid_input(self):
        script='const a=require("./engine.js");let rejected=0;for(const x of ["Time,OP,MV\\n0,1,2", "OP,MV\\n1,2"]){try{a.parse(x)}catch{rejected++}}process.stdout.write(String(rejected));'
        self.assertEqual(subprocess.check_output(['node','-e',script],cwd=HERE,text=True).strip(),'2')
if __name__=='__main__':unittest.main()
