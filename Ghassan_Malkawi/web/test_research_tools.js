'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../..'),ctx=vm.createContext({});
const engine=fs.readFileSync(path.join(root,'engine.js'),'utf8').replace('return {parse,synthetic,analyze,split,names,labels};','return {parse,synthetic,analyze,split,names,labels,fuzzy,conventional};');
vm.runInContext(engine+'\n'+fs.readFileSync(path.join(__dirname,'research_tools.js'),'utf8')+'\nthis.V=ValveLab;this.R=ResearchTools;',ctx);
const a=ctx.V.synthetic(),b=ctx.V.synthetic(201,5,1,20,50,'cosine');
const near=(a,b,t=1e-10)=>assert.ok(Math.abs(a-b)<=t,`${a} != ${b}`);
test('source-only paired transfer and exact finite-record bounds',()=>{const r=ctx.R.pair(a,b,101);assert.equal(r.rows.length,18);near(r.floor,r.d/2);near(r.localBound,r.peak/2);for(const x of r.rows){assert.equal(x.status,'OK');assert.ok(x.target_rmse>=x.directed_lower-1e-9&&x.target_rmse<=x.directed_upper+1e-9);}near(r.d,1.014059,1e-6);});
test('alignment failure produces HOLD',()=>{const bad=b.map(r=>Array.from(r));bad[1][1]+=1;assert.throws(()=>ctx.R.validatePair(a,bad),/Alignment HOLD/);});
test('generated S/J interval witness and new command probe',()=>{const r=ctx.R.sj((2.7851594599211253+3.1134414899596976)/2,a);assert.ok(r.sameState);near(r.maxDifference,0);near(r.maxProbeDifference,.99);assert.ok(ctx.R.sj(3.5,a).maxDifference>1e-3);});
test('pressure recurrence',()=>{const p=ctx.R.pressure(.9,2,.1,100,[10,20,30]);near(p[1],93);near(p[2],87.7);assert.throws(()=>ctx.R.pressure(1,2,.1,100,[10,20]),/0 < a < 1/);});
test('English-only standalone HTML, no external assets',()=>{const s=fs.readFileSync(path.join(root,'Ghassan_Malkawi/index.html'),'utf8');assert.ok(s.includes('<html lang="en">'));assert.ok(!/[\u0600-\u06ff]/.test(s));assert.ok(!/<script\b[^>]*\bsrc\s*=|<link\b[^>]*\brel=["']stylesheet|@@ENGINE@@/i.test(s));});

test('Application uses the manuscript title without a personal-name heading',()=>{const s=fs.readFileSync(path.join(root,'Ghassan_Malkawi/index.html'),'utf8');const title="Offline Reconstruction of Control-Valve Stiction Hysteresis: Fuzzy and Conventional Methods and Cross-Valve Transfer Limits";assert.ok(s.includes('<title>'+title+'</title>'));assert.ok(s.includes('<h1 data-i18n="title">'+title+'</h1>'));assert.ok(s.includes('"title":"'+title+'"'));assert.ok(!s.includes('GHASSAN_MALKAWI · RESEARCH SOFTWARE'));assert.ok(!s.includes('Ghassan_Malkawi | Valve Stiction Research Lab'));});
