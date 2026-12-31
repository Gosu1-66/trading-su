"""商品分析頁的資料（財務、申報文件、幣種對照），每天跑，推到 fin-data 分支。

  <目錄>/s/<代號>.json   美股、台股財報：Yahoo Finance 的年度／季度報表、市值和本益比、配息；美股另有 SEC EDGAR 的申報文件
  <目錄>/idx.json        有財報的代號清單（網頁用它決定要不要顯示「財務」「申報文件」）
  <目錄>/coins.json      幣種 → CoinGecko 代號、DefiLlama 鏈名、Coin Metrics 有哪些鏈上指標
沒有的欄位就不寫，不估算、不補值。
用法：python fin.py <目錄> [stocks|coins] [代號,代號…]
"""
import concurrent.futures as cf, json, os, re, sys, time, urllib.parse, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else 'fin'
WHAT = sys.argv[2] if len(sys.argv) > 2 else ''
ONLY = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
SEC = {'User-Agent': os.environ.get('SEC_UA') or re.search(r"or '([^']+@[^']+)'", open(os.path.join(ROOT, 'scripts/insider.py'), encoding='utf-8').read()).group(1)}
NOW = int(time.time())


def get(u, hd=WEB, tries=3, wait=2):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=hd), timeout=30) as r:
                return json.loads(r.read().decode('utf-8', 'replace'))
        except Exception as e:
            if getattr(e, 'code', 0) == 404:
                return None
            if i == tries - 1:
                print('fail', u[:110], e)
            time.sleep(wait * (i + 1))
    return None


def save(p, d):
    p = os.path.join(OUT, p)
    os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'))


# 短名 → Yahoo 欄位
F = {'rev': 'OperatingRevenue', 'cogs': 'CostOfRevenue', 'gp': 'GrossProfit', 'opex': 'OperatingExpense', 'oi': 'OperatingIncome',
     'pti': 'PretaxIncome', 'tax': 'TaxProvision', 'ni': 'NetIncome', 'nic': 'NetIncomeCommonStockholders', 'sh': 'OrdinarySharesNumber', 'eq': 'StockholdersEquity', 'debt': 'TotalDebt',
     'cash': 'CashAndCashEquivalents', 'fcf': 'FreeCashFlow', 'ta': 'TotalAssets', 'tl': 'TotalLiabilitiesNetMinorityInterest',
     'ca': 'CurrentAssets', 'cl': 'CurrentLiabilities'}
V = {'pe': 'PeRatio', 'ps': 'PsRatio', 'pb': 'PbRatio'}
TR = {'rev': 'OperatingRevenue', 'ni': 'NetIncome', 'nic': 'NetIncomeCommonStockholders', 'fcf': 'FreeCashFlow'}


def yahoo(ys):
    types = [p + x for p in ('annual', 'quarterly') for x in list(F.values()) + list(V.values())] + ['trailing' + x for x in TR.values()]
    u = (f'https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{urllib.parse.quote(ys)}?symbol={urllib.parse.quote(ys)}'
         f'&type={",".join(types)}&period1={NOW - 86400 * 366 * 6}&period2={NOW}')
    j = get(u)
    res = ((j or {}).get('timeseries') or {}).get('result') or []
    raw, seg = {}, None
    for r in res:
        t = (r.get('meta') or {}).get('type', [''])[0]
        rows = [(x['asOfDate'], x['reportedValue']['raw'], x.get('currencyCode')) for x in r.get(t) or [] if x and x.get('reportedValue')]
        if rows:  # 同一欄位可能回兩份，其中一份是空的
            raw[t] = rows
        if t == 'annualOperatingRevenue':
            for x in r.get(t) or []:
                if x and x.get('businessSegmentData') and x.get('reportedValue'):
                    g = {y['segmentName']: y['dataValue'] for y in x['businessSegmentData'] if y.get('segmentType') == 'Business' and y.get('dataValue', 0) > 0}
                    if len(g) > 1 and abs(sum(g.values()) / x['reportedValue']['raw'] - 1) < .03:  # 加起來等於營收才算數
                        seg = [x['asOfDate'], sorted(g.items(), key=lambda q: -q[1])]
    o = {}
    for key, pre in (('a', 'annual'), ('q', 'quarterly')):
        ds = sorted({x[0] for n in F.values() for x in raw.get(pre + n, [])})
        if not ds:
            continue
        b = {'d': ds}
        for s, n in {**F, **V}.items():
            m = {x[0]: x[1] for x in raw.get(pre + n, [])}
            if s in V:  # 估值倍數的日期有時差幾天，對到同一個月
                m = {d: next((v for k, v in m.items() if k[:7] == d[:7]), None) for d in ds}
            row = [m.get(d) for d in ds]
            if any(v is not None for v in row):
                b[s] = row
        if b.get('cogs') and b.get('gp'):  # 成本＋毛利就是營收
            b['rev'] = [c + g if c is not None and g is not None else v for c, g, v in zip(b['cogs'], b['gp'], b.get('rev') or [None] * len(ds))]
        o[key] = b
        c = next((x[2] for n in F.values() for x in raw.get(pre + n, []) if x[2]), None)
        if c:
            o['cur'] = c
    tr = {s: [raw['trailing' + n][-1][0], raw['trailing' + n][-1][1]] for s, n in TR.items() if raw.get('trailing' + n)}
    if tr:
        o['tr'] = tr
    if seg:
        o['seg'] = seg
    return o


def eps_sec(cik, o):
    """每股盈餘用公司申報給 SEC 的稀釋後 EPS；股票分割前後對不上的那一期不用"""
    j = get(f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/EarningsPerShareDiluted.json', SEC)
    u = ((j or {}).get('units') or {}).get('USD/shares') or []
    if not u or not o.get('a'):
        return
    m = {}
    for x in sorted(u, key=lambda x: x['filed']):
        if x.get('start'):
            m[(x['start'], x['end'])] = x['val']
    T = lambda s: time.mktime(time.strptime(s, '%Y-%m-%d')) / 86400
    L = [(T(a), T(b), v) for (a, b), v in m.items()]

    def at(end, lo, hi):  # 結束日差 7 天內（有些公司是 52 週制）
        e = T(end)
        c = [x for x in L if abs(x[1] - e) <= 7 and lo <= x[1] - x[0] <= hi]
        return max(c, key=lambda x: x[1] - x[0]) if c else None

    def quarter(end):
        q = at(end, 80, 100)
        if q:
            return q[2]
        y, n = at(end, 340, 380), None
        if y:  # 第四季沒有單獨申報：全年減前三季
            n = next((x for x in L if abs(x[0] - y[0]) <= 7 and 255 <= x[1] - x[0] <= 290), None)
        return round(y[2] - n[2], 4) if y and n else None

    def ok(b, i, v):
        n, s = (b.get('nic') or b.get('ni') or [])[i:i + 1], (b.get('sh') or [])[i:i + 1]
        if v is None or not n or not s or not n[0] or not s[0]:
            return v
        return v if abs(v - n[0] / s[0]) <= max(.25 * abs(v), .06) else None

    for k in ('a', 'q'):
        b = o.get(k)
        if b:
            e = [ok(b, i, (at(d, 340, 380) or [0, 0, None])[2] if k == 'a' else quarter(d)) for i, d in enumerate(b['d'])]
            if any(v is not None for v in e):
                b['eps'] = e
    q = o.get('q')
    if q and q.get('eps') and len(q['eps']) >= 4:
        l4 = q['eps'][-4:]
        a = o['a']
        if a['d'][-1] == q['d'][-1] and a.get('eps') and a['eps'][-1] is not None:
            o.setdefault('tr', {})['eps'] = [a['d'][-1], a['eps'][-1]]
        elif all(v is not None for v in l4) and T(q['d'][-1]) - T(q['d'][-4]) < 290:
            o.setdefault('tr', {})['eps'] = [q['d'][-1], round(sum(l4), 4)]


def caps():
    """美股現在的市值：那斯達克交易所的公開清單；台股本益比、淨值比：證交所、櫃買中心每天公布"""
    us, tw = {}, {}
    j = get('https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0&download=true', {**WEB, 'Accept': 'application/json'}, tries=2)
    for x in ((j or {}).get('data') or {}).get('rows') or []:
        try:
            us[x['symbol'].strip().replace('/', '-').replace('.', '-')] = float(x['marketCap'])
        except Exception:
            pass
    n = lambda v: float(v) if re.fullmatch(r'\d+(\.\d+)?', str(v).replace(',', '')) else None
    for x in get('https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL') or []:
        tw[x['Code']] = (n(x.get('PEratio')), n(x.get('PBratio')))
    for x in get('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis') or []:
        tw[x['SecuritiesCompanyCode']] = (n(x.get('PriceEarningRatio')), n(x.get('PriceBookRatio')))
    print(int(time.time()) - NOW, '秒 市值', len(us), '台股本益比', len(tw), {k: us.get(k) for k in ('AAPL', 'BRK-B', 'TSM', 'JPM')}, tw.get('2330'), tw.get('6488'))
    return us, tw


FX = {}


def fx(cur):
    if cur in (None, 'USD'):
        return 1
    if cur not in FX:
        j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{cur}=X?range=5d&interval=1d')
        try:
            FX[cur] = j['chart']['result'][0]['meta']['regularMarketPrice']
        except Exception:
            FX[cur] = None
    return FX[cur]


def value(s, o, px, us, tw):
    """現在的市值、本益比、股價營收比、股價淨值比"""
    t = o.setdefault('tr', {})
    day = time.strftime('%Y-%m-%d', time.gmtime(NOW))
    b = o.get('q') or o.get('a')
    last = lambda k: next((v for v in reversed(b.get(k) or []) if v is not None), None) if b else None
    if s in tw or s[:1].isdigit():
        sh, cap = last('sh'), None
        if sh and px:
            cap = sh * px
        pe, pb = tw.get(s, (None, None))
        if pe:
            t['pe'] = [day, pe]
        if pb:
            t['pb'] = [day, pb]
        r = 1
        nic = t.get('nic') or t.get('ni')
        if nic and sh:
            t['eps'] = [nic[0], round(nic[1] / sh, 2)]
        for k in ('a', 'q'):
            c = o.get(k)
            if c and c.get('sh'):
                e = [round(n / h, 2) if n is not None and h else None for n, h in zip(c.get('nic') or c.get('ni') or [], c['sh'])]
                if any(v is not None for v in e):
                    c['eps'] = e
    else:
        cap, r = us.get(s), fx(o.get('cur'))
        ps, rv = last('ps'), t.get('rev')
        if cap and r and ps and rv and not .3 < cap * r / (ps * rv[1]) < 3.3:  # 跟上一季差太多，多半是只算到其中一種股票
            cap = None
        nic = t.get('nic') or t.get('ni')
        if cap and r and nic and nic[1] > 0:
            t['pe'] = [day, round(cap * r / nic[1], 2)]
        if cap and r and last('eq') and last('eq') > 0:
            t['pb'] = [day, round(cap * r / last('eq'), 2)]
    if cap:
        t['cap'] = [day, cap]
        if r and t.get('rev') and t['rev'][1] > 0:
            t['ps'] = [day, round(cap * r / t['rev'][1], 2)]


def divs(ys):
    j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ys)}?range=10y&interval=1mo&events=div')
    try:
        r = j['chart']['result'][0]
    except Exception:
        return {}
    d = sorted((int(x['date']), round(x['amount'], 6)) for x in ((r.get('events') or {}).get('dividends') or {}).values())
    m = r['meta']
    return {'div': d, 'pcur': m.get('currency'), 'px': m.get('regularMarketPrice'), 'ty': m.get('instrumentType'), 'name': m.get('longName') or m.get('shortName')}


FORMS = {'10-K', '10-Q', '8-K', '20-F', '6-K', '40-F', 'DEF 14A', '10-K/A', '10-Q/A', '8-K/A', 'S-1', '424B4', '424B5', '4', 'SC 13G', 'SC 13D', 'SCHEDULE 13G', 'SCHEDULE 13D'}


def filings(cik):
    j = get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json', SEC)
    r = ((j or {}).get('filings') or {}).get('recent') or {}
    out, n4 = [], 0
    for i, f in enumerate(r.get('form', [])):
        if f not in FORMS:
            continue
        if f == '4':
            n4 += 1
            if n4 > 25:
                continue
        acc = r['accessionNumber'][i].replace('-', '')
        out.append([f, r['filingDate'][i], r['reportDate'][i], r['items'][i] if f.startswith('8-K') else '', f'{acc}/{r["primaryDocument"][i]}'])
        if len(out) >= 90:
            break
    return {'cik': cik, 'rows': out} if out else None


def us_syms():
    s = open(os.path.join(ROOT, 'scripts/us.py'), encoding='utf-8').read()
    a = re.search(r"SYMS = '''(.*?)'''", s, re.S).group(1).split()
    h = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    a += re.findall(r"'([A-Z0-9.]+)'", re.search(r'const STK=new Set\(\[(.*?)\]\)', h, re.S).group(1))
    for br in ('bingx-data/bx/list.json', 'bingx-all/list.json'):
        bx = get('https://raw.githubusercontent.com/Gosu1-66/trading-su/' + br, tries=1) or {}
        for x in (bx.get('P') or []) if isinstance(bx, dict) else []:
            m = re.match(r'NCSK\d*([A-Z]+?)2USD', x.get('s', ''))
            if m:
                a.append(m.group(1))
    return list(dict.fromkeys(a))


def stocks():
    ck = get('https://www.sec.gov/files/company_tickers.json', SEC) or {}
    ciks = {x['ticker']: x['cik_str'] for x in ck.values()}
    print('SEC 代號', len(ciks))
    tw = json.load(open(os.path.join(ROOT, 'data/tw.json'), encoding='utf-8'))['rows']
    tw = sorted((r for r in tw if re.fullmatch(r'\d{4}', r['c'])), key=lambda r: -(r.get('val') or 0))[:400]
    jobs = [(s, s, ciks.get(s)) for s in us_syms()] + [(r['c'], r['c'] + ('.TWO' if r['m'] == '上櫃' else '.TW'), None) for r in tw]
    if ONLY:
        jobs = [j for j in jobs if j[0] in ONLY]
    idx = {}
    us, twv = caps()

    def one(j):
        s, ys, cik = j
        o = yahoo(ys)
        d = divs(ys)
        if d.get('ty') and d['ty'] != 'EQUITY':
            return s, None
        if cik:
            fl = filings(cik)
            if fl:
                o['sec'] = fl
            if o.get('a') and o.get('cur') == 'USD':
                eps_sec(cik, o)
        if not o.get('a') and not o.get('sec'):
            return s, None
        if o.get('a'):
            value(s, o, d.get('px'), us, twv)
            for k in ('a', 'q'):
                for f in ('nic', 'sh', 'eq'):
                    (o.get(k) or {}).pop(f, None)
        o.update({k: v for k, v in d.items() if v and k not in ('ty', 'px')})
        o['t'] = NOW
        save(f's/{s}.json', o)
        return s, (1 if o.get('a') else 0) + (2 if o.get('sec') else 0)

    with cf.ThreadPoolExecutor(6) as ex:
        for s, v in ex.map(one, jobs):
            if v:
                idx[s] = v
    for s in ('AAPL', 'NVDA', 'JPM', 'BRK-B', 'TSM', 'ASML', '2330', '6488'):
        p = os.path.join(OUT, f's/{s}.json')
        if os.path.exists(p):
            o = json.load(open(p, encoding='utf-8'))
            print(s, {k: v[1] for k, v in (o.get('tr') or {}).items()}, (o.get('a') or {}).get('eps'), (o.get('q') or {}).get('eps'), (o.get('a') or {}).get('rev'), o.get('seg'))
    print(int(time.time()) - NOW, '秒 財報', len(idx), '/', len(jobs))
    if len(idx) > (0 if ONLY else 200):
        save('idx.json', {'t': NOW, 's': idx})


def coins():
    out = {}
    for p in range(1, 5):
        r = get(f'https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page={p}', tries=5, wait=20)
        for x in r or []:
            s = x['symbol'].upper()
            if s not in out and re.fullmatch(r'[A-Z0-9]{1,15}', s):  # 同代號時取市值最大的；網頁還會再比對價格
                pr = x.get('current_price') or 0
                out[s] = {'g': x['id'], 'n': x['name'], 'p': pr, 's': x.get('circulating_supply'), 'x': x.get('max_supply'), 'r': x.get('market_cap_rank'),
                          'v': round(x['fully_diluted_valuation'] / pr, 2) if x.get('fully_diluted_valuation') and pr else None, 'h': x.get('ath'), 'd': (x.get('ath_date') or '')[:10]}
        time.sleep(15)
    print('幣種', len(out))
    gid = {v['g']: v for v in out.values()}
    for c in sorted(get('https://api.llama.fi/v2/chains') or [], key=lambda c: c.get('tvl') or 0):
        for g in (c.get('gecko_id'), ):
            if g in gid and (c.get('tvl') or 0) > 1e5:
                gid[g]['l'] = c['name']
    cat = get('https://community-api.coinmetrics.io/v4/catalog-v2/asset-metrics?page_size=10000') or {}
    fresh = time.strftime('%Y-%m-%d', time.gmtime(NOW - 6 * 86400))
    want = {'AdrActCnt': 'a', 'TxCnt': 't', 'FeeTotNtv': 'f', 'CapMVRVCur': 'm', 'AdrBalCnt': 'b'}
    n = 0
    for a in cat.get('data') or []:
        k = ''.join(want[m['metric']] for m in a['metrics'] if m['metric'] in want and any(f['frequency'] == '1d' and f['max_time'][:10] >= fresh for f in m['frequencies']))
        base = re.sub(r'_eth$', '', a['asset'])
        s = {'avaxc': 'AVAX', 'flow_native': 'FLOW'}.get(base, base.upper())
        if k and s in out and ('c' not in out[s] or not a['asset'].endswith('_eth')):
            out[s]['c'], out[s]['m'] = a['asset'], k
            n += 1
    print('鏈', sum('l' in v for v in out.values()), '鏈上指標', n)
    if len(out) > 400:
        save('coins.json', {'t': NOW, 'c': out})


if WHAT in ('', 'coins'):
    coins()
if WHAT in ('', 'stocks'):
    stocks()
