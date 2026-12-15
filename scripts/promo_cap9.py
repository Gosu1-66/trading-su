"""宣傳短片補錄 v12：找比例全對、D 點後真的反轉的蝴蝶／蝙蝠：用 CDP screencast 錄網站真實畫面（每段一個資料夾，含時間戳）。GitHub Action 執行。"""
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



JS_SCAN = r'''
async (cfg)=>{
function patPivots(d,v){const L=d.length,n=v.length,rr=Math.max(1,Math.floor((L-1)/(n-1)/2)),out=[];for(let j=0;j<n;j++){const c=Math.round(j/(n-1)*(L-1)),pk=(j===0?v[j]>=v[j+1]:j===n-1?v[j]>=v[j-1]:v[j]>=v[j-1]&&v[j]>=v[j+1]);let bi=c,bv=pk?-Infinity:Infinity;for(let q=Math.max(0,c-rr);q<=Math.min(L-1,c+rr);q++){const val=pk?d[q].high:d[q].low;if(pk?val>bv:val<bv){bv=val;bi=q}}out.push({t:d[bi].time,p:bv,pk})}return out}
const HRULE={'Gartley':{B:[.55,.68],C:[.382,.886],D:[.72,.85]},'蝙蝠':{B:[.382,.5],C:[.382,.886],D:[.84,.93]},'蝴蝶':{B:[.72,.85],C:[.382,.886],D:[1.2,1.65]},'深海螃蟹':{B:[.84,.93],C:[.382,.886],D:[1.5,1.7]},'螃蟹':{B:[.382,.618],C:[.382,.886],D:[1.5,1.7]},'Cypher':{B:[.382,.618],X:[1.272,1.414],DC:[.72,.85]},'ABCD':{C:[.382,.886],CD:[1.13,1.618]}};
function harmCheck(name,pr){const dd=(a,b)=>Math.abs(pr[b]-pr[a])||1e-12,key=Object.keys(HRULE).find(k=>name.includes(k)),R0=key?HRULE[key]:null,items=[];const chk=(tag,val,ln,rg)=>{const ok=rg?val>=rg[0]&&val<=rg[1]:null;items.push({tag,val,ln,ok,rg:rg?`${rg[0]}~${rg[1]}`:''});return ok};
 if(/三驅|Shark/.test(name)||pr.length<5){return{ok:null,items}}
 if(key==='ABCD'){chk('C',dd(1,2)/dd(0,1),[0,2],R0.C);chk('D',dd(2,3)/dd(1,2),[1,3],R0.CD)}
 else if(key==='Cypher'){chk('B',dd(1,2)/dd(0,1),[0,2],R0.B);chk('C',Math.abs(pr[3]-pr[0])/dd(0,1),[1,3],R0.X);chk('D',dd(3,4)/Math.abs(pr[3]-pr[0]||1e-12),[0,4],R0.DC)}
 else if(R0){chk('B',dd(1,2)/dd(0,1),[0,2],R0.B);chk('C',dd(2,3)/dd(1,2),[1,3],R0.C);chk('',dd(3,4)/dd(2,3),[2,4],null);chk('D',Math.abs(pr[4]-pr[1])/dd(0,1),[0,4],R0.D)}
 const rs=items.filter(i=>i.ok!=null);return{ok:rs.length?rs.every(i=>i.ok):null,items}}

const PT={'蝴蝶 Butterfly（空）':[0.9,0.1,0.73,0.35,1.12,0.85],'蝴蝶 Butterfly（多）':[0.1,0.9,0.27,0.65,-0.12,0.15],'蝙蝠 Bat（空）':[0.9,0.1,0.46,0.24,0.81,0.58],'蝙蝠 Bat（多）':[0.1,0.9,0.54,0.76,0.19,0.42]};
const M=40,resample=(a,m)=>{const o=[];for(let i=0;i<m;i++){const x=i*(a.length-1)/(m-1),j=Math.floor(x),f=x-j;o.push(a[j]+(a[Math.min(j+1,a.length-1)]-a[j])*f)}return o};
const zn=a=>{const mu=a.reduce((s,x)=>s+x,0)/a.length,sd=Math.sqrt(a.reduce((s,x)=>s+(x-mu)**2,0)/a.length)||1;return a.map(x=>(x-mu)/sd)};
const SH={};for(const n in PT){const v0=PT[n],mn=Math.min(...v0),mx=Math.max(...v0),v=v0.map(x=>(x-mn)/(mx-mn));SH[n]={v,sh:zn(resample(v,M))}}
const T=TSU.T,out=[];const t0=performance.now();
for(const base of cfg.bases){const e=TSU.ex(base),m=TSU.mk(base);
 const U=Object.keys(T).filter(k=>TSU.ex(k)===e&&TSU.mk(k)===m).sort((a,b)=>T[b].v-T[a].v).slice(0,100);
 for(const tf of cfg.tfs){ if(performance.now()-t0>cfg.budget)break;
  const q=U.slice();const run=async()=>{while(q.length){const k=q.shift();let d;try{d=await TSU.kl(k,tf,120)}catch(x){continue}
   if(!d||d.length<100)continue;
   for(const L of [30,60,120]){const w=d.slice(-L);if(w.length<L*.8)continue;const c=w.map(b=>b.close),z=zn(resample(c,M));
    for(const n in SH){const s=z.reduce((a,x,i)=>a+x*SH[n].sh[i],0)/M;if(s<.6)continue;
     const pv=patPivots(w,SH[n].v);const hc=harmCheck(n,pv.map(o=>o.p));if(hc.ok!==true)continue;
     const Di=w.findIndex(b=>b.time===pv[4].t);const after=w.slice(Di+1);if(after.length<4)continue;
     const bear=n.includes('空'),D=pv[4].p,C=pv[3].p,leg=Math.abs(D-C)||1e-12;
     const ext=bear?Math.min(...after.map(b=>b.low)):Math.max(...after.map(b=>b.high));
     const bad=bear?Math.max(...after.map(b=>b.high)):Math.min(...after.map(b=>b.low));
     const last=after[after.length-1].close;
     const mv=bear?(D-ext)/leg:(ext-D)/leg, lastmv=bear?(D-last)/leg:(last-D)/leg, viol=bear?(bad-D)/leg:(D-bad)/leg;
     out.push({base,tf,L,k,n,s:+s.toFixed(3),mv:+mv.toFixed(2),lastmv:+lastmv.toFixed(2),viol:+viol.toFixed(2),na:after.length,items:hc.items.map(i=>i.tag+':'+i.val.toFixed(3))})}}}};
  await Promise.all(Array.from({length:6},run));
 }}
return out}
'''


async def desktop(b):
    W, H, K = 1920, 1080, 1
    c = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=K, locale='zh-TW', color_scheme='dark')
    await c.add_init_script(CURSOR_JS)
    pg = await c.new_page()
    await pg.goto(URL + '?promo=12', wait_until='networkidle', timeout=90000)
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
    found = []
    for base in ['BINGX|P|BTC-USDT', 'BITGET|P|BTCUSDT', 'OKX|P|BTC-USDT-SWAP', 'BINANCE|S|BTCUSDT', 'GATE|S|BTC_USDT']:
        try:
            await pg.evaluate("k=>TSU.setSym(k)", base)
            await pg.wait_for_timeout(2500)
            r = await pg.evaluate(JS_SCAN, {'bases': [base], 'tfs': ['1h', '2h', '4h', '12h', '1d'], 'budget': 420000})
            print(base, len(r), flush=True)
            found += r
        except Exception as e:
            print('scan', base, e)
    good = [x for x in found if x['mv'] >= .6 and x['lastmv'] >= .3 and x['viol'] <= .05]
    good.sort(key=lambda x: -(x['s'] + .15 * min(x['mv'], 2) + (.1 if '蝴蝶' in x['n'] and '空' in x['n'] else 0)))
    info['found'] = sorted(found, key=lambda x: -x['s'])[:60]
    info['good'] = good[:30]
    print('good', json.dumps(good[:15], ensure_ascii=False))
    for kk, x in enumerate(good[:6]):
        tag = f'g{kk + 1}'
        try:
            await pg.evaluate(CLR)
            await pg.evaluate("k=>TSU.setSym(k)", x['base'])
            await pg.wait_for_timeout(3000)
            await set_tf(pg, x['tf'])
            await rec.start('d_' + tag)
            await open_harm(pg, x['L'])
            opts = await pg.evaluate("()=>[...document.querySelectorAll('#patSel option')].map(o=>[o.value,o.textContent])")
            v = next(o[0] for o in opts if o[1] == x['n'])
            await pg.wait_for_timeout(400)
            await click_sel(pg, '#mPat .patDB')
            await pg.wait_for_timeout(700)
            await pg.evaluate("v=>{const it=document.querySelector('#mPat .patDL [data-v=\"'+v+'\"]');it&&it.scrollIntoView({block:'center'})}", v)
            await pg.wait_for_timeout(500)
            await click_sel(pg, f'#mPat .patDL [data-v="{v}"]')
            await wait_found(pg)
            await pg.wait_for_timeout(1200)
            await still(pg, f'd_{tag}_res')
            nmx = await pg.evaluate("k=>TSU.nm(k)", x['k'])
            idx = await pg.evaluate("n=>[...document.querySelectorAll('#pRes .res b')].filter(e=>!e.classList.contains('num')).findIndex(e=>e.textContent.trim()===n)", nmx)
            x['idx'] = idx; x['nm'] = nmx
            if idx < 0:
                print('not in list', x); await rec.stop(); continue
            await click_sel(pg, f'#pRes .res >> nth={idx}')
            await pg.wait_for_timeout(3500)
            await rec.stop()
            await still(pg, f'd_{tag}_mark')
            info[tag] = x
        except Exception as e:
            print('mark', kk, e); await stop(rec)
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
