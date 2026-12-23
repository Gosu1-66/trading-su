"""美股（NASDAQ／NYSE／AMEX／CBOE）延遲 K 線，來源 Yahoo（全美各交易所合併的成交資料，跟 TV 付費版的交易所 K 線同一種，晚約 15 分）。
輸出到 <目錄>/<代號>_<週期>.json（[秒, 開, 高, 低, 收, 量]，週期 1m 5m 1h 1d）和 list.json。
  python us.py <目錄>        完整：1 分 5 天、5 分 1 個月、60 分 2 年、日 K 10 年
  python us.py <目錄> tail   只抓今天的 1 分 K，接到舊檔，再把今天的 5 分／60 分／日 K 重算（盤中每幾分鐘一次）
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse, concurrent.futures as cf
from zoneinfo import ZoneInfo

OUT = sys.argv[1] if len(sys.argv) > 1 else 'us'
TAIL = len(sys.argv) > 2 and sys.argv[2] == 'tail'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
NY = ZoneInfo('America/New_York')

# 那斯達克 100 + 道瓊 30 + 常用 ETF / 槓桿 ETF + 熱門個股
SYMS = '''AAPL MSFT NVDA AMZN GOOGL GOOG META TSLA AVGO COST NFLX AMD PEP ADBE CSCO TMUS INTC QCOM INTU TXN AMGN
ISRG HON AMAT BKNG CMCSA SBUX VRTX GILD ADP MDLZ REGN ADI PANW LRCX MU KLAC SNPS CDNS MELI ASML PYPL CRWD MAR ORLY
CTAS MRVL ABNB FTNT CSX PCAR WDAY NXPI ROP CHTR MNST ADSK CPRT AEP PAYX KDP ODFL ROST FAST DDOG KHC EA EXC VRSK
CTSH BKR GEHC XEL IDXX CCEP TTWO LULU ON CSGP ZS DXCM TEAM ANSS FANG CDW BIIB MDB WBD GFS ARM PLTR APP AXON MSTR
SHOP DASH TTD LIN AZN PDD
JPM V UNH HD PG JNJ MRK KO CVX WMT DIS CRM IBM CAT GS MCD AXP BA MMM NKE TRV VZ SHW AMGN DOW
BRK-B LLY XOM ORCL UBER COIN HOOD SMCI TSM BABA NIO RIVN SOFI RBLX SNOW PFE T BAC WFC C
SPY QQQ VOO IVV DIA IWM VTI TLT GLD SLV USO SMH SOXX XLK XLF XLE ARKK TQQQ SQQQ QLD SOXL SOXS UVXY
TSLL NVDL GGLL MSFU AMZU CONL MSTU
RKLB SPCX SPCH CRCL RDDT DELL NOW GME NBIS CRWV OKLO IONQ IREN SNDK
MA MCO SE OXY QSR DHR MLM GE WEN FERG DE CNI BRK-A CB DVA KR SPGI ICE BN CP TMO ABT BMY'''.split()
SYMS = list(dict.fromkeys(SYMS))
EXM = {'NMS': 'NASDAQ', 'NGM': 'NASDAQ', 'NCM': 'NASDAQ', 'NAS': 'NASDAQ', 'NYQ': 'NYSE', 'NYS': 'NYSE',
       'PCX': 'AMEX', 'ASE': 'AMEX', 'BTS': 'CBOE', 'BZX': 'CBOE'}


def get(u, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode('utf-8', 'replace'))
        except Exception as e:
            if i == tries - 1:
                print('fail', u[-70:], e)
            time.sleep(1 + i * 3)
    return None


def chart(s, rng, iv):
    j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?range={rng}&interval={iv}&includePrePost=false')
    try:
        r = j['chart']['result'][0]
        q = r['indicators']['quote'][0]
    except Exception:
        return None, []
    bars = []
    for i, ts in enumerate(r.get('timestamp') or []):
        o, h, l, c, v = (q[k][i] for k in ('open', 'high', 'low', 'close', 'volume'))
        if None in (o, h, l, c):
            continue
        if iv != '1d':  # Yahoo 會多一根 16:00 收盤價（量 0），TV 沒有；只留 9:30–15:59
            d = datetime.datetime.fromtimestamp(ts, NY)
            if not (570 <= d.hour * 60 + d.minute < 960):
                continue
        n = 2 if c >= 1 else 4  # 跟 TV 一樣到分（Yahoo 的浮點數會變成 342.0100）
        bars.append([ts, round(o, n), round(h, n), round(l, n), round(c, n), v or 0])
    return r.get('meta') or {}, bars


def fp(s, tf):
    return os.path.join(OUT, f'{s}_{tf}.json')


def load(s, tf):
    try:
        with open(fp(s, tf)) as f:
            return json.load(f)
    except Exception:
        return []


def dump(s, tf, bars):
    with open(fp(s, tf), 'w') as f:
        json.dump(bars, f, separators=(',', ':'))


def agg(bars, key):
    out = []
    for b in bars:
        t = key(b[0])
        if out and out[-1][0] == t:
            L = out[-1]
            L[2] = max(L[2], b[2]); L[3] = min(L[3], b[3]); L[4] = b[4]; L[5] += b[5]
        else:
            out.append([t, b[1], b[2], b[3], b[4], b[5]])
    return out


def info(s, m):
    return {'s': s, 'e': EXM.get(m.get('exchangeName'), 'NYSE' if m.get('exchangeName') else 'NASDAQ'),
            'n': m.get('longName') or m.get('shortName') or s, 'ty': m.get('instrumentType', '')}


def full(s):
    m, b1 = chart(s, '5d', '1m')
    if not b1:
        return None
    dump(s, '1m', b1)
    for tf, rng, iv in (('5m', '1mo', '5m'), ('1h', '730d', '60m'), ('1d', '10y', '1d')):
        mm, b = chart(s, rng, iv)
        for r2 in ('1y', '6mo', '3mo', '1mo') if tf == '1h' and not b else ():  # 上市不到 2 年的，Yahoo 不給 730d
            mm, b = chart(s, r2, iv)
            if b:
                break
        if b:
            dump(s, tf, b)
            if tf == '1d':
                m = mm or m
        time.sleep(0.2)
    return row(s, m)


def row(s, m):
    d = load(s, '1d')
    o = info(s, m)
    p = m.get('regularMarketPrice') or (d[-1][4] if d else None)
    p = p and round(p, 2 if p >= 1 else 4)
    if not p:
        return None
    last = d[-1] if d else None
    pc = d[-2][4] if len(d) >= 2 else m.get('chartPreviousClose')
    o.update({'p': p, 'o24': pc, 'hi': last[2] if last else None, 'lo': last[3] if last else None,
              'v': (last[5] if last else 0) * p, 't': m.get('regularMarketTime')})
    return o


def tail(s):
    m, nb = chart(s, '1d', '1m')
    if not nb:
        return None
    old = load(s, '1m')
    t0 = nb[0][0]
    b1 = [b for b in old if b[0] < t0] + nb
    dump(s, '1m', b1[-2400:])
    d = datetime.datetime.fromtimestamp(t0, NY)
    op = int(datetime.datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).timestamp())
    today = [b for b in b1 if b[0] >= op]
    for tf, sec in (('5m', 300), ('1h', 3600)):
        x = load(s, tf)
        if x:
            dump(s, tf, [b for b in x if b[0] < op] + agg(today, lambda t, sec=sec: op + (t - op) // sec * sec))
    x = load(s, '1d')
    if x and today:
        dd = agg(today, lambda t: op)[0]
        if datetime.datetime.fromtimestamp(x[-1][0], NY).date() == d.date():
            dd[0] = x[-1][0]
            dd[5] = max(dd[5], m.get('regularMarketVolume') or 0)
            x[-1] = dd
        else:
            x.append(dd)
        dump(s, '1d', x)
    return row(s, m)


def main():
    os.makedirs(OUT, exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        rows = [r for r in ex.map(tail if TAIL else full, SYMS) if r]
    print('us', 'tail' if TAIL else 'full', len(rows), '/', len(SYMS))
    if len(rows) < len(SYMS) * 0.7:
        sys.exit(1)
    with open(os.path.join(OUT, 'list.json'), 'w') as f:
        json.dump({'t': int(time.time()), 'rows': rows}, f, ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
