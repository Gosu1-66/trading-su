"""BingX 行情快照：瀏覽器不能直接呼叫 BingX REST（CORS），由排程抓下來放到 bingx-data 分支。"""
import base64, json, os, re, struct, sys, time, urllib.request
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

# 介紹首頁的 16 張圖和觀察清單
INTRO_16 = [x.split('/') for x in 'BTC-USDT/1h NCSKNVDA2USD-USDT/4h NCCOGOLD2USD-USDT/1h ETH-USDT/1d NCSKTSLA2USD-USDT/1h NCSINASDAQ1002USD-USDT/4h SOL-USDT/15m NCSKAAPL2USD-USDT/1d NCCO1OILWTI2USD-USDT/4h XRP-USDT/1h NCSKAMD2USD-USDT/1d BNB-USDT/4h NCSISP5002USD-USDT/1d DOGE-USDT/1h NCSKMSTR2USD-USDT/4h SUI-USDT/1d'.split()]
INTRO_WL = 'BTC-USDT ETH-USDT SOL-USDT NCSKNVDA2USD-USDT NCSKTSLA2USD-USDT NCSKAAPL2USD-USDT NCCOGOLD2USD-USDT NCFXEUR2USD-USDT'.split()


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


def intro(syms):
    """介紹首頁（intro.html）開頁用的小檔：把很多商品的走勢壓在一個 intro.json 裡，網頁不用抓上百個檔。
    只在完整更新時寫（約 30 分鐘一次）；最新價和目前這根由網頁自己接 list.json、_t.json 和 WebSocket。"""
    now = time.time()

    def bars(s, tf):
        try:
            with open(os.path.join(OUT, 'P', f'{s}_{tf}.json')) as f:
                d = [b for b in json.load(f) if None not in b[:5]]
        except Exception:
            return []
        return d if d and now - d[-1][0] < 6 * 86400 else []  # 下架的不要；週末休市的留著

    def b8(v):
        lo, hi = min(v), max(v)
        return base64.b64encode(bytes(round((x - lo) / ((hi - lo) or 1) * 255) for x in v)).decode()

    out = {'t': int(now), 'S': [], 'K': {}, 'W': [], 'wl': {}, 'btc': [b[:5] for b in bars('BTC-USDT', '1d')[-90:]]}
    for s in syms:
        a = bars(s, '4h')[-360:]
        if len(a) < 120:
            continue
        k = a[-120:]
        lo, hi = min(b[3] for b in k), max(b[2] for b in k)
        raw = b''.join(struct.pack('<5H', (b[0] - k[0][0]) // 14400, *(round((x - lo) / ((hi - lo) or 1) * 65535) for x in b[1:5])) for b in k)
        out['K'][s] = [k[0][0], lo, hi, base64.b64encode(raw).decode()]
        # 手畫找相似只比中間沒有缺口的（跟網站的手畫找形態一樣看收盤）
        if len(a) == 360 and a[-1][0] - a[0][0] == 359 * 14400:
            c = [b[4] for b in a]
            out['S'].append([s, a[-1][0], min(c), max(c), b8(c)])
    for s, tf in INTRO_16:
        c = [b[4] for b in bars(s, tf)[-64:]]
        if len(c) == 64:
            out['W'].append([s, tf, b8(c), int(c[-1] >= c[0])])
    for s in INTRO_WL:
        c = [b[4] for b in bars(s, '1h')[-49:]]
        if len(c) == 49:
            out['wl'][s] = [c[-1], round((c[-1] / c[-25] - 1) * 100, 2), b8(c)]
    save('intro.json', out)
    print('intro', len(out['S']), len(out['K']), len(out['W']), len(out['wl']))


def main():
    ts = int(time.time() * 1000)
    # 資金費率：fr＝這一期費率、fi＝幾小時收一次（網頁用來和其他交易所比較）
    F = {x.get('symbol'): x for x in get('/openApi/swap/v2/quote/premiumIndex', 2) or [] if isinstance(x, dict)}
    P = []
    for t in get('/openApi/swap/v2/quote/ticker') or []:
        s = t.get('symbol', '')
        if not s.endswith('-USDT'):
            continue
        P.append({'s': s, 'p': num(t.get('lastPrice')), 'o24': num(t.get('openPrice')), 'hi': num(t.get('highPrice')), 'lo': num(t.get('lowPrice')),
                  'v': num(t.get('quoteVolume')) or 0})
        x = F.get(s) or {}
        fr, fi = num(x.get('lastFundingRate')), num(x.get('fundingIntervalHours'))
        if fr is not None:
            P[-1]['fr'] = fr
            if fi:
                P[-1]['fi'] = fi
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
    if not TAILMODE:
        try:
            intro(list(dict.fromkeys(wantP)))
        except Exception as e:  # 介紹首頁的檔壞了不能影響行情更新
            print('intro 失敗', e)
    print('kline', 'tail' if TAILMODE else 'full', sum(1 for x in n if x), '/', len(jobs))


main()
