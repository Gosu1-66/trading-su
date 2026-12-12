"""宣傳片素材：新版搜尋視窗與名人持倉（GitHub Action 執行）。"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

URL = 'https://gosu1-66.github.io/trading-su/'
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        c = await b.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2, locale='zh-TW', color_scheme='dark')
        pg = await c.new_page()
        await pg.goto(URL + '?promo=3', wait_until='networkidle', timeout=90000)
        await pg.wait_for_timeout(12000)
        try:
            await pg.evaluate("()=>TSU.setSym('BITGET|P|BTCUSDT')")
            await pg.wait_for_timeout(5000)
            await pg.click('#bSym')
            await pg.wait_for_timeout(6000)
            bx = await pg.locator('#mSrch .box').first.bounding_box()
            if not bx:
                bx = await pg.locator('#mSrch > div').first.bounding_box()
            await pg.screenshot(path=f'{OUT}/d_search2.jpg', type='jpeg', quality=95, clip=bx)
            print('search ok', bx)
        except Exception as e:
            print('search fail', e)
        await c.close()
        c = await b.new_context(viewport={'width': 430, 'height': 932}, device_scale_factor=3, is_mobile=True, has_touch=True, locale='zh-TW',
                                user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
        pg = await c.new_page()
        await pg.goto(URL + '?promo=3', wait_until='networkidle', timeout=90000)
        await pg.wait_for_timeout(12000)
        try:
            await pg.evaluate("async()=>{await SUGU.load();SUGU.open(0)}")
            await pg.wait_for_timeout(4000)
            await pg.screenshot(path=f'{OUT}/m_guru2.jpg', type='jpeg', quality=95)
            print('guru ok')
        except Exception as e:
            print('guru fail', e)
        await b.close()

asyncio.run(main())
