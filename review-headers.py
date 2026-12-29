"""Single isolated Chrome run for four apps: actual header layout and clicks."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

def fixture(app):
    f=Path(app)/'sync-browser-test.py'
    scope={'__file__':str(f.resolve()),'__name__':'__fixture__'}
    sys.argv=[str(f),app.lower()]
    exec(compile(f.read_text().split('with sync_playwright() as p:',1)[0],str(f),'exec'),scope)
    return scope

def metrics(page,header):
    return page.locator(header).evaluate("""b=>{const r=b.getBoundingClientRect(),p=getComputedStyle(document.body,'::before'),t=b.querySelector('.tools'),s=b.querySelector('.stats');return {top:r.top,bottom:r.bottom,height:r.height,overflow:b.scrollWidth-b.clientWidth,toolsOverflow:t?t.scrollWidth-t.clientWidth:0,statsRight:s?s.getBoundingClientRect().right:0,statsDisplay:s?getComputedStyle(s).display:null,position:getComputedStyle(b).position,guard:p.position,guardHeight:p.height,guardEvents:p.pointerEvents,guardBackground:p.backgroundColor,headerBackground:getComputedStyle(b).backgroundColor}}""")

with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    for app in ['hongaki','bunpitu','Tebikae','kousei']:
        env=fixture(app);base=env['base'];vertical=app in ('hongaki','bunpitu')
        cases=[(1133,744,True),(1366,1024,True),(1440,900,False)] if vertical else [(1133,744,True),(402,874,True)]
        for w,h,touch in cases:
            c=browser.new_context(viewport={'width':w,'height':h},has_touch=touch,service_workers='block')
            if touch:
                c.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true});Object.defineProperty(navigator,'maxTouchPoints',{get:()=>5});")
            c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') and 'firebase' not in r.request.url else r.abort())
            page=c.new_page();errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('dialog',lambda d:d.accept())
            page.route(base+'/index.html',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body=env['instrumented']))
            page.goto(base+'/index.html',wait_until='domcontentloaded')
            page.wait_for_function('window.T && T.ready()',timeout=20000)
            page.evaluate('T.start(null)')
            header='.bar' if vertical else '#top' if app=='Tebikae' else '#topbar'
            if vertical:
                page.evaluate('T.seed()')
                assert page.evaluate("document.documentElement.classList.contains('ipadapp')")==touch
                assert page.locator('#topInfo').count()==0
                page.evaluate("T.edit('検証用の本文です。'.repeat(150))")
                page.wait_for_function("!!document.querySelector('.stats #syncMark')")
                page.evaluate("""app=>{if(app==='hongaki'){document.querySelector('#sPages').textContent='123';document.querySelector('#sChars').textContent='21,552';document.querySelector('#sPos').textContent='123枚目 20行'}else{document.querySelector('#sMai').textContent='123';document.querySelector('#sNet').textContent='21,552';document.querySelector('#sSel').hidden=false;document.querySelector('#sSelNet').textContent='12,345'}}""",app)
                m=metrics(page,header)
                assert abs(m['height']-55)<1 and m['toolsOverflow']<=1 and m['statsRight']<=w+1 and m['statsDisplay']!='none', (app,w,m)
                assert m['position']=='sticky' and abs(m['top'])<1,(app,w,m)
                page.evaluate("""()=>{const el=document.querySelectorAll('.page')[1];if(!el)throw Error('fixture needs two pages');const pad=parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)||65;window.scrollTo({top:el.getBoundingClientRect().top+window.scrollY-pad,behavior:'instant'})}""")
                page.wait_for_function("window.scrollY>100",timeout=5000)
                # Allow proximity snap to settle at the actual second-page anchor.
                page.wait_for_timeout(250)
                before_scroll=page.evaluate('window.scrollY')
                assert before_scroll>100,(app,w,'second page did not settle',before_scroll)
                assert abs(metrics(page,header)['top'])<1,(app,w,metrics(page,header))
            elif app=='kousei':
                page.evaluate('T.prepareSettings()')
            m=metrics(page,header)
            assert m['guard']=='fixed' and m['guardHeight']=='1px' and m['guardEvents']=='none', (app,w,m)
            assert m['guardBackground']==m['headerBackground'] and m['overflow']<=1,(app,w,m)
            gear=page.get_by_role('button',name='設定',exact=True)
            # A locator click can request scrollIntoView even on sticky controls.
            # Tap/click actual visible coordinates, like a user.
            gear.wait_for(state='visible')
            rect=gear.bounding_box()
            x,y=rect['x']+rect['width']/2,rect['y']+rect['height']/2
            assert 0<x<w and 0<y<h,(app,w,rect)
            if touch: c.pages[0].touchscreen.tap(x,y)
            else: page.mouse.click(x,y)
            page.get_by_role('menu',name='設定',exact=True).wait_for(state='visible',timeout=5000)
            if vertical: assert abs(page.evaluate('window.scrollY')-before_scroll)<3,(app,w,'gear scroll reset',before_scroll,page.evaluate('window.scrollY'))
            assert not errors,(app,w,errors)
            print(f'PASS {app} {w}x{h} touch={touch} {m}',flush=True)
            c.close()
        env['server'].shutdown();env['server'].server_close()
    browser.close()
