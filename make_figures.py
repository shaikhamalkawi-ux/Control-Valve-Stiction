from pathlib import Path
import sys
import numpy as np, pandas as pd
import audit
out=Path(sys.argv[2])
raw=pd.read_csv(sys.argv[1])[['u_controller_pct','x_valve_pct']].to_numpy()[:201]
agg=pd.read_csv(out/'all_noise_means.csv')
den=pd.read_csv(out/'rule_density_runs.csv')
# Figure assets from actual recomputed or archived-parameter predictions
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
figdir=Path(sys.argv[3]);figdir.mkdir(exist_ok=True,parents=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelsize':9,'axes.titlesize':9,'legend.fontsize':8,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':120,'savefig.dpi':300,'axes.edgecolor':'#25303a','axes.linewidth':.9,'xtick.color':'#25303a','ytick.color':'#25303a'})
ap=pd.read_csv(out/'archived_descriptive_predictions.csv')
fr=pd.read_csv(out/'archived_descriptive_replay.csv')
label={'FCM6':'FCM–TS','SC9':'SC9–TS','SC16':'SC16–TS','ANFIS9':'ANFIS–TS','Linear':'Linear','CubicSpline':'Cubic spline','PCHIP':'PCHIP','Poly5':'Polynomial (5)','CubicRegressionSpline':'Cubic regression spline'}
col={'FCM6':'#366b98','SC9':'#188572','SC16':'#a44b37','ANFIS9':'#7057a6','Linear':'#22333b','CubicSpline':'#956824','PCHIP':'#317d83','Poly5':'#b64b7e','CubicRegressionSpline':'#666666'}
for m,fig in [('FCM6',6),('SC16',8),('SC9',10),('ANFIS9',13)]:
 pred=ap[ap.model==m].sort_values('index')[['u_pred','x_pred']].to_numpy()
 f,axes=plt.subplots(1,3,figsize=(7.1,2.55),layout='constrained')
 for ax,lims,ttl in zip(axes,[None,(27.5,36,28.5,37),(64,72,63,72)],['(a) Complete trajectory','(b) Lower reversal','(c) Upper reversal']):
  ax.plot(raw[:,0],raw[:,1],color='#161616',lw=1.4,label='Benchmark')
  ax.plot(*pred.T,color=col[m],lw=1.3,ls='--',label=label[m])
  if lims:ax.set_xlim(lims[:2]);ax.set_ylim(lims[2:])
  ax.set_xlabel('Controller output (% span)');ax.set_ylabel('Valve position (% span)')
  ax.set_title(ttl);ax.grid(alpha=.18)
 axes[0].legend(loc='upper left',frameon=False)
 f.savefig(figdir/f'Fig{fig:02d}_R1.png',bbox_inches='tight');plt.close(f)
# Fig11 uses archived-premise fixed consequent sensitivity rather than an unverified optimizer trace.
pr=pd.read_csv(out/'ridge_and_merge_sensitivity.csv')
a=pr[(pr.model=='ANFIS9') & pr.ridge.notna()]
b=pr[(pr.model=='ANFIS9') & pr.ridge.isna()]
f,axes=plt.subplots(1,2,figsize=(6.7,2.65),layout='constrained')
axes[0].semilogx(a.ridge,a.nrmse,'o-',color=col['ANFIS9']);axes[0].set(xlabel='Ridge coefficient',ylabel='Combined NRMSE',title='(a) Fixed-premise ridge sensitivity')
axes[1].plot(b.rules,b.nrmse,'o-',color=col['ANFIS9']);axes[1].set(xlabel='Number of retained rules',ylabel='Combined NRMSE',title='(b) Adjacent-center merge test');axes[1].set_xticks([6,7,8,9])
for ax in axes:ax.grid(alpha=.2)
f.savefig(figdir/'Fig11_R1.png',bbox_inches='tight');plt.close(f)
# All model means incl regression, plot protocol distinction (log scale).
vr=pd.concat([pd.read_csv(out/'validation_runs.csv'),pd.read_csv(out/'cubic_regression_runs.csv')],ignore_index=True)
vmean=vr.groupby(['protocol','model']).mean(numeric_only=True)
ordered=list(label.keys())
f,axes=plt.subplots(1,2,figsize=(7.0,3.4),layout='constrained',sharey=True)
for ax,prot,ttl in zip(axes,['random','block60'],['(a) Random 70/30 (10 splits)','(b) Contiguous blocks (5 splits)']):
 vals=[vmean.loc[(prot,m),'nrmse'] for m in ordered]
 ax.barh(range(len(ordered)),vals,color=[col[m] for m in ordered]);ax.set_xscale('log');ax.set_yticks(range(len(ordered)),[label[m] for m in ordered]);ax.invert_yaxis();ax.set_xlabel('Mean NRMSE (log scale)');ax.set_title(ttl);ax.grid(axis='x',alpha=.2)
f.savefig(figdir/'Fig20_R1.png',bbox_inches='tight');plt.close(f)
# Noise clean-test, plotting four fuzzy models and meaningful conventional methods.
f,ax=plt.subplots(figsize=(6.8,3.4),layout='constrained')
for m in ordered:
 a=agg[(agg.target=='clean_test')&(agg.model==m)].sort_values('sigma')
 ax.plot(100*a.sigma,a.nrmse,marker='o',ms=3,lw=1.4,color=col[m],ls='-' if m in audit.MODELS[:4] else '--',label=label[m])
ax.set(xlabel='Training-noise SD (% of training channel range)',ylabel='Mean clean-test NRMSE');ax.grid(alpha=.2);ax.legend(ncol=3,frameon=False,loc='upper left',fontsize=7)
f.savefig(figdir/'Fig21_R1.png',bbox_inches='tight');plt.close(f)
f,ax=plt.subplots(figsize=(5.7,2.8),layout='constrained')
a=den.groupby('rules').nrmse.mean()
ax.plot(a.index,a.values,'o-',color=col['SC16']);ax.set(xlabel='Subtractive-clustering rule count',ylabel='Mean test NRMSE');ax.set_xticks(a.index);ax.grid(alpha=.2)
f.savefig(figdir/'Fig22_R1.png',bbox_inches='tight');plt.close(f)
print('figures',[(f.name,f.stat().st_size) for f in figdir.iterdir()])
lo=raw.min(0);span=np.ptp(raw,axis=0);q=(raw[:,0]-lo[0])/span[0];yy=(raw-lo)/span
cc=np.linspace(0,1,16);ss=np.full(16,.08);B=audit.fitcoef(q,yy[:,1:],cc,ss)
xp=lo[1]+span[1]*(audit.design(q,cc,ss)@B).ravel()
fig,ax=plt.subplots(figsize=(6.6,3.6));ax.plot(raw[:,0],raw[:,1],label='Numerical benchmark',lw=1.7);ax.plot(raw[:,0],xp,'--',label='Static TS16',lw=1.5);ax.set(xlabel='Controller output (% span)',ylabel='Valve position (% span)');ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(figdir/'Fig19_Static_TS16.png',dpi=200);plt.close(fig)
