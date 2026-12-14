"""台股 60 分 K 歷史（約 60 個交易日，來源 Yahoo，收盤後一天抓一次）→ tw-data 分支 tw/<代號>.json。
當天盤中的 K 線由網頁直接向鉅亨網拿即時資料，這裡只補「之前的日子」。
輸出 [秒, 開, 高, 低, 收, 量]；清單從 TWSE / TPEx 官方 OpenAPI 取得。"""
import json, os, re, sys, time, datetime, urllib.request, concurrent.futures as cf

OUT = sys.argv[1] if len(sys.argv) > 1 else 'tw'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}


def get(u, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode('utf-8', 'replace'))
        except Exception as e:
            if i == tries - 1:
                print('fail', u[-60:], e)
            time.sleep(1 + i * 2)
    return None


def codes():
    out = []
    for x in get('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL') or []:
        out.append((x.get('Code', ''), 'TW'))
    for x in get('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes') or []:
        out.append((x.get('SecuritiesCompanyCode', ''), 'TWO'))
    out = [(c, s) for c, s in out if re.fullmatch(r'\d{4}|00\d{2,4}[A-Z]?', c)]
    return out + [('TAIEX', '^TWII'), ('TWOI', '^TWOII')]


def one(cs):
    c, suf = cs
    ys = suf if suf.startswith('^') else f'{c}.{suf}'
    j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(ys)}?range=3mo&interval=60m')
    try:
        r = j['chart']['result'][0]
        q = r['indicators']['quote'][0]
    except Exception:
        return 0
    bars = []
    for i, ts in enumerate(r.get('timestamp') or []):
        o, h, l, cl, v = (q[k][i] for k in ('open', 'high', 'low', 'close', 'volume'))
        if None in (o, h, l, cl):
            continue
        bars.append([ts, round(o, 4), round(h, 4), round(l, 4), round(cl, 4), v or 0])
    if not bars:
        return 0
    with open(os.path.join(OUT, f'{c}.json'), 'w') as f:
        json.dump(bars, f, separators=(',', ':'))
    return 1


def main():
    os.makedirs(OUT, exist_ok=True)
    cs = codes()
    print('codes', len(cs))
    if len(cs) < 1000:
        sys.exit(1)
    with cf.ThreadPoolExecutor(4) as ex:
        n = sum(ex.map(one, cs))
    print('saved', n)
    if n < len(cs) * 0.8:
        sys.exit(1)
    with open(os.path.join(OUT, 'stamp.txt'), 'w') as f:
        f.write(datetime.datetime.utcnow().strftime('%Y-%m-%d'))


main()
