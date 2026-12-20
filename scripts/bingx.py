"""BingX 行情快照：瀏覽器不能直接呼叫 BingX REST（CORS），由排程抓下來放到 bingx-data 分支。"""
import json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = sys.argv[1] if len(sys.argv) > 1 else 'bx'
# tail 模式：只抓每個週期最後 TAIL 根，寫成 <代號>_t.json（{週期: K 線}），檔案小、可以每分鐘推；
# 完整模式（預設）：抓完整歷史 <代號>_<週期>.json，同時也寫 tail 檔。
TAILMODE = len(sys.argv) > 2 and sys.argv[2] == 'tail'
TAIL = 90
API = 'https://open-api.bingx.com'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36'}
TFS = {'1m': 1000, '5m': 600, '15m': 600, '1h': 600, '4h': 500, '1d': 500}
MY_P = 'BTC ETH SOL DOGE BNB WIF AAVE AVAX SUI DOT WLD ARB APT SUSHI SEI PYTH ADA OP LUNA GMT GALA TAC ORDI LTC XRP LINK NEAR ZEC ONDO TON'.split()
MY_S = 'ONDO ZEC NEAR LINK SIGN XRP RATS BTC ETH SOL YGG'.split()
# 觀察清單裡的美股、指數、商品、外匯永續合約（完整代號）
MY_PX = 'NCCO1OILWTI2USD-USDT NCCOGOLD2USD-USDT NCCOXAG2USD-USDT NCFXAUD2JPY-USDT NCFXAUD2USD-USDT NCFXEUR2USD-USDT NCFXGBP2AUD-USDT NCFXGBP2CAD-USDT NCFXGBP2JPY-USDT NCFXGBP2NZD-USDT NCFXGBP2USD-USDT NCFXNZD2USD-USDT NCFXUSD2CAD-USDT NCFXUSD2CHF-USDT NCFXUSD2JPY-USDT NCSIDXY2USD-USDT NCSINASDAQ1002USD-USDT NCSIRUSSELL20002USD-USDT NCSISP5002USD-USDT NCSKAAPL2USD-USDT NCSKAMD2USD-USDT NCSKAMZN2USD-USDT NCSKAMZU2USD-USDT NCSKGOOGL2USD-USDT NCSKMSFT2USD-USDT NCSKMSFU2USD-USDT NCSKMSTR2USD-USDT NCSKMU2USD-USDT NCSKNVDA2USD-USDT NCSKNVDL2USD-USDT NCSKQQQ2USD-USDT NCSKRKLB2USD-USDT NCSKSPCH2USD-USDT NCSKSPCX2USD-USDT NCSKTSLA2USD-USDT NCSKTSLL2USD-USDT'.split()


def get(path, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers=UA), timeout=20) as r:
                j = json.loads(r.read().decode())
                if j.get('code') in (0, '0', None):
                    return j.get('data')
                if str(j.get('code')) == '100410':
                    time.sleep(1.5 + i * 2)
                    continue
                print('api', path, j.get('code'), j.get('msg'))
                return None
        except Exception as e:
            print('retry', path, e)
            time.sleep(1 + i)
    return None


def save(rel, obj):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        json.dump(obj, f, separators=(',', ':'))


def num(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    ts = int(time.time() * 1000)
    P = []
    for t in get('/openApi/swap/v2/quote/ticker') or []:
        s = t.get('symbol', '')
        if not s.endswith('-USDT'):
            continue
        P.append({'s': s, 'p': num(t.get('lastPrice')), 'o24': num(t.get('openPrice')), 'hi': num(t.get('highPrice')), 'lo': num(t.get('lowPrice')),
                  'v': num(t.get('quoteVolume')) or 0})
    S = []
    for t in get(f'/openApi/spot/v1/ticker/24hr?timestamp={ts}') or []:
        s = t.get('symbol', '')
        if not s.endswith('-USDT'):
            continue
        S.append({'s': s, 'p': num(t.get('lastPrice')), 'o24': num(t.get('openPrice')), 'hi': num(t.get('highPrice')), 'lo': num(t.get('lowPrice')),
                  'v': num(t.get('quoteVolume')) or 0})
    save('list.json', {'t': int(time.time()), 'P': P, 'S': S})
    print('tickers', len(P), len(S))
    ps = {x['s'] for x in P}
    ss = {x['s'] for x in S}
    # 外匯／部分指數合約週末會從行情列表消失，但 K 線還抓得到：自選的 NC 合約一律抓
    wantP = [b + '-USDT' for b in MY_P if b + '-USDT' in ps] + MY_PX + [x['s'] for x in sorted(P, key=lambda x: -x['v'])[:40]]
    wantS = [b + '-USDT' for b in MY_S if b + '-USDT' in ss] + [x['s'] for x in sorted(S, key=lambda x: -x['v'])[:12]]
    jobs = [('P', s, tf) for s in dict.fromkeys(wantP) for tf in TFS] + [('S', s, tf) for s in dict.fromkeys(wantS) for tf in TFS]

    def one(job):
        m, s, tf = job
        time.sleep(0.15)
        lim = TAIL if TAILMODE else TFS[tf]
        if m == 'P':
            d = get(f'/openApi/swap/v3/quote/klines?symbol={s}&interval={tf}&limit={lim}')
            bars = [[int(x['time']) // 1000, num(x['open']), num(x['high']), num(x['low']), num(x['close']), num(x['volume'])] for x in d or []]
        else:
            d = get(f'/openApi/spot/v2/market/kline?symbol={s}&interval={tf}&limit={lim}&timeZone=0&timestamp={int(time.time()*1000)}')
            bars = [[int(x[0]) // 1000, num(x[1]), num(x[2]), num(x[3]), num(x[4]), num(x[5])] for x in d or []]
        bars.sort(key=lambda b: b[0])
        if bars and not TAILMODE:
            save(f'{m}/{s}_{tf}.json', bars)
        return bars

    with ThreadPoolExecutor(3) as ex:
        n = list(ex.map(one, jobs))
    tails = {}
    for (m, s, tf), bars in zip(jobs, n):
        if bars:
            tails.setdefault((m, s), {})[tf] = bars[-TAIL:]
    for (m, s), d in tails.items():
        d['t'] = int(time.time())
        save(f'{m}/{s}_t.json', d)
    print('kline', 'tail' if TAILMODE else 'full', sum(1 for x in n if x), '/', len(jobs))


main()
