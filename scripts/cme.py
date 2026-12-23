"""CME 期貨（延遲報價，來源 Yahoo Finance）：每 5 分鐘抓一次，存到 cme-data 分支。

第二個參數給 yk：改抓 fetch.py 的 YH 清單（指數、外匯、槓桿 ETF…），由 bx-all.yml 推到 yk-data 分支。
輸出 sys.argv[1]/list.json 與 <代號>_<週期>.json（[秒, 開, 高, 低, 收, 量]）。
"""
import datetime, json, os, sys, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

OUT = sys.argv[1] if len(sys.argv) > 1 else 'cme'
UA = {'User-Agent': 'Mozilla/5.0'}
# (代號, Yahoo, 中文名, 類別)
FUT = [
    ('MNQ', 'MNQ=F', '微型那斯達克 100 期貨', 'idx'), ('NQ', 'NQ=F', '那斯達克 100 期貨', 'idx'),
    ('MES', 'MES=F', '微型標普 500 期貨', 'idx'), ('ES', 'ES=F', '標普 500 期貨', 'idx'),
    ('MYM', 'MYM=F', '微型道瓊期貨', 'idx'), ('YM', 'YM=F', '道瓊期貨', 'idx'),
    ('M2K', 'M2K=F', '微型羅素 2000 期貨', 'idx'), ('RTY', 'RTY=F', '羅素 2000 期貨', 'idx'),
    ('MGC', 'MGC=F', '微型黃金期貨', 'cmdty'), ('GC', 'GC=F', '黃金期貨', 'cmdty'),
    ('SI', 'SI=F', '白銀期貨', 'cmdty'), ('HG', 'HG=F', '銅期貨', 'cmdty'),
    ('MCL', 'MCL=F', '微型原油期貨', 'cmdty'), ('CL', 'CL=F', 'WTI 原油期貨', 'cmdty'), ('NG', 'NG=F', '天然氣期貨', 'cmdty'),
    ('ZN', 'ZN=F', '美國 10 年期公債期貨', 'idx'), ('ZB', 'ZB=F', '美國 30 年期公債期貨', 'idx'),
    ('6E', '6E=F', '歐元期貨', 'fx'), ('6J', '6J=F', '日圓期貨', 'fx'),
    ('BTC', 'BTC=F', 'CME 比特幣期貨', 'crypto'), ('MBT', 'MBT=F', 'CME 微型比特幣期貨', 'crypto'), ('ETH', 'ETH=F', 'CME 以太幣期貨', 'crypto'),
]
TFS = (('1m', '5d', '1m'), ('5m', '60d', '5m'), ('15m', '60d', '15m'), ('1h', '730d', '60m'), ('1d', '10y', '1d'))
NY = ZoneInfo('America/New_York')
if len(sys.argv) > 2 and sys.argv[2] == 'yk':
    from fetch import YH as FUT
    TFS = (('1m', '2d', '1m'), ('5m', '5d', '5m'), ('15m', '1mo', '15m'), ('1h', '90d', '60m'), ('1d', '5y', '1d'))


def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            print('retry', u[-50:], e)
            time.sleep(1 + i)
    return None


def daily(h1):
    """60 分 K 合成日 K：期貨的一天從紐約前一天 18:00 開始，時間標在當天 0 點（跟 Yahoo 其他期貨一樣）"""
    out = []
    for t, o, h, l, c, v in h1:
        d = (datetime.datetime.fromtimestamp(t, NY) + datetime.timedelta(hours=6)).date()
        k = int(datetime.datetime(d.year, d.month, d.day, tzinfo=NY).timestamp())
        if out and out[-1][0] == k:
            x = out[-1]
            x[2], x[3], x[4], x[5] = max(x[2], h), min(x[3], l), c, x[5] + v
        else:
            out.append([k, o, h, l, c, v])
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for sid, ys, name, cat in FUT:
        meta, h1 = None, []
        for tf, rng, itv in TFS:
            j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ys)}?range={rng}&interval={itv}&includePrePost=true')
            try:
                r = j['chart']['result'][0]
            except Exception:
                continue
            q = r['indicators']['quote'][0]
            bars = []
            for i, ts in enumerate(r.get('timestamp') or []):
                o, h, l, c, v = (q[k][i] for k in ('open', 'high', 'low', 'close', 'volume'))
                if None in (o, h, l, c):
                    continue
                bars.append([ts, round(o, 6), round(h, 6), round(l, 6), round(c, 6), v or 0])
            if tf == '1h':
                h1 = bars
            if tf == '1d' and len(bars) < 30 and len(h1) > 200:
                bars = daily(h1)  # Yahoo 的 MCL、MBT 日 K 只回 1 根
            json.dump(bars, open(os.path.join(OUT, f'{sid}_{tf}.json'), 'w'), separators=(',', ':'))
            if tf == '1d':
                meta = (r['meta'], bars)
            time.sleep(0.2)
        if meta:
            m, bars = meta
            p = m.get('regularMarketPrice') or (bars[-1][4] if bars else None)
            pc = bars[-2][4] if len(bars) >= 2 else m.get('chartPreviousClose')
            rows.append({'s': sid, 'n': name, 'cat': cat, 'p': p, 'o24': pc, 'hi': m.get('regularMarketDayHigh'), 'lo': m.get('regularMarketDayLow'),
                         'v': (m.get('regularMarketVolume') or 0) * (p or 0), 't': m.get('regularMarketTime')})
    json.dump({'t': int(time.time()), 'rows': rows}, open(os.path.join(OUT, 'list.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print('done', len(rows))


main()
