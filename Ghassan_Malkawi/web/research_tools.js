'use strict';
// Browser-only diagnostics. The original nine-model fitting kernel is reused.
const ResearchTools=(()=>{
 const rms=a=>Math.hypot(...a)/Math.sqrt(a.length);
 const rmse=(a,b)=>rms(a.map((x,i)=>x-b[i]));
 function validatePair(a,b){
  if(!Array.isArray(a)||!Array.isArray(b)||a.length!==b.length||a.length<60||a.length>1000)throw Error('Use two records with the same 60–1,000 aligned rows.');
  for(const rows of [a,b]){if(rows.some((r,i)=>r.length!==3||r.some(x=>!Number.isFinite(x))||(i&&r[0]<=rows[i-1][0])))throw Error('Rows must contain finite Time, OP and MV with strictly increasing Time.');}
  const dt=Math.max(...a.map((r,i)=>Math.abs(r[0]-b[i][0]))),du=Math.max(...a.map((r,i)=>Math.abs(r[1]-b[i][1])));
  const tt=1e-9*Math.max(1,...a.map(r=>Math.abs(r[0])),...b.map(r=>Math.abs(r[0]))),ut=1e-9*Math.max(1,...a.map(r=>Math.abs(r[1])),...b.map(r=>Math.abs(r[1])));
  if(dt>tt||du>ut)throw Error('Alignment HOLD: Time and OP must match row by row within numerical tolerance. No automatic resampling or alignment is performed.');
  return {dt,du,tt,ut};
 }
 function pair(a,b,anchorBudget=101){
  const alignment=validatePair(a,b),n=a.length,xi=a.map((_,i)=>i/(n-1)),g=a.map(r=>r[2]),h=b.map(r=>r[2]);
  if(!Number.isInteger(anchorBudget)||anchorBudget<30||anchorBudget>201)throw Error('Select a valid anchor budget.');
  const k=Math.min(anchorBudget,n),anchors=Array.from({length:k},(_,i)=>Math.round(i*(n-1)/(k-1))),X=anchors.map(i=>xi[i]);
  const d=rmse(g,h),diam=g.map((x,i)=>Math.abs(x-h[i])),peak=Math.max(...diam),peakIndex=diam.indexOf(peak),rows=[],predictions={};
  for(const [label,s,t] of [['A to B',a,b],['B to A',b,a]]){
   const Y0=anchors.map(i=>s[i].slice(1)),lo=[0,1].map(j=>Math.min(...Y0.map(r=>r[j]))),span=[0,1].map(j=>Math.max(...Y0.map(r=>r[j]))-lo[j]);
   if(span.some(x=>!Number.isFinite(x)||x<=1e-12))throw Error('Source training anchors must have nonzero OP and MV ranges.');
   const Y=Y0.map(r=>r.map((v,j)=>(v-lo[j])/span[j]));
   for(const model of ValveLab.names){try{
    const z=ValveLab.names.indexOf(model)<4?ValveLab.fuzzy(X,Y,xi,model):ValveLab.conventional(X,Y,xi,model);
    const p=z.map(r=>r[1]*span[1]+lo[1]);if(p.some(x=>!Number.isFinite(x)))throw Error('Non-finite prediction');
    const es=rmse(p,s.map(r=>r[2])),et=rmse(p,t.map(r=>r[2])),lower=Math.abs(d-es),upper=d+es,tol=1e-9*Math.max(1,upper,et);
    if(et<lower-tol||et>upper+tol)throw Error('Triangle identity numerical check failed');
    rows.push({direction:label,model,anchors:k,rows:n,source_fit_rmse:es,target_rmse:et,pair_rmse:d,directed_lower:lower,directed_upper:upper,status:'OK'});predictions[label+'|'+model]=p;
   }catch(e){rows.push({direction:label,model,anchors:k,rows:n,status:'HOLD: '+e.message});}}
  }
  return {alignment,n,k,d,floor:d/2,peak,peakIndex,phase:xi[peakIndex],localBound:peak/2,rows,predictions,xi,g,h};
 }
 // Source law on a supplied finite OP sequence; used only in the generated-law example.
 function generate(u,S,J,dt=.25){
  if(!(S>0&&J>=0&&J<=S&&dt>0))throw Error('Use 0 ≤ J ≤ S and a positive sample interval.');
  let x=[u[0]+(S-J)/2],state=[true],ref=u[0],vold=0,zero=0;
  const clip=v=>Math.min(100,Math.max(0,v));
  for(let k=1;k<u.length;k++){
   let uk=clip(u[k]),up=clip(u[k-1]),v=(uk-up)/dt,s=Math.abs(v)<1e-12?0:Math.sign(v),o=Math.abs(vold)<1e-12?0:Math.sign(vold),z=x[k-1],st=false;
   if(u[k]>=100||u[k]<=0){z=clip(u[k]);ref=uk;}
   else {let changed=s!==0&&o!==0&&s!==o;zero=s===0?zero+1:0;
    if(changed){ref=up;st=true;}else if(zero>=2){ref=uk;st=true;}else if(s===0){st=state[k-1];}else if(Math.abs(uk-ref)>S){z=clip(uk-s*(S-J)/2);}else st=true;}
   x.push(z);state.push(st);if(s!==0)vold=v;
  }
  return {x,state};
 }
 function sj(S,nominal){
  const D=1,J=S-2*D,u=nominal.map(r=>r[1]);if(!Number.isFinite(S)||S<2||S>5)throw Error('Choose S from 2 to 5 percentage points.');
  const model=generate(u,S,J),base=generate(u,3,1),probe=[30,32.99,40,30],p=generate(probe,S,J).x,q=generate(probe,3,1).x;
  return {S,J,maxDifference:Math.max(...model.x.map((x,i)=>Math.abs(x-base.x[i]))),maxProbeDifference:Math.max(...p.map((x,i)=>Math.abs(x-q[i]))),sameState:model.state.every((v,i)=>v===base.state[i]),probe,p,q,trajectory:model.x,reference:base.x};
 }
 function pressure(a,b,c,p0,op){if(![a,b,c,p0,...op].every(Number.isFinite)||a<=0||a>=1||op.length<2)throw Error('Use finite values and 0 < a < 1.');let p=[p0];for(let i=1;i<op.length;i++){let v=a*p[i-1]+b+c*op[i-1];if(!Number.isFinite(v))throw Error('Pressure recurrence overflow.');p.push(v);}return p;}
 return {validatePair,pair,generate,sj,pressure};
})();
