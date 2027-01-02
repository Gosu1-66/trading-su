"""Trading SU 資料排程：抓台股、經濟日曆、新聞，存成 data/*.json。
只用 Python 標準函式庫，給 GitHub Actions 每小時跑一次。"""
import json, os, re, time, datetime, urllib.request, urllib.parse

OUT = os.path.join(os.path.dirname(__file__), '..', 'data')
os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', 'Accept': 'application/json,text/xml,*/*'}
SEC_UA = {'User-Agent': 'TradingSU Research tradingsu.app@gmail.com', 'Accept-Encoding': 'identity', 'Accept': '*/*'}


def get(url, binary=False, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=SEC_UA if 'sec.gov' in url else UA), timeout=40) as r:
                b = r.read()
                return b if binary else b.decode('utf-8', 'replace')
        except Exception as e:
            print('retry', url, e)
            time.sleep(2 + i * 3)
    return None


def save(name, obj):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
    print('saved', name)


def num(x):
    try:
        return float(str(x).replace(',', '').replace('+', '').strip())
    except Exception:
        return None


def taiwan():
    rows = []
    t = get('https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL')
    if t:
        for x in json.loads(t):
            p, ch = num(x.get('ClosingPrice')), num(x.get('Change'))
            if p is None:
                continue
            rows.append({'c': x.get('Code'), 'n': x.get('Name'), 'm': '上市', 'o': num(x.get('OpeningPrice')), 'h': num(x.get('HighestPrice')),
                         'l': num(x.get('LowestPrice')), 'p': p, 'ch': ch, 'v': num(x.get('TradeVolume')), 'val': num(x.get('TradeValue'))})
    t = get('https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes')
    if t:
        for x in json.loads(t):
            p, ch = num(x.get('Close')), num(x.get('Change'))
            if p is None:
                continue
            rows.append({'c': x.get('SecuritiesCompanyCode'), 'n': x.get('CompanyName'), 'm': '上櫃', 'o': num(x.get('Open')), 'h': num(x.get('High')),
                         'l': num(x.get('Low')), 'p': p, 'ch': ch, 'v': num(x.get('TradingShares')), 'val': num(x.get('TransactionAmount'))})
    for r in rows:
        prev = (r['p'] - r['ch']) if r['ch'] is not None else None
        r['pc'] = round(r['ch'] / prev * 100, 2) if prev else None
    if rows:
        save('tw.json', {'t': int(time.time()), 'rows': rows})


CAL_ZH = {'CPI': '消費者物價指數 CPI', 'Core CPI': '核心 CPI', 'PPI': '生產者物價指數 PPI', 'Core PPI': '核心 PPI', 'Non-Farm Employment Change': '非農就業人數',
          'Unemployment Rate': '失業率', 'Federal Funds Rate': '聯準會利率決議', 'FOMC Statement': 'FOMC 聲明', 'FOMC Press Conference': 'FOMC 記者會',
          'FOMC Meeting Minutes': 'FOMC 會議紀要', 'Advance GDP q/q': 'GDP 初值（季增）', 'Prelim GDP q/q': 'GDP 修正值（季增）', 'Final GDP q/q': 'GDP 終值（季增）',
          'Retail Sales m/m': '零售銷售（月增）', 'Core Retail Sales m/m': '核心零售銷售（月增）', 'ISM Manufacturing PMI': 'ISM 製造業 PMI',
          'ISM Services PMI': 'ISM 服務業 PMI', 'Unemployment Claims': '初領失業救濟金人數', 'Core PCE Price Index m/m': '核心 PCE 物價（月增）',
          'JOLTS Job Openings': 'JOLTS 職缺', 'ADP Non-Farm Employment Change': 'ADP 就業人數', 'Average Hourly Earnings m/m': '平均時薪（月增）',
          'CB Consumer Confidence': '經評會消費者信心', 'Prelim UoM Consumer Sentiment': '密大消費者信心初值', 'Crude Oil Inventories': '原油庫存',
          'Main Refinancing Rate': '歐洲央行利率決議', 'BOJ Policy Rate': '日本央行利率決議', 'Official Bank Rate': '英國央行利率決議',
          'Flash Manufacturing PMI': '製造業 PMI 初值', 'Flash Services PMI': '服務業 PMI 初值', 'Building Permits': '營建許可', 'Housing Starts': '新屋開工',
          'Existing Home Sales': '成屋銷售', 'New Home Sales': '新屋銷售', 'Durable Goods Orders m/m': '耐久財訂單（月增）', 'Trade Balance': '貿易收支'}
CTRY = {'USD': '美國', 'EUR': '歐元區', 'GBP': '英國', 'JPY': '日本', 'CNY': '中國', 'AUD': '澳洲', 'CAD': '加拿大', 'CHF': '瑞士', 'NZD': '紐西蘭', 'All': '全球'}

CAL_W = [('Non-Farm Employment Change', '非農就業人數'), ('Unemployment Claims', '初領失業金人數'), ('Unemployment Rate', '失業率'), ('Unemployment Change', '失業人數變化'),
 ('Employment Change', '就業人數變化'), ('Average Hourly Earnings', '平均時薪'), ('JOLTS Job Openings', 'JOLTS 職缺數'), ('Challenger Job Cuts', '挑戰者裁員人數'),
 ('ADP Non-Farm Employment Change', 'ADP 就業人數'), ('Federal Funds Rate', '聯準會利率決議'), ('Cash Rate', '基準利率'), ('Official Bank Rate', '基準利率'), ('Main Refinancing Rate', '主要再融資利率'),
 ('Monetary Policy Statement', '貨幣政策聲明'), ('Press Conference', '記者會'), ('FOMC Meeting Minutes', 'FOMC 會議紀要'), ('FOMC Statement', 'FOMC 聲明'),
 ('Prelim UoM Inflation Expectations', '密大通膨預期（初值）'), ('Prelim UoM Consumer Sentiment', '密大消費者信心（初值）'), ('MI Inflation Gauge', '墨爾本通膨指標'),
 ('ISM Manufacturing Prices', 'ISM 製造業物價'), ('ISM Manufacturing PMI', 'ISM 製造業 PMI'), ('ISM Services PMI', 'ISM 服務業 PMI'), ('ISM Services Prices', 'ISM 服務業物價'),
 ('Non-Manufacturing PMI', '非製造業 PMI'), ('Manufacturing PMI', '製造業 PMI'), ('Services PMI', '服務業 PMI'), ('Construction PMI', '營建業 PMI'), ('Chicago PMI', '芝加哥 PMI'), ('Ivey PMI', 'Ivey 採購經理人指數'),
 ('Core PCE Price Index', '核心 PCE 物價指數'), ('PCE Price Index', 'PCE 物價指數'), ('Core CPI', '核心 CPI'), ('CPI', '消費者物價指數 CPI'), ('Core PPI', '核心 PPI'), ('PPI', '生產者物價指數 PPI'),
 ('Import Prices', '進口物價'), ('Export Prices', '出口物價'), ('Core Retail Sales', '核心零售銷售'), ('Retail Sales', '零售銷售'), ('Household Spending', '家庭支出'),
 ('Industrial Production', '工業生產'), ('Factory Orders', '工廠訂單'), ('Durable Goods Orders', '耐久財訂單'), ('Construction Spending', '營建支出'), ('Capital Spending', '資本支出'),
 ('Building Approvals', '建築許可'), ('Building Consents', '建築許可'), ('Building Permits', '建築許可'), ('Housing Starts', '新屋開工'), ('Existing Home Sales', '成屋銷售'), ('New Home Sales', '新屋銷售'),
 ('Pending Home Sales', '成屋簽約銷售'), ('Mortgage Approvals', '房貸核准件數'), ('Nationwide HPI', 'Nationwide 房價指數'), ('HPI', '房價指數'),
 ('Consumer Confidence', '消費者信心'), ('Business Confidence', '企業信心'), ('Economic Optimism', '經濟樂觀指數'), ('Economic Barometer', '經濟晴雨表'), ('Shop Price Index', '商店物價指數'),
 ('Trade Balance', '貿易收支'), ('Goods Trade Balance', '商品貿易收支'), ('Current Account', '經常帳'), ('Gov Budget Balance', '政府預算收支'), ('Overseas Trade Index', '海外貿易指數'),
 ('Labor Productivity', '勞動生產力'), ('Unit Labor Costs', '單位勞動成本'), ('Company Operating Profits', '企業營業利潤'), ('Private Sector Credit', '民間部門信貸'),
 ('Net Lending to Individuals', '個人淨借貸'), ('M4 Money Supply', 'M4 貨幣供給'), ('M2 Money Supply', 'M2 貨幣供給'), ('Monetary Base', '貨幣基數'),
 ('Commodity Prices', '商品價格'), ('GDT Price Index', '全球乳製品價格指數'), ('Total Vehicle Sales', '汽車總銷量'), ('Natural Gas Storage', '天然氣庫存'),
 ('Crude Oil Inventories', '原油庫存'), ('API Weekly Statistical Bulletin', 'API 每週原油庫存'), ('Bond Auction', '公債標售'), ('Parliamentary Election', '國會選舉'),
 ('OPEC-JMMC Meetings', 'OPEC 部長級監督委員會會議'), ('OPEC Meetings', 'OPEC 會議'), ('Bank Holiday', '銀行休市'), ('Final GDP', 'GDP 終值'), ('Prelim GDP', 'GDP 初值'), ('Advance GDP', 'GDP 初值'), ('GDP', '國內生產毛額 GDP'),
 ('Gov ', '總裁 '), ('ECB President', '歐洲央行總裁'), ('Fed Chair', '聯準會主席'), ('FOMC Member', 'FOMC 委員'), ('MPC Member', '英國央行委員'), ('Buba President', '德國央行總裁'),
 ('BOJ', '日本央行'), ('RBA', '澳洲央行'), ('RBNZ', '紐西蘭央行'), ('BOE', '英國央行'), ('BOC', '加拿大央行'), ('SNB', '瑞士央行'), ('ECB', '歐洲央行'), ('Speaks', '講話'),
 ('German ', '德國'), ('French ', '法國'), ('Italian ', '義大利'), ('Spanish ', '西班牙'), ('Flash Estimate', '（初值）'), ('Prelim ', '（初值）'), ('Final ', '（終值）'), ('Flash ', '（初值）'), ('Bowman', '鮑曼'), ('Breeden', '布里登'), ('Mann', '曼恩'), ('Pill', '皮爾'), ('Waller', '沃勒'), ('Williams', '威廉斯'), ('Jefferson', '傑佛遜'), ('Barr', '巴爾'), ('Cook', '庫克'), ('Schnabel', '施納貝爾'), ('Macklem', '麥克勒姆'), ('Monthly ', '每月'),
 ('m/m', '月增率'), ('q/q', '季增率'), ('y/y', '年增率'), ('q/y', '年增率'), ('10-y', '10 年期'), ('30-y', '30 年期'), ('5-y', '5 年期'), ('2-y', '2 年期'),
 ('Ueda', '植田和男'), ('Lagarde', '拉加德'), ('Powell', '鮑爾'), ('Bullock', '布洛克'), ('Nagel', '納格爾'), ('Bailey', '貝利'), ('RatingDog', 'RatingDog'), ('KOF', 'KOF'), ('ANZ', '澳紐銀行'),
 ('BRC', '英國零售協會'), ('Omdia', 'Omdia'), ('Challenger', '挑戰者'), ('RCM/TIPP', 'RCM/TIPP'), ('Chicago', '芝加哥')]


def zh_title(t):
    if t in CAL_ZH:
        return CAL_ZH[t]
    s = t
    for k, v in sorted(CAL_W, key=lambda kv: -len(kv[0])):
        if k in s:
            s = s.replace(k, '\x00' + v + '\x00')
    s = s.replace('\x00', ' ')
    s = re.sub(r'\s+', ' ', s).strip()
    for m in ('（初值）', '（終值）'):
        if m in s:
            s = re.sub(r'\s+', ' ', s.replace(m, ' ')).strip() + m
    return s


def calendar():
    t = get('https://nfs.faireconomy.media/ff_calendar_thisweek.json')
    if not t:
        return
    out = []
    for x in json.loads(t):
        title = x.get('title', '')
        zh = zh_title(title)
        out.append({'d': x.get('date'), 'c': x.get('country'), 'cz': CTRY.get(x.get('country'), x.get('country')), 'en': title, 'zh': zh,
                    'imp': {'High': 3, 'Medium': 2, 'Low': 1}.get(x.get('impact'), 0), 'f': x.get('forecast'), 'p': x.get('previous'), 'a': x.get('actual')})
    save('calendar.json', {'t': int(time.time()), 'rows': out})


def news():
    out = []
    for cat, tag in [('headline', '頭條'), ('bc', '加密貨幣'), ('wd_stock', '美股'), ('tw_stock', '台股'), ('forex', '外匯')]:
        t = get(f'https://api.cnyes.com/media/api/v1/newslist/category/{cat}?limit=30')
        if not t:
            continue
        try:
            for x in json.loads(t)['items']['data']:
                out.append({'id': x.get('newsId'), 'title': x.get('title'), 'sum': re.sub(r'<[^>]+>', '', x.get('summary') or '')[:160],
                            't': x.get('publishAt'), 'cat': tag, 'url': f"https://news.cnyes.com/news/id/{x.get('newsId')}"})
        except Exception as e:
            print('news parse', cat, e)
    seen, rows = set(), []
    for x in sorted(out, key=lambda z: -(z['t'] or 0)):
        if x['id'] in seen:
            continue
        seen.add(x['id'])
        rows.append(x)
    if rows:
        save('news.json', {'t': int(time.time()), 'rows': rows[:150]})


YH = [  # (自己的代號, Yahoo 代號, 名稱, 類別)
    ('2330', '2330.TW', '台積電', 'tw'), ('2317', '2317.TW', '鴻海', 'tw'), ('2303', '2303.TW', '聯電', 'tw'), ('2327', '2327.TW', '國巨', 'tw'),
    ('2454', '2454.TW', '聯發科', 'tw'), ('2308', '2308.TW', '台達電', 'tw'), ('2882', '2882.TW', '國泰金', 'tw'), ('2881', '2881.TW', '富邦金', 'tw'),
    ('0050', '0050.TW', '元大台灣50', 'tw'), ('00878', '00878.TW', '國泰永續高股息', 'tw'), ('00631L', '00631L.TW', '元大台灣50正2', 'tw'),
    ('0056', '0056.TW', '元大高股息', 'tw'), ('00919', '00919.TW', '群益台灣精選高息', 'tw'), ('TWII', '^TWII', '台灣加權指數', 'idx'),
    ('QQQ', 'QQQ', 'Invesco 那斯達克100 ETF', 'stk'), ('VOO', 'VOO', 'Vanguard S&P 500 ETF', 'stk'), ('SPY', 'SPY', 'SPDR S&P 500 ETF', 'stk'),
    ('QLD', 'QLD', 'ProShares 那斯達克100 兩倍', 'stk'), ('TSLL', 'TSLL', '特斯拉 兩倍做多', 'stk'), ('GGLL', 'GGLL', 'Google 兩倍做多', 'stk'),
    ('NVDL', 'NVDL', '輝達 兩倍做多', 'stk'), ('MSFU', 'MSFU', '微軟 兩倍做多', 'stk'), ('AMZU', 'AMZU', '亞馬遜 兩倍做多', 'stk'), ('SPCH', 'SPCH', 'SpaceX 兩倍做多', 'stk'),
    ('DXY', 'DX-Y.NYB', '美元指數', 'idx'), ('NDX', '^NDX', '那斯達克100 指數', 'idx'), ('SPX', '^GSPC', 'S&P 500 指數', 'idx'), ('VIX', '^VIX', '恐慌指數 VIX', 'idx'),
    ('MNQ', 'MNQ=F', '微型那斯達克期貨 MNQ', 'idx'), ('MES', 'MES=F', '微型標普期貨 MES', 'idx'), ('MGC', 'MGC=F', '微型黃金期貨 MGC', 'cmdty'),
    ('M2K', 'M2K=F', '微型羅素2000期貨', 'idx'), ('BTC1', 'BTC=F', 'CME 比特幣期貨', 'crypto'), ('NQ', 'NQ=F', '那斯達克期貨 NQ', 'idx'), ('ES', 'ES=F', '標普期貨 ES', 'idx'),
    ('GC', 'GC=F', '黃金期貨', 'cmdty'), ('CL', 'CL=F', '原油期貨', 'cmdty'),
    ('AUDNZD', 'AUDNZD=X', 'AUD / NZD', 'fx'), ('AUDCHF', 'AUDCHF=X', 'AUD / CHF', 'fx'), ('AUDCAD', 'AUDCAD=X', 'AUD / CAD', 'fx'), ('AUDJPY', 'AUDJPY=X', 'AUD / JPY', 'fx'),
    ('GBPJPY', 'GBPJPY=X', 'GBP / JPY', 'fx'), ('GBPCAD', 'GBPCAD=X', 'GBP / CAD', 'fx'), ('GBPNZD', 'GBPNZD=X', 'GBP / NZD', 'fx'), ('GBPAUD', 'GBPAUD=X', 'GBP / AUD', 'fx'),
    ('NZDUSD', 'NZDUSD=X', 'NZD / USD', 'fx'), ('EURAUD', 'EURAUD=X', 'EUR / AUD', 'fx'), ('NZDCHF', 'NZDCHF=X', 'NZD / CHF', 'fx'), ('USDTWD', 'TWD=X', 'USD / TWD', 'fx'), ('USDCNH', 'CNH=X', 'USD / CNH', 'fx'), ('USDHKD', 'HKD=X', 'USD / HKD', 'fx'),
    ('XAGUSD', 'SI=F', '白銀', 'cmdty'), ('USOIL', 'CL=F', '美國原油', 'cmdty')]


def yahoo():
    rows = []
    os.makedirs(os.path.join(OUT, 'yk'), exist_ok=True)
    for sid, ys, name, cat in YH:
        try:
            last = None
            for tf, rng, itv in (('1d', '5y', '1d'), ('1h', '90d', '60m')):
                t = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ys)}?range={rng}&interval={itv}', tries=2)
                if not t:
                    continue
                r = json.loads(t)['chart']['result'][0]
                q = r['indicators']['quote'][0]
                bars = []
                for i, ts in enumerate(r.get('timestamp') or []):
                    o, hh, l, c, v = (q[k][i] for k in ('open', 'high', 'low', 'close', 'volume'))
                    if None in (o, hh, l, c):
                        continue
                    bars.append([ts, round(o, 6), round(hh, 6), round(l, 6), round(c, 6), v or 0])
                with open(os.path.join(OUT, 'yk', f'{sid}_{tf}.json'), 'w') as f:
                    json.dump(bars, f, separators=(',', ':'))
                if tf == '1d':
                    last = (r['meta'], bars)
                time.sleep(0.3)
            if last:
                m, bars = last
                p = m.get('regularMarketPrice') or (bars[-1][4] if bars else None)
                pc = m.get('chartPreviousClose') if len(bars) < 2 else bars[-2][4]
                rows.append({'s': sid, 'n': name, 'cat': cat, 'p': p, 'o24': pc, 'hi': m.get('regularMarketDayHigh'), 'lo': m.get('regularMarketDayLow'),
                             'v': (m.get('regularMarketVolume') or 0) * (p or 0), 'cur': m.get('currency'), 't': m.get('regularMarketTime')})
        except Exception as e:
            print('yahoo fail', sid, e)
    if rows:
        save('yh.json', {'t': int(time.time()), 'rows': rows})


UST = (('US03M', '3 Mo', '美國 3 個月期公債殖利率'), ('US02Y', '2 Yr', '美國 2 年期公債殖利率'), ('US05Y', '5 Yr', '美國 5 年期公債殖利率'),
       ('US10Y', '10 Yr', '美國 10 年期公債殖利率'), ('US30Y', '30 Yr', '美國 30 年期公債殖利率'))


def treasury():
    """美債殖利率：美國財政部每日公布（收盤後資料），存 data/ust/<代號>.json（[秒, 殖利率]）與 list.json。"""
    t = get('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/all/all?type=daily_treasury_yield_curve&field_tdr_date_value=all&page&_format=csv')
    if not t or not t.startswith('Date'):
        print('treasury: no data')
        return
    import csv, io
    rd = list(csv.reader(io.StringIO(t)))
    hdr = rd[0]
    ser = {s: [] for s, _, _ in UST}
    for r in rd[1:]:
        try:
            m, d, y = (int(x) for x in r[0].split('/'))
            ts = int(datetime.datetime(y, m, d, tzinfo=datetime.timezone.utc).timestamp())
        except Exception:
            continue
        for s, col, _ in UST:
            if col in hdr:
                v = num(r[hdr.index(col)]) if hdr.index(col) < len(r) else None
                if v is not None:
                    ser[s].append([ts, v])
    for s in ser:
        ser[s].sort()
    a, b = dict(ser['US10Y']), dict(ser['US02Y'])
    ser['US10Y2Y'] = [[ts, round(a[ts] - b[ts], 2)] for ts in sorted(set(a) & set(b))]
    names = {s: n for s, _, n in UST}
    names['US10Y2Y'] = '美債 10 年減 2 年利差（負的＝倒掛）'
    os.makedirs(os.path.join(OUT, 'ust'), exist_ok=True)
    rows = []
    for s, v in ser.items():
        if len(v) < 2:
            continue
        with open(os.path.join(OUT, 'ust', s + '.json'), 'w') as f:
            json.dump(v, f, separators=(',', ':'))
        rows.append({'s': s, 'n': names[s], 'p': v[-1][1], 'o24': v[-2][1], 'd': v[-1][0]})
    if rows:
        save('ust/list.json', {'t': int(time.time()), 'rows': rows})


if __name__ == '__main__':
    for fn in (news, calendar, taiwan, yahoo, treasury):
        try:
            fn()
        except Exception as e:
            print('fail', fn.__name__, e)
