"""數網站能看的商品數（按交易所 / 市場分類）。"""
import asyncio, json
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1920, 'height': 1080})
        await pg.goto('https://gosu1-66.github.io/trading-su/?cnt=1', wait_until='networkidle', timeout=90000)
        for i in range(6):
            await pg.wait_for_timeout(10000)
            r = await pg.evaluate("""()=>{const T=TSU.T,ks=Object.keys(T),by={},mk={};for(const k of ks){const e=TSU.ex(k),m=TSU.mk(k);by[e]=(by[e]||0)+1;mk[m]=(mk[m]||0)+1}
              const uniq=new Set(ks.map(k=>{try{return TSU.nm(k)}catch(e){return k}}));return {total:ks.length,uniqNames:uniq.size,byEx:by,byMk:mk,sample:ks.filter((k,i)=>i%400===0)}}""")
            print(i, json.dumps(r, ensure_ascii=False))
        await b.close()
asyncio.run(main())
