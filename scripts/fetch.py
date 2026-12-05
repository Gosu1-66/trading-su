"""Trading SU 資料排程：抓台股、經濟日曆、新聞、13F 大師持倉，存成 data/*.json。
只用 Python 標準函式庫，給 GitHub Actions 每小時跑一次。"""
import json, os, re, time, datetime, urllib.request, xml.etree.ElementTree as ET

OUT = os.path.join(os.path.dirname(__file__), '..', 'data')
os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (compatible; TradingSU/1.0)', 'Accept': 'application/json,text/xml,*/*'}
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


def calendar():
    t = get('https://nfs.faireconomy.media/ff_calendar_thisweek.json')
    if not t:
        return
    out = []
    for x in json.loads(t):
        title = x.get('title', '')
        zh = CAL_ZH.get(title) or next((v for k, v in CAL_ZH.items() if title.startswith(k)), '')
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


GURUS = [('巴菲特 Warren Buffett', '波克夏 Berkshire Hathaway', 1067983), ('麥可·貝瑞 Michael Burry', 'Scion Asset Management', 1649339),
         ('比爾·艾克曼 Bill Ackman', 'Pershing Square', 1336528), ('瑞·達利歐 Ray Dalio', '橋水 Bridgewater', 1350694),
         ('索羅斯 George Soros', 'Soros Fund Management', 1029160), ('大衛·泰珀 David Tepper', 'Appaloosa', 1656456),
         ('賽斯·卡拉曼 Seth Klarman', 'Baupost Group', 1061768), ('丹·勒布 Dan Loeb', 'Third Point', 1040273),
         ('大衛·安宏 David Einhorn', 'Greenlight Capital', 1079114), ('卡爾·伊坎 Carl Icahn', 'Icahn Enterprises', 921669),
         ('德魯肯米勒 Stanley Druckenmiller', 'Duquesne Family Office', 1536411), ('凱西·伍德 Cathie Wood', 'ARK Invest', 1697748),
         ('李錄 Li Lu', 'Himalaya Capital', 1709323), ('莫尼什·帕伯萊 Mohnish Pabrai', 'Dalal Street', 1549575),
         ('比爾·蓋茲 Bill Gates', 'Gates Foundation Trust', 1166559), ('泰瑞·史密斯 Terry Smith', 'Fundsmith', 1569205),
         ('霍華·馬克斯 Howard Marks', 'Oaktree Capital', 949509), ('切斯·柯爾曼 Chase Coleman', 'Tiger Global', 1167483),
         ('史蒂芬·曼德爾 Stephen Mandel', 'Lone Pine Capital', 1061165), ('菲利普·拉方特 Philippe Laffont', 'Coatue Management', 1135730),
         ('安德烈亞斯·哈弗曼 Andreas Halvorsen', 'Viking Global', 1103804), ('查克·阿克雷 Chuck Akre', 'Akre Capital', 1112520),
         ('湯瑪斯·羅素 Tom Russo', 'Gardner Russo & Quinn', 860643), ('尼爾森·佩爾茲 Nelson Peltz', 'Trian Fund', 1345471),
         ('傑夫·史密斯 Jeff Smith', 'Starboard Value', 1517137), ('布魯斯·伯科維茨 Bruce Berkowitz', 'Fairholme', 1056831),
         ('吉姆·西蒙斯 Jim Simons', '文藝復興 Renaissance', 1037389), ('肯·格里芬 Ken Griffin', 'Citadel Advisors', 1423053),
         ('保羅·辛格 Paul Singer', 'Elliott Investment', 1791786), ('格倫·格林伯格 Glenn Greenberg', 'Brave Warrior', 1553733)]


def holdings_of(cik, acc):
    folder = f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-", "")}/'
    idx = get(folder + 'index.json')
    if not idx:
        return None
    files = [f['name'] for f in json.loads(idx)['directory']['item']]
    xmls = [f for f in files if f.lower().endswith('.xml') and 'primary' not in f.lower()]
    if not xmls:
        return None
    time.sleep(0.25)
    raw = get(folder + xmls[0])
    if not raw:
        return None
    raw = re.sub(r'\sxmlns(:\w+)?="[^"]+"', '', raw)
    raw = re.sub(r'<(/?)\w+:', r'<\1', raw)
    root = ET.fromstring(raw.encode('utf-8'))
    agg = {}
    for it in root.iter('infoTable'):
        if (it.findtext('putCall') or '').strip():
            continue
        name = (it.findtext('nameOfIssuer') or '').strip()
        cusip = (it.findtext('cusip') or '').strip()
        val = num(it.findtext('value')) or 0
        sh = num(it.findtext('shrsOrPrnAmt/sshPrnamt')) or 0
        a = agg.setdefault(cusip, {'n': name, 'cu': cusip, 'v': 0, 'sh': 0})
        a['v'] += val
        a['sh'] += sh
    return agg


def gurus():
    old = {}
    try:
        with open(os.path.join(OUT, '13f.json'), encoding='utf-8') as f:
            old = {g['cik']: g for g in json.load(f)['rows']}
    except Exception:
        pass
    rows = []
    fails = 0
    for zh, fund, cik in GURUS:
        try:
            t = get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json')
            time.sleep(0.25)
            if not t:
                fails += 1
                if fails >= 3 and not rows:
                    print('SEC 無法連線，放棄這次')
                    break
                continue
            f = json.loads(t)['filings']['recent']
            idx = [i for i, x in enumerate(f['form']) if x in ('13F-HR', '13F-HR/A')]
            if not idx:
                continue
            i0 = idx[0]
            prev_i = next((i for i in idx[1:] if f['reportDate'][i] != f['reportDate'][i0]), None)
            if cik in old and old[cik].get('acc') == f['accessionNumber'][i0]:
                rows.append(old[cik])
                print('unchanged', fund)
                continue
            cur = holdings_of(cik, f['accessionNumber'][i0])
            if not cur:
                continue
            prev = holdings_of(cik, f['accessionNumber'][prev_i]) if prev_i is not None else None
            tot = sum(a['v'] for a in cur.values()) or 1
            hs = sorted(cur.values(), key=lambda a: -a['v'])
            out = []
            for a in hs[:40]:
                chg = '新增'
                if prev is not None and a['cu'] in prev:
                    p = prev[a['cu']]['sh'] or 0
                    chg = '加碼' if a['sh'] > p * 1.01 else '減碼' if a['sh'] < p * 0.99 else '不變'
                elif prev is None:
                    chg = ''
                out.append({'n': a['n'], 'cu': a['cu'], 'w': round(a['v'] / tot * 100, 2), 'v': a['v'], 'sh': a['sh'], 'chg': chg})
            sold = [prev[c]['n'] for c in (prev or {}) if c not in cur][:20]
            rows.append({'cik': cik, 'zh': zh, 'fund': fund, 'acc': f['accessionNumber'][i0], 'date': f['reportDate'][i0], 'filed': f['filingDate'][i0],
                         'total': tot, 'count': len(cur), 'h': out, 'sold': sold})
            print('ok', fund, len(cur))
        except Exception as e:
            print('guru fail', fund, e)
            if cik in old:
                rows.append(old[cik])
    if rows:
        save('13f.json', {'t': int(time.time()), 'rows': rows})


if __name__ == '__main__':
    hour = datetime.datetime.utcnow().hour
    for fn in (news, calendar, taiwan):
        try:
            fn()
        except Exception as e:
            print('fail', fn.__name__, e)
    if hour in (21, 22) or not os.path.exists(os.path.join(OUT, '13f.json')) or os.environ.get('FORCE_13F'):
        try:
            gurus()
        except Exception as e:
            print('fail gurus', e)
