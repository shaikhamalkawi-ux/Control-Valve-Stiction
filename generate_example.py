"""Generate numerical demonstration data from the independent state-law implementation.
No measurements or original author archive are used. Output is NOT a physical valve dataset.
"""
import argparse
import numpy as np
import pandas as pd
from audit import generate

def build():
    t=np.arange(801,dtype=float)*.25
    u=50-20*np.cos(2*np.pi*t/50)
    x,state,ref,direction,event=generate(u,3.,1.,.25)
    return pd.DataFrame(dict(t_s=t,u_controller_pct=u,x_valve_pct=x,
        state=np.where(state,'STUCK','MOVING'),u_stick_reference_pct=ref,
        direction=direction,transition=event))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',default='generated_example.csv')
    a=p.parse_args();build().to_csv(a.output,index=False)
