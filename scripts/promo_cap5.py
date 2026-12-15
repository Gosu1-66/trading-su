"""宣傳短片補錄 v8（全部 1 倍解析度重錄）：用 CDP screencast 錄網站真實畫面（每段一個資料夾，含時間戳）。GitHub Action 執行。"""
import asyncio, base64, json, math, os, sys, time
from playwright.async_api import async_playwright

URL = 'https://gosu1-66.github.io/trading-su/'
ONLY = set(sys.argv[2].split(',')) if len(sys.argv) > 2 else None
def want(k): return ONLY is None or k in ONLY
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
info = {}

CURSOR_JS = r"""
(()=>{if(window.__fc)return;window.__fc=1;
const d=document.createElement('div');d.id='__fc';
d.innerHTML='<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 11-7 1 4 7-3 1.5-4-7-5 5z" fill="#fff" stroke="#000" stroke-width="1.3" stroke-linejoin="round"/></svg>';
d.style.cssText='position:fixed;left:-50px;top:-50px;z-index:2147483647;pointer-events:none;filter:drop-shadow(0 2px 3px rgba(0,0,0,.6));transition:none';
const rp=document.createElement('div');rp.style.cssText='position:fixed;z-index:2147483646;pointer-events:none;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #2979ff;opacity:0';
document.documentElement.append(d,rp);
const mv=e=>{d.style.left=(e.clientX-4)+'px';d.style.top=(e.clientY-2)+'px'};
addEventListener('pointermove',mv,true);addEventListener('mousemove',mv,true);
addEventListener('pointerdown',e=>{mv(e);rp.style.left=e.clientX+'px';rp.style.top=e.clientY+'px';rp.animate([{transform:'scale(.3)',opacity:1},{transform:'scale(1.4)',opacity:0}],{duration:450,easing:'ease-out'})},true);
})()
"""


class Rec:
    """把 CDP screencast 每一張畫面存成 jpg，記下時間。"""
    def __init__(self, pg, ctx, w, h):
        self.pg, self.ctx, self.w, self.h = pg, ctx, w, h
        self.cdp = None
        self.dir = None
        self.n = 0
        self.meta = []

    async def init(self):
        self.cdp = await self.ctx.new_cdp_session(self.pg)
        self.cdp.on('Page.screencastFrame', self._frame)

    def _frame(self, p):
        if self.dir:
            self.n += 1
            fn = f'{self.n:05d}.jpg'
            with open(os.path.join(self.dir, fn), 'wb') as f:
                f.write(base64.b64decode(p['data']))
            self.meta.append([fn, p['metadata'].get('timestamp', time.time())])
        asyncio.ensure_future(self.cdp.send('Page.screencastFrameAck', {'sessionId': p['sessionId']}))

    async def start(self, name):
        self.dir = os.path.join(OUT, name)
        os.makedirs(self.dir, exist_ok=True)
        self.n = 0
        self.meta = []
        await self.cdp.send('Page.startScreencast', {'format': 'jpeg', 'quality': 85, 'maxWidth': self.w, 'maxHeight': self.h, 'everyNthFrame': 1})
        print('rec', name)

    async def stop(self):
        await self.cdp.send('Page.stopScreencast')
        await asyncio.sleep(0.3)
        json.dump(self.meta, open(os.path.join(self.dir, 'meta.json'), 'w'))
        print('  frames', len(self.meta))
        self.dir = None


async def still(pg, name, clip=None):
    try:
        await pg.screenshot(path=f'{OUT}/{name}.jpg', type='jpeg', quality=92, clip=clip)
    except Exception as e:
        print('still fail', name, e)


async def glide(pg, x0, y0, x1, y1, steps=25, dt=12):
    for i in range(1, steps + 1):
        t = i / steps
        e = t * t * (3 - 2 * t)
        await pg.mouse.move(x0 + (x1 - x0) * e, y0 + (y1 - y0) * e)
        await pg.wait_for_timeout(dt)


CUR = [0, 0]


async def go(pg, x, y, steps=22):
    await glide(pg, CUR[0], CUR[1], x, y, steps)
    CUR[0], CUR[1] = x, y


async def click(pg, x, y, steps=22):
    await go(pg, x, y, steps)
    await pg.wait_for_timeout(120)
    await pg.mouse.down()
    await pg.wait_for_timeout(70)
    await pg.mouse.up()


async def click_sel(pg, sel, steps=22):
    b = await pg.locator(sel).first.bounding_box()
    if not b:
        raise Exception('no box ' + sel)
    await click(pg, b['x'] + b['width'] / 2, b['y'] + b['height'] / 2, steps)


async def text_box(pg, sel, txt):
    return await pg.evaluate("([s,t])=>{const e=[...document.querySelectorAll(s)].find(x=>x.offsetParent!==null&&x.textContent.trim().startsWith(t));if(!e)return null;const b=e.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]}", [sel, txt])


async def click_text(pg, sel, txt):
    p = await text_box(pg, sel, txt)
    if not p:
        raise Exception('no text ' + txt)
    await click(pg, p[0], p[1])


# 找圖上的擺動高低點，換成螢幕座標
SWING_JS = r"""
(n)=>{const r=TSU.R[0],d=r.data,ts=r.chart.timeScale(),rg=ts.getVisibleLogicalRange();if(!rg)return null;
const a=Math.max(0,Math.ceil(rg.from)+2),b=Math.min(d.length-1,Math.floor(rg.to)-1);const cb=r.cv.getBoundingClientRect();
const P=(i,p)=>[cb.x+ts.logicalToCoordinate(i),cb.y+r.cs.priceToCoordinate(p)];
const s=Math.max(a,b-n);let hi=s,lo=s;for(let i=s;i<=b;i++){if(d[i].high>d[hi].high)hi=i;if(d[i].low<d[lo].low)lo=i}
let lo2=b;for(let i=Math.max(lo,hi)+3;i<=b;i++)if(d[i].low<d[lo2].low)lo2=i;let hi2=Math.min(b,hi+8);for(let i=hi+8;i<=b-3;i++)if(d[i].high>d[hi2].high)hi2=i;
return {hi:P(hi,d[hi].high),lo:P(lo,d[lo].low),hiI:hi,loI:lo,last:P(b,d[b].close),lo2:P(lo2,d[lo2].low),hi2:P(hi2,d[hi2].high),cb:[cb.x,cb.y,cb.width,cb.height],n:d.length}}
"""


async def tool(pg, k):
    g = await pg.evaluate("k=>TSU.TL[k]&&TSU.TL[k].g", k)
    if await pg.locator(f'#lt [data-m="{k}"]').count():
        await click_sel(pg, f'#lt [data-m="{k}"]')
        return
    await click_sel(pg, f'#lt [data-g="{g}"]')
    await pg.wait_for_timeout(450)
    await click_sel(pg, f'#tFly [data-v="{k}"]')
    await pg.wait_for_timeout(250)


async def stop(rec):
    if rec.dir:
        await rec.stop()


async def pat_tab(pg, grp):
    p = await text_box(pg, '#mPat [data-pg]', grp)
    if p:
        await click(pg, p[0], p[1])
    for i in range(5):
        await pg.wait_for_timeout(300)
        ok = await pg.evaluate("g=>{const b=[...document.querySelectorAll('#mPat [data-pg]')].find(x=>x.dataset.pg.startsWith(g));if(!b)return 'none';if(!b.classList.contains('on'))b.click();return b.classList.contains('on')}", grp)
        if ok is True:
            return
    print('tab fail', grp)


# SU Logo 綠線（icon-512 座標）：上、下、上，直線尖角
LOGO = [(90, 462), (243, 330), (290, 425), (438, 293)]


def logo_pts(w, h):
    xs = [p[0] for p in LOGO]; ys = [p[1] for p in LOGO]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    s = min(w * .86 / bw, h * .74 / bh)
    ox = (w - bw * s) / 2; oy = (h - bh * s) / 2
    P = [(ox + (x - min(xs)) * s, oy + (y - min(ys)) * s) for x, y in LOGO]
    pts = []
    for i in range(len(P) - 1):
        n = max(8, int(math.hypot(P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1]) / 4))
        for j in range(n):
            t = j / n
            pts.append((P[i][0] + (P[i + 1][0] - P[i][0]) * t, P[i][1] + (P[i + 1][1] - P[i][1]) * t))
    pts.append(P[-1])
    return pts


async def draw_logo(pg, slow=True):
    bx = await pg.locator('#padc').bounding_box()
    x0, y0, w, h = bx['x'], bx['y'], bx['width'], bx['height']
    pts = logo_pts(w, h)
    if slow:
        await go(pg, x0 + pts[0][0], y0 + pts[0][1], 20)
    else:
        await pg.mouse.move(x0 + pts[0][0], y0 + pts[0][1])
    await pg.mouse.down()
    for (u, v) in pts:
        await pg.mouse.move(x0 + u, y0 + v)
        if slow:
            await pg.wait_for_timeout(14)
    await pg.mouse.up()
    CUR[0], CUR[1] = x0 + pts[-1][0], y0 + pts[-1][1]
    return bx


async def wait_found(pg):
    for i in range(60):
        await pg.wait_for_timeout(400)
        t = await pg.locator('#pProg').inner_text()
        if t.startswith('找完了'):
            return True
    return False


async def desktop(b):
    W, H, K = 1920, 1080, 1
    c = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=K, locale='zh-TW', color_scheme='dark')
    await c.add_init_script(CURSOR_JS)
    pg = await c.new_page()
    pg.on('console', lambda m: print('console', m.text[:150]) if m.type == 'error' else None)
    await pg.goto(URL + '?promo=9', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(9000)
    rec = Rec(pg, c, W, H)
    await rec.init()
    CUR[0], CUR[1] = W / 2, H / 2
    info['th0'] = await pg.evaluate("()=>TSU.S.th")
    info['layout'] = await pg.evaluate("()=>{const r=e=>{const b=document.querySelector(e);if(!b)return null;const q=b.getBoundingClientRect();return [q.x,q.y,q.width,q.height]};return {cv:r('.pane .cv'),rt:r('#side')||r('aside'),top:r('#top'),lt:r('#lt')}}")
    try:
        await pg.evaluate("()=>{TSU.S.mag=2;TSU.setSym('BINGX|P|BTC-USDT')}")
        await pg.wait_for_timeout(6000)
    except Exception as e:
        print('sym', e)
    await still(pg, 'd_chart_light')

    # 1. 白天：淺色圖表縮放、拖曳
    try:
        cb = info['layout']['cv'] or [50, 90, 560, 1400]
        cx, cy = cb[0] + cb[2] * .6, cb[1] + cb[3] * .45
        await rec.start('d_chart')
        await go(pg, cx, cy, 10)
        for i in range(10):
            await pg.mouse.wheel(0, -120)
            await pg.wait_for_timeout(90)
        await pg.wait_for_timeout(300)
        await pg.mouse.down()
        await glide(pg, cx, cy, cx + 160, cy - 20, 40, 16)
        await pg.mouse.up()
        CUR[0], CUR[1] = cx + 160, cy - 20
        await pg.wait_for_timeout(500)
        await rec.stop()
    except Exception as e:
        print('chart', e); await stop(rec)

    # 2. 天黑：點 SU 選單切暗色
    try:
        await rec.start('d_theme')
        await pg.wait_for_timeout(300)
        await click_sel(pg, '#top .brand')
        await pg.wait_for_timeout(700)
        await click_sel(pg, '[data-su="dark"]')
        await pg.wait_for_timeout(1500)
        await rec.stop()
        info['th1'] = await pg.evaluate("()=>TSU.S.th")
        await pg.keyboard.press('Escape')
        await pg.evaluate("()=>{const m=document.querySelector('#suMM');if(m)m.style.display='none'}")
        await pg.wait_for_timeout(800)
        await still(pg, 'd_chart_dark')
    except Exception as e:
        print('theme', e); await stop(rec)

    # 3. ICT 結構（短中長期高低點）
    try:
        await rec.start('d_ict')
        await click_sel(pg, '#bStr')
        await pg.wait_for_timeout(600)
        await click_text(pg, 'button.tmI', '兩種一起顯示')
        await pg.wait_for_timeout(2500)
        await rec.stop()
        await still(pg, 'd_ict')
        info['ict'] = await pg.evaluate("()=>{const r=TSU.R[0];return r._ict?JSON.stringify(r._ict).slice(0,1500):null}")
    except Exception as e:
        print('ict', e); await stop(rec)

    # 4. 畫線工具：費波那契、趨勢線、多單部位
    try:
        sw = await pg.evaluate(SWING_JS, 70)
        info['swing'] = sw
        await rec.start('d_draw')
        await tool(pg, 'fib')
        a, bb = sw['hi'], sw['lo']
        await click(pg, a[0], a[1])
        await pg.wait_for_timeout(200)
        await glide(pg, a[0], a[1], bb[0], bb[1], 40, 18)
        CUR[0], CUR[1] = bb
        await pg.mouse.down(); await pg.wait_for_timeout(60); await pg.mouse.up()
        await pg.wait_for_timeout(900)
        await pg.keyboard.press('Escape')
        sw = await pg.evaluate(SWING_JS, 70)
        await tool(pg, 't')
        await click(pg, sw['hi'][0], sw['hi'][1])
        await glide(pg, sw['hi'][0], sw['hi'][1], sw['hi2'][0], sw['hi2'][1], 35, 18)
        CUR[0], CUR[1] = sw['hi2']
        await pg.mouse.down(); await pg.wait_for_timeout(60); await pg.mouse.up()
        await pg.wait_for_timeout(800)
        await pg.keyboard.press('Escape')
        await tool(pg, 'long')
        await click(pg, sw['last'][0] - 20, sw['last'][1])
        await pg.wait_for_timeout(1500)
        await pg.keyboard.press('Escape')
        await go(pg, 300, 500, 20)
        await pg.wait_for_timeout(700)
        await rec.stop()
        await still(pg, 'd_draw')
        await pg.evaluate("()=>{const k=TSU.S.panes[0].sym;TSU.S.draws[k]=[];TSU.redraw(k)}")
    except Exception as e:
        print('draw', e); await stop(rec)

    # 1. 一筆畫 SU Logo 的線 → 先在頁面裡算：哪個週期 × 根數，前 100 名裡最像 Logo 的分數最高
    try:
        await pg.evaluate("()=>{document.querySelector('#bPat').click()}")
        await pg.wait_for_timeout(900)
        await pat_tab(pg, '傳統')
        bx = await pg.locator('#padc').bounding_box()
        lp = logo_pts(bx['width'], bx['height'])
        best = await pg.evaluate("""async(lp)=>{
          const M=40,S=TSU.S,sym=S.panes[0].sym,ex=TSU.ex,mk=TSU.mk;
          const zn=a=>{const mu=a.reduce((s,x)=>s+x,0)/a.length,sd=Math.sqrt(a.reduce((s,x)=>s+(x-mu)**2,0)/a.length)||1;return a.map(x=>(x-mu)/sd)};
          const rs=(a,m)=>{const o=[];for(let i=0;i<m;i++){const x=i*(a.length-1)/(m-1),j=Math.floor(x),f=x-j;o.push(a[j]+(a[Math.min(j+1,a.length-1)]-a[j])*f)}return o};
          const xs=lp.map(p=>p[0]),x0=Math.min(...xs),x1=Math.max(...xs);const B=Array.from({length:M},()=>[]);
          for(const[x,y]of lp)B[Math.min(M-1,Math.floor((x-x0)/(x1-x0)*M))].push(-y);
          let v=B.map(b=>b.length?b.reduce((s,x)=>s+x,0)/b.length:null);
          for(let i=0;i<M;i++)if(v[i]==null){let a=i-1,b=i+1;while(a>=0&&v[a]==null)a--;while(b<M&&v[b]==null)b++;v[i]=a<0?v[b]:b>=M?v[a]:v[a]+(v[b]-v[a])*(i-a)/(b-a)}
          const sh=zn(v);
          const U=Object.keys(TSU.T).filter(k=>ex(k)===ex(sym)&&mk(k)===mk(sym)).sort((a,b)=>TSU.T[b].v-TSU.T[a].v).slice(0,100);
          const tfs=['1h','4h','1d','1w'];
          const out=[];
          for(const tf of tfs){const q=U.slice();const got={};
            const run=async()=>{while(q.length){const k=q.shift();try{const d=await Promise.race([TSU.kl(k,tf,120),new Promise((_,r)=>setTimeout(()=>r(0),8000))]);if(d&&d.length)got[k]=d.map(b=>b.close)}catch(e){}}};
            await Promise.all(Array.from({length:5},run));
            for(const L of [30,60,120]){let bs=-9,bk=null;for(const k in got){const c=got[k].slice(-L);if(c.length<L*.8)continue;const z=zn(rs(c,M));const s=z.reduce((s,x,i)=>s+x*sh[i],0)/M;if(s>bs){bs=s;bk=k}}out.push([tf,L,Math.round(bs*100),bk,Object.keys(got).length])}}
          out.sort((a,b)=>b[2]-a[2]);return {tfs,out:out.slice(0,12)}}""", lp)
        print('search', best)
        info['logo_search'] = best
        top = best['out'][0]
        info['logo_best'] = top
        await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'))}")
        await pg.evaluate("()=>document.querySelector('#bTf').click()")
        await pg.wait_for_timeout(600)
        await pg.evaluate("tf=>{const e=[...document.querySelectorAll('[data-v]')].find(x=>x.dataset.v===tf&&x.offsetParent!==null);e&&e.click()}", top[0])
        await pg.wait_for_timeout(2500)
        await pg.evaluate("v=>{const e=document.querySelector('#pL');e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}))}", str(top[1]))
        info['tf_now'] = await pg.evaluate("()=>TSU.S.panes[TSU.S.active].tf")
        await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));document.querySelector('#pRes').innerHTML='';document.querySelector('#pProg').textContent=''}")
        await pg.wait_for_timeout(1500)
        await rec.start('d_pat')
        await click_sel(pg, '#bPat')
        await pg.wait_for_timeout(900)
        await pat_tab(pg, '傳統')
        await pg.evaluate("()=>{const c=document.querySelector('#padc');c.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));c.dispatchEvent(new PointerEvent('pointerup',{bubbles:true}))}")
        await pg.wait_for_timeout(600)
        info['pad'] = await draw_logo(pg)
        await pg.wait_for_timeout(900)
        await click_sel(pg, '#pGo')
        await wait_found(pg)
        await pg.wait_for_timeout(1200)
        info['pat_res'] = await pg.evaluate("()=>[...document.querySelectorAll('#pRes .res')].slice(0,6).map(x=>x.innerText.replace(/\\s+/g,' '))")
        info['pat_box'] = await pg.evaluate("()=>{const q=document.querySelector('#mPat .box').getBoundingClientRect();return [q.x,q.y,q.width,q.height]}")
        await still(pg, 'd_pat_res')
        await click_sel(pg, '#pRes .res')
        await pg.wait_for_timeout(3000)
        await rec.stop()
        await still(pg, 'd_pat_mark')
    except Exception as e:
        print('pat', e); await stop(rec)

    # 6. 諧波、SMC/ICT：選範本 → 自動找 → 點結果標在圖上
    for grp, tag, want in [('傳統', 'pick', ['雙頂 M頭', '頭肩底']), ('諧波', 'harm', ['Gartley 加特利（多）', '蝙蝠 Bat（多）', '蝴蝶 Butterfly（多）', 'Cypher 賽福（多）']), ('SMC', 'smc', ['ICT 2022 模型（多）'])]:
        try:
            await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));TSU.setSym('BINGX|P|BTC-USDT')}")
            await pg.wait_for_timeout(2000)
            await rec.start('d_' + tag)
            await click_sel(pg, '#bPat')
            await pg.wait_for_timeout(800)
            await pat_tab(pg, grp)
            await pg.wait_for_timeout(500)
            opts = await pg.evaluate("()=>[...document.querySelectorAll('#patSel option')].map(o=>[o.value,o.textContent])")
            info[tag + '_opts'] = opts[:8]
            v = None
            if tag == 'pick':
                best = None
                for nm_ in ['雙頂 M頭', '雙底 W底', '頭肩頂', '頭肩底', '三重頂', '三重底', '上升三角', '下降三角']:
                    vv = next((o[0] for o in opts if o[1] == nm_), None)
                    if not vv:
                        continue
                    await pg.evaluate("v=>{const s=document.querySelector('#patSel');s.value=v;s.dispatchEvent(new Event('change',{bubbles:true}))}", vv)
                    await wait_found(pg)
                    await pg.wait_for_timeout(600)
                    sc = await pg.evaluate("()=>{const e=document.querySelector('#pRes .res .num');return e?parseFloat(e.textContent):0}")
                    print('pick try', nm_, sc)
                    if best is None or sc > best[1]:
                        best = (vv, sc, nm_)
                info['pick_best'] = best
                await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));document.querySelector('#pRes').innerHTML='';document.querySelector('#pProg').textContent='';const s=document.querySelector('#patSel');s.value='';s.dispatchEvent(new Event('change',{bubbles:true}))}")
                await pg.wait_for_timeout(1500)
                await rec.stop()
                await rec.start('d_' + tag)
                await click_sel(pg, '#bPat')
                await pg.wait_for_timeout(800)
                await pat_tab(pg, grp)
                await pg.wait_for_timeout(500)
                want = [best[2]] if best else want
            for w in want:
                v = next((o[0] for o in opts if o[1] == w), None)
                if v: break
            if v is None:
                v = next(o[0] for o in opts if o[0])
            info[tag + '_pick'] = v
            # 看得到的操作：點「選擇型態…」下拉，再點型態
            await click_sel(pg, '#mPat .patDB')
            await pg.wait_for_timeout(700)
            await pg.evaluate("v=>{const it=document.querySelector('#mPat .patDL [data-v=\"'+v+'\"]');it&&it.scrollIntoView({block:'center'})}", v)
            await pg.wait_for_timeout(500)
            await click_sel(pg, f'#mPat .patDL [data-v="{v}"]')
            for i in range(40):
                await pg.wait_for_timeout(400)
                t = await pg.locator('#pProg').inner_text()
                if t.startswith('找完了'):
                    break
            await pg.wait_for_timeout(1200)
            info[tag + '_res'] = await pg.evaluate("()=>[...document.querySelectorAll('#pRes .res')].slice(0,6).map(x=>x.innerText)")
            await still(pg, f'd_{tag}_res')
            idx = await pg.evaluate("()=>{const a=[...document.querySelectorAll('#pRes .res')];const i=a.findIndex(x=>x.innerText.includes('比例符合'));return i<0?0:i}")
            await click_sel(pg, f'#pRes .res >> nth={idx}')
            await pg.wait_for_timeout(3000)
            await rec.stop()
        except Exception as e:
            print('grp', tag, e); await stop(rec)

    # 7. 一次看 16 張圖
    try:
        await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));TSU.setSym('BINGX|P|BTC-USDT')}")
        await pg.wait_for_timeout(2500)
        await rec.start('d_grid')
        await click_sel(pg, '#bLay')
        await pg.wait_for_timeout(700)
        info['lays'] = await pg.evaluate("()=>[...document.querySelectorAll('[data-l]')].map(b=>b.dataset.l)")
        p = await pg.evaluate("()=>{const b=[...document.querySelectorAll('[data-l^=\"16|\"]')].find(x=>x.offsetParent!==null);if(!b)return null;const q=b.getBoundingClientRect();return [q.x+q.width/2,q.y+q.height/2]}")
        if p:
            await click(pg, p[0], p[1])
        else:
            await pg.evaluate("()=>{const b=document.querySelector('[data-v=\"L16\"]');b&&b.click()}")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("()=>{const m=document.querySelector('#layMenu');if(m)m.style.display='none'}")
        await pg.wait_for_timeout(3500)
        await pg.evaluate("()=>TSU.R.forEach(r=>{try{const n=r.data.length;r.chart.timeScale().setVisibleLogicalRange({from:n-90,to:n+2})}catch(e){}})")
        await pg.wait_for_timeout(2500)
        await rec.stop()
        await still(pg, 'd_grid16')
        await pg.evaluate("()=>{document.querySelector('#bLay').click()}")
        await pg.wait_for_timeout(500)
        await pg.evaluate("()=>{const b=[...document.querySelectorAll('[data-l^=\"1|\"]')].find(x=>x.offsetParent!==null);b&&b.click();const m=document.querySelector('#layMenu');if(m)m.style.display='none'}")
        await pg.wait_for_timeout(4000)
    except Exception as e:
        print('grid', e); await stop(rec)

    # 8. 商品搜尋：台股 2330、美債
    try:
        await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));document.querySelector('#tFly').style.display='none'}")
        await rec.start('d_search')
        await click_sel(pg, '#bSym')
        await pg.wait_for_timeout(700)
        await pg.fill('#sq', '')
        await pg.evaluate("()=>{document.querySelector('#sq').dispatchEvent(new Event('input',{bubbles:true}))}")
        await click_sel(pg, '#sCat [data-c="tw"]')
        await pg.wait_for_timeout(1500)
        await click_sel(pg, '#sCat [data-c="bond"]')
        await pg.wait_for_timeout(1500)
        await still(pg, 'd_search_bond')
        await click_sel(pg, '#sCat [data-c="tw"]')
        await pg.wait_for_timeout(600)
        await click_sel(pg, '#sq')
        for ch in '2330':
            await pg.keyboard.type(ch)
            await pg.wait_for_timeout(180)
        await pg.wait_for_timeout(1200)
        await still(pg, 'd_search_2330')
        await click_sel(pg, '#sList .sr')
        await pg.wait_for_timeout(5000)
        await rec.stop()
        await still(pg, 'd_2330')
    except Exception as e:
        print('search', e); await stop(rec)

    try:
        await pg.evaluate("()=>TSU.setSym('UST|D|US10Y')")
        await pg.wait_for_timeout(4000)
        await still(pg, 'd_us10y')
    except Exception as e:
        print('ust', e)

    # 9. 個人檔案（展示用帳號）
    try:
        await pg.evaluate("()=>{TSU.setSym('BINGX|P|BTC-USDT');window.SUAUTH.user={uid:'promo',displayName:'Trading SU',email:'',photoURL:'',metadata:{creationTime:new Date().toUTCString()}};try{hpAuthRender()}catch(e){}}")
        await pg.wait_for_timeout(3000)
        await rec.start('d_prof')
        await pg.evaluate("()=>suProfOpen()")
        await pg.wait_for_timeout(2500)
        await rec.stop()
        await still(pg, 'd_prof')
    except Exception as e:
        print('prof', e); await stop(rec)
    await c.close()




async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        try:
            await desktop(b)
        except Exception as e:
            print('FAIL', e)
        await b.close()
    json.dump(info, open(f'{OUT}/info.json', 'w'), ensure_ascii=False, indent=1)

asyncio.run(main())
