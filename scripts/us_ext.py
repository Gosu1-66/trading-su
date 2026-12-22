"""美股盤前／盤後最新價，來源 Yahoo（跟 TV 的「延長時段」欄同一種數字：盤前＝比昨天收盤、盤後＝比今天收盤）。
  python us_ext.py <輸出檔>
輸出 {"t":抓取時間,"tp":[盤前開始,開盤,收盤,盤後結束],"rows":{代號:[價格,漲跌%,最後成交時間]}}，時間都是秒。
只在盤前、盤後抓報價；其他時間只更新 tp（休假、提早收盤都以 Yahoo 給的時段為準）。
"""
import json, os, sys, time, urllib.error, urllib.request, concurrent.futures as cf

FILE = sys.argv[1]
sys.argv = sys.argv[:1]  # us.py 會讀 argv，不要讓它拿到這裡的參數
from us import SYMS, UA

BX = 'https://raw.githubusercontent.com/Gosu1-66/trading-su/bingx-data/bx/list.json'
URL = 'https://query1.finance.yahoo.com/v8/finance/chart/{}?range=1d&interval=1m&includePrePost=true'
STATE = FILE + '.state'  # 只給下一輪用：BingX 美股清單、Yahoo 沒有的代號


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def load(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return {}


def bx_stocks():
    """BingX 股票永續的代號和價格（清單裡放的是永續時，要顯示原本那檔股票的盤前盤後）"""
    out = {}
    try:
        for r in get(BX).get('P') or []:
            if r['s'].startswith('NCSK') and r['s'].endswith('2USD-USDT'):
                out[r['s'][4:-9].replace('BRKB', 'BRK-B')] = r['p']
    except Exception as e:
        print('bingx list', e)
    return out


def quote(s):
    try:
        r = get(URL.format(s))['chart']['result'][0]
    except urllib.error.HTTPError as e:
        return s, 'none' if e.code == 404 else None
    except Exception:
        return s, None
    return s, r


def main():
    st = load(STATE)
    if time.time() - st.get('bt', 0) > 6 * 3600:
        b = bx_stocks()
        if b:
            st = {'bt': int(time.time()), 'bx': b, 'skip': []}
    old = load(FILE)
    _, ref = quote('SPY')
    if not isinstance(ref, dict):
        sys.exit('SPY 抓不到，這輪跳過')
    c = ref['meta']['currentTradingPeriod']
    tp = [c['pre']['start'], c['regular']['start'], c['regular']['end'], c['post']['end']]
    now = time.time()
    # 收盤後 換到新時段（下一天）就清空重來
    rows = dict(old.get('rows') or {}) if old.get('tp') == tp else {}
    lo, hi = (tp[0], tp[1]) if now < tp[1] else (tp[2], tp[3])
    rows = {k: v for k, v in rows.items() if lo <= v[2] < hi}
    if lo <= now < hi + 300:
        bx = st.get('bx') or {}
        syms = [s for s in dict.fromkeys(SYMS + list(bx)) if s not in st.get('skip', [])]
        bad = 0
        with cf.ThreadPoolExecutor(8) as ex:
            for s, r in ex.map(quote, syms):
                if not isinstance(r, dict):
                    bad += 1
                    if r == 'none':
                        st.setdefault('skip', []).append(s)
                    continue
                m = r.get('meta') or {}
                base = m.get('regularMarketPrice')
                # BingX 有些代號跟美股同名但不是同一檔：價格差太多就不要
                if not base or m.get('currency') != 'USD' or (s in bx and s not in SYMS and abs(bx[s] / base - 1) > .25):
                    st.setdefault('skip', []).append(s)
                    continue
                q = (r.get('indicators') or {}).get('quote') or [{}]
                cl = q[0].get('close') or []
                for t, p in zip(reversed(r.get('timestamp') or []), reversed(cl)):
                    if p is not None and lo <= t < hi:
                        rows[s] = [round(p, 2 if p >= 1 else 4), round((p / base - 1) * 100, 2), t]
                        break
        print('ext', len(rows), '/', len(syms), '失敗', bad)
        if bad > len(syms) * .5:
            sys.exit(1)
    with open(STATE, 'w') as f:
        json.dump(st, f)
    os.makedirs(os.path.dirname(FILE) or '.', exist_ok=True)
    with open(FILE, 'w') as f:
        json.dump({'t': int(now), 'tp': tp, 'rows': rows}, f, separators=(',', ':'))


main()
