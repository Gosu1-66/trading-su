"""宣傳短片補錄 v13：平順縮放 + 傳統型態、SMC 成功案例：用 CDP screencast 錄網站真實畫面（每段一個資料夾，含時間戳）。GitHub Action 執行。"""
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

const PT=cfg.pt;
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
     const v=SH[n].v,pv=patPivots(w,v),bull=v[v.length-1]>v[v.length-2];
     const mid=pv.slice(1,-1),hi=Math.max(...w.map(b=>b.high)),lo=Math.min(...w.map(b=>b.low)),rg=(hi-lo)||1e-12,last=w[w.length-1].close;
     const ref=bull?Math.max(...mid.filter(o=>o.pk).map(o=>o.p)):Math.min(...mid.filter(o=>!o.pk).map(o=>o.p));
     if(!isFinite(ref))continue;const brk=(bull?last-ref:ref-last)/rg;if(brk<cfg.brk)continue;
     out.push({base,tf,L,k,n,s:+s.toFixed(3),brk:+brk.toFixed(2)})}}}};
  await Promise.all(Array.from({length:6},run));
 }}
return out}
'''


TRAD = ['頭肩頂', '頭肩底', '雙頂 M頭', '雙底 W底', '三重頂', '三重底', '上升三角', '下降三角', '杯柄']
SMC = ['ICT 2022 模型（多）', 'ICT 2022 模型（空）', '獨角獸模型（多）', '獨角獸模型（空）', '流動性掃蕩 海龜湯（多）', '流動性掃蕩 海龜湯（空）', 'Breaker 破壞塊（多）', 'Breaker 破壞塊（空）']
PATS_JS = r"""PATS={'傳統型態':[
 ['頭肩頂',[.2,.6,.42,.88,.42,.6,.15],'左肩、頭、右肩，跌破頸線看跌'],['頭肩底',[.8,.4,.58,.12,.58,.4,.85],'倒過來的頭肩，突破頸線看漲'],
 ['雙頂 M頭',[.2,.85,.5,.85,.15],'兩次碰到同一高點失敗，看跌'],['雙底 W底',[.8,.15,.5,.15,.85],'兩次守住同一低點，看漲'],
 ['三重頂',[.2,.82,.5,.82,.5,.82,.15],'三次碰高失敗'],['三重底',[.8,.18,.5,.18,.5,.18,.85],'三次守住低點'],
 ['對稱三角收斂',[.1,.9,.25,.75,.38,.62,.48,.55],'高點越來越低、低點越來越高，等突破'],['上升三角',[.1,.8,.35,.8,.55,.8,.7,.95],'壓力水平、低點墊高，常向上突破'],
 ['下降三角',[.9,.2,.65,.2,.45,.2,.3,.05],'支撐水平、高點下壓，常向下跌破'],['上升楔形',[.1,.45,.3,.6,.48,.7,.62,.74,.4],'兩條上升線收斂，看跌'],
 ['下降楔形',[.9,.55,.7,.4,.52,.3,.38,.26,.6],'兩條下降線收斂，看漲'],['多頭旗形',[.05,.75,.65,.7,.6,.65,.55,.95],'急漲旗桿後小幅回檔，續漲'],
 ['空頭旗形',[.95,.25,.35,.3,.4,.35,.45,.05],'急跌旗桿後小幅反彈，續跌'],['杯柄',[.85,.55,.32,.25,.32,.55,.85,.72,.76,.95],'圓弧杯底加小柄，看漲'],
 ['圓弧底',[.9,.6,.38,.24,.2,.24,.38,.6,.9],'慢慢打底翻多'],['V 型反轉',[.9,.55,.1,.55,.92],'急跌後急漲'],['矩形整理',[.3,.7,.3,.7,.3,.7,.3],'在區間上下來回'],['擴張三角 喇叭',[.5,.6,.4,.7,.3,.8,.2],'高點越來越高、低點越來越低，波動放大'],['鑽石頂',[.3,.55,.42,.75,.35,.65,.45,.55,.15],'先擴張後收斂的頂部，看跌'],['鑽石底',[.7,.45,.58,.25,.65,.35,.55,.45,.85],'先擴張後收斂的底部，看漲'],['上升通道',[.1,.4,.25,.55,.4,.7,.55,.85],'高低點同步墊高'],['下降通道',[.9,.6,.75,.45,.6,.3,.45,.15],'高低點同步下降'],['島狀反轉 頂',[.2,.5,.8,.85,.82,.5,.2],'跳空上漲後跳空下跌'],['島狀反轉 底',[.8,.5,.2,.15,.18,.5,.8],'跳空下跌後跳空上漲'],['頭肩頂失敗',[.2,.6,.42,.88,.42,.6,.38,.95],'右肩跌破頸線失敗後反向大漲']],
'諧波型態':[['Gartley 加特利（多）',[0.1, 0.9, 0.41, 0.7, 0.27, 0.5],'看漲B 回撤 XA 0.618，D 在 XA 0.786'],['Gartley 加特利（空）',[0.9, 0.1, 0.59, 0.3, 0.73, 0.5],'看跌B 回撤 XA 0.618，D 在 XA 0.786'],['蝙蝠 Bat（多）',[0.1, 0.9, 0.54, 0.76, 0.19, 0.42],'看漲B 回撤 0.382~0.5，D 在 XA 0.886'],['蝙蝠 Bat（空）',[0.9, 0.1, 0.46, 0.24, 0.81, 0.58],'看跌B 回撤 0.382~0.5，D 在 XA 0.886'],['蝴蝶 Butterfly（多）',[0.1, 0.9, 0.27, 0.65, -0.12, 0.15],'看漲B 回撤 0.786，D 延伸到 XA 1.27'],['蝴蝶 Butterfly（空）',[0.9, 0.1, 0.73, 0.35, 1.12, 0.85],'看跌B 回撤 0.786，D 延伸到 XA 1.27'],['螃蟹 Crab（多）',[0.1, 0.9, 0.5, 0.74, -0.39, -0.1],'看漲B 回撤 0.382~0.618，D 延伸到 XA 1.618'],['螃蟹 Crab（空）',[0.9, 0.1, 0.5, 0.26, 1.39, 1.1],'看跌B 回撤 0.382~0.618，D 延伸到 XA 1.618'],['深海螃蟹 Deep Crab（多）',[0.1, 0.9, 0.19, 0.62, -0.39, -0.1],'看漲B 回撤 0.886，D 延伸到 XA 1.618'],['深海螃蟹 Deep Crab（空）',[0.9, 0.1, 0.81, 0.38, 1.39, 1.1],'看跌B 回撤 0.886，D 延伸到 XA 1.618'],['鯊魚 Shark（多）',[0.55, 0.95, 0.35, 1.05, -0.05, 0.25],'看漲0XABC 五點，C 延伸 1.13~1.618，D 回到 0X 0.886~1.13'],['鯊魚 Shark（空）',[0.45, 0.05, 0.65, -0.05, 1.05, 0.75],'看跌0XABC 五點，C 延伸 1.13~1.618，D 回到 0X 0.886~1.13'],['Cypher 賽福（多）',[0.1, 0.7, 0.4, 0.88, 0.27, 0.5],'看漲C 延伸 XA 1.27~1.414，D 回撤 XC 0.786'],['Cypher 賽福（空）',[0.9, 0.3, 0.6, 0.12, 0.73, 0.5],'看跌C 延伸 XA 1.27~1.414，D 回撤 XC 0.786'],['三驅 Three Drives（多）',[0.95, 0.6, 0.75, 0.4, 0.55, 0.2, 0.55],'看漲三段等距下跌，每段 1.27~1.618 延伸'],['三驅 Three Drives（空）',[0.05, 0.4, 0.25, 0.6, 0.45, 0.8, 0.45],'看跌三段等距下跌，每段 1.27~1.618 延伸'],['ABCD（多）',[0.9, 0.4, 0.7, 0.1, 0.45],'看漲AB 等於 CD 的對稱走勢'],['ABCD（空）',[0.1, 0.6, 0.3, 0.9, 0.55],'看跌AB 等於 CD 的對稱走勢']],
'SMC / ICT':[
 ['ICT 2022 模型（多）',[.6,.7,.45,.55,.18,.62,.46,.92],'掃前低流動性 → 結構轉變 MSS → 回到 FVG → 上漲'],['ICT 2022 模型（空）',[.4,.3,.55,.45,.82,.38,.54,.08],'掃前高流動性 → MSS 向下 → 回到 FVG → 下跌'],
 ['獨角獸模型（多）',[.5,.3,.62,.14,.72,.46,.96],'掃低 → 突破形成 Breaker → 回測 Breaker 與 FVG 重疊區 → 上漲'],['獨角獸模型（空）',[.5,.7,.38,.86,.28,.54,.04],'掃高 → 跌破形成 Breaker → 回測重疊區 → 下跌'],
 ['AMD 三段式（多）',[.5,.55,.47,.53,.49,.22,.6,.95],'盤整吸籌 → 假跌破操縱 → 拉升派發'],['AMD 三段式（空）',[.5,.45,.53,.47,.51,.78,.4,.05],'盤整 → 假突破操縱 → 下殺'],
 ['結構轉變 CHoCH（多）',[.9,.6,.75,.4,.55,.24,.72,.6,.88],'下跌結構中第一次突破前高'],['結構轉變 CHoCH（空）',[.1,.4,.25,.6,.45,.76,.28,.4,.12],'上漲結構中第一次跌破前低'],
 ['流動性掃蕩 海龜湯（多）',[.6,.38,.55,.4,.52,.22,.8],'跌破等低點掃停損後快速收回'],['流動性掃蕩 海龜湯（空）',[.4,.62,.45,.6,.48,.78,.2],'突破等高點掃停損後快速跌回'],
 ['訂單塊回測 OB（多）',[.3,.24,.82,.7,.38,.95],'強勢上漲前最後一根跌K，回測後續漲'],['訂單塊回測 OB（空）',[.7,.76,.18,.3,.62,.05],'強勢下跌前最後一根漲K，回測後續跌'],
 ['FVG 回補（多）',[.2,.3,.75,.8,.55,.9],'急漲留下缺口，回補缺口後續漲'],['FVG 回補（空）',[.8,.7,.25,.2,.45,.1],'急跌留下缺口，回補後續跌'],['BOS 結構延續（多）',[.1,.45,.3,.6,.45,.78,.62,.95],'突破前高 BOS 後回踩再續漲'],['BOS 結構延續（空）',[.9,.55,.7,.4,.55,.22,.38,.05],'跌破前低 BOS 後反彈再續跌'],['Breaker 破壞塊（多）',[.6,.8,.3,.7,.2,.85,.6,.95],'掃高後掃低，突破後回測破壞塊上漲'],['Breaker 破壞塊（空）',[.4,.2,.7,.3,.8,.15,.4,.05],'掃低後掃高，跌破後回測破壞塊下跌'],['OTE 最佳回撤（多）',[.15,.85,.55,.4,.95],'衝高後回撤到 0.62~0.79 再上漲'],['OTE 最佳回撤（空）',[.85,.15,.45,.6,.05],'急跌後反彈到 0.62~0.79 再下跌'],['Judas Swing 假動作（多）',[.55,.5,.56,.35,.7,.9],'開盤先假跌掃流動性，再真正上漲'],['Judas Swing 假動作（空）',[.45,.5,.44,.65,.3,.1],'開盤先假漲掃流動性，再真正下跌'],['Silver Bullet 銀彈（多）',[.5,.35,.42,.25,.6,.5,.85],'時段內掃低、形成 FVG、回補後上漲'],['Silver Bullet 銀彈（空）',[.5,.65,.58,.75,.4,.5,.15],'時段內掃高、形成 FVG、回補後下跌'],['供需區 Mitigation（多）',[.3,.15,.7,.5,.25,.9],'回到前一個需求區被消化後上漲'],['供需區 Mitigation（空）',[.7,.85,.3,.5,.75,.1],'回到前一個供給區被消化後下跌']]};"""

ZOOM_JS = r"""
async ()=>{const r=TSU.R[0],ts=r.chart.timeScale(),g=ts.getVisibleLogicalRange(),n=r.data.length;
const a0=g.from,b0=g.to,b1=n+3,a1=b1-(b0-a0)*0.42;const ez=t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;
const anim=(f,dur)=>new Promise(res=>{const t0=performance.now();const st=()=>{const t=Math.min(1,(performance.now()-t0)/dur);f(ez(t));if(t<1)requestAnimationFrame(st);else res()};requestAnimationFrame(st)});
await new Promise(r=>setTimeout(r,500));
await anim(t=>ts.setVisibleLogicalRange({from:a0+(a1-a0)*t,to:b0+(b1-b0)*t}),2600);
await new Promise(r=>setTimeout(r,250));
const sh=(b1-a1)*0.18;
await anim(t=>ts.setVisibleLogicalRange({from:a1-sh*t,to:b1-sh*t}),1500);
await new Promise(r=>setTimeout(r,500));return [a0,b0,a1,b1,n]}
"""


async def open_grp(pg, grp, n):
    await pg.evaluate("()=>document.querySelector('#bPat').click()")
    await pg.wait_for_timeout(800)
    await pat_tab(pg, grp)
    await pg.evaluate("v=>{const e=document.querySelector('#pL');e.value=v;e.dispatchEvent(new Event('change',{bubbles:true}))}", str(n))
    await pg.wait_for_timeout(300)


async def desktop(b):
    W, H, K = 1920, 1080, 1
    c = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=K, locale='zh-TW', color_scheme='dark')
    await c.add_init_script(CURSOR_JS)
    pg = await c.new_page()
    await pg.goto(URL + '?promo=13', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(9000)
    rec = Rec(pg, c, W, H)
    await rec.init()
    CUR[0], CUR[1] = W / 2, H / 2
    await pg.evaluate("()=>{TSU.S.mag=2;TSU.setSym('BINGX|P|BTC-USDT')}")
    await pg.wait_for_timeout(6000)
    await pg.mouse.move(1900, 1070)
    await pg.wait_for_timeout(500)
    # 1. 平順縮放（淺色）
    try:
        await still(pg, 'd_zoom0')
        await rec.start('d_zoom')
        info['zoom'] = await pg.evaluate(ZOOM_JS)
        await rec.stop()
        await still(pg, 'd_zoom1')
    except Exception as e:
        print('zoom', e); await stop(rec)
    try:
        await click_sel(pg, '#top .brand')
        await pg.wait_for_timeout(600)
        await click_sel(pg, '[data-su="dark"]')
        await pg.wait_for_timeout(1500)
        await pg.evaluate("()=>{const m=document.querySelector('#suMM');if(m)m.style.display='none'}")
    except Exception as e:
        print('dark', e)
    pt = await pg.evaluate("([src,names])=>{const P=(new Function(src+';return PATS'))();const o={};for(const g in P)for(const [n,v] of P[g])if(names.includes(n))o[n]=v;return o}", [PATS_JS, TRAD + SMC])
    print('templates', len(pt))
    found = []
    for base in ['BINGX|P|BTC-USDT', 'BITGET|P|BTCUSDT', 'OKX|P|BTC-USDT-SWAP', 'BINANCE|S|BTCUSDT']:
        try:
            await pg.evaluate("k=>TSU.setSym(k)", base)
            await pg.wait_for_timeout(2500)
            r = await pg.evaluate(JS_SCAN, {'bases': [base], 'tfs': ['1h', '2h', '4h', '12h', '1d'], 'budget': 300000, 'pt': pt, 'smin': .6, 'brk': .08})
            print(base, len(r), flush=True)
            found += r
        except Exception as e:
            print('scan', base, e)
    info['found'] = sorted(found, key=lambda x: -x['s'])[:80]
    picks = []
    for grp, names in (('傳統', TRAD), ('SMC', SMC)):
        g = [x for x in found if x['n'] in names and x['s'] >= .78]
        g.sort(key=lambda x: -(x['s'] + .2 * min(x['brk'], .5)))
        seen = set(); top = []
        for x in g:
            if (x['k'], x['n']) in seen: continue
            seen.add((x['k'], x['n'])); top.append(x)
        print(grp, json.dumps(top[:8], ensure_ascii=False))
        for x in top[:4]:
            x['grp'] = grp; picks.append(x)
    for kk, x in enumerate(picks):
        tag = ('t' if x['grp'] == '傳統' else 's') + str(kk + 1)
        try:
            await pg.evaluate(CLR)
            await pg.evaluate("k=>TSU.setSym(k)", x['base'])
            await pg.wait_for_timeout(3000)
            await set_tf(pg, x['tf'])
            await rec.start('d_' + tag)
            await open_grp(pg, x['grp'], x['L'])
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
            await pg.mouse.move(1900, 1070)
            await pg.wait_for_timeout(500)
            await rec.stop()
            await still(pg, f'd_{tag}_mark')
            info[tag] = x
        except Exception as e:
            print('mark', tag, e); await stop(rec)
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
