
'use strict';
const ValveLab=(()=>{
const names=['FCM6','SC9','SC16','ANFIS9','Linear','CubicSpline','PCHIP','Poly5','CubicRegressionSpline'];
const labels={FCM6:'FCM–TS (6 rules)',SC9:'SC–TS (9 rules)',SC16:'SC–TS (16 rules)',ANFIS9:'ANFIS–TS (9 rules)',Linear:'Linear interpolation',CubicSpline:'Cubic spline',PCHIP:'PCHIP',Poly5:'Polynomial (degree 5)',CubicRegressionSpline:'Cubic regression spline'};
const sum=a=>a.reduce((s,v)=>s+v,0),mean=a=>sum(a)/a.length,range=a=>Math.max(...a)-Math.min(...a),clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),lin=(a,b,n)=>Array.from({length:n},(_,i)=>a+(b-a)*i/(n-1));
function parse(text){
  const lines=text.replace(/^\uFEFF/,'').trim().split(/\r\n|\n|\r/).filter(x=>x.trim());
  if(!lines.length)throw Error('No data found.');
  const sep=lines[0].includes('\t')?'\t':lines[0].includes(';')?';':',';
  function fields(s){let a=[],v='',quoted=false;for(let i=0;i<s.length;i++){let c=s[i];if(c==='"'){if(quoted&&s[i+1]==='"'){v+='"';i++}else quoted=!quoted}else if(c===sep&&!quoted){a.push(v.trim());v=''}else v+=c}if(quoted)throw Error('Unclosed quoted field.');a.push(v.trim());return a}
  let h=fields(lines[0]).map(x=>x.toLowerCase().replace(/[^\w]/g,''));
  const lookup=opts=>h.findIndex(v=>opts.includes(v));
  let idx=[lookup(['time','ts','t_s','time_s','seconds','timestamp']),lookup(['op','u','u_controller_pct','controller_output','controlleroutput','demand']),lookup(['mv','x','x_valve_pct','valve_position','valveposition','stemposition'])];
  if(idx.some(i=>i<0)||new Set(idx).size!==3)throw Error('Use columns Time, OP, MV. Download the template or paste the three columns from Excel.');
  const a=lines.slice(1).map((s,k)=>{const f=fields(s);return idx.map(i=>{if(!f[i]||!Number.isFinite(Number(f[i])))throw Error(`Invalid or missing numeric value in row ${k+2}.`);return Number(f[i])})});
  validate(a);return a
}
function validate(a){
 if(a.length<60||a.length>1000)throw Error('Choose 60–1,000 consecutive paired samples.');
 if(a.some(r=>r.length!==3||r.some(v=>!Number.isFinite(v))))throw Error('All values must be finite numbers.');
 if(a.some((r,i)=>i>0&&r[0]<=a[i-1][0]))throw Error('Time must be strictly increasing. Sort and remove duplicate timestamps.');
 if(range(a.map(r=>r[1]))<=0||range(a.map(r=>r[2]))<=0)throw Error('Both OP and MV must vary.');
}
function synthetic(n=201,S=3,J=1,A=20,T=50,wave='cosine'){
 if(!Number.isInteger(n)||n<60||n>1000||!Number.isFinite(S)||!Number.isFinite(J)||!Number.isFinite(A)||!Number.isFinite(T)||S<=0||J<0||J>S||A<=0||A>=50||T<=0||S>=2*A)throw Error('Use 0 ≤ J ≤ S < 2A, 0 < A < 50, T > 0, and 60–1,000 samples.');
 let t=lin(0,T,n),u=t.map(v=>wave==='triangle'?50-A+2*A*(1-Math.abs(2*v/T-1)):50-A*Math.cos(2*Math.PI*v/T)),dt=T/(n-1);
 let x=[u[0]+(S-J)/2],ref=u[0],vold=0,zero=0;
 for(let k=1;k<n;k++){let v=(u[k]-u[k-1])/dt,s=Math.abs(v)<1e-12?0:Math.sign(v),o=Math.abs(vold)<1e-12?0:Math.sign(vold);zero=s===0?zero+1:0;
 if(s!==0&&o!==0&&s!==o){ref=u[k-1];x.push(x[k-1])}
 else if(zero>=2){ref=u[k];x.push(x[k-1])}
 else if(s===0){x.push(x[k-1])}
 else if(Math.abs(u[k]-ref)>S){x.push(clamp(u[k]-s*(S-J)/2,0,100))}
 else x.push(x[k-1]);if(s!==0)vold=v}
 return t.map((v,i)=>[v,u[i],x[i]])
}
function split(n,protocol,seed=20261003){
 let all=Array.from({length:n},(_,i)=>i),k=Math.round(.7*n),size=n-k,te;
 if(protocol==='random'){let a=all.slice();let s=seed>>>0;const rng=()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296};for(let i=n-1;i>0;i--){let j=Math.floor(rng()*(i+1));[a[i],a[j]]=[a[j],a[i]]}te=a.slice(k).sort((a,b)=>a-b)}
 else{let start=protocol==='start'?0:protocol==='end'?k:Math.floor((n-size)/2);te=all.slice(start,start+size)}
 let set=new Set(te);return {tr:all.filter(i=>!set.has(i)),te}
}
function solve(A,B){
 let n=A.length,m=B[0].length,C=A.map((r,i)=>r.slice().concat(B[i]));
 for(let i=0;i<n;i++){let k=i;for(let j=i+1;j<n;j++)if(Math.abs(C[j][i])>Math.abs(C[k][i]))k=j;
 if(!Number.isFinite(C[k][i])||Math.abs(C[k][i])<1e-14)throw Error('Rank-deficient numerical system.');
 [C[i],C[k]]=[C[k],C[i]];let d=C[i][i];for(let j=i;j<n+m;j++)C[i][j]/=d;
 for(let j=0;j<n;j++)if(j!==i){let c=C[j][i];if(c!==0)for(let h=i;h<n+m;h++)C[j][h]-=c*C[i][h]}}
 return C.map(r=>r.slice(n))
}
function fit(A,Y,ridge=0){
 let m=A[0].length,G=Array.from({length:m},()=>Array(m).fill(0)),B=Array.from({length:m},()=>[0,0]);
 for(let i=0;i<A.length;i++){let r=A[i];for(let j=0;j<m;j++){B[j][0]+=r[j]*Y[i][0];B[j][1]+=r[j]*Y[i][1];for(let k=0;k<m;k++)G[j][k]+=r[j]*r[k]}}
 for(let j=0;j<m;j++)G[j][j]+=ridge;return solve(G,B)
}
function mult(A,B){return A.map(r=>[sum(r.map((v,i)=>v*B[i][0])),sum(r.map((v,i)=>v*B[i][1]))])}
function design(X,c,s){
 // Match audit.py's declared Gaussian normalization, including its EPS denominator.
 return X.map(x=>{let w=c.map((v,i)=>Math.exp(-(((x-v)/s[i])**2)));let tot=sum(w)+Number.EPSILON;return w.flatMap(v=>[v*x/tot,v/tot])})
}
function centersFCM(X,n=6){let c=lin(X[0]+.05,X.at(-1)-.05,n);
 for(let iter=0;iter<300;iter++){let num=Array(n).fill(0),den=Array(n).fill(0);for(let x of X){let q=c.map(v=>1/(Math.abs(x-v)+1e-12)**2);let s=sum(q);for(let j=0;j<n;j++){let w=(q[j]/s)**2;num[j]+=w*x;den[j]+=w}}let nc=num.map((v,j)=>v/den[j]).sort((a,b)=>a-b);let d=Math.max(...nc.map((v,j)=>Math.abs(v-c[j])));c=nc;if(d<1e-10)break}return c
}
function centersSC(X,Y,n,r){
 let a=X.map((x,i)=>[x,...Y[i]]);for(let j=0;j<3;j++){let v=a.map(r=>r[j]),lo=Math.min(...v),s=range(v)||1;a.forEach(r=>r[j]=(r[j]-lo)/s)}
 let D=a.map(v=>a.map(w=>sum(v.map((x,j)=>(x-w[j])**2)))),pot=D.map(row=>sum(row.map(d=>Math.exp(-4*d/r**2)))),c=[];
 for(let k=0;k<n;k++){let i=pot.indexOf(Math.max(...pot)),p=pot[i];c.push(X[i]);pot=pot.map((v,j)=>Math.max(0,v-p*Math.exp(-4*D[i][j]/(1.25*r)**2)));pot[i]=0}
 return c.sort((a,b)=>a-b)
}
function widths(c,f,m){let g=c.slice(1).map((v,i)=>v-c[i]);return c.map((_,i)=>Math.max(m,f*(i===0?g[0]:i===c.length-1?g.at(-1):(g[i-1]+g[i])/2)))}
function nelder(fun,p0,iter=90){
 let n=p0.length,s=[p0.slice()];for(let i=0;i<n;i++){let p=p0.slice();p[i]=p[i]===0?.00025:p[i]*1.05;s.push(p)}
 let a=s.map(p=>({p,f:fun(p)})),mix=(x,y,k)=>x.map((v,i)=>v+k*(y[i]-v));
 for(let it=1;it<iter;it++){a.sort((x,y)=>x.f-y.f);let best=a[0],last=a[n],cent=Array.from({length:n},(_,i)=>sum(a.slice(0,n).map(z=>z.p[i]))/n);
 if(Math.max(...a.slice(1).flatMap(z=>z.p.map((v,i)=>Math.abs(v-best.p[i]))))<1e-8&&Math.max(...a.map(z=>Math.abs(z.f-best.f)))<1e-10)break;
 let r=mix(cent,last.p,-1),fr=fun(r);
 if(fr<best.f){let e=mix(cent,last.p,-2),fe=fun(e);a[n]=fe<fr?{p:e,f:fe}:{p:r,f:fr}}
 else if(fr<a[n-1].f)a[n]={p:r,f:fr};
 else{let out=fr<last.f,c=out?mix(cent,last.p,-.5):mix(cent,last.p,.5),fc=fun(c);
 if(fc<(out?fr:last.f)||out&&fc===fr)a[n]={p:c,f:fc};else for(let j=1;j<=n;j++){let p=mix(best.p,a[j].p,.5);a[j]={p,f:fun(p)}}}
 }a.sort((x,y)=>x.f-y.f);return a[0].p
}
function fuzzy(X,Y,Q,m){let c,s;if(m==='FCM6'){c=centersFCM(X);s=widths(c,.58,.05)}else{let [n,r,min]=m==='SC16'?[16,.31,.012]:[9,.42,.025];c=centersSC(X,Y,n,r);s=widths(c,1,min)}
 if(m==='ANFIS9'){let n=c.length,p0=c.concat(s.map(Math.log));
 let fn=p=>{let C=p.slice(0,n),S=p.slice(n).map(Math.exp);if(C.some(v=>v<0||v>1)||S.some(v=>v<.008||v>.35))return 1000+sum(p.map((v,i)=>(v-p0[i])**2));
 try{let a=design(X,C,S),pred=mult(a,fit(a,Y,1e-8)),cc=C.slice().sort((a,b)=>a-b);return mean(pred.flatMap((v,i)=>v.map((w,j)=>(w-Y[i][j])**2)))+5*sum(cc.slice(1).map((v,i)=>Math.max(0,.008-v+cc[i])**2))+1e-6*mean(p.map((v,i)=>(v-p0[i])**2))}catch{return 1e6}};
 let p=nelder(fn,p0),pairs=p.slice(0,n).map((v,i)=>[clamp(v,0,1),clamp(Math.exp(p[n+i]),.008,.35)]).sort((a,b)=>a[0]-b[0]);c=pairs.map(r=>r[0]);s=pairs.map(r=>r[1])}
 return mult(design(Q,c,s),fit(design(X,c,s),Y,1e-8))
}
function interval(X,x){if(x<=X[0])return 0;if(x>=X.at(-1))return X.length-2;let l=0,r=X.length-1;while(r-l>1){let m=(l+r)>>1;if(X[m]<=x)l=m;else r=m}return l}
function slopesPCHIP(X,y){let h=X.slice(1).map((v,i)=>v-X[i]),d=y.slice(1).map((v,i)=>(v-y[i])/h[i]),n=y.length,s=Array(n).fill(0);
 let edge=(h0,h1,d0,d1)=>{let a=((2*h0+h1)*d0-h0*d1)/(h0+h1);if(Math.sign(a)!==Math.sign(d0))return 0;if(Math.sign(d0)!==Math.sign(d1)&&Math.abs(a)>3*Math.abs(d0))return 3*d0;return a};
 s[0]=edge(h[0],h[1],d[0],d[1]);s[n-1]=edge(h.at(-1),h.at(-2),d.at(-1),d.at(-2));for(let i=1;i<n-1;i++)if(d[i-1]*d[i]>0){let a=2*h[i]+h[i-1],b=h[i]+2*h[i-1];s[i]=(a+b)/(a/d[i-1]+b/d[i])}return s
}
function cubicSecond(X,y){let n=X.length,h=X.slice(1).map((v,i)=>v-X[i]),d=y.slice(1).map((v,i)=>(v-y[i])/h[i]),A=Array.from({length:n},()=>Array(n).fill(0)),B=Array.from({length:n},()=>[0]);
 A[0][0]=-h[1];A[0][1]=h[0]+h[1];A[0][2]=-h[0];
 A[n-1][n-3]=-h[n-2];A[n-1][n-2]=h[n-3]+h[n-2];A[n-1][n-1]=-h[n-3];
 for(let i=1;i<n-1;i++){A[i][i-1]=h[i-1];A[i][i]=2*(h[i-1]+h[i]);A[i][i+1]=h[i];B[i][0]=6*(d[i]-d[i-1])}
 return solve(A,B).map(r=>r[0])
}
function conventional(X,Y,Q,m){
 if(m==='Poly5'){let f=x=>[1,x,x*x,x**3,x**4,x**5];return mult(Q.map(f),fit(X.map(f),Y))}
 if(m==='CubicRegressionSpline'){let knots=lin(X[0],X.at(-1),9).slice(1,-1);
 // A fixed-knot cubic regression spline with truncated-power basis, same spline space as the R1 B-spline fit.
 let f=x=>[1,x,x*x,x**3,...knots.map(k=>Math.max(0,x-k)**3)];return mult(Q.map(f),fit(X.map(f),Y))}
 let ys=[Y.map(r=>r[0]),Y.map(r=>r[1])],aux=ys.map(y=>m==='PCHIP'?slopesPCHIP(X,y):m==='CubicSpline'?cubicSecond(X,y):null);
 return Q.map(q=>{let i=interval(X,q),h=X[i+1]-X[i],t=(q-X[i])/h,a=1-t,b=t;return ys.map((y,j)=>{let d=aux[j];if(m==='Linear')return a*y[i]+b*y[i+1];if(m==='PCHIP')return (2*t**3-3*t*t+1)*y[i]+(t**3-2*t*t+t)*h*d[i]+(-2*t**3+3*t*t)*y[i+1]+(t**3-t*t)*h*d[i+1];return a*y[i]+b*y[i+1]+((a**3-a)*d[i]+(b**3-b)*d[i+1])*h*h/6})})
}
function analyze(a,protocol='random',seed=20261003,custom=null){
 validate(a);if(!['random','gap','start','end'].includes(protocol))throw Error('Unknown split.');if(!Number.isSafeInteger(seed)||seed<0||seed>4294967295)throw Error('Invalid seed.');
 let n=a.length,{tr,te}=custom||split(n,protocol,seed);
 if(tr.length<30||te.length<1||new Set([...tr,...te]).size!==n||tr.length+te.length!==n||[...tr,...te].some(i=>!Number.isInteger(i)||i<0||i>=n))throw Error('Invalid split registry.');
 let y=a.map(r=>r.slice(1)),lo=[0,1].map(j=>Math.min(...tr.map(i=>y[i][j]))),span=[0,1].map(j=>range(tr.map(i=>y[i][j])));
 if(span.some(v=>!Number.isFinite(v)||v<=1e-12))throw Error('Both training channels need a positive range. Choose a different window or split.');
 let z=y.map(r=>r.map((v,j)=>(v-lo[j])/span[j])),xi=lin(0,1,n),X=tr.map(i=>xi[i]),Y=tr.map(i=>z[i]),Q=te.map(i=>xi[i]),rows=[],predictions=[];
 for(let model of names){try{let pred=names.indexOf(model)<4?fuzzy(X,Y,Q,model):conventional(X,Y,Q,model);if(pred.flat().some(v=>!Number.isFinite(v)))throw Error('Non-finite reconstruction.');
 let err=pred.map((r,i)=>r.map((v,j)=>v-z[te[i]][j])),u=Math.sqrt(mean(err.map(r=>r[0]**2))),x=Math.sqrt(mean(err.map(r=>r[1]**2))),rm=Math.sqrt((u*u+x*x)/2);
 let max=Math.max(...err.map(r=>Math.abs(r[1]))),mae=mean(err.map(r=>Math.abs(r[1])));
 rows.push({model,status:'OK',nrmse:rm,u_nrmse:u,x_nrmse:x,x_rmse_units:x*span[1],x_mae_units:mae*span[1],x_max_units:max*span[1]});
 for(let j=0;j<te.length;j++){let i=te[j],ph=pred[j].map((v,k)=>v*span[k]+lo[k]);predictions.push({model,index:i,time:a[i][0],OP_actual:a[i][1],MV_actual:a[i][2],OP_pred:ph[0],MV_pred:ph[1]})}
 }catch(e){rows.push({model,status:'HOLD: '+e.message})}}
 return {n,protocol,seed,train:tr,test:te,metrics:rows,predictions,observed:a,trainingMin:lo,trainingRange:span,uniformTime:a.slice(2).every((r,i)=>Math.abs((r[0]-a[i+1][0])-(a[1][0]-a[0][0]))<=1e-7*Math.max(1,Math.abs(a[1][0]-a[0][0])))}
}
return {parse,synthetic,analyze,split,names,labels};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=ValveLab;
