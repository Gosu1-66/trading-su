"""BingX 其餘商品的 K 線歷史 → bingx-all 分支（網站的搜尋列得出來、但 bingx.py 沒有抓的）。

bingx.py 只抓成交量前幾名＋自選，每分鐘更新；其他商品以前沒有歷史檔，點進去就「載入不到 K 線」。
這支補上：全部的美股／外匯／指數／商品合約（NC 開頭），以及 Bitget、Binance 都沒有同名交易對的加密幣
（有同名交易對的，網頁會直接用那兩家的 K 線）。
  開始：抓 6 個週期 → <P|S>/<代號>_<週期>.json（約 13 分鐘）
  補新：之後每 5 分鐘只抓 1 分 K，自己合成其他週期 → <P|S>/<代號>_t.json（完整檔之後的部分）
  整理：每 3 小時把補新的併回完整檔、抓新上架的商品，分支重開成單一 commit（不會無限長大）
用法：python bx_all.py <目錄> <跑幾分鐘>；環境變數 REPO＝推送網址（沒有就不推，只在本機產生）
"""
import json, os, subprocess, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT = sys.argv[1]
END = time.time() + float(sys.argv[2]) * 60
REPO = os.environ.get('REPO')
RAW = 'https://raw.githubusercontent.com/Gosu1-66/trading-su/bingx-data/bx/'
API = 'https://open-api.bingx.com'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36'}
TFS = {'1m': 500, '5m': 500, '15m': 500, '1h': 600, '4h': 500, '1d': 500}
SEC = {'1m': 60, '5m': 300, '15m': 900, '1h': 3600, '4h': 14400, '1d': 86400}
PACK_EVERY, TAIL_EVERY, GAP = 3 * 3600, 300, 0.11  # GAP：兩個請求至少隔幾秒（BingX 每個 IP 有次數限制）
_lk, _next = threading.Lock(), [0.0]


def fetch(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            if i == tries - 1:
                print('fail', url[-90:], e)
            time.sleep(1 + i)
    return None


def bx(path):
    for i in range(5):
        with _lk:
            w = max(0, _next[0] - time.time())
            _next[0] = max(_next[0], time.time()) + GAP
        time.sleep(w)
        j = fetch(API + path)
        if j is None:
            return None
        if str(j.get('code')) == '100410':  # 太頻繁：全部一起停一下
            with _lk:
                _next[0] = max(_next[0], time.time() + 2 + 2 * i)
            continue
        if j.get('code') not in (0, '0', None):
            print('api', path[:90], j.get('code'), j.get('msg'))
            return None
        return j.get('data')
    return None


def kl(m, s, tf, n):
    if m == 'P':
        d = bx(f'/openApi/swap/v3/quote/klines?symbol={s}&interval={tf}&limit={n}') or []
        b = [[int(x['time']) // 1000] + [float(x[k]) for k in ('open', 'high', 'low', 'close', 'volume')] for x in d]
    else:
        d = bx(f'/openApi/spot/v2/market/kline?symbol={s}&interval={tf}&limit={n}&timeZone=0&timestamp={int(time.time() * 1000)}') or []
        b = [[int(x[0]) // 1000] + [float(v) for v in x[1:6]] for x in d]
    return sorted(b)


def symbols():
    """[(P/S, 代號)]：bingx.py 沒抓、網頁也沒有別家可以代替的商品"""
    P = [x['symbol'] for x in bx('/openApi/swap/v2/quote/ticker') or [] if x.get('symbol', '').endswith('-USDT')]
    S = [x['symbol'] for x in bx(f'/openApi/spot/v1/ticker/24hr?timestamp={int(time.time() * 1000)}') or [] if x.get('symbol', '').endswith('-USDT')]
    bg = lambda u: {x['symbol'] for x in (fetch('https://api.bitget.com/api/v2/' + u) or {}).get('data') or []}
    fp, fs = bg('mix/market/tickers?productType=USDT-FUTURES'), bg('spot/market/tickers')
    # 下架的還會留在 Binance 清單裡，看最後成交時間
    fs |= {x['symbol'] for x in fetch('https://data-api.binance.vision/api/v3/ticker/24hr') or [] if x['closeTime'] > (time.time() - 3 * 86400) * 1000}
    alt = {'P': fp, 'S': fs}
    return [(m, s) for m, L in (('P', P), ('S', S)) for s in L if s.startswith('NC') or s.replace('-', '') not in alt[m]]


def path(m, s, tf):
    return os.path.join(OUT, m, f'{s}_{tf}.json')


def dump(m, s, tf, obj):
    os.makedirs(os.path.join(OUT, m), exist_ok=True)
    with open(path(m, s, tf), 'w') as f:
        json.dump(obj, f, separators=(',', ':'))


def git(*a, **k):
    return subprocess.run(['git', *a], cwd=OUT, **k).returncode == 0


def push(msg, new):
    if not REPO:
        return
    if new or not os.path.isdir(os.path.join(OUT, '.git')):
        subprocess.run(['rm', '-rf', os.path.join(OUT, '.git')])
        git('init', '-q', '-b', 'bingx-all')
        git('config', 'user.name', 'trading-su-bot')
        git('config', 'user.email', 'trading-su-bot@users.noreply.github.com')
    git('add', '-A')
    if not git('diff', '--cached', '--quiet'):
        git('commit', '-q', '-m', msg)
        if not git('push', '-qf', REPO, 'bingx-all'):
            print('推送失敗')


BASE, LAST = {}, {}  # {(m,s): {週期: K 線}}、{(m,s): 已經算進去的最後一根收完的 1 分 K}


def safe(fn):
    def g(ms):
        try:
            return fn(ms)
        except Exception as e:  # 一檔的資料有問題不要拖累全部
            print('error', ms, repr(e))
            return False
    return g


@safe
def full(ms):
    m, s = ms
    d = {}
    for tf, n in TFS.items():
        b = kl(m, s, tf, n)
        if b:
            d[tf] = b
    if not d.get('1d'):
        return False
    old = BASE.get(ms) or {}
    BASE[ms] = {tf: d.get(tf) or old.get(tf) or [] for tf in TFS}
    LAST[ms] = d['1m'][-1][0] - 60 if d.get('1m') else 0
    for tf, b in d.items():
        dump(m, s, tf, b)
    dump(m, s, 't', {'t': int(time.time())})
    d0[ms] = {tf: b[-1][0] for tf, b in BASE[ms].items() if b}
    return True


d0 = {}  # 完整檔裡每個週期最後一根的時間：補新檔只放這之後的


def pack(ms):
    """補新的部分併回完整檔"""
    m, s = ms
    for tf, L in BASE[ms].items():
        BASE[ms][tf] = L = L[-1000:]
        if L:
            dump(m, s, tf, L)
            d0[ms][tf] = L[-1][0]
    dump(m, s, 't', {'t': int(time.time())})


def merge(base, bars, last):
    """把 last 之後收完的 1 分 K 併進各週期（正在走的那一根不算，網頁用即時連線補）"""
    for x in bars:
        if x[0] <= last:
            continue
        for tf, sec in SEC.items():
            L, t = base[tf], x[0] // sec * sec
            if L and L[-1][0] == t and tf != '1m':
                y = L[-1]
                y[2], y[3], y[4], y[5] = max(y[2], x[2]), min(y[3], x[3]), x[4], round(y[5] + x[5], 6)
            elif L and L[-1][0] == t:
                L[-1] = list(x)
            elif not L or L[-1][0] < t:
                L.append([t] + list(x[1:]))
        last = x[0]
    return last


@safe
def tail(ms):
    m, s = ms
    b = kl(m, s, '1m', 300)[:-1]
    if not b or b[-1][0] <= LAST[ms]:
        return False
    LAST[ms] = merge(BASE[ms], b, LAST[ms])
    o = {tf: [x for x in L if x[0] >= d0[ms].get(tf, 0)] for tf, L in BASE[ms].items()}
    o['t'] = int(time.time())
    dump(m, s, 't', o)
    return True


def main():
    os.makedirs(OUT, exist_ok=True)
    npack = 0
    while True:
        t0 = time.time()
        with ThreadPoolExecutor(6) as ex:
            ok = list(ex.map(tail, list(BASE)))
            if BASE:
                print(f'補新 {sum(ok)}/{len(BASE)}，{time.time() - t0:.0f} 秒')
            new = t0 >= npack
            if new:
                L = symbols()
                if not BASE and len(L) < 50:  # 清單沒抓到就不要動分支
                    print('清單太少', len(L))
                    sys.exit(1)
                L = [x for x in L if x not in BASE]
                for ms in list(BASE):
                    pack(ms)
                ok = list(ex.map(full, L))
                print(f'抓完整 {sum(ok)}/{len(L)}，{time.time() - t0:.0f} 秒；沒有 K 線：', [s for (_, s), k in zip(L, ok) if not k])
                npack = t0 + PACK_EVERY
                if len(BASE) < 300:  # 大部分都沒抓到（BingX 暫時擋住）：保留分支上的舊資料，10 分鐘後再試
                    npack, new = t0 + 600, None
            if new is not None:
                push('BingX 全部 ' + time.strftime('%H:%M', time.gmtime()), new)
        sys.stdout.flush()
        w = max(5, t0 + TAIL_EVERY - time.time())
        if time.time() + w >= END:
            return
        time.sleep(w)


if __name__ == '__main__':
    main()
