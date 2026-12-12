"""宣傳片素材：用真瀏覽器打開線上網站拍高解析截圖（GitHub Action 執行）。"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

URL = 'https://gosu1-66.github.io/trading-su/'
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
info = {}


async def shot(pg, name, **kw):
    try:
        await pg.screenshot(path=f'{OUT}/{name}.jpg', type='jpeg', quality=95, **kw)
        print('shot', name)
    except Exception as e:
        print('fail', name, e)


async def boxes(pg, name, sels):
    r = {}
    for s in sels:
        try:
            b = await pg.locator(s).first.bounding_box(timeout=2000)
            if b:
                r[s] = b
        except Exception:
            pass
    info[name] = r


async def desk(b):
    c = await b.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2, locale='zh-TW', color_scheme='dark')
    pg = await c.new_page()
    await pg.goto(URL + '?promo=1', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(15000)
    info['state'] = await pg.evaluate("()=>{try{return {k:TSU.R.k,n:(TSU.R.d||[]).length}}catch(e){return String(e)}}")
    await shot(pg, 'd_chart')
    await boxes(pg, 'd_chart', ['#bSym', 'canvas', '#favBar', '#dtb'])
    # 換成暗色主題、4 小時，拍一張
    for k, v in [('d_chart_eth', 'BINGX|P|ETH-USDT')]:
        try:
            await pg.evaluate(f"()=>TSU.setSym && TSU.setSym('{v}')")
            await pg.wait_for_timeout(6000)
            await shot(pg, k)
        except Exception as e:
            print('sym fail', e)
    # 搜尋視窗
    try:
        await pg.click('#bSym', timeout=4000)
        await pg.wait_for_timeout(1500)
        await pg.keyboard.type('BTC', delay=120)
        await pg.wait_for_timeout(2500)
        await shot(pg, 'd_search')
        await pg.keyboard.press('Escape')
    except Exception as e:
        print('search fail', e)
    # 首頁
    try:
        await pg.evaluate("()=>window.suHomeOpen&&suHomeOpen()")
        await pg.wait_for_timeout(9000)
        await shot(pg, 'd_home')
        await pg.mouse.wheel(0, 900)
        await pg.wait_for_timeout(2500)
        await shot(pg, 'd_home2')
        await pg.evaluate("()=>{try{closeHome()}catch(e){};document.querySelectorAll('#suHome').forEach(x=>x.classList.remove('on'))}")
    except Exception as e:
        print('home fail', e)
    # 大師持倉
    try:
        await pg.evaluate("async()=>{await SUGU.load();SUGU.open(0)}")
        await pg.wait_for_timeout(2500)
        await shot(pg, 'd_guru')
        await pg.evaluate("()=>document.querySelector('#hpGD').classList.remove('on')")
        await pg.evaluate("()=>{const t=document.querySelector('[data-v=\"guru\"],[data-t=\"guru\"]');t&&t.click()}")
        await pg.wait_for_timeout(2500)
        await shot(pg, 'd_guru_list')
    except Exception as e:
        print('guru fail', e)
    await c.close()


async def mob(b):
    c = await b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=3, is_mobile=True, has_touch=True, locale='zh-TW',
                            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
    pg = await c.new_page()
    await pg.goto(URL + '?promo=1', wait_until='networkidle', timeout=90000)
    await pg.wait_for_timeout(15000)
    await shot(pg, 'm_chart')
    try:
        await pg.evaluate("()=>window.hfOpen&&hfOpen()")
        await pg.wait_for_timeout(8000)
        await shot(pg, 'm_home')
        await pg.evaluate("()=>{const s=document.querySelector('#hp');if(s)s.scrollTop=700}")
        await pg.wait_for_timeout(2000)
        await shot(pg, 'm_home2')
        await pg.evaluate("()=>window.hfClose&&hfClose()")
    except Exception as e:
        print('mhome fail', e)
    try:
        await pg.evaluate("async()=>{await SUGU.load();SUGU.open(0)}")
        await pg.wait_for_timeout(2500)
        await shot(pg, 'm_guru')
    except Exception as e:
        print('mguru fail', e)
    await c.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        await desk(b)
        await mob(b)
        await b.close()
    json.dump(info, open(f'{OUT}/info.json', 'w'), ensure_ascii=False, indent=1)

asyncio.run(main())
