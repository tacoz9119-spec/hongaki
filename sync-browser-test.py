"""Exercise the actual application functions with IndexedDB and an isolated
Firestore REST fixture. No real Firebase, personal data or login."""
import os,sys,re,json,http.server,socketserver,threading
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
# Read the canonical app version; do not hard-code a release number in this regression.
version_matches=re.findall(r"\b(?:VERSION|BAK_VER)\s*=\s*['\"](\d+\.\d+\.\d+)['\"]",src)
assert len(version_matches)==1,version_matches
version_label='Version '+version_matches[0]
src,n=re.subn(r'const CFG=\(FBC&&FBC.apiKey\)\?FBC:null;', "const CFG={projectId:'fixture'};",src)
assert n==1
# Accelerate the receive retry timer only in the isolated fixture.
if APP=='hongaki':
    assert 'const RECEIVE_RETRY=20000;' in src
    src=src.replace('const RECEIVE_RETRY=20000;', 'const RECEIVE_RETRY=300;')
i=src.index('const BAK=BackupV1');end=src.index('</script>',i);pos=src.rfind('})();',i,end)
assert pos>i
hook=r"""
let fixture={},tick=0,calls=[],lost=false,race=false,badRead=new Set(),gate=null,listener=null,listenCount=0;
const root='projects/fixture/databases/(default)/documents/users/fixture-user/'+SYNC_COLLECTION;
const cloneF=x=>JSON.parse(JSON.stringify(x)),response=(x,status=200)=>new Response(JSON.stringify(x),{status});
const wire=(name,fields)=>({name,fields,updateTime:new Date(1800000000000+(++tick)*1000).toISOString()});
async function fixtureStart(rows){
 fixture=rows?cloneF(rows):{};tick=200;calls=[];lost=false;race=false;
 const user={uid:'fixture-user',getIdToken:async()=>'fixture-token'};
 auth={currentUser:user};uid=user.uid;authKnown=true;authGeneration++;mode='online';saveErr=null;
 if(!await ownerBinding.claim(user.uid,'fixture@example.invalid',false,()=>true))throw Error('fixture owner binding failed');updateOwnerLock();render();
 schedulePush=function(){};
 window.FB={collection:()=>({}),onSnapshot:(ref,opt,cb,err)=>{listener=cb;listenCount++;return ()=>{listener=null}}};
 window.fetch=async(url,opt)=>{
  const u=new URL(url),name=decodeURIComponent(u.pathname.slice('/v1/'.length)),method=opt.method||'GET';
  if(opt.headers.Authorization!=='Bearer fixture-token')throw Error('wrong account');
  calls.push({name,method,body:opt.body?JSON.parse(opt.body):null});
  if(method==='GET'){
   if(badRead.has(name))return response({error:{status:'UNAVAILABLE'}},503);
   if(gate&&gate.name===name)await gate.promise;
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
function fixtureSnapshot(ids,changes=ids,meta={}){
 const d=id=>({id,metadata:{hasPendingWrites:false}});
 return {docs:ids.map(d),metadata:meta,docChanges:()=>changes.map(id=>({doc:d(id)}))};
}
window.T={
  reorderFixture:scope=>{const values=['first','second\nlong','third'];setMemo(values);setTab('notes');},
  reorderValues:scope=>memoList(),
 confirmFixture:()=>{$('delPanel').hidden=false},
 lintFixture:()=>vaultRestore({id:'lint-fixture',title:'校正テスト',d:'　'+'文字'.repeat(22)+'、、続き',y:'n',p:'',n:{},m:{},cv:false},'lint-fixture'),
 lintState:()=>{const tmp=document.createElement('template');tmp.innerHTML=spanBoxes(lints.slice(0,2000).map(x=>[x.a,x.b]));const styles=el=>Array.from(el.children,x=>x.getAttribute('style'));const actual=styles(lintLayer),expected=styles(tmp.content);return {count:lints.length,actual,expected,aligned:JSON.stringify(actual)===JSON.stringify(expected),sig:lintSig,per:PER,rows:ROWS,text:doc.join('')}},
 lintFormat:()=>setType('togaki'),
 ready:()=>idb&&curId&&recs.size&&authKnown,
 start:fixtureStart,ownerState:()=>({kind:ownerBinding.kind,reason:ownerBinding.reason,uid:ownerBinding.owner(),locked:ownerLocked(),authKnown}),
 marker:()=>tx("kv","readonly",s=>s.get(OWNER_KEY)),mirror:()=>localStorage.getItem(OWNER_MIRROR),
 dropMirror:()=>localStorage.removeItem(OWNER_MIRROR),setMirror:v=>localStorage.setItem(OWNER_MIRROR,v),
 dropMarker:()=>tx("kv","readwrite",s=>s.delete(OWNER_KEY)),
 tryClaim:id=>ownerBinding.claim(id,"fixture@example.invalid",false,()=>true),
 repairMirror:([uid,p,approved,active])=>ownerBinding.repairMirror(uid,p,()=>active,()=>approved),
 raceClaim:async()=>{const a=ownerBindingFactory(),b=ownerBindingFactory();await Promise.all([a.load(async()=>false),b.load(async()=>false)]);return Promise.all([a.claim("account-A","A",false,()=>true),b.claim("account-B","B",false,()=>true)])}, cloud:()=>cloneF(fixture),calls:()=>cloneF(calls),
 rows:()=>[...recs.values()],durable:()=>idbAll(),
 seed:()=>vaultRestore({id:'item',title:'fixture',d:'alpha',y:'',p:'',n:{memo:'keep'},m:{},cv:false},'item'),
 edit:async body=>{await requireSaved();const r={...recs.get('item'),d:body,updatedAt:Date.now(),dirty:true};await putLocalRecord(r);loadRec(r);render()},
 push:()=>pushOne(recs.get('item')),sync:()=>syncRemote('item'),
 lose:()=>{lost=true},race:()=>{race=true},
 removePart:()=>{delete fixture[root+'/item/parts/0']},
 owner:(state)=>{if(state==='checking'){uid=null;authKnown=false}else if(state==='wrong'){uid='other';authKnown=true}else{uid='fixture-user';authKnown=true}updateOwnerLock();return {locked:ownerLocked(),notice:!$('syncOwnerLock').hidden,message:$('syncOwnerMessage').textContent,login:!$('syncOwnerLogin').hidden}},
 body:()=>fixture[root+'/item/parts/0']?.fields.text.stringValue,
 cloudSeed:async(id,body)=>{const s=syncSession(),old=await AS.read(s,id,'parts');
  const parts=AS.parts(body,PART),r={title:id,d:body,y:'',p:'',n:{},m:{},cv:false,c:0};
  const t=await AS.target(parentOf(r,parts,Math.max(Date.now(),(old?.parent.updatedAt||0)+1)),parts);
  if(!await AS.commit(s,id,'parts',old,t))throw Error('fixture commit failed');
 },
 cloudDelete:id=>{for(const k of Object.keys(fixture))if(k===root+'/'+id||k.startsWith(root+'/'+id+'/'))delete fixture[k]},
 readFail:(id,on)=>{const n=root+'/'+id;if(on)badRead.add(n);else badRead.delete(n)},
 hold:id=>{let release;const promise=new Promise(r=>release=r);gate={name:root+'/'+id,promise,release}},
 release:()=>{if(gate){gate.release();gate=null}},
 notify:(ids,changes,meta)=>listener?listener(fixtureSnapshot(ids,changes,meta)):onRemote(fixtureSnapshot(ids,changes,meta)),
 begin:(ids,changes,meta)=>{onRemote(fixtureSnapshot(ids,changes,meta));return T.status()},
 resetReceive:()=>{stopSync();updateSave()},
 status:()=>{updateSave();return {text:$('sSave').textContent,ready:remoteReady,pending:remotePending,working:remoteWorking,errors:[...remoteErrors.keys()],last:lastSyncConfirmed(),unsent:pendingSyncCount()}},
 detailFixture:(n,err)=>{const p=pendingSyncCount,e=remoteListenError;try{pendingSyncCount=()=>n;remoteListenError=err?Error("fixture"):null;updateSave();return Object.fromEntries(["pending","receive"].map(k=>[k,!document.getElementById("settings-"+k).parentElement.hidden]))}finally{pendingSyncCount=p;remoteListenError=e;updateSave()}},
 openSettings:()=>openSync(),manual:()=>syncNow(),listenCount:()=>listenCount,
 reloadStamp:()=>{lastSyncRecord=null;lastSync=0;return lastSyncConfirmed()},noOpPush:()=>pushAll(),
 offline:state=>Object.defineProperty(navigator,"onLine",{configurable:true,value:!state}),
 trash:()=>V.trash(),
 menu:()=>MENUS.bMan().map(x=>x.act).filter(Boolean),
 editId:async(id,body)=>{await requireSaved();const r={...recs.get(id),d:body,dirty:true,updatedAt:Date.now()};await putLocalRecord(r)},

 failEdit:async()=>{await requireSaved();
  setDoc({id:curId,t:'未保存の題名',d:'未保存の本文\n台詞',y:['togaki','serifu'],pids:[41,42],memos:{41:'場面メモ'},notes:{memo:'未保存のノート'},c:0});markDirty();render();
  // A same-origin second tab invalidates recordStore's compare-and-swap.
  const r={...recs.get(curId),title:'another tab'};await tx('docs','readwrite',s=>s.put(r));
  await saveLocalNow();return {pending:localPending,error:saveErr,body:title};
 },
 rawDocs:()=>tx('docs','readonly',s=>s.getAll()),
 rescue:()=>rescueLocal(),
 importRescue:raw=>{const f=new File([raw],'rescue.json',{type:'application/json'}),dt=new DataTransfer();dt.items.add(f);$('jsonIn').files=dt.files;$('jsonIn').dispatchEvent(new Event('change'))},
 seedOther:()=>vaultRestore({id:'other',title:'other',d:'other body',y:'',p:'',n:{},m:{},cv:false},'other'),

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
    # Isolate the targeted proof-mark reflow regression before the sync fixtures.
    page.set_viewport_size({'width':1280,'height':850})
    load();ev('T.start(null)');ev('T.lintFixture()')
    page.wait_for_function('T.lintState().count===1 && T.lintState().aligned',timeout=5000)
    before=ev('T.lintState()')
    ev("document.querySelector('#sizeSel [data-size=l]').click()")
    assert ev('T.lintState()')['aligned']
    page.set_viewport_size({'width':960,'height':650})
    page.wait_for_function("previous=>T.lintState().aligned && JSON.stringify(T.lintState().expected)!==JSON.stringify(previous)",arg=before['expected'],timeout=5000)
    resized=ev('T.lintState()')
    ev('T.lintFormat()')
    page.wait_for_function("previous=>T.lintState().aligned && JSON.stringify(T.lintState().expected)!==JSON.stringify(previous)",arg=resized['expected'],timeout=5000)
    final=ev('T.lintState()')
    assert final['sig']==before['sig'] and final['text']==before['text'],(before,resized,final)
    assert not errors,errors
    print('PASS: proofreading marks follow text after layout changes',flush=True)
    c.close()
    c=browser.new_context(service_workers='block',accept_downloads=True)
    c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
    page=c.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept())
    page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
    load();ev('T.start(null)');ev('T.seed()');ev('T.push()')
    assert ev('T.body()')=='alpha' and not row()['dirty'] and row()['syncFP']
    assert row()['n']['memo']=='keep'
    ev("T.edit('beta')");ev('T.lose()')
    try:ev('T.push()')
    except Exception as e:assert 'response lost' in str(e),e
    else:raise AssertionError('lost response not simulated')
    assert row()['dirty'] and row()['syncPending'] and ev('T.body()')=='beta'
    ev("T.edit('gamma')");saved=ev('T.cloud()')
    marker=ev('T.marker()');assert marker['uid']=='fixture-user' and marker['project']=='fixture'
    ev('T.dropMirror()');assert ev('T.mirror()') is None and ev('T.ownerState().uid')=='fixture-user'
    load();assert ev('T.marker()')==marker and ev('T.mirror()')=='fixture-user' and ev('T.ownerState().locked')
    assert ev("T.tryClaim('other')") is False
    ev('x=>T.start(x)',saved)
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
    assert page.locator('#syncOwnerLogin').is_visible()
    assert page.locator('#syncOwnerLogin').evaluate("e=>getComputedStyle(e).borderTopWidth")=='0px'
    signed=ev("T.owner('same')");assert not signed['locked'] and not signed['notice'],signed
    # Reuse the signed-in fixture to inspect the common confirmation; never delete data.
    ev('T.confirmFixture()')
    confirm_ui=page.locator('.wu-delete-confirm')
    assert confirm_ui.is_visible()
    saved_viewport=page.viewport_size
    for width in [1024,375]:
        page.set_viewport_size({'width':width,'height':768})
        bounds=confirm_ui.bounding_box()
        assert abs(bounds['width']-min(360,width-32))<=1,(width,bounds)
        assert confirm_ui.evaluate("e=>getComputedStyle(e).padding")=='20px'
        close=confirm_ui.get_by_role('button',name='閉じる',exact=True)
        assert close.is_visible() and close.evaluate("e=>getComputedStyle(e).borderTopWidth")=='0px'
        assert confirm_ui.get_by_role('button',name='削除する',exact=True).evaluate("e=>getComputedStyle(e).borderTopWidth")=='0px'
    close.click()
    assert not confirm_ui.is_visible()
    page.set_viewport_size(saved_viewport)
    print('PASS: common delete confirmation and owner gate presentation',flush=True)
    assert not errors,errors
    print('PASS: actual app conditional commit, durable pending/restart, conflict copy, missing parts and auth display')
    c.close()
    if APP=='hongaki':
        c=browser.new_context(service_workers='block',accept_downloads=True)
        c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
        page=c.new_page();errors=[]
        page.add_init_script("localStorage.setItem('hongaki-focus','1')")
        page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
        page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
        load();ev('T.start(null)')
        assert ev('T.status().text')=='最新の版を確認中…'
        menu=ev('T.menu()');assert 'pHist' in menu and all(x not in menu for x in ['pBackup','pRestore','pTrash','pRescue']),menu
        ev("T.cloudSeed('first','first body')");ev("T.cloudSeed('second','second body')")
        ev("T.readFail('first',true)");ev("T.hold('second')")
        ev("T.notify([],[],{fromCache:true})")
        assert not ev("T.status().ready") and not ev("T.status().last")
        initial=ev("T.begin(['first','second'],['first','second'],{})")
        assert initial['pending']==1 and initial['text']=='同期中…',initial
        page.wait_for_function("T.status().working && T.status().errors.includes('first')")
        assert ev("T.status().text")!='同期済み'
        ev("T.release()")
        page.wait_for_function("T.status().pending===0 && !T.status().working")
        assert row('second')['d']=='second body'
        assert not any(x['id']=='first' for x in ev('T.rows()'))
        assert ev("T.status().errors")==['first'] and not ev('T.status().last')
        ev("T.readFail('first',false)")
        # No further snapshot: independent timed retry must finish the failed ID.
        page.wait_for_function("T.status().text==='同期済み'",timeout=10000)
        assert row('first')['d']=='first body' and ev('T.status().last')>0
        stamp=ev('T.status().last');assert stamp>0 and ev('T.reloadStamp()')==stamp
        # No dirty records: a timer-driven push must not move the timestamp or use the network.
        calls=ev('T.calls()');ev('T.noOpPush()');assert ev('T.calls()')==calls and ev('T.status().last')==stamp
        assert page.locator('#bFocus,#bFocusOff').count()==0
        assert not ev("document.documentElement.classList.contains('focus')")
        assert ev("localStorage.getItem('hongaki-focus')") is None
        assert page.locator('#pgDn10').evaluate("e=>Array.from(e.parentElement.querySelectorAll('button')).slice(-4).map(b=>b.id)")==['pgDn10','bMan','bLook','bDocs']
        assert page.get_by_role('button',name='原稿',exact=True).locator('svg').count()==1
        assert page.get_by_role('button',name='書式',exact=True).locator('svg').count()==1
        assert page.get_by_role('button',name='設定',exact=True).locator('svg').count()==1
        page.get_by_role('button',name='書式',exact=True).click()
        page.get_by_role('menuitem',name='書体',exact=True).wait_for(state='visible')
        assert not page.get_by_role('menuitem',name='配色',exact=True).is_visible()
        assert page.get_by_role('menuitemcheckbox',name='表紙',exact=True).is_visible()
        # All toolbar dropdowns share a width, including every available submenu;
        # narrow displays must permit returning without selecting an option.
        page.get_by_role('button',name='書式',exact=True).click()
        original_view=page.viewport_size
        def assert_toolbar_width(loc,vw,vh):
            loc.wait_for(state='visible')
            b=loc.bounding_box()
            assert abs(b['width']-min(276,vw-16))<=1 and b['x']>=0 and b['x']+b['width']<=vw+1 and b['y']>=0 and b['y']+b['height']<=vh+1,b
            assert abs(loc.evaluate("e=>{const r=document.documentElement,h=r.classList.contains('ipad');r.classList.add('ipad');try{return e.getBoundingClientRect().width}finally{if(!h)r.classList.remove('ipad')}}")-min(276,vw-16))<=1
            # Standard items must fit without truncation or horizontal overflow.
            assert loc.locator('.mlb').evaluate_all("es=>es.every(e=>e.scrollWidth<=e.clientWidth+1)")
            assert loc.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
            assert loc.locator('.mlb').evaluate_all("es=>es.filter(e=>e.textContent.length<=20).every(e=>{const r=document.createRange();r.selectNodeContents(e);const a=[...r.getClientRects()];return a.length>0&&Math.max(...a.map(x=>x.top))-Math.min(...a.map(x=>x.top))<1})")
        for vw,vh in [(1280,720),(1024,768),(768,1024),(375,667)]:
            page.set_viewport_size({'width':vw,'height':vh})
            page.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            for title in ['原稿','書式']:
                btn=page.get_by_role('button',name=title,exact=True)
                btn.click()
                root=page.locator('#topMenu')
                root.wait_for(state='visible')
                names=root.locator('.msub .mlb').all_text_contents()
                assert_toolbar_width(root,vw,vh)
                anchor=btn.bounding_box(); bounds=root.bounding_box()
                assert abs(bounds['y']-(anchor['y']+anchor['height']+4))<=1,(title,vw,vh,anchor,bounds)
                assert abs(bounds['x']-max(8,min(anchor['x'],vw-bounds['width']-8)))<=1,(title,vw,vh,anchor,bounds)
                for name in names:
                    root.get_by_role('menuitem',name=name,exact=True).click()
                    sub=page.locator('#subMenu')
                    assert_toolbar_width(sub,vw,vh)
                    if not root.is_visible():
                        sub.get_by_role('menuitem',name='戻る',exact=False).click()
                        assert root.is_visible() and not sub.is_visible()
                    else:
                        btn.click()
                        root.wait_for(state='hidden')
                        btn.click()
                        assert_toolbar_width(root,vw,vh)
                btn.click()
                root.wait_for(state='hidden')
        page.set_viewport_size(original_view)
        man=page.get_by_role('button',name='原稿',exact=True)
        man.click()
        root=page.locator('#topMenu')
        root.wait_for(state='visible')
        assert not root.get_by_text('本文をコピー',exact=True).count()
        assert root.get_by_role('menuitem',name='テキストで書き出す',exact=True).is_visible()
        man.click();root.wait_for(state='hidden')
        look=page.get_by_role('button',name='書式',exact=True)
        look.focus();page.keyboard.press('Enter');root.wait_for(state='visible')
        page.keyboard.press('End');assert root.locator('button:not(:disabled)').last.evaluate('e=>e===document.activeElement')
        page.keyboard.press('Home');assert root.locator('button:not(:disabled)').first.evaluate('e=>e===document.activeElement')
        assert root.get_by_text('柱番号',exact=True).is_visible()
        assert not root.get_by_text('柱の番号',exact=True).count()
        assert not root.get_by_text('表紙の右端の行を朱書',exact=True).count()
        page.keyboard.press('Escape');root.wait_for(state='hidden')
        page.get_by_role('button',name='書式',exact=True).click()
        page.get_by_role('menuitem',name='書体',exact=True).wait_for(state='visible')
        # Actual toolbar and nested menu, using the production click path.
        for label in ['原稿','書式','設定']: assert page.get_by_role('button',name=label,exact=True).locator('svg').evaluate("e=>getComputedStyle(e).width")=='16px'
        # Pane boundaries match Tebikae; the toolbar keeps its original color.
        colors=ev("()=>{const r=document.documentElement,old=r.getAttribute('data-theme');try{return ['light','dark'].map(theme=>{r.setAttribute('data-theme',theme);const hair=getComputedStyle(r).getPropertyValue('--hair').trim();const pane=['#outline'].map((sel)=>{const e=document.querySelector(sel);const p=sel==='#cmts'?'::before':'::after';const c=getComputedStyle(e,p);return p?c.backgroundColor:c.borderRightColor});const toolbar='.tools .sep';return {hair,pane,toolbar:toolbar?getComputedStyle(document.querySelector(toolbar)).backgroundColor:null}})}finally{if(old===null)r.removeAttribute('data-theme');else r.setAttribute('data-theme',old)}}")
        assert colors==[{'hair': '#E1E1E1', 'pane': ['rgb(225, 225, 225)'], 'toolbar': 'rgb(213, 213, 213)'}, {'hair': '#2C3335', 'pane': ['rgb(44, 51, 53)'], 'toolbar': 'rgb(52, 60, 62)'}],colors
        # Readability changes are confined to UI; the manuscript geometry and font must be identical.
        # Measure adjacent rendered panel elements with no saved data changes.
        spacing=ev("""()=>{const f=document.querySelector('#tabFind').cloneNode(true);f.hidden=false;f.style.cssText='position:absolute;left:-1000px;top:0;width:240px;height:600px;visibility:hidden';document.querySelector('#outline').append(f);try{const a=f.querySelectorAll('.search'),r=e=>e.getBoundingClientRect();return [r(a[0]).height,r(a[1]).top-r(a[0]).bottom,getComputedStyle(f).gap]}finally{f.remove()}}""")
        assert abs(spacing[0]-34)<1 and abs(spacing[1]-8)<1 and spacing[2]=='8px',spacing
        # Verify all panel rhythms on the real stylesheet, including populated and empty states.
        panel_spacing=ev("""()=>{const p=document.querySelector('#outline').cloneNode(true);p.style.cssText='position:fixed;left:-2000px;top:0;height:800px;visibility:hidden';document.body.append(p);
          const q=s=>p.querySelector(s),r=e=>e.getBoundingClientRect(),gap=(a,b)=>r(b).top-r(a).bottom,style=e=>getComputedStyle(e),show=s=>{p.querySelectorAll('section.tab').forEach(e=>e.hidden=e.id!==s)};
          const fill=(sel,html)=>{const e=q(sel);e.innerHTML=html;return e},row=(sel,html)=>{const e=fill(sel,html+html);return [style(e.firstElementChild).paddingTop,style(e.firstElementChild).paddingBottom,gap(e.firstElementChild,e.lastElementChild),r(e.firstElementChild).height]};
          const marker=e=>{const c=style(e),b=getComputedStyle(e,"::before");return [b.top,b.bottom,b.left,b.width,b.position,b.pointerEvents,c.borderLeftWidth,c.borderLeftColor,b.backgroundColor,b.content,parseFloat(b.height),r(e).height]};
          try{
            show('tabScenes');q('#olMeta').hidden=false;q('#olEmpty').hidden=true;
            const ol=fill('#olList','<li><button data-i="1"><span class="t">a</span><span class="m">1</span></button></li><li><button data-i="2"><span class="t">b</span><span class="m">2</span></button></li>');
            const ob=ol.firstElementChild.firstElementChild;
            const result={outline:[style(ob).paddingTop,style(ob).paddingBottom,gap(ol.firstElementChild,ol.lastElementChild),r(ob).height]};
            show('tabPeople');result.people=row('#castList','<button class="crow">a</button>');
            const cast=q('#castList');cast.insertAdjacentHTML('beforeend','<div class="bform panel-entry"><input><div class="hint">a</div></div>');
            result.form=gap(cast.children[1],cast.children[2]);
            result.peopleBoundary=[gap(q('#castBox'),q('#spokenBox')),style(q('#castBox')).paddingBottom];
            q('#pplList').replaceChildren();q('#pplEmpty').hidden=false;result.empty=[style(q('#pplList')).display,style(q('#pplEmpty')).marginTop,gap(q('#spokenBox .chead'),q('#pplEmpty'))];
            show('tabNotes');result.memo=row('#memoList','<button class="pcard">a</button>');result.memoMarker=marker(q('#memoList .pcard'));
            show('tabLint');q('#lCount').hidden=false;q('#lEmpty').hidden=true;
            const lint=fill('#lList','<li><button class="proof-item" data-i="1"><span class="k">a</span><span class="s">b</span></button></li><li><button class="proof-item" data-i="2"><span class="k">a</span><span class="s">b</span></button></li>');
            const lb=lint.firstElementChild.firstElementChild;result.lint=[style(lb).paddingTop,style(lb).paddingBottom,gap(lint.firstElementChild,lint.lastElementChild),r(lb).height];
            show('tabFind');const fl=fill('#fList','<li><button><span class="m">a</span><span class="s">b</span></button></li><li><button><span class="m">a</span><span class="s">b</span></button></li>');const fb=fl.firstElementChild.firstElementChild;
            result.find=[style(fb).paddingTop,style(fb).paddingBottom,gap(fl.firstElementChild,fl.lastElementChild),r(fb).height];
            result.rubyBoundary=[gap(fl,q('#rSec')),style(q('#rSec')).paddingTop];
            q('#rBox').hidden=false;const rl=fill('#rList','<li><button><span class="m">a</span><span class="r">b</span></button></li><li><button><span class="m">a</span><span class="r">b</span></button></li>');const rb=rl.firstElementChild.firstElementChild;
            result.ruby=[style(rb).paddingTop,style(rb).paddingBottom,gap(rl.firstElementChild,rl.lastElementChild),r(rb).height];
            return result;
          }finally{p.remove()}}""")
        for name in ('outline','people','memo','lint','find','ruby'):
            metrics=panel_spacing[name]
            assert metrics[:2]==['6px','6px'] and abs(metrics[2])<1 and metrics[3]>=31.9,(name,panel_spacing)
        for name in ('memoMarker',):
            m=panel_spacing[name]
            assert m[:8]==['6px','6px','-2px','2px','absolute','none','2px','rgba(0, 0, 0, 0)'],(name,m)
            assert m[8]!='rgba(0, 0, 0, 0)' and m[9]!='none' and abs(m[10]-(m[11]-12))<1,(name,m)
        assert abs(panel_spacing['form']-6)<1,panel_spacing
        for name in ('peopleBoundary','rubyBoundary'):
            g,pad=panel_spacing[name]
            assert abs(g-8)<1 and pad=='8px',(name,panel_spacing)
        assert panel_spacing['empty'][:2]==['none','0px'] and abs(panel_spacing['empty'][2])<1,panel_spacing
        def typography(sel):
            return page.locator(sel).first.evaluate("e=>{const c=getComputedStyle(e);return [c.fontSize,c.fontWeight,c.fontFamily]}")
        for sel,expected in [('#title',['18px','300']),('.bar .stats',['14px','300']),('#outline .tabs button[aria-selected=true]',['14px','400']),('#outline .tabs button[aria-selected=false]',['14px','300']),('#outline',['14px','300']),('#memoBox .chead b',['14px','400']),('#memoAdd',['14px','300']),('#memoBox .chead small',['14px','300']),('#tabFind .search input',['14px','300'])]:
            actual=typography(sel)
            assert actual[:2]==expected and 'Writing Hiragino Sans' in actual[2],(sel,actual)
        unchanged=ev("""()=>{const sheet=document.getElementById('editor-ui-typography').sheet;
          const snapshot=()=>['.page','.ch','#ta'].map(s=>{const e=document.querySelector(s);if(!e)return null;const c=getComputedStyle(e);return [c.fontFamily,c.fontSize,c.fontWeight,c.lineHeight,c.letterSpacing,c.width,c.height,c.writingMode]});
          const after=snapshot();sheet.disabled=true;const before=snapshot();sheet.disabled=false;
          return {after,before};
        }""")
        assert unchanged['after']==unchanged['before'],unchanged
        assert ev("()=>{const r=document.documentElement,old=r.getAttribute('data-theme');r.setAttribute('data-theme','light');const a=getComputedStyle(document.querySelector('.bar')).backgroundColor;if(old===null)r.removeAttribute('data-theme');else r.setAttribute('data-theme',old);return a}")=='rgb(248, 248, 248)'
        gear=page.get_by_role('button',name='設定',exact=True)
        assert gear.locator('svg').evaluate("e=>getComputedStyle(e).width")=='16px'
        gear.click()
        menu=page.get_by_role('menu',name='設定',exact=True)
        menu.wait_for(state='visible')
        assert not page.locator('.common-settings:visible').count()
        assert round(menu.bounding_box()['width'])==276,menu.bounding_box()
        assert abs(menu.bounding_box()['y']-(gear.bounding_box()['y']+gear.bounding_box()['height']+4))<=1
        assert menu.locator('.wsm-label').all_text_contents()==['配色', 'バックアップ', 'データ管理', '同期', 'ヘルプ']
        assert menu.locator('.wsm-separator:visible').count()>0
        assert menu.locator('.wsm-separator:visible').evaluate_all("""es=>{const p=document.createElement('span');p.style.color='var(--wu-hair)';document.body.append(p);const color=getComputedStyle(p).color;p.remove();return es.every(e=>{const c=getComputedStyle(e);return c.height==='1px'&&c.backgroundColor===color})}""")
        assert typography('.wsm-label')[:2]==['14px','300']
        assert typography('.wsm-version')[:2]==['14px','300']
        assert menu.locator('.wsm-version').inner_text()==version_label
        assert menu.locator('.wsm-version').evaluate("e=>e===e.parentElement.lastElementChild&&!e.matches('button,[tabindex]')")
        # Pointer-opened settings never draws a focus rectangle; keyboard navigation still does.
        assert menu.locator('.wsm-item').first.evaluate("e=>getComputedStyle(e).outlineStyle")=='none'
        assert menu.get_attribute('data-keyboard') is None
        page.keyboard.press('ArrowDown')
        assert menu.locator('.wsm-item:focus').evaluate("e=>[getComputedStyle(e).outlineStyle,getComputedStyle(e).outlineWidth]")==['solid','2px']
        menu.get_by_role('menuitem',name='バックアップ',exact=True).hover()
        assert menu.get_attribute('data-keyboard') is None
        assert menu.locator('.wsm-item:focus').evaluate("e=>getComputedStyle(e).outlineStyle")=='none'
        menu.get_by_role('menuitem',name='配色',exact=True).click()
        sub=page.get_by_role('menu',name='配色',exact=True)
        assert round(sub.bounding_box()['width'])==round(menu.bounding_box()['width'])==276,sub.bounding_box()
        assert sub.locator('.wsm-label').evaluate_all("es=>es.every(e=>{const r=document.createRange();r.selectNodeContents(e);const a=[...r.getClientRects()];return a.length>0&&Math.max(...a.map(x=>x.top))-Math.min(...a.map(x=>x.top))<1&&e.scrollWidth<=e.clientWidth+1})")
        assert sub.get_by_role('menuitemradio',name='端末に合わせる',exact=True).is_visible()
        assert sub.get_by_role('menuitemradio',name='端末に合わせる',exact=True).get_attribute('aria-checked')=='true'
        page.keyboard.press('Escape')
        assert not sub.is_visible() and menu.is_visible()
        menu.get_by_role('menuitem',name='バックアップ',exact=True).click()
        sub=page.get_by_role('menu',name='バックアップ',exact=True)
        assert sub.get_by_role('menuitem',name='バックアップを保存',exact=True).is_visible()
        assert sub.get_by_role('menuitem',name='バックアップから読み込む',exact=True).is_visible()
        assert round(sub.bounding_box()['width'])==276,sub.bounding_box()
        label=sub.get_by_role('menuitem',name='バックアップから読み込む',exact=True).locator('.wsm-label')
        assert label.evaluate("e=>{const r=document.createRange();r.selectNodeContents(e);const a=[...r.getClientRects()];return a.length>0&&Math.max(...a.map(x=>x.top))-Math.min(...a.map(x=>x.top))<1&&e.scrollWidth<=e.clientWidth+1}")
        assert sub.get_attribute('data-keyboard') is None
        page.keyboard.press('Escape')
        menu.get_by_role('menuitem',name='データ管理',exact=True).click()
        sub=page.get_by_role('menu',name='データ管理',exact=True)
        assert round(sub.bounding_box()['width'])==round(menu.bounding_box()['width'])==276,sub.bounding_box()
        assert sub.locator('.wsm-label').evaluate_all("es=>es.every(e=>{const r=document.createRange();r.selectNodeContents(e);const a=[...r.getClientRects()];return a.length>0&&Math.max(...a.map(x=>x.top))-Math.min(...a.map(x=>x.top))<1&&e.scrollWidth<=e.clientWidth+1})")
        assert sub.get_by_role('menuitem',name='ゴミ箱',exact=True).is_visible()
        assert sub.get_by_role('menuitem',name='端末データを緊急退避',exact=True).is_visible()
        page.keyboard.press('Escape')
        menu.get_by_role('menuitem',name='ヘルプ',exact=True).click()
        help_table=page.locator('.common-help-table')
        help_table.wait_for(state='visible')
        assert '設定の「バックアップ」からJSON形式' in help_table.inner_text()
        assert re.search(r'Version \d+\.\d+\.\d+',help_table.locator('..').inner_text()) is None
        help_style=help_table.evaluate("t=>{const p=t.parentElement,a=getComputedStyle(p),h=getComputedStyle(p.querySelector('h2')),first=getComputedStyle(t.querySelector('th')),last=getComputedStyle(t.querySelector('tr:last-child td'));return {width:Math.round(p.getBoundingClientRect().width),padding:a.padding,gap:a.gap,title:h.fontSize,weight:h.fontWeight,line:first.borderBottomWidth,color:first.borderBottomColor,last:last.borderBottomWidth,cellPadding:first.paddingTop}}")
        assert help_style=={'width':960,'padding':'20px','gap':'12px','title':'18px','weight':'400','line':'1px','color':help_style['color'],'last':'0px','cellPadding':'9px'} and help_style['color'] in ('rgb(225, 225, 225)','rgb(44, 51, 53)'),help_style
        assert typography('.common-help-table td')[:2]==['16px','300'] and 'Writing Hiragino Sans' in typography('.common-help-table td')[2],typography('.common-help-table td')
        assert not menu.is_visible()
        size=page.viewport_size
        # Tablet landscape, tablet portrait, and phone: adapt to available width,
        # keep the label column compact, and ensure the last row can be reached.
        for vw,vh,expected in [(1024,768,960),(768,1024,736),(375,667,343)]:
            page.set_viewport_size({'width':vw,'height':vh})
            result=help_table.evaluate("t=>{const p=t.parentElement,b=p.getBoundingClientRect(),th=t.querySelector('th'),td=t.querySelector('td');p.scrollTop=p.scrollHeight;const lr=t.querySelector('tr:last-child').getBoundingClientRect();const result={width:Math.round(b.width),left:b.left,right:b.right,top:b.top,bottom:b.bottom,th:th.getBoundingClientRect().width,td:td.getBoundingClientRect().width,tableFits:t.scrollWidth<=t.clientWidth+1,reachable:lr.bottom<=Math.min(b.bottom,innerHeight)+1&&lr.top>=b.top-1};p.scrollTop=0;return result}")
            assert abs(result['width']-expected)<=1 and result['left']>=0 and result['right']<=vw+1 and result['top']>=0 and result['bottom']<=vh+1 and 75<result['th']<=193 and result['td']>140 and result['tableFits'] and result['reachable'],result
        page.get_by_role('button',name='閉じる',exact=True).click()
        assert menu.is_visible() and not help_table.is_visible()
        # On a phone the same-width submenu replaces the root and can return.
        assert round(menu.bounding_box()['width'])==276,menu.bounding_box()
        for name in ['配色','バックアップ','データ管理']:
            menu.get_by_role('menuitem',name=name,exact=True).click()
            sub=page.get_by_role('menu',name=name,exact=True)
            assert sub.is_visible() and not menu.is_visible()
            b=sub.bounding_box()
            assert round(b['width'])==276 and b['x']>=0 and b['x']+b['width']<=375 and b['y']>=0 and b['y']+b['height']<=667,b
            sub.get_by_role('menuitem',name='戻る',exact=True).click()
            assert menu.is_visible() and not sub.is_visible()
        page.set_viewport_size(size)
        menu.wait_for(state="hidden")
        gear.click()
        assert menu.is_visible()
        menu.get_by_role('menuitem',name='同期',exact=True).click()
        panel=page.locator('.common-settings:visible')
        panel.wait_for(state='visible')
        assert page.get_by_role('heading',name='同期',exact=True).is_visible()
        assert not menu.is_visible()
        assert not page.get_by_role('heading',name='バックアップ',exact=True).is_visible()
        assert round(panel.bounding_box()['width'])==420,panel.bounding_box()
        page.set_viewport_size({'width':375,'height':800})
        bounds=panel.bounding_box()
        assert bounds and bounds['x']>=0 and bounds['x']+bounds['width']<=375 and 300<bounds['width']<420,bounds
        page.set_viewport_size(size)
        page.get_by_role('button',name='閉じる',exact=True).click()
        assert menu.is_visible() and not panel.is_visible()
        menu.get_by_role('menuitem',name='同期',exact=True).click()
        panel.wait_for(state='visible')
        box=panel.locator('.cm-box:visible').first
        assert box.evaluate("e=>getComputedStyle(e).borderLeftWidth")=='0px'
        assert box.evaluate("e=>getComputedStyle(e).borderRightWidth")=='0px'
        assert page.locator('#settings-last').is_visible() and re.match(r'\d{4}/\d{2}/\d{2} \d{2}:\d{2}',page.locator('#settings-last').inner_text())
        assert not page.locator('#settings-pending').is_visible() and not page.locator('#settings-receive').is_visible()
        assert ev('T.detailFixture(1,false)')=={'pending':True,'receive':False}
        assert ev('T.detailFixture(0,true)')=={'pending':False,'receive':True}
        assert ev('T.detailFixture(0,false)')=={'pending':False,'receive':False}
        scope_text=page.locator('#settings-scope').inner_text()
        assert '同期対象：原稿' in scope_text and '端末のみ：履歴・ゴミ箱' in scope_text
        n=ev('T.listenCount()');posts=sum(x['method']=='POST' for x in ev('T.calls()'))
        page.locator('#settings-now').click();page.wait_for_function(f'T.listenCount()>{n}')
        assert not ev('T.status().ready') and ev('T.status().last')==stamp
        ev('T.manual()');assert ev('T.listenCount()')==n+1
        ev("T.notify([],[],{fromCache:true})");assert ev('T.status().last')==stamp
        ev("T.notify(['first','second'],[],{})")
        assert ev('T.status().text')=='同期済み' and ev('T.status().last')>stamp
        assert sum(x['method']=='POST' for x in ev('T.calls()'))==posts
        stamp=ev('T.status().last')
        ev('T.offline(true)');ev('T.manual()');assert ev('T.listenCount()')==n+1 and ev('T.status().last')==stamp;ev('T.offline(false)')
        page.locator('#pClose').click()
        ev("T.owner('wrong')");ev('T.manual()');assert ev('T.status().last')==0 and ev('T.listenCount()')==n+1
        ev("T.owner('same')");assert ev('T.status().last')==stamp
        ev("T.editId('second','manual local edit')");assert ev('T.status().last')==stamp and ev('T.status().unsent')==1
        ev('T.noOpPush()');assert ev('T.status().text')=='同期済み' and ev('T.status().last')>stamp and ev('T.status().unsent')==0
        # Incomplete/cache snapshots must not trigger deletion; an authoritative
        # initial snapshot must reconcile absent cloud records, not unsent locals.
        ev("T.cloudDelete('first')");ev("T.resetReceive()");ev("T.notify(['second'],[],{fromCache:true})")
        assert row('first')['d']=='first body'
        ev("T.notify(['second'],[],{hasPendingWrites:true})")
        assert row('first')['d']=='first body'
        ev("T.notify(['second'],[],{})")
        assert not any(x['id']=='first' for x in ev('T.rows()'))
        assert any(x['doc']=='first' and x['body']['d']=='first body' for x in ev('T.trash()'))
        # A stale snapshot's absence is checked against current REST data.
        ev("T.cloudSeed('first','recreated')");ev("T.notify(['first','second'],['first'],{})")
        ev("T.resetReceive()");ev("T.notify(['second'],[],{})")
        assert row('first')['d']=='recreated'
        # A deletion concurrent with unsent edits preserves a separate copy.
        ev("T.editId('first','unsent edit')");ev("T.cloudDelete('first')")
        ev("T.resetReceive()");ev("T.notify(['second'],[],{})")
        assert any(x['d']=='unsent edit' and '競合版' in x['title'] for x in ev('T.rows()'))
        assert not any(x['id']=='first' for x in ev('T.rows()'))
        # Non-authoritative events invalidate the baseline; the next server
        # snapshot replays all docs even with empty docChanges.
        ev("T.cloudSeed('third','offline update')");ev("T.notify(['second','third'],['third'],{fromCache:true})")
        assert not any(x['id']=='third' for x in ev('T.rows()'))
        ev("T.notify(['second','third'],[],{})")
        assert row('third')['d']=='offline update'
        assert not errors,errors
        print('PASS: receive queue, failed-ID retry without new snapshot, authoritative deletion, conflict preservation, cache/pending isolation and menu order')
        c.close()
    if APP=='hongaki':
        c=browser.new_context(service_workers='block',accept_downloads=True)
        c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
        page=c.new_page();errors=[];dialogs=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('dialog',lambda d:(dialogs.append(d.message),d.accept()))
        page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
        load();ev('T.start(null)');ev('T.seedOther()');ev('T.seed()')
        assert not page.locator('#rescueNotice').is_visible()
        result=ev('T.failEdit()');assert result=={'pending':True,'error':'local','body':'未保存の題名'},result
        assert page.locator('#rescueNotice').is_visible()
        old=ev('T.rows()');durable=ev('T.rawDocs()');calls=ev('T.calls()')
        ev("T.owner('wrong')");ev('T.rescue()')
        assert not dialogs and not page.locator('#rescueNotice').is_visible()
        ev("T.owner('same')")
        # Actual warning button, not just a call to the helper.
        with page.expect_download(timeout=15000) as dl:page.locator('#rescueNow').click()
        assert dl.value.suggested_filename.startswith('Hongaki-編集中データ退避-') and dl.value.suggested_filename.endswith('.json')
        raw=Path(dl.value.path()).read_text();data=json.loads(raw)
        assert data['app']=='hongaki' and data['emergency'] is True and len(data['docs'])==2,data
        rescued=next(x for x in data['docs'] if x['id']=='item')
        assert rescued['title']=='未保存の題名' and rescued['d']=='未保存の本文\n台詞' and rescued['y']=='ts',rescued
        assert rescued['m']=={'41':'場面メモ'} and rescued['n']['memo']=='未保存のノート',rescued
        assert any(x['id']=='other' and x['d']=='other body' for x in data['docs'])
        assert '履歴・ゴミ箱' in dialogs[-1] and '通常のバックアップではありません' in dialogs[-1]
        assert ev('T.rows()')==old and ev('T.rawDocs()')==durable and ev('T.calls()')==calls
        assert ev('T.status().text')=='端末に保存できません'
        assert not errors,errors
        c.close()
        # Recover into a fresh isolated session. The original must stay untouched.
        c=browser.new_context(service_workers='block',accept_downloads=True)
        c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
        page=c.new_page();errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
        page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
        load();ev('T.start(null)');ev('T.seed()')
        # Input supports the same JSON selected from "バックアップから読み込む".
        ev('raw=>T.importRescue(raw)',raw)
        page.wait_for_function("T.rows().some(r=>r.d==='未保存の本文\\n台詞')")
        assert row()['d']=='alpha'
        assert any(x['id']!='item' and x['d']==rescued['d'] and x['m']==rescued['m'] and x['n']==rescued['n'] for x in ev('T.rows()'))
        assert any(x['id']!='other' and x['title']=='other' and x['d']=='other body' for x in ev('T.rows()')) and not errors,errors
        print('PASS: emergency JSON from unsaved editor after CAS failure, owner lock, no storage/cloud mutation, additive recovery')
        c.close()

    # Legacy migration from the old mirror preserves existing cloud-linked records.
    c=browser.new_context(service_workers='block',accept_downloads=True)
    c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
    page=c.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
    load();ev('T.start(null)');ev('T.seed()');ev('T.push()')
    saved=ev('T.cloud()');ev('T.dropMarker()');assert ev('T.mirror()')=='fixture-user'
    load();assert ev('T.marker()')['uid']=='fixture-user' and ev('T.ownerState().locked')
    ev('x=>T.start(x)',saved);assert not ev('T.ownerState().locked')
    # A conflicting mirror cannot replace the durable owner or unlock records.
    ev("T.setMirror('other')");load()
    state=ev('T.ownerState()');assert state['kind']=='error' and state['reason']=='conflict' and state['locked'],state
    assert ev('T.marker()')['uid']=='fixture-user'
    assert not page.locator('#syncOwnerLogin').is_visible()
    assert ev("T.tryClaim('other')") is False
    assert '所有者情報が一致しません' in page.locator('#syncOwnerMessage').inner_text()
    marker=ev('T.marker()')
    assert ev('x=>T.repairMirror(x)',['other','fixture',True,True]) is False
    assert ev('x=>T.repairMirror(x)',['fixture-user','wrong-project',True,True]) is False
    assert ev('x=>T.repairMirror(x)',['fixture-user','fixture',True,False]) is False
    assert ev('x=>T.repairMirror(x)',['fixture-user','fixture',False,True]) is None
    assert ev('T.marker()')==marker and ev('T.mirror()')=='other'
    assert ev('x=>T.repairMirror(x)',['fixture-user','fixture',True,True]) is True
    assert ev('T.marker()')==marker and ev('T.mirror()')=='fixture-user'
    assert ev('T.ownerState().locked')
    load();assert ev('T.marker()')==marker and ev('T.ownerState().locked')
    ev('x=>T.start(x)',saved);assert not ev('T.ownerState().locked')
    # If both old and new ownership records are lost but cloud-linked docs remain, do not guess.
    ev('T.dropMarker()');ev('T.dropMirror()');load()
    state=ev('T.ownerState()');assert state['kind']=='error' and state['reason']=='missing' and state['locked'],state
    assert ev("T.tryClaim('other')") is False and ev('T.marker()') is None
    assert '所有者情報が見つかりません' in page.locator('#syncOwnerMessage').inner_text()
    assert ev('x=>T.repairMirror(x)',['fixture-user','fixture',True,True]) is False
    assert ev('T.marker()') is None and ev('T.mirror()') is None
    assert any(r['id']=='item' for r in ev('T.rows()'))
    assert not errors,errors
    c.close()
    c=browser.new_context(service_workers='block',accept_downloads=True)
    c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
    page=c.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
    load();result=ev('T.raceClaim()');assert result.count(True)==1 and result.count(False)==1,result
    assert ev('T.marker()')['uid'] in ('account-A','account-B')
    assert not errors,errors
    print('PASS: durable owner marker, loss of mirror, legacy migration, mismatch and missing-owner lock, atomic first association')
    c.close()
    # Separate fixture for actual rendered rows, no personal data and no production service.
    c=browser.new_context(service_workers='block',accept_downloads=True)
    c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and not re.search(r'firebase(?:-config)?\.js',r.request.url) else r.abort())
    page=c.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=instrumented))
    load();ev('T.start(null)');ev('T.seed()')
    for scope,sel in [('memo', '#memoList .pcard')]:
        ev('s=>T.reorderFixture(s)',scope)
        page.locator(sel).first.wait_for(state='visible')
        result=ev('''async sel=>{
          const rs=[...document.querySelectorAll(sel)],a=rs[0],c=rs[2];
          const pos=e=>{const r=e.getBoundingClientRect();return {identifier:1,clientX:r.left+10,clientY:r.top+r.height/2}};
          const start=pos(a),end=pos(c),finish={...end,clientY:end.clientY+8};
          const fire=(type,t)=>{const e=new Event(type,{bubbles:true,cancelable:true});Object.defineProperties(e,{touches:{value:type==='touchend'||type==='touchcancel'?[]:[t]},changedTouches:{value:[t]}});a.dispatchEvent(e);return e.defaultPrevented};
          fire('touchstart',start);fire('touchmove',finish);fire('touchend',finish);
          const fast=[...document.querySelectorAll(sel)].map(e=>e.textContent);
          fire('touchstart',start);await new Promise(r=>setTimeout(r,450));
          fire('touchmove',finish);fire('touchcancel',finish);
          const cancelled=[...document.querySelectorAll(sel)].map(e=>e.textContent);
          fire('touchstart',start);await new Promise(r=>setTimeout(r,450));
          const active=a.classList.contains('list-dragging'),prevented=fire('touchmove',finish);
          fire('touchend',finish);
          return {active,prevented,fast,cancelled};
        }''',sel)
        assert result['active'] and result['prevented'] and result['fast']==result['cancelled'],(scope,result)
        assert ev('s=>T.reorderValues(s)',scope)==['second\nlong','third','first'],(scope,result)
        # New tap still opens the editor after a completed drag.
        page.locator(sel).first.click()
        assert page.locator('#memoList .pedit textarea').is_visible()
        page.keyboard.press('Escape')
        a=page.locator(sel).last.bounding_box();b=page.locator(sel).first.bounding_box()
        page.mouse.move(a['x']+10,a['y']+a['height']/2)
        page.mouse.down();page.mouse.move(b['x']+10,b['y']+b['height']/2-5,steps=8);page.mouse.up()
        assert ev('s=>T.reorderValues(s)',scope)==['first','second\nlong','third']
    assert not errors,errors
    print('PASS: rendered memo/person rows: quick scroll, hold cancellation, held-drag reorder and next tap')
    c.close();browser.close()
