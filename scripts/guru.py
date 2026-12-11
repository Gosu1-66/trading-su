"""大師持倉：從美國證管會（SEC）抓各基金最新兩季的 13F 申報，整理成 guru.json。

輸出到 sys.argv[1] 目錄：
  guru.json      每位大師：最新一季總值、檔數、前 50 大持股、與上一季比較的變化
  cusip.json     CUSIP → 股票代號 的快取（用 OpenFIGI 查，查過就不再查）
資料全部來自 SEC 正式申報，沒有任何手填數字。
SEC 要求 User-Agent 帶聯絡方式：在 GitHub 的 Secrets 設 SEC_UA（例如「Trading SU 你的信箱」）。
"""
import ast, json, os, sys, time, urllib.request, xml.etree.ElementTree as ET

OUT = sys.argv[1] if len(sys.argv) > 1 else 'guru'
UA = {'User-Agent': os.environ.get('SEC_UA') or 'TradingSU Research tradingsu.app@gmail.com', 'Accept-Encoding': 'identity'}

# (代號, 中文名, 機構中文名, SEC CIK, SEC 名稱必須包含的字, 分類, 國家)
FILERS = [
    ('buffett', '巴菲特', '波克夏・海瑟威', 1067983, 'BERKSHIRE', '投資人', '美國'),
    ('ackman', '比爾・艾克曼', '潘興廣場', 1336528, 'PERSHING', '投資人', '美國'),
    ('dalio', '瑞・達利歐', '橋水基金', 1350694, 'BRIDGEWATER', '機構', '美國'),
    ('druckenmiller', '史丹利・卓肯米勒', '杜肯家族辦公室', 1536411, 'DUQUESNE', '投資人', '美國'),
    ('soros', '喬治・索羅斯', '索羅斯基金管理', 1029160, 'SOROS', '投資人', '美國'),
    ('wood', '凱西・伍德', '方舟投資 ARK', 1697748, 'ARK INVEST', '投資人', '美國'),
    ('icahn', '卡爾・伊坎', '伊坎', 921669, 'ICAHN', '投資人', '美國'),
    ('tepper', '大衛・泰珀', '阿帕盧薩', 1656456, 'APPALOOSA', '投資人', '美國'),
    ('cohen', '史蒂夫・柯恩', 'Point72', 1603466, 'POINT72', '機構', '美國'),
    ('griffin', '肯・格里芬', 'Citadel', 1423053, 'CITADEL', '機構', '美國'),
    ('simons', '文藝復興科技', '詹姆斯・西蒙斯創立', 1037389, 'RENAISSANCE', '機構', '美國'),
    ('sundheim', '丹・桑德海姆', 'D1 資本', 1747057, 'D1 CAPITAL', '機構', '美國'),
    ('coleman', '蔡斯・科爾曼', '老虎環球', 1167483, 'TIGER GLOBAL', '機構', '美國'),
    ('mandel', '史蒂芬・曼德爾', '孤松資本 Lone Pine', 1061165, 'LONE PINE', '機構', '美國'),
    ('laffont', '菲利普・拉豐', 'Coatue', 1135730, 'COATUE', '機構', '美國'),
    ('halvorsen', '安德烈亞斯・哈沃森', '維京環球', 1103804, 'VIKING', '機構', '美國'),
    ('loeb', '丹尼爾・勒布', 'Third Point', 1040273, 'THIRD POINT', '投資人', '美國'),
    ('peltz', '尼爾森・佩爾茲', 'Trian', 1345471, 'TRIAN', '投資人', '美國'),
    ('marks', '霍華・馬克斯', '橡樹資本', 949509, 'OAKTREE', '投資人', '美國'),
    ('klarman', '賽斯・克拉曼', 'Baupost', 1061768, 'BAUPOST', '投資人', '美國'),
    ('lilu', '李錄', '喜馬拉雅資本', 1709323, 'HIMALAYA', '投資人', '美國'),
    ('pabrai', '莫尼許・帕伯萊', 'Dalal Street', 1549575, 'DALAL', '投資人', '美國'),
    ('akre', '查克・阿克雷', 'Akre Capital', 1112520, 'AKRE', '投資人', '美國'),
    ('berkowitz', '布魯斯・伯克維茲', 'Fairholme', 1056831, 'FAIRHOLME', '投資人', '美國'),
    ('gayner', '湯姆・蓋納', '馬克爾', 1096343, 'MARKEL', '投資人', '美國'),
    ('paulson', '約翰・鮑爾森', 'Paulson & Co.', 1035674, 'PAULSON', '投資人', '美國'),
    ('gates', '比爾・蓋茲', '蓋茲基金會信託', 1166559, 'GATES', '機構', '美國'),
    ('nvidia', '輝達公司', '輝達（公司自身投資）', 1045810, 'NVIDIA', '公司', '美國'),
    ('duan', '段永平', 'H&H 國際投資', 1759760, 'H&H', '投資人', '中國'),
    ('hohn', '克里斯・霍恩', 'TCI 兒童投資基金', 1647251, 'TCI', '投資人', '英國'),
    ('smith', '泰瑞・史密斯', 'Fundsmith', 1569205, 'FUNDSMITH', '投資人', '英國'),
    ('watsa', '普雷姆・瓦薩', 'Fairfax', 915191, 'FAIRFAX', '投資人', '加拿大'),
    ('burry', '麥可・貝瑞', 'Scion 資產管理', 1649339, 'SCION', '投資人', '美國'),
]


def _load_zh():
    # 沿用 fetch.py 裡的「英文公司名 → 中文名」對照表
    try:
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fetch.py'), encoding='utf-8').read()
        for nd in ast.parse(src).body:
            if isinstance(nd, ast.Assign) and any(getattr(t, 'id', '') == 'STK_ZH' for t in nd.targets):
                return ast.literal_eval(nd.value)
    except Exception as e:
        print('zh map fail', e)
    return {}


STK_ZH = _load_zh()


def zh(n):
    u = (n or '').upper()
    for k in sorted(STK_ZH, key=len, reverse=True):
        if u.startswith(k) or (' ' + k) in (' ' + u):
            return STK_ZH[k]
    return ''


def get(url, tries=4, raw=False):
    for i in range(tries):
        try:
            time.sleep(0.15)  # SEC 規定每秒最多 10 次
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                b = r.read()
                return b if raw else json.loads(b.decode())
        except Exception as e:
            print('retry', url, e)
            time.sleep(1.5 * (i + 1))
    return None


def latest_13f(cik, n=2):
    d = get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json')
    if not d:
        return '', []
    rec = d['filings']['recent']
    out, seen = [], set()
    for f, acc, fd, rd in zip(rec['form'], rec['accessionNumber'], rec['filingDate'], rec['reportDate']):
        if f != '13F-HR' or rd in seen:  # 只取原始申報，同一季只取最新一份
            continue
        seen.add(rd)
        out.append({'acc': acc, 'filed': fd, 'period': rd})
        if len(out) >= n:
            break
    return d.get('name', ''), out


def strip(tag):
    return tag.split('}', 1)[-1]


def info_table(cik, acc):
    """讀 13F 的持股明細 XML。"""
    base = f'https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace("-", "")}/'
    idx = get(base + 'index.json')
    if not idx:
        return None
    names = [x['name'] for x in idx['directory']['item'] if x['name'].lower().endswith('.xml')]
    names = [x for x in names if x.lower() != 'primary_doc.xml'] or names
    for nm in names:
        b = get(base + nm, raw=True)
        if not b:
            continue
        try:
            root = ET.fromstring(b)
        except Exception:
            continue
        rows = []
        for it in root.iter():
            if strip(it.tag) != 'infoTable':
                continue
            r = {}
            for c in it.iter():
                t = strip(c.tag)
                if t in ('nameOfIssuer', 'titleOfClass', 'cusip', 'value', 'putCall', 'sshPrnamt', 'sshPrnamtType'):
                    r[t] = (c.text or '').strip()
            if r.get('cusip'):
                rows.append(r)
        if rows:
            return rows
    return None


def summarize(rows):
    """依 CUSIP 合併；股票部位與選擇權分開。回傳 (股票部位dict, 選擇權總值, 全部總值)。"""
    vals = []
    for r in rows:
        try:
            vals.append((r, float(r.get('value') or 0), float(r.get('sshPrnamt') or 0)))
        except Exception:
            pass
    # 舊式申報以「千美元」為單位：若多數持股的每股價值不到 1 美元，就乘 1000
    ratios = sorted(v / s for r, v, s in vals if s > 0 and not r.get('putCall') and r.get('sshPrnamtType', 'SH') == 'SH')
    mult = 1000 if ratios and ratios[len(ratios) // 2] < 1 else 1
    eq, opt, tot = {}, 0.0, 0.0
    for r, v, s in vals:
        v *= mult
        tot += v
        if r.get('putCall'):
            opt += v
            continue
        c = r['cusip'].upper()
        e = eq.setdefault(c, {'cusip': c, 'name': r.get('nameOfIssuer', ''), 'v': 0.0, 'sh': 0.0})
        e['v'] += v
        e['sh'] += s
    return eq, opt, tot


def figi(cusips, cache):
    todo = [c for c in dict.fromkeys(cusips) if c not in cache]
    for i in range(0, len(todo), 10):
        chunk = todo[i:i + 10]
        body = json.dumps([{'idType': 'ID_CUSIP', 'idValue': c} for c in chunk]).encode()
        req = urllib.request.Request('https://api.openfigi.com/v3/mapping', data=body, headers={'Content-Type': 'application/json'})
        for t in range(4):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    res = json.loads(r.read().decode())
                for c, x in zip(chunk, res):
                    d = x.get('data') or []
                    us = [y for y in d if y.get('exchCode') == 'US'] or d
                    cache[c] = (us[0].get('ticker') or '') if us else ''
                break
            except Exception as e:
                print('figi retry', e)
                time.sleep(15 * (t + 1))
        time.sleep(2.6)  # 沒有金鑰：每分鐘 25 次


def main():
    os.makedirs(OUT, exist_ok=True)
    cp = os.path.join(OUT, 'cusip.json')
    try:
        cache = json.load(open(cp))
    except Exception:
        cache = {}
    out = []
    for key, zhn, firm, cik, must, cat, ctry in FILERS:
        name, fs = latest_13f(cik)
        if not fs or must not in name.upper():
            print('skip', key, cik, name)
            continue
        cur = info_table(cik, fs[0]['acc'])
        if not cur:
            print('no table', key)
            continue
        eq, opt, tot = summarize(cur)
        prev_eq, ptot = {}, 0
        if len(fs) > 1:
            pt = info_table(cik, fs[1]['acc'])
            if pt:
                prev_eq, _, ptot = summarize(pt)
        eqv = sum(e['v'] for e in eq.values()) or 1
        hold = sorted(eq.values(), key=lambda e: -e['v'])
        for e in hold:
            p = prev_eq.get(e['cusip'])
            e['c'], e['d'] = '', None
            if not prev_eq:
                continue
            if not p:
                e['c'] = 'new'
            elif p['sh'] and e['sh'] > p['sh'] * 1.005:
                e['c'], e['d'] = 'add', round((e['sh'] / p['sh'] - 1) * 100, 1)
            elif p['sh'] and e['sh'] < p['sh'] * 0.995:
                e['c'], e['d'] = 'cut', round((e['sh'] / p['sh'] - 1) * 100, 1)
        exits = sorted((p for c, p in prev_eq.items() if c not in eq), key=lambda p: -p['v'])
        top = hold[:50]
        figi([e['cusip'] for e in top] + [p['cusip'] for p in exits[:15]], cache)
        json.dump(cache, open(cp, 'w'))
        out.append({
            'k': key, 'n': zhn, 'firm': firm, 'sec': name, 'cik': cik, 'cat': cat, 'ctry': ctry,
            'period': fs[0]['period'], 'filed': fs[0]['filed'], 'prev': fs[1]['period'] if len(fs) > 1 else '',
            'acc': fs[0]['acc'], 'total': round(tot), 'ptot': round(ptot), 'peq': round(sum(p['v'] for p in prev_eq.values())), 'eq': round(eqv), 'opt': round(opt), 'cnt': len(eq),
            'h': [{'t': cache.get(e['cusip'], ''), 'nm': e['name'], 'z': zh(e['name']), 'v': round(e['v']), 'sh': round(e['sh']),
                   'w': round(e['v'] / eqv * 100, 2), 'c': e['c'], 'd': e['d']} for e in top],
            'x': [{'t': cache.get(p['cusip'], ''), 'nm': p['name'], 'z': zh(p['name']), 'v': round(p['v'])} for p in exits[:15]],
            'nNew': sum(1 for e in hold if e['c'] == 'new'), 'nAdd': sum(1 for e in hold if e['c'] == 'add'),
            'nCut': sum(1 for e in hold if e['c'] == 'cut'), 'nExit': len(exits),
        })
        print('ok', key, fs[0]['period'], round(tot / 1e9, 2), 'B', len(eq))
    json.dump({'t': int(time.time()), 'g': out}, open(os.path.join(OUT, 'guru.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print('done', len(out))


main()
