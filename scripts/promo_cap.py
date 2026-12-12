"""宣傳片素材 v4：諧波型態、傳統型態找形態，與新版名人持倉、經濟日曆（GitHub Action 執行）。"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

URL = 'https://gosu1-66.github.io/trading-su/'
OUT = sys.argv[1]
os.makedirs(OUT + '/seq', exist_ok=True)
info = {}
n = [0]


async def snap(pg, tag, clip=None):
    n[0] += 1
    try:
        await pg.screenshot(path=f'{OUT}/seq/{n[0]:03d}_{tag}.jpg', type='jpeg', quality=92, clip=clip)
    except Exception as e:
        print('fail', tag, e)


async def boxclip(pg):
    b = await pg.locator('#mPat .box').bounding_box()
    return {'x': b['x'], 'y': b['y'], 'width': b['width'], 'height': min(1080 - b['y'], b['height'])}


async def group(pg, name, picks, tag):
    """切到某一類範本，逐一拍範本，再掃描、拍結果，點前幾名拍圖上標記。"""
    await pg.evaluate("()=>document.querySelector('#bPat').click()")
    await pg.wait_for_timeout(1000)
    await pg.evaluate("()=>{const c=document.querySelector('#pClr');c&&c.click()}")
    await pg.evaluate("n=>{const b=[...document.querySelectorAll('[data-pg]')].find(x=>x.dataset.pg.startsWith(n));b&&b.click()}", name)
    await pg.wait_for_timeout(700)
    clip = await boxclip(pg)
    opts = await pg.evaluate("()=>[...document.querySelectorAll('#patSel option')].map(o=>[o.value,o.textContent])")
    info[tag + '_opts'] = opts
    for want in picks:
        v = next((o[0] for o in opts if o[1] == want), None)
        if v is None:
            print('no opt', want)
            continue
        await pg.select_option('#patSel', v)
        await pg.wait_for_timeout(700)
        await snap(pg, f'{tag}_tpl_{picks.index(want)}', clip)
    tries = [o[1] for o in opts if o[0]] if tag == 'harm' else [picks[0]]
    for want in tries:
        v = next((o[0] for o in opts if o[1] == want), None)
        await pg.select_option('#patSel', v)
        await pg.wait_for_timeout(500)
        await pg.evaluate("()=>document.querySelector('#pGo').click()")
        for i in range(30):
            await pg.wait_for_timeout(700)
            await snap(pg, f'{tag}_scan', clip)
            t = await pg.locator('#pProg').inner_text()
            if t.startswith('找完了'):
                break
        ok = await pg.evaluate("()=>[...document.querySelectorAll('#pRes .res')].slice(0,4).some(x=>x.innerText.includes('比例符合'))")
        print('try', want, ok)
        info[tag + '_pick'] = want
        if ok or tag != 'harm':
            break
    info[tag + '_prog'] = await pg.locator('#pProg').inner_text()
    await pg.wait_for_timeout(500)
    await snap(pg, f'{tag}_res', await boxclip(pg))
    info[tag + '_res'] = await pg.evaluate("()=>[...document.querySelectorAll('#pRes .res')].slice(0,6).map(x=>x.innerText)")
    rs = info[tag + '_res']
    order = [i for i, x in enumerate(rs) if '比例符合' in x] + [i for i, x in enumerate(rs) if '比例符合' not in x]
    for idx in order[:4]:
        try:
            if idx != order[0]:
                await pg.evaluate("()=>document.querySelector('#bPat').click()")
                await pg.wait_for_timeout(1200)
            await pg.locator('#pRes .res').nth(idx).click()
            for i in range(10):
                await pg.wait_for_timeout(400)
                await snap(pg, f'{tag}_mark{idx}')
            await pg.wait_for_timeout(6000)
            await snap(pg, f'{tag}_markF{idx}')
        except Exception as e:
            print('mark', tag, idx, e)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        c = await b.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2, locale='zh-TW', color_scheme='dark')
        pg = await c.new_page()
        pg.on('console', lambda m: print('console', m.text[:150]) if m.type == 'error' else None)
        await pg.goto(URL + '?promo=4', wait_until='networkidle', timeout=90000)
        await pg.wait_for_timeout(12000)
        try:
            await pg.evaluate("()=>TSU.setSym('BITGET|P|BTCUSDT')")
            await pg.wait_for_timeout(6000)
        except Exception as e:
            print('sym', e)
        await snap(pg, 'chart0')
        for name, picks, tag in [
            ('諧波', ['Gartley 加特利（多）', '蝙蝠 Bat（多）', '蝴蝶 Butterfly（多）', '螃蟹 Crab（多）', 'Cypher 賽福（多）'], 'harm'),
            ('傳統', ['頭肩底', '雙底 W底', '杯柄', '對稱三角收斂', '上升楔形'], 'trad'),
        ]:
            try:
                await group(pg, name, picks, tag)
            except Exception as e:
                print('group fail', tag, e)
        # 名人持倉（電腦版，按市值排序）
        try:
            await pg.evaluate("()=>{document.querySelectorAll('.mdl.on,#mPat.on').forEach(x=>x.classList.remove('on'));setTab('guru')}")
            await pg.wait_for_timeout(6000)
            await pg.evaluate("()=>{const b=document.querySelector('[data-gsort=\"cap\"]');b&&b.click()}")
            await pg.wait_for_timeout(1500)
            bx = await pg.locator('#v-guru').bounding_box()
            await snap(pg, 'guru_desk', bx)
            await pg.evaluate("()=>SUGU.open(0)")
            await pg.wait_for_timeout(3000)
            await snap(pg, 'guru_open')
            await pg.evaluate("()=>{const m=document.querySelector('#hpGD');m&&m.classList.remove('on')}")
        except Exception as e:
            print('guru', e)
        try:
            await pg.evaluate("()=>setTab('cal')")
            await pg.wait_for_timeout(5000)
            bx = await pg.locator('#v-cal').bounding_box()
            await snap(pg, 'cal_desk', bx)
        except Exception as e:
            print('cal', e)
        await c.close()
        # 手機：名人持倉列表（市值排序）
        c = await b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=3, is_mobile=True, has_touch=True, locale='zh-TW',
                                user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
        pg = await c.new_page()
        await pg.goto(URL + '?promo=4', wait_until='networkidle', timeout=90000)
        await pg.wait_for_timeout(12000)
        await snap(pg, 'm_home')
        try:
            await pg.evaluate("async()=>{await SUGU.load();SUGU.all('cap')}")
            await pg.wait_for_timeout(3000)
            await snap(pg, 'm_guru_list')
            await pg.evaluate("()=>{document.querySelector('#hpGA').classList.remove('on');SUGU.open(0)}")
            await pg.wait_for_timeout(3000)
            await snap(pg, 'm_guru_open')
        except Exception as e:
            print('mguru', e)
        await b.close()
    json.dump(info, open(f'{OUT}/info.json', 'w'), ensure_ascii=False, indent=1)

asyncio.run(main())
