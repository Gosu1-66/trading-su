"""宣傳短片補錄 v6（一筆畫 SU Logo、16 圖）：用 CDP screencast 錄網站真實畫面（每段一個資料夾，含時間戳）。GitHub Action 執行。"""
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
    W, H, K = 1920, 1080, 2
    c = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=K, locale='zh-TW', color_scheme='dark')
    await c.add_init_script(CURSOR_JS)
    pg = await c.new_page()
    pg.on('console', lambda m: print('console', m.text[:150]) if m.type == 'error' else None)
    await pg.goto(URL + '?promo=7', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(9000)
    rec = Rec(pg, c, round(W * K), round(H * K))
    await rec.init()
    CUR[0], CUR[1] = W / 2, H / 2
    # 跟上一版一樣：暗色主題
    if await pg.evaluate("()=>TSU.S.th") != 'dark':
        await pg.evaluate("()=>{document.querySelector('#top .brand').click()}")
        await pg.wait_for_timeout(600)
        await pg.evaluate("()=>{const b=document.querySelector('[data-su=\"dark\"]');b&&b.click()}")
        await pg.wait_for_timeout(1500)
    info['th'] = await pg.evaluate("()=>TSU.S.th")
    await pg.evaluate("()=>{TSU.S.mag=2;TSU.setSym('BINGX|P|BTC-USDT')}")
    await pg.wait_for_timeout(5000)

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

    if True:
        await c.close(); return  # 16 圖上一輪已錄好
    # 2. 16 圖：先切好、等 16 張都載入完，再錄（轉場在剪輯做）
    try:
        await pg.evaluate("()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));TSU.setSym('BINGX|P|BTC-USDT')}")
        await pg.wait_for_timeout(2500)
        await pg.evaluate("()=>{document.querySelector('#bLay').click()}")
        await pg.wait_for_timeout(700)
        await pg.evaluate("()=>{const b=[...document.querySelectorAll('[data-l^=\"16|\"]')].find(x=>x.offsetParent!==null);b&&b.click()}")
        await pg.wait_for_timeout(800)
        await pg.evaluate("()=>{const m=document.querySelector('#layMenu');if(m)m.style.display='none'}")
        FB = ['BINGX|P|ETH-USDT', 'BINGX|P|SOL-USDT', 'BINGX|P|XRP-USDT', 'BINGX|P|DOGE-USDT', 'BINGX|P|BNB-USDT', 'BINGX|P|ADA-USDT',
              'BINGX|P|LINK-USDT', 'BINGX|P|AVAX-USDT', 'BINGX|P|LTC-USDT', 'BINGX|P|TRX-USDT', 'BINGX|P|SUI-USDT', 'BINGX|P|DOT-USDT',
              'BINGX|P|BCH-USDT', 'BINGX|P|NEAR-USDT', 'BINGX|P|UNI-USDT']
        for rnd in range(4):
            await pg.wait_for_timeout(8000)
            st = await pg.evaluate("()=>TSU.R.map(r=>[r.i,TSU.S.panes[r.i].sym,(r.data||[]).length])")
            print('grid', rnd, st)
            bad = [x for x in st if x[2] < 60]
            if not bad:
                break
            if rnd >= 1:
                used = {x[1] for x in st}
                for x in bad:
                    k = next((f for f in FB if f not in used), None)
                    if not k:
                        continue
                    used.add(k)
                    await pg.evaluate("([i,k])=>{TSU.S.active=i;TSU.setSym(k)}", [x[0], k])
                    await pg.wait_for_timeout(300)
        await pg.evaluate("()=>{TSU.S.active=0}")
        await pg.wait_for_timeout(2000)
        await pg.evaluate("()=>TSU.R.forEach(r=>{try{const n=r.data.length;r.chart.timeScale().setVisibleLogicalRange({from:n-90,to:n+2})}catch(e){}})")
        await pg.wait_for_timeout(2500)
        info['grid'] = await pg.evaluate("()=>TSU.R.map(r=>[TSU.S.panes[r.i].sym,(r.data||[]).length])")
        await go(pg, W - 40, H - 40, 5)
        await rec.start('d_grid')
        await pg.wait_for_timeout(5000)
        await rec.stop()
        await still(pg, 'd_grid16')
    except Exception as e:
        print('grid', e); await stop(rec)
    await c.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--force-device-scale-factor=2'])
        try:
            await desktop(b)
        except Exception as e:
            print('FAIL', e)
        await b.close()
    json.dump(info, open(f'{OUT}/info.json', 'w'), ensure_ascii=False, indent=1)

asyncio.run(main())
