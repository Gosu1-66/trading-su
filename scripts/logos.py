"""商品圖示對照：照 TradingView 用的 logo（股票、ETF、台股、股票代幣）。

輸出到 sys.argv[1]/logos.json：{代號: TV 的 logoid}
網站上的圖示網址 = https://s3-symbol-logo.tradingview.com/<logoid>.svg
加密貨幣不用查（固定是 crypto/XTVC<幣>），指數、商品、外匯在網站裡寫死。
"""
import json, os, re, sys, time, urllib.parse, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else 'logo'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = {'User-Agent': 'Mozilla/5.0', 'Origin': 'https://www.tradingview.com', 'Referer': 'https://www.tradingview.com/'}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            print('retry', url[-60:], e)
            time.sleep(2 * (i + 1))
    return None


def tickers():
    s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    out = set()
    m = re.search(r"const STK=new Set\(\[(.*?)\]\)", s, re.S)
    if m:
        out |= set(re.findall(r"'([A-Z0-9.]+)'", m.group(1)))
    m = re.search(r"const YHN=\{(.*?)\};", s, re.S)
    if m:
        for k, cat in re.findall(r"'?([A-Z0-9]+)'?:\['[^']*','(tw|stk)'\]", m.group(1)):
            out.add(k)
    out |= set(re.findall(r"YAHOO\|D\|([A-Z0-9]{2,6})['\"`|]", s))
    # BingX 股票合約
    try:
        bx = get('https://raw.githubusercontent.com/Gosu1-66/trading-su/bingx-data/bx/list.json')
        for x in (bx or {}).get('P', []):
            m = re.match(r'NCSK([A-Z]+)2USD', x.get('s', ''))
            if m:
                out.add(m.group(1))
    except Exception as e:
        print('bingx', e)
    # Bitget 股票代幣（R 開頭現貨）
    try:
        bg = get('https://api.bitget.com/api/v2/spot/public/symbols')
        for x in (bg or {}).get('data', []):
            b = x.get('baseCoin', '')
            if re.fullmatch(r'R[A-Z]{1,5}', b) and x.get('quoteCoin') == 'USDT':
                out.add(b[1:])
    except Exception as e:
        print('bitget', e)
    return sorted(out)


PREF = ['NASDAQ', 'NYSE', 'AMEX', 'NYSE ARCA', 'CBOE', 'TWSE', 'TPEX', 'BATS']


def look(t):
    q = urllib.parse.quote(t)
    j = get(f'https://symbol-search.tradingview.com/symbol_search/v3/?text={q}&hl=0&exchange=&lang=en&search_type=undefined&domain=production')
    if not j:
        return ''
    best = None
    for s in j.get('symbols', []):
        sym = re.sub(r'</?em>', '', s.get('symbol', ''))
        lid = s.get('logoid') or (s.get('logo') or {}).get('logoid') or ''
        if sym != t or not lid:
            continue
        r = PREF.index(s.get('exchange')) if s.get('exchange') in PREF else 99
        if best is None or r < best[0]:
            best = (r, lid)
    return best[1] if best else ''


def main():
    os.makedirs(OUT, exist_ok=True)
    ts = tickers()
    print('tickers', len(ts))
    res = {}
    for i, t in enumerate(ts):
        lid = look(t)
        if lid:
            res[t] = lid
        time.sleep(0.25)
        if i % 50 == 0:
            print(i, t, lid)
    json.dump(res, open(os.path.join(OUT, 'logos.json'), 'w'), separators=(',', ':'))
    print('done', len(res), '/', len(ts))


main()
