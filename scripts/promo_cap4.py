"""宣傳短片補錄 v7（1 倍解析度、較順：K 線、暗色、ICT）：用 CDP screencast 錄網站真實畫面（每段一個資料夾，含時間戳）。GitHub Action 執行。"""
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


async def desktop(b):
    W, H, K = 1920, 1080, 1
    c = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=K, locale='zh-TW', color_scheme='dark')
    await c.add_init_script(CURSOR_JS)
    pg = await c.new_page()
    await pg.goto(URL + '?promo=8', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(9000)
    rec = Rec(pg, c, W, H)
    await rec.init()
    CUR[0], CUR[1] = W / 2, H / 2
    info['th0'] = await pg.evaluate("()=>TSU.S.th")
    await pg.evaluate("()=>{TSU.S.mag=2;TSU.setSym('BINGX|P|BTC-USDT')}")
    await pg.wait_for_timeout(6000)
    await still(pg, 'd_chart_light')
    # 1. K 線縮放、拖曳（慢慢做，剪的時候再加速）
    try:
        cb = await pg.evaluate("()=>{const q=document.querySelector('.pane .cv').getBoundingClientRect();return [q.x,q.y,q.width,q.height]}")
        cx, cy = cb[0] + cb[2] * .6, cb[1] + cb[3] * .45
        await go(pg, cx, cy, 10)
        await rec.start('d_chart')
        await pg.wait_for_timeout(400)
        for i in range(16):
            await pg.mouse.wheel(0, -60)
            await pg.wait_for_timeout(110)
        await pg.wait_for_timeout(400)
        await pg.mouse.down()
        await glide(pg, cx, cy, cx + 200, cy - 20, 80, 20)
        await pg.mouse.up()
        CUR[0], CUR[1] = cx + 200, cy - 20
        await pg.wait_for_timeout(600)
        await rec.stop()
    except Exception as e:
        print('chart', e); await stop(rec)
    # 2. 暗色：打開 SU 選單，游標移到開關，停一下再按
    try:
        await rec.start('d_theme')
        await pg.wait_for_timeout(400)
        await click_sel(pg, '#top .brand', 30)
        await pg.wait_for_timeout(900)
        bx = await pg.locator('[data-su="dark"]').first.bounding_box()
        info['toggle'] = bx
        await go(pg, bx['x'] + bx['width'] - 24, bx['y'] + bx['height'] / 2, 40)
        await pg.wait_for_timeout(1500)
        t0 = time.time()
        await pg.mouse.down(); await pg.wait_for_timeout(70); await pg.mouse.up()
        info['theme_click_wall'] = t0
        await pg.wait_for_timeout(2200)
        await rec.stop()
        info['th1'] = await pg.evaluate("()=>TSU.S.th")
        info['menu_box'] = await pg.evaluate("()=>{const m=[...document.querySelectorAll('#suMM,.suMenu,[data-su]')].map(e=>e.closest('div'));const e=document.querySelector('[data-su=\"dark\"]');let p=e;for(let i=0;i<6&&p;i++){const q=p.getBoundingClientRect();if(q.height>200)return [q.x,q.y,q.width,q.height];p=p.parentElement}return null}")
        await pg.keyboard.press('Escape')
        await pg.evaluate("()=>{const m=document.querySelector('#suMM');if(m)m.style.display='none'}")
        await pg.mouse.click(W / 2, H / 2)
        await pg.wait_for_timeout(800)
        await still(pg, 'd_chart_dark')
    except Exception as e:
        print('theme', e); await stop(rec)
    # 3. ICT 市場結構：先拉近最近 120 根，再開結構
    try:
        await pg.evaluate("()=>{const r=TSU.R[0];const n=r.data.length;r.chart.timeScale().setVisibleLogicalRange({from:n-120,to:n+3})}")
        await pg.wait_for_timeout(1200)
        await rec.start('d_ict')
        await click_sel(pg, '#bStr', 30)
        await pg.wait_for_timeout(700)
        await click_text(pg, 'button.tmI', '兩種一起顯示')
        await pg.wait_for_timeout(1200)
        await go(pg, 1200, 700, 40)
        for i in range(8):
            await pg.mouse.wheel(0, -40)
            await pg.wait_for_timeout(140)
        await pg.wait_for_timeout(1500)
        await rec.stop()
        await still(pg, 'd_ict')
    except Exception as e:
        print('ict', e); await stop(rec)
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
