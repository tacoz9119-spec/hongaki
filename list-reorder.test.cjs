'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const html=fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
const start=html.indexOf('function installHoldDrag(');
assert(start>=0);const end=html.indexOf('\n}',start)+2;
const helper=html.slice(start,end);
function events(){
 let now=0,next=0,timers=new Map();
 const listeners=()=>{const map={};return {addEventListener(k,f,opt){(map[k]??=[]).push({f,opt})},removeEventListener(k,f){map[k]=(map[k]||[]).filter(x=>x.f!==f)},fire(k,attrs={}){const e={type:k,cancelable:true,detail:1,preventDefault(){this.defaultPrevented=true},stopPropagation(){this.stopped=true},stopImmediatePropagation(){this.stopped=true},...attrs};for(const {f} of map[k]||[]){if(e.stopped)break;f(e)}return e},listeners:map,contains:x=>x?.isConnected===true}};
 const doc=listeners(),win=listeners(),root=listeners();
 const tick=ms=>{now+=ms;for(const [k,v] of [...timers])if(v.at<=now&&timers.delete(k))v.f()};
 const ctx=vm.createContext({document:doc,window:win,setTimeout(f,ms){timers.set(++next,{f,at:now+ms});return next},clearTimeout:k=>timers.delete(k)});
 vm.runInContext(helper,ctx);
 const t=(x,y,id=1)=>({identifier:id,clientX:x,clientY:y});
 const touch=(kind,target,x=10,y=10,other={})=>{const p=t(x,y);return root.fire(kind,{target,touches:kind==='touchend'||kind==='touchcancel'?[]:[p],changedTouches:[p],...other})};
 const mouse=(kind,target,x=10,y=10,other={})=>(kind==='pointerdown'?root:doc).fire(kind,{target,pointerType:'mouse',pointerId:1,button:0,clientX:x,clientY:y,...other});
 return {doc,win,root,tick,ctx,touch,mouse};
}

const at=html.indexOf('function installListReorder(');
assert(at>=0);const adapter=html.slice(at,html.indexOf('\n}',at)+2);
function setup(){
 const f=events(),{ctx,root}=f,applied=[],rlist=[];
 function create(y){const cl=new Set(),r={isConnected:true,parentElement:root,style:{},offsetHeight:40,offsetTop:y,
  getBoundingClientRect:()=>({top:y,bottom:y+40,height:40}),matches:s=>s==='.entry',
  closest:s=>s==='.entry'?r:null,contains:t=>t===r,focus(){r.focused=true},
  classList:{add:(...args)=>args.forEach(v=>cl.add(v)),remove:(...args)=>args.forEach(v=>cl.delete(v)),contains:x=>cl.has(x)}};return r}
 const rs=[create(0),create(40),create(80),create(120)];
 Object.assign(root,{children:rs,classList:{add(){},remove(){}},offsetHeight:160});
 Object.assign(ctx,{getComputedStyle:()=>({overflowY:'visible'}),allowed:true});
 vm.runInContext(adapter,ctx);
 ctx.installListReorder(root,'.entry',()=>ctx.allowed,(a,b,rows)=>{applied.push([a,b]);assert.equal(rows.length,4)});
 return {...f,rs,applied};
}
test('row reorder: mouse from text or whole row, forward/backward, no click after drop',()=>{
 const f=setup(),[a,b,c,d]=f.rs;
 const child={closest:s=>s==='.entry'?a:null};f.mouse('pointerdown',child,10,20);f.mouse('pointermove',child,10,145);
 assert.equal(a.style.transform,'translateY(125px)');assert.equal(b.style.transform,'translateY(-40px)');
 f.mouse('pointerup',child,10,145);assert.deepEqual(f.applied,[[0,3]]);assert.equal(a.style.transform,'');assert(f.root.fire('click',{target:child}).defaultPrevented);
 f.mouse('pointerdown',d,10,140);f.mouse('pointermove',d,10,15);f.mouse('pointerup',d,10,15);assert.deepEqual(f.applied,[[0,3],[3,0]]);
});
test('row reorder: tap, scroll, hold without movement and cancellation do not commit; held touch moves row',()=>{
 const f=setup(),[a,b]=f.rs;
 f.touch('touchstart',a,10,20);f.touch('touchend',a,10,20);assert(!f.root.fire('click',{target:a}).defaultPrevented);
 f.touch('touchstart',a,10,20);f.touch('touchmove',a,10,55);f.tick(500);f.touch('touchend',a,10,55);assert.equal(f.applied.length,0);
 f.touch('touchstart',a,10,20);f.tick(400);f.touch('touchend',a,10,20);assert.equal(f.applied.length,0);
 f.touch('touchstart',a,10,20);f.tick(400);f.touch('touchmove',a,10,100);f.touch('touchcancel',a);assert.equal(f.applied.length,0);
 f.touch('touchstart',b,10,60);f.tick(400);assert(f.touch('touchmove',b,10,145).defaultPrevented);f.touch('touchend',b,10,145);assert.deepEqual(f.applied,[[1,3]]);
});
test('row reorder: keyboard, locked state, and replaced or changed rows',()=>{
 const f=setup(),[a,b,c,d]=f.rs;
 f.root.fire('keydown',{target:b,key:'ArrowDown'});assert.deepEqual(f.applied,[[1,2]]);assert(c.focused);
 f.ctx.allowed=false;f.mouse('pointerdown',a,10,20);f.mouse('pointermove',a,10,140);f.mouse('pointerup',a,10,140);assert.equal(f.applied.length,1);
 f.ctx.allowed=true;f.mouse('pointerdown',a,10,20);f.mouse('pointermove',a,10,140);f.root.children=[a,c,b,d];f.mouse('pointerup',a,10,140);assert.equal(f.applied.length,1);
});

const startCast=html.indexOf('function reorderCastLines('),endCast=html.indexOf('function castDel(',startCast);
const json=x=>JSON.parse(JSON.stringify(x));
test('cast: reorders actual visible lines, preserves blank lines and identical names, submits once',()=>{
 const calls=[],lines=['A','','B','A','C'],rs=lines.map((t,i)=>({t,i})).filter(x=>x.t).map(x=>({dataset:{i:String(x.i)},textContent:x.t}));
 let cb;const ctx=vm.createContext({$:()=>({}),castLocked:()=>ctx.locked,locked:false,castEdit:-1,castAdding:false,castLines:()=>lines.slice(),setCast:x=>calls.push(json(x)),installListReorder:(l,s,a,b)=>{cb=b}});
 vm.runInContext(html.slice(startCast,endCast),ctx);
 assert.equal(cb(0,3,rs),true);assert.deepEqual(calls,[['B','','A','C','A']]);
 assert.equal(cb(3,0,rs),true);assert.deepEqual(calls[1],['C','','A','B','A']);
 ctx.castEdit=1;assert.equal(cb(0,3,rs),false);ctx.castEdit=-1;ctx.castAdding=true;assert.equal(cb(0,3,rs),false);ctx.castAdding=false;
 ctx.locked=true;assert.equal(cb(0,3,rs),false);ctx.locked=false;assert.equal(cb(0,3,rs.slice(1)),false);assert.equal(calls.length,2);
});
