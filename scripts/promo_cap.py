"""宣傳片素材：手畫找形態（SMC）實際操作過程，逐格截圖（GitHub Action 執行）。"""
import asyncio, json, os, sys, math
from playwright.async_api import async_playwright

URL = 'https://gosu1-66.github.io/trading-su/'
OUT = sys.argv[1]
os.makedirs(OUT + '/seq', exist_ok=True)
info = {}
n = [0]


async def snap(pg, tag, clip=None):
    n[0] += 1
    p = f'{OUT}/seq/{n[0]:03d}_{tag}.jpg'
    try:
        await pg.screenshot(path=p, type='jpeg', quality=92, clip=clip)
    except Exception as e:
        print('fail', tag, e)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        c = await b.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2, locale='zh-TW', color_scheme='dark')
        pg = await c.new_page()
        pg.on('console', lambda m: print('console', m.text[:150]) if m.type == 'error' else None)
        await pg.goto(URL + '?promo=2', wait_until='networkidle', timeout=90000)
        await pg.wait_for_timeout(12000)
        # 用 Bitget 的 BTC 永續（掃描用成交量前 100 名）
        try:
            await pg.evaluate("()=>TSU.setSym('BITGET|P|BTCUSDT')")
            await pg.wait_for_timeout(6000)
        except Exception as e:
            print('sym', e)
        await snap(pg, 'chart0')
        await pg.evaluate("()=>document.querySelector('#bPat').click()")
        await pg.wait_for_timeout(1200)
        box = await pg.locator('#mPat .box').bounding_box()
        pad = await pg.locator('#padc').bounding_box()
        info['box'] = box; info['pad'] = pad
        clip = {'x': box['x'], 'y': box['y'], 'width': box['width'], 'height': box['height']}
        await snap(pg, 'open', clip)
        # A：手畫一段 W 底，逐格拍
        x0, y0, w, h = pad['x'] + 20, pad['y'] + 15, pad['width'] - 40, pad['height'] - 30
        ys = [.15, .75, .45, .78, .1]
        def f(t):
            x = t * (len(ys) - 1); j = min(len(ys) - 2, int(x)); q = x - j
            q = (1 - math.cos(q * math.pi)) / 2
            return ys[j] + (ys[j + 1] - ys[j]) * q
        steps = 36
        await pg.mouse.move(x0, y0 + f(0) * h)
        await pg.mouse.down()
        for i in range(1, steps + 1):
            t = i / steps
            await pg.mouse.move(x0 + t * w, y0 + f(t) * h, steps=3)
            if i % 2 == 0:
                await snap(pg, 'draw', clip)
        await pg.mouse.up()
        await snap(pg, 'drawn', clip)
        await pg.evaluate("()=>document.querySelector('#pGo').click()")
        for i in range(14):
            await pg.wait_for_timeout(700)
            await snap(pg, 'scanA', clip)
            t = await pg.locator('#pProg').inner_text()
            if t.startswith('找完了'):
                break
        info['progA'] = await pg.locator('#pProg').inner_text()
        await pg.wait_for_timeout(500)
        box2 = await pg.locator('#mPat .box').bounding_box()
        await snap(pg, 'resA', {'x': box2['x'], 'y': box2['y'], 'width': box2['width'], 'height': min(1080 - box2['y'], box2['height'])})
        # B：SMC / ICT 範本：結構轉變 CHoCH（多）
        await pg.evaluate("()=>document.querySelector('#pClr').click()")
        await pg.evaluate("()=>{const b=[...document.querySelectorAll('[data-pg]')].find(x=>x.dataset.pg.startsWith('SMC'));b&&b.click()}")
        await pg.wait_for_timeout(600)
        box = await pg.locator('#mPat .box').bounding_box()
        clip = {'x': box['x'], 'y': box['y'], 'width': box['width'], 'height': min(1080 - box['y'], box['height'])}
        await snap(pg, 'smcTab', clip)
        opts = await pg.evaluate("()=>[...document.querySelectorAll('#patSel option')].map(o=>[o.value,o.textContent])")
        info['opts'] = opts
        for want in ['結構轉變 CHoCH（多）', '流動性掃蕩 海龜湯（多）', '訂單塊回測 OB（多）', 'FVG 回補（多）']:
            v = next((o[0] for o in opts if o[1] == want), None)
            if v is None:
                continue
            await pg.select_option('#patSel', v)
            await pg.wait_for_timeout(700)
            await snap(pg, 'smc_' + want[:4], clip)
        v = next((o[0] for o in opts if o[1] == '結構轉變 CHoCH（多）'), None)
        if v is not None:
            await pg.select_option('#patSel', v)
            await pg.wait_for_timeout(500)
        await pg.evaluate("()=>document.querySelector('#pGo').click()")
        for i in range(16):
            await pg.wait_for_timeout(700)
            await snap(pg, 'scanB', clip)
            t = await pg.locator('#pProg').inner_text()
            if t.startswith('找完了'):
                break
        info['progB'] = await pg.locator('#pProg').inner_text()
        await pg.wait_for_timeout(500)
        box2 = await pg.locator('#mPat .box').bounding_box()
        await snap(pg, 'resB', {'x': box2['x'], 'y': box2['y'], 'width': box2['width'], 'height': min(1080 - box2['y'], box2['height'])})
        info['resB'] = await pg.evaluate("()=>[...document.querySelectorAll('#pRes .res')].slice(0,6).map(x=>x.innerText)")
        # 點結果 → 圖上標出形態（試前三名）
        for idx in range(3):
            try:
                if idx:
                    await pg.evaluate("()=>document.querySelector('#bPat').click()")
                    await pg.wait_for_timeout(800)
                await pg.locator('#pRes .res').nth(idx).click()
                for i in range(16):
                    await pg.wait_for_timeout(250)
                    await snap(pg, f'mark{idx}')
                await pg.wait_for_timeout(3000)
            except Exception as e:
                print('mark', e)
        await snap(pg, 'final')
        await b.close()
    json.dump(info, open(f'{OUT}/info.json', 'w'), ensure_ascii=False, indent=1)

asyncio.run(main())
