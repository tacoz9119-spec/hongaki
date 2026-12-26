"""Exercise the actual application functions with IndexedDB and an isolated
Firestore REST fixture. No real Firebase, personal data or login."""
import os,sys,re,http.server,socketserver,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
APP=sys.argv[1]
COLL='docs' if APP=='hongaki' else 'bunpitu'
ROOT=Path(__file__).resolve().parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=socketserver.TCPServer(('127.0.0.1',0),lambda *a,**k:Quiet(*a,directory=str(ROOT),**k))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_address[1]}'
src=(ROOT/'index.html').read_text()
src,n=re.subn(r'const CFG=\(FBC&&FBC.apiKey\)\?FBC:null;', "const CFG={projectId:'fixture'};",src)
assert n==1
i=src.index('const BAK=BackupV1');end=src.index('</script>',i);pos=src.rfind('})();',i,end)
assert pos>i
hook=r"""
let fixture={},tick=0,calls=[],lost=false,race=false;
const root='projects/fixture/databases/(default)/documents/users/fixture-user/'+SYNC_COLLECTION;
const cloneF=x=>JSON.parse(JSON.stringify(x)),response=(x,status=200)=>new Response(JSON.stringify(x),{status});
const wire=(name,fields)=>({name,fields,updateTime:new Date(1800000000000+(++tick)*1000).toISOString()});
function fixtureStart(rows){
 fixture=rows?cloneF(rows):{};tick=200;calls=[];lost=false;race=false;
 const user={uid:'fixture-user',getIdToken:async()=>'fixture-token'};
 auth={currentUser:user};uid=user.uid;authKnown=true;authGeneration++;mode='online';saveErr=null;
 localStorage.setItem('backup-owner-v1-'+BAK_APP,user.uid);updateOwnerLock();render();
 schedulePush=function(){};
 window.fetch=async(url,opt)=>{
  const u=new URL(url),name=decodeURIComponent(u.pathname.slice('/v1/'.length)),method=opt.method||'GET';
  if(opt.headers.Authorization!=='Bearer fixture-token')throw Error('wrong account');
  calls.push({name,method,body:opt.body?JSON.parse(opt.body):null});
  if(method==='GET'){
   if(!name.startsWith(root+'/'))throw Error('wrong collection');
   if(name.endsWith('/parts'))return response({documents:Object.values(fixture).filter(v=>v.name.startsWith(name+'/'))});
   return fixture[name]?response(fixture[name]):response({},404)
  }
  if(method!=='POST')throw Error('unexpected method');
  const writes=JSON.parse(opt.body).writes;
  if(race){race=false;const p=root+'/item';fixture[p]={...fixture[p],updateTime:'2026-12-26T00:00:00.123456Z',fields:{...fixture[p].fields,title:{stringValue:'Remote title'}}}}
  for(const w of writes){const id=w.update?.name||w.delete,pre=w.currentDocument,c=fixture[id];if(!id.startsWith(root+'/'))throw Error('wrong write collection');if(pre.exists===false?!!c:c?.updateTime!==pre.updateTime)return response({error:{status:'FAILED_PRECONDITION'}},400)}
  for(const w of writes){if(w.delete)delete fixture[w.delete];else fixture[w.update.name]=wire(w.update.name,w.update.fields)}
  if(lost){lost=false;throw Error('response lost')}
  return response({});
 };
}
window.T={
 ready:()=>idb&&curId&&recs.size&&authKnown,
 start:fixtureStart, cloud:()=>cloneF(fixture),calls:()=>cloneF(calls),
 rows:()=>[...recs.values()],durable:()=>idbAll(),
 seed:()=>vaultRestore({id:'item',title:'fixture',d:'alpha',y:'',p:'',n:{memo:'keep'},m:{},cv:false},'item'),
 edit:async body=>{await requireSaved();const r={...recs.get('item'),d:body,updatedAt:Date.now(),dirty:true};await putLocalRecord(r);loadRec(r);render()},
 push:()=>pushOne(recs.get('item')),sync:()=>syncRemote('item'),
 lose:()=>{lost=true},race:()=>{race=true},
 removePart:()=>{delete fixture[root+'/item/parts/0']},
 owner:(state)=>{if(state==='checking'){uid=null;authKnown=false}else if(state==='wrong'){uid='other';authKnown=true}else{uid='fixture-user';authKnown=true}updateOwnerLock();return {locked:ownerLocked(),notice:!$('syncOwnerLock').hidden,message:$('syncOwnerMessage').textContent,login:!$('syncOwnerLogin').hidden}},
 body:()=>fixture[root+'/item/parts/0']?.fields.text.stringValue,
 failEdit:async()=>{const original=recordStore.put;const before=localPending;title='failed';markDirty();
  // A same-origin second tab invalidates recordStore's compare-and-swap.
  const r={...recs.get(curId),title:'another tab'};await tx('docs','readwrite',s=>s.put(r));
  await saveLocalNow();return {pending:localPending,error:saveErr,body:title};
 }
};
"""
# idbAll() seeds the CAS map; use only after operation ends, not for concurrency injection.
instrumented=src[:pos]+hook+src[pos:]
with sync_playwright() as p:
    browser=getattr(p,os.environ.get('TEST_BROWSER','chromium')).launch(headless=True)
    c=browser.new_context(service_workers='block',accept_downloads=True)
    c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
    page=c.new_page(); errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
    def ev(expr,arg=None):return page.evaluate(expr,arg)
    def load():
        page.goto(base+'/index.html',wait_until='domcontentloaded')
        page.wait_for_function('window.T && T.ready()',timeout=20000)
    def row(id='item'):return next(x for x in ev('T.rows()') if x['id']==id)
    load();ev('T.start(null)');ev('T.seed()');ev('T.push()')
    assert ev('T.body()')=='alpha' and not row()['dirty'] and row()['syncFP']
    assert row()['n']['memo']=='keep'
    ev("T.edit('beta')");ev('T.lose()')
    try:ev('T.push()')
    except Exception as e:assert 'response lost' in str(e),e
    else:raise AssertionError('lost response not simulated')
    assert row()['dirty'] and row()['syncPending'] and ev('T.body()')=='beta'
    ev("T.edit('gamma')");saved=ev('T.cloud()')
    load();ev('x=>T.start(x)',saved)
    ev('T.push()');assert row()['dirty'] and ev('T.body()')=='beta' and 'syncPending' not in row()
    ev('T.push()');assert ev('T.body()')=='gamma' and not row()['dirty']
    ev("T.edit('local edit')");ev('T.race()')
    try:ev('T.push()')
    except Exception as e:assert '再確認' in str(e),e
    else:raise AssertionError('expected write conflict')
    assert ev('T.body()')=='gamma'
    ev('T.push()');assert row()['title']=='Remote title' and row()['d']=='gamma'
    assert sum(x['d']=='local edit' and '競合版' in x['title'] for x in ev('T.rows()'))==1
    ev('T.push()');assert sum(x['d']=='local edit' and '競合版' in x['title'] for x in ev('T.rows()'))==1
    # Existing parent contains a hash, so a missing part cannot replace local content.
    ev('T.removePart()')
    try:ev('T.sync()')
    except Exception as e:assert '一致' in str(e),e
    else:raise AssertionError('missing part accepted')
    assert row()['d']=='gamma'
    checking=ev("T.owner('checking')");assert checking=={'locked':True,'notice':True,'message':'読み込み中…','login':False},checking
    wrong=ev("T.owner('wrong')");assert wrong['locked'] and wrong['login'] and '元のアカウント' in wrong['message'],wrong
    signed=ev("T.owner('same')");assert not signed['locked'] and not signed['notice'],signed
    assert not errors,errors
    print('PASS: actual app conditional commit, durable pending/restart, conflict copy, missing parts and auth display')
    c.close();browser.close()
