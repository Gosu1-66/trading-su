"""名人持股（企業家）：從美國證管會 SEC 的 Form 3/4/5 內部人申報，算出每位創辦人／執行長目前持有自家公司多少股，
再乘上 Yahoo 的最新股價，得到即時市值。

輸出到 sys.argv[1] 目錄：
  insider.json   每位名人：持股數、最新股價、昨收、最新申報日、申報連結
  f4cache.json   已讀過的申報快取（每份只讀一次）
資料全部來自 SEC 正式申報與交易所報價，沒有手填數字。
"""
import json, os, sys, time, urllib.request, xml.etree.ElementTree as ET

OUT = sys.argv[1] if len(sys.argv) > 1 else 'insider'
SEC = {'User-Agent': os.environ.get('SEC_UA') or 'TradingSU Research tradingsu.app@gmail.com', 'Accept-Encoding': 'identity'}
WEB = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36', 'Accept': 'application/json'}

# (代號, 中文名, 公司中文名, 職稱, 公司 SEC CIK, 股票代號, 申報人姓名必須包含的字)
PEOPLE = [
    ('musk', '伊隆・馬斯克', '特斯拉', '執行長', 1318605, 'TSLA', 'MUSK'),
    ('huang', '黃仁勳', '輝達', '執行長', 1045810, 'NVDA', 'HUANG JEN'),
    ('zuckerberg', '馬克・祖克柏', 'Meta', '執行長', 1326801, 'META', 'ZUCKERBERG'),
    ('bezos', '傑夫・貝佐斯', '亞馬遜', '創辦人', 1018724, 'AMZN', 'BEZOS'),
    ('ellison', '賴瑞・艾利森', '甲骨文', '創辦人', 1341439, 'ORCL', 'ELLISON LAWRENCE'),
    ('page', '賴瑞・佩吉', 'Alphabet 谷歌', '創辦人', 1652044, 'GOOGL', 'PAGE LAWRENCE'),
    ('brin', '謝爾蓋・布林', 'Alphabet 谷歌', '創辦人', 1652044, 'GOOGL', 'BRIN SERGEY'),
    ('pichai', '桑德・皮查伊', 'Alphabet 谷歌', '執行長', 1652044, 'GOOGL', 'PICHAI'),
    ('dell', '麥可・戴爾', '戴爾', '執行長', 1571996, 'DELL', 'DELL MICHAEL'),
    ('cook', '提姆・庫克', '蘋果', '執行長', 320193, 'AAPL', 'COOK TIMOTHY'),
    ('nadella', '薩蒂亞・納德拉', '微軟', '執行長', 789019, 'MSFT', 'NADELLA'),
    ('lisasu', '蘇姿丰', '超微 AMD', '執行長', 2488, 'AMD', 'SU LISA'),
    ('karp', '亞歷克斯・卡普', 'Palantir', '執行長', 1321655, 'PLTR', 'KARP'),
    ('thiel', '彼得・提爾', 'Palantir', '共同創辦人', 1321655, 'PLTR', 'THIEL'),
    ('saylor', '麥可・塞勒', 'Strategy', '執行董事長', 1050446, 'MSTR', 'SAYLOR'),
    ('armstrong', '布萊恩・阿姆斯壯', 'Coinbase', '執行長', 1679788, 'COIN', 'ARMSTRONG BRIAN'),
    ('dimon', '傑米・戴蒙', '摩根大通', '執行長', 19617, 'JPM', 'DIMON'),
    ('hastings', '里德・哈斯廷斯', 'Netflix', '共同創辦人', 1065280, 'NFLX', 'HASTINGS'),
]
FORMS = {'3', '4', '5', '3/A', '4/A', '5/A'}
MAX_AGE = 3 * 365 * 86400  # 只看三年內的申報


def get(url, hd, raw=False, tries=3):
    for i in range(tries):
        try:
            time.sleep(0.15)
            with urllib.request.urlopen(urllib.request.Request(url, headers=hd), timeout=20) as r:
                b = r.read()
                return b if raw else json.loads(b.decode())
        except Exception as e:
            print('retry', url, e)
            time.sleep(1.5 * (i + 1))
    return None


def tx(n, path):
    x = n.find(path)
    return (x.text or '').strip() if x is not None and x.text else ''


def num(s):
    try:
        return float(s)
    except Exception:
        return None


def parse(b):
    """讀一份 Form 3/4/5 XML：回傳 申報人姓名清單、每條持股線的「申報後股數」。"""
    root = ET.fromstring(b)
    owners = [tx(o, 'reportingOwnerId/rptOwnerName').upper() for o in root.findall('reportingOwner')]
    lines = {}

    def add(n, deriv):
        title = tx(n, 'securityTitle/value')
        tl = title.lower()
        if deriv:
            # 只算「B 股普通股」這種可 1:1 轉換的普通股；選擇權、限制股等未到手的不算
            if 'class b' not in tl or any(w in tl for w in ('option', 'restricted', 'unit', 'warrant', 'right')):
                return
            p = num(tx(n, 'conversionOrExercisePrice/value'))
            if p:
                return
        elif not any(w in tl for w in ('common', 'capital stock', 'ordinary', 'class a', 'class c')):
            return
        sh = num(tx(n, 'postTransactionAmounts/sharesOwnedFollowingTransaction/value'))
        if sh is None:
            return
        di = tx(n, 'ownershipNature/directOrIndirectOwnership/value') or 'D'
        nat = tx(n, 'ownershipNature/natureOfOwnership/value')
        key = '|'.join([title.strip().lower(), di, nat.strip().lower()])
        lines[key] = sh  # 同一份申報內，後面的交易列才是最後的股數

    for tag, d in (('nonDerivativeTable', False), ('derivativeTable', True)):
        t = root.find(tag)
        if t is None:
            continue
        for n in t:
            add(n, d)
    return owners, lines


def quote(tk):
    d = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{tk}?range=5d&interval=1d', WEB)
    try:
        m = d['chart']['result'][0]['meta']
        return m.get('regularMarketPrice'), m.get('chartPreviousClose') or m.get('previousClose'), m.get('regularMarketTime')
    except Exception:
        return None, None, None


def main():
    os.makedirs(OUT, exist_ok=True)
    cp = os.path.join(OUT, 'f4cache.json')
    try:
        cache = json.load(open(cp))
    except Exception:
        cache = {}
    now = time.time()
    subs = {}
    for cik in dict.fromkeys(p[4] for p in PEOPLE):
        d = get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json', SEC)
        if not d:
            continue
        r = d['filings']['recent']
        subs[cik] = [(a, f, fd, doc) for f, a, fd, doc in zip(r['form'], r['accessionNumber'], r['filingDate'], r['primaryDocument'])
                     if f in FORMS and now - time.mktime(time.strptime(fd, '%Y-%m-%d')) < MAX_AGE]
        print('issuer', cik, len(subs[cik]), 'insider filings')
        for acc, f, fd, doc in subs[cik]:
            if acc in cache:
                continue
            if time.time() - now > 18 * 60:  # 每次最多讀 18 分鐘，剩下的下次再讀
                break
            fn = doc.split('/')[-1]
            b = get(f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-", "")}/{fn}', SEC, raw=True)
            if not b:
                continue
            try:
                o, ln = parse(b)
                cache[acc] = {'o': o, 'l': ln}
            except Exception as e:
                print('bad xml', acc, e)
                cache[acc] = {'o': [], 'l': {}}
        json.dump(cache, open(cp, 'w'), separators=(',', ':'))

    out = []
    for key, zhn, co, role, cik, tk, must in PEOPLE:
        lines, last = {}, None
        for acc, f, fd, doc in subs.get(cik, []):  # 新 → 舊
            c = cache.get(acc)
            if not c or not any(must in o for o in c['o']):
                continue
            if not last:
                last = {'acc': acc, 'filed': fd, 'form': f}
            for k, v in c['l'].items():
                lines.setdefault(k, v)  # 只保留每條持股線最新的數字
        sh = sum(lines.values())
        if not last or sh <= 0:
            print('skip', key, last)
            continue
        px, pc, pt = quote(tk)
        if not px:
            print('no price', tk)
            continue
        out.append({'k': key, 'n': zhn, 'co': co, 'role': role, 'tk': tk, 'cik': cik, 'sh': round(sh), 'lines': len(lines),
                    'px': px, 'pc': pc, 'pt': pt, 'filed': last['filed'], 'form': last['form'], 'acc': last['acc']})
        print('ok', key, tk, round(sh), round(sh * px / 1e9, 1), 'B')
    json.dump({'t': int(now), 'p': out}, open(os.path.join(OUT, 'insider.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print('done', len(out))


main()
