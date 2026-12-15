"""宣傳短片補錄 v11：多交易所找比例符合的蝴蝶（空）：用 CDP screencast 錄網站真實畫面（每段一個資料夾，含時間戳）。GitHub Action 執行。"""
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


SELV = "v=>{const s=document.querySelector('#patSel');s.value=v;s.dispatchEvent(new Event('change',{bubbles:true}))}"
CLR = "()=>{document.querySelectorAll('.modal.on').forEach(x=>x.classList.remove('on'));document.querySelector('#pRes').innerHTML='';document.querySelector('#pProg').textContent=''}"


async def set_tf(pg, tf):
    await pg.evaluate(CLR)
    await pg.evaluate("()=>document.querySelector('#bTf').click()")
    await pg.wait_for_timeout(600)
    await pg.evaluate("tf=>{const e=[...document.querySelectorAll('[data-v]')].find(x=>x.dataset.v===tf&&x.offsetParent!==null);e&&e.click()}", tf)
    await pg.wait_for_timeout(2500)


async def open_harm(pg, n):
    await pg.evaluate("()=>document.querySelector('#bPat').click()")
    await pg.wait_for_timeout(800)
    await pat_tab(pg, '諧波')
    await pg.evaluate("v=>{const e=document.querySelector('#pL');e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}))}", str(n))
    await pg.wait_for_timeout(300)


async def desktop(b):
    W, H, K = 1920, 1080, 1
    c = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=K, locale='zh-TW', color_scheme='dark')
    await c.add_init_script(CURSOR_JS)
    pg = await c.new_page()
    await pg.goto(URL + '?promo=11', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(9000)
    rec = Rec(pg, c, W, H)
    await rec.init()
    CUR[0], CUR[1] = W / 2, H / 2
    await pg.evaluate("()=>{TSU.S.mag=2;TSU.setSym('BINGX|P|BTC-USDT')}")
    await pg.wait_for_timeout(5000)
    try:
        await click_sel(pg, '#top .brand')
        await pg.wait_for_timeout(600)
        await click_sel(pg, '[data-su="dark"]')
        await pg.wait_for_timeout(1500)
        await pg.evaluate("()=>{const m=document.querySelector('#suMM');if(m)m.style.display='none'}")
    except Exception as e:
        print('dark', e)
    await open_harm(pg, 60)
    opts = await pg.evaluate("()=>[...document.querySelectorAll('#patSel option')].map(o=>[o.value,o.textContent])")
    v = next(o[0] for o in opts if '蝴蝶' in o[1] and '空' in o[1])
    info['v'] = v
    cands = []
    t_start = time.time()
    for base in ['BINGX|P|BTC-USDT', 'BINANCE|S|BTCUSDT', 'BITGET|P|BTCUSDT', 'OKX|P|BTC-USDT-SWAP', 'TWSE|S|2330']:
        await pg.evaluate(CLR)
        await pg.evaluate("k=>TSU.setSym(k)", base)
        await pg.wait_for_timeout(3000)
        for tf in ['30m', '1h', '2h', '4h', '12h', '1d']:
            if time.time() - t_start > 1900:
                break
            await set_tf(pg, tf)
            for n in (60, 120):
                try:
                    await open_harm(pg, n)
                    await pg.evaluate(SELV, '')
                    await pg.wait_for_timeout(200)
                    await pg.evaluate(SELV, v)
                    await wait_found(pg)
                    await pg.wait_for_timeout(400)
                    r = await pg.evaluate("()=>[...document.querySelectorAll('#pRes .res')].map((x,i)=>[i,x.innerText.replace(/\\s+/g,' '),parseFloat(x.querySelector('.num').textContent)])")
                    for i, t, sc in r:
                        if '✓' in t:
                            cands.append([base, tf, n, i, t, sc])
                    print(base, tf, n, [x[1] for x in r[:3]], flush=True)
                except Exception as e:
                    print('try', base, tf, n, e)
    cands.sort(key=lambda x: -x[5])
    info['cands'] = cands[:20]
    print('cands', cands[:20])
    for k, (base, tf, n, i, t, sc) in enumerate(cands[:6]):
        try:
            await pg.evaluate(CLR)
            await pg.evaluate("k=>TSU.setSym(k)", base)
            await pg.wait_for_timeout(3000)
            await set_tf(pg, tf)
            tag = f'b{k + 1}'
            await rec.start('d_' + tag)
            await open_harm(pg, n)
            await pg.wait_for_timeout(400)
            await click_sel(pg, '#mPat .patDB')
            await pg.wait_for_timeout(700)
            await pg.evaluate("v=>{const it=document.querySelector('#mPat .patDL [data-v=\"'+v+'\"]');it&&it.scrollIntoView({block:'center'})}", v)
            await pg.wait_for_timeout(500)
            await click_sel(pg, f'#mPat .patDL [data-v="{v}"]')
            await wait_found(pg)
            await pg.wait_for_timeout(1200)
            await still(pg, f'd_{tag}_res')
            await click_sel(pg, f'#pRes .res >> nth={i}')
            await pg.wait_for_timeout(3500)
            await rec.stop()
            await still(pg, f'd_{tag}_mark')
            info[tag] = [base, tf, n, i, t, sc]
        except Exception as e:
            print('mark', k, e); await stop(rec)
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
