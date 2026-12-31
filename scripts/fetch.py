"""Trading SU 資料排程：抓台股、經濟日曆、新聞、13F 大師持倉，存成 data/*.json。
只用 Python 標準函式庫，給 GitHub Actions 每小時跑一次。"""
import json, os, re, time, datetime, urllib.request, urllib.parse, xml.etree.ElementTree as ET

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

STK_ZH = {'ALPHABET': 'Google 母公司 Alphabet', 'META PLATFORMS': 'Meta（臉書）', 'AMAZON': '亞馬遜', 'TAIWAN SEMICONDUCTOR': '台積電 ADR', 'MICROSOFT': '微軟', 'NVIDIA': '輝達',
 'VISA': 'Visa', 'APPLE': '蘋果', 'BROADCOM': '博通', 'MICRON': '美光', 'INTEL': '英特爾', 'BERKSHIRE': '波克夏', 'UBER': 'Uber', 'LAM RESEARCH': '科林研發',
 'ADVANCED MICRO': 'AMD 超微', 'APPLIED MATLS': '應用材料', 'APPLIED MATERIALS': '應用材料', 'SPACE EXPLORATION': 'SpaceX', 'MASTERCARD': '萬事達卡', 'SPDR S&P 500': 'S&P 500 ETF（SPY）',
 'ISHARES': 'iShares ETF', 'SEAGATE': '希捷', 'SEA LTD': 'Sea（蝦皮母公司）', 'COUPANG': 'Coupang 酷澎', 'TESLA': '特斯拉', 'ETSY': 'Etsy', 'BANK OF AMER': '美國銀行',
 'CHEVRON': '雪佛龍', 'MOODYS': '穆迪', 'KRAFT HEINZ': '卡夫亨氏', 'LENNAR': 'Lennar 建商', 'VERISIGN': 'VeriSign', 'MOLINA': 'Molina 醫療', 'BROOKFIELD': '布魯克菲爾德',
 'RESTAURANT BRANDS': '餐飲品牌國際（漢堡王）', 'NEWMONT': '紐蒙特礦業', 'ORACLE': '甲骨文', 'ASML': '艾司摩爾', 'COREWEAVE': 'CoreWeave', 'ELEVANCE': 'Elevance 醫療',
 'HONEYWELL': '漢威聯合', 'BLOCK INC': 'Block（Square）', 'SHOPIFY': 'Shopify', 'TRANSOCEAN': 'Transocean 鑽油', 'FEDEX': '聯邦快遞', 'DANAHER': '丹納赫',
 'PROCTER': '寶僑 P&G', 'GE VERNOVA': 'GE Vernova', 'GE AEROSPACE': 'GE 航太', 'SALESFORCE': 'Salesforce', 'EQUINIX': 'Equinix', 'JPMORGAN': '摩根大通', 'AMERICAN EXPRESS': '美國運通',
 'COCA COLA': '可口可樂', 'OCCIDENTAL': '西方石油', 'CHUBB': '安達保險 Chubb', 'DELTA AIR': '達美航空', 'DAVITA': 'DaVita 洗腎', 'SIRIUSXM': '天狼星 XM', 'KROGER': '克羅格超市',
 'ALLY FINL': 'Ally 金融', 'NEW YORK TIMES': '紐約時報', 'LULULEMON': 'Lululemon', 'APPLOVIN': 'AppLovin', 'SHELL': '殼牌', 'VANGUARD': 'Vanguard ETF', 'QUALCOMM': '高通',
 'PETROLEO BRASILEIRO': '巴西石油', 'PG&E': '太平洋瓦電', 'ZSCALER': 'Zscaler', 'RIVIAN': 'Rivian', 'ALNYLAM': 'Alnylam 製藥', 'JD.COM': '京東', 'ALIBABA': '阿里巴巴',
 'BOEING': '波音', 'BAIDU': '百度', 'PDD': '拼多多', 'UNION PAC': '聯合太平洋鐵路', 'CME GROUP': '芝商所', 'CAPITAL ONE': '第一資本', 'SPDR GOLD': '黃金 ETF（GLD）',
 'VIATRIS': '暉致', 'STMICROELECTRONICS': '意法半導體', 'BARRICK': '巴里克黃金', 'AGNICO': 'Agnico 礦業', 'NETFLIX': '網飛', 'ELI LILLY': '禮來', 'LILLY': '禮來',
 'UNITEDHEALTH': '聯合健康', 'JOHNSON & JOHNSON': '嬌生', 'WALMART': '沃爾瑪', 'COSTCO': '好市多', 'HOME DEPOT': '家得寶', 'PALANTIR': 'Palantir', 'ADOBE': 'Adobe',
 'BOOKING': 'Booking', 'NIKE': 'Nike', 'STARBUCKS': '星巴克', 'DISNEY': '迪士尼', 'WALT DISNEY': '迪士尼', 'PFIZER': '輝瑞', 'MERCK': '默克', 'ABBVIE': '艾伯維',
 'EXXON': '埃克森美孚', 'CITIGROUP': '花旗', 'WELLS FARGO': '富國銀行', 'GOLDMAN': '高盛', 'MORGAN STANLEY': '摩根士丹利', 'S&P GLOBAL': '標普全球', 'CONSTELLATION': 'Constellation',
 'NATERA': 'Natera', 'WATERS': 'Waters', 'TORM': 'TORM 航運', 'WARRIOR MET': 'Warrior 煤礦', 'PHILLIPS 66': 'Phillips 66 煉油', 'ICAHN': '伊坎企業', 'ST JOE': 'St. Joe 地產',
 'ICON PUB': 'ICON 臨床研究', 'GREEN BRICK': 'Green Brick 建商', 'CAESARS': '凱薩娛樂', 'FOX CORP': '福斯', 'NEWS CORP': '新聞集團', 'TKO': 'TKO（UFC/WWE）', 'LIVE NATION': 'Live Nation'}


def stk_zh(n):
    u = n.upper()
    for k in sorted(STK_ZH, key=len, reverse=True):
        if u.startswith(k) or (' ' + k) in (' ' + u):
            return STK_ZH[k]
    return ''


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
    raw = re.sub(r'\s[\w.-]+:[\w.-]+=("[^"]*"|\'[^\']*\')', '', raw)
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
            if cik in old and old[cik].get('acc') == f['accessionNumber'][i0] and old[cik]['h'] and 'z' in old[cik]['h'][0]:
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
                out.append({'n': a['n'], 'z': stk_zh(a['n']), 'cu': a['cu'], 'w': round(a['v'] / tot * 100, 2), 'v': a['v'], 'sh': a['sh'], 'chg': chg})
            sold = [stk_zh(prev[c]['n']) or prev[c]['n'] for c in (prev or {}) if c not in cur][:20]
            rows.append({'cik': cik, 'zh': zh, 'fund': fund, 'acc': f['accessionNumber'][i0], 'date': f['reportDate'][i0], 'filed': f['filingDate'][i0],
                         'total': tot, 'count': len(cur), 'h': out, 'sold': sold})
            print('ok', fund, len(cur))
        except Exception as e:
            print('guru fail', fund, e)
            if cik in old:
                rows.append(old[cik])
    if rows:
        save('13f.json', {'t': int(time.time()), 'rows': rows})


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
    hour = datetime.datetime.utcnow().hour
    for fn in (news, calendar, taiwan, yahoo, treasury):
        try:
            fn()
        except Exception as e:
            print('fail', fn.__name__, e)
    if hour in (21, 22) or not os.path.exists(os.path.join(OUT, '13f.json')) or os.environ.get('FORCE_13F'):
        try:
            gurus()
        except Exception as e:
            print('fail gurus', e)
