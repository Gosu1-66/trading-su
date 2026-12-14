"""Trading SU 橫式宣傳片（諧波版風格）：python lt.py ig|dy [at b1 b2 ...]"""
import sys, os, json, functools, math, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lhelp import *  # noqa  W,H=1920x1080, text/over/textl/textc/card/quad/radial/BG_*/GRID/streak

CAP = os.environ.get('CAP', '/tmp/pc/capd/cap')
which = sys.argv[1]
if which == 'ig':
    T = 60 / 143; AUD = '/tmp/aud/ig25.wav'
else:
    T = 60 / 102.85; AUD = '/tmp/aud/dy25.wav'
DUR = 25.0; NB = DUR / T
NF = int(round(DUR * FPS))
def bf(k): return int(round(k * T * FPS))
WHITE = (255, 255, 255); GREY = (205, 212, 205)

# ---------- 素材 ----------
CAP3 = os.environ.get('CAP3', '/tmp/pc/cap3/cap')
NEW = {'d_pat', 'd_grid', 'd_grid16', 'd_pat_res', 'd_pat_mark'}
def cdir(n): return CAP3 if n in NEW and (os.path.exists(f'{CAP3}/{n}') or os.path.exists(f'{CAP3}/{n}.jpg')) else CAP
class Clip:
    def __init__(self, n):
        self.d = f'{cdir(n)}/{n}'; m = json.load(open(self.d + '/meta.json')); t0 = m[0][1]
        self.ts = np.array([x[1] - t0 for x in m]); self.fn = [x[0] for x in m]
    @functools.lru_cache(maxsize=24)
    def img(self, i): return cv2.imread(f'{self.d}/{self.fn[i]}')
    def at(self, t):
        i = int(np.searchsorted(self.ts, t, side='right') - 1)
        return self.img(max(0, min(i, len(self.fn) - 1)))
_C = {}
def clip(n):
    if n not in _C: _C[n] = Clip(n)
    return _C[n]
@functools.lru_cache(maxsize=16)
def still(n): return cv2.imread(f'{cdir(n)}/{n}.jpg')
@functools.lru_cache(maxsize=32)
def mask(w, h, r): return rr_mask(w, h, r)

def crop(img, box):
    """box = CSS (x0,y0,x1,y1)，來源是 2 倍解析度。"""
    k = img.shape[1] / 1920
    x0, y0, x1, y1 = [int(v * k) for v in box]
    return img[y0:y1, x0:x1]

def mk(img, w, r=22, border=(60, 70, 60)):
    h = int(img.shape[0] * w / img.shape[1])
    im = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    cv2.rectangle(im, (0, 0), (w - 1, h - 1), border, 2, cv2.LINE_AA)
    return im, mask(w, h, r)

FULL = (0, 0, 1920, 1080)
CHART = (36, 46, 1570, 1060)
WATCH = (1570, 46, 1920, 680)
MENU = (0, 0, 760, 430)
ICT = (520, 60, 1560, 640)
SRCH = (540, 170, 1380, 560)
PADW = (680, 300, 1240, 900)     # 找形態視窗（畫板附近），錄完再對
MODAL = (680, 40, 1240, 1040)

# ---------- 檢查用開關：關掉字或卡片，比對有沒有重疊 ----------
NOTXT = [False]; NOCARD = [False]
_textl, _textc, _quad = textl, textc, quad
def textl(*a, **k):
    if not NOTXT[0]: _textl(*a, **k)
def textc(*a, **k):
    if not NOTXT[0]: _textc(*a, **k)
CHK = [False]
def quad(*a, **k):
    if CHK[0]: k['shadow'] = False
    if not NOCARD[0]: _quad(*a, **k)

# ---------- 小工具 ----------
def punch(f, a): return 1 + 0.07 * (1 - eo(seg(f, a, a + 6)))
def flash(fr, f, a, k0=.55):
    t = f - a
    if 0 <= t < 3:
        k = [k0, k0 * .45, k0 * .15][t]
        fr[:] = cv2.addWeighted(fr, 1 - k, np.full_like(fr, 255), k, 0)
def title(fr, f, a, t1, t2=None, x=110, y=930, big=62, dark=False):
    op = eo(seg(f, a, a + 8))
    c1 = (30, 30, 30) if dark else WHITE; c2 = (70, 70, 70) if dark else GREY
    textl(fr, t1, big, x, y - 36 + (1 - op) * 24, op, color=c1)
    if t2: textl(fr, t2, 30, x + 2, y + 32 + (1 - op) * 24, op * .85, font=FM, color=c2)
def label(fr, f, a, small, big, x=110, y=H / 2):
    op = eo(seg(f, a, a + 6))
    textl(fr, small, 34, x, y - 70 + (1 - op) * 20, op * .85, font=FM, color=GREY)
    textl(fr, big, 76, x, y + 6 + (1 - op) * 20, op, color=WHITE)
def ctitle(fr, f, a, t1, t2=None, y=120):
    op = eo(seg(f, a, a + 8))
    textc(fr, t1, 64, W / 2, y + (1 - op) * 20, op, color=WHITE)
    if t2: textc(fr, t2, 30, W / 2, y + 66 + (1 - op) * 20, op * .85, font=FM, color=GREY)

BG_DAY = np.zeros((H, W, 3), np.float32)
_y = np.linspace(0, 1, H)[:, None, None]
BG_DAY[:] = np.array([250, 226, 196]) * (1 - _y) + np.array([252, 246, 238]) * _y
BG_DAY = BG_DAY.astype(np.uint8)
GRID_D = np.zeros((H, W, 3), np.uint8)
for x in range(0, W, 80): cv2.line(GRID_D, (x, 0), (x, H), (16, 12, 8), 1)
for y in range(0, H, 80): cv2.line(GRID_D, (0, y), (W, y), (16, 12, 8), 1)
def bg_day(): return cv2.subtract(BG_DAY, GRID_D)
def bg_dark(green=False): return BG_GREEN.copy() if green else cv2.add(BG_DARK, GRID)

ICON = cv2.imread(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon512.png'), cv2.IMREAD_UNCHANGED)
def logo(fr, cx, cy, op, scale=1.0, dark_text=False):
    """網站正式 Logo（icon-512.png 原圖）+ Trading SU 字樣（一般白字）。"""
    s = int(150 * scale)
    ic = cv2.resize(ICON, (s, s), interpolation=cv2.INTER_AREA)
    nrgb, na = text('Trading SU', int(118 * scale), color=(30, 30, 30) if dark_text else WHITE)
    gap = int(40 * scale)
    tw = s + gap + na.shape[1]
    x = cx - tw / 2
    over(fr, ic[..., :3].copy(), ic[..., 3].copy(), x, cy - s / 2, op)
    over(fr, nrgb, na, x + s + gap, cy - na.shape[0] / 2 + 4 * scale, op)

def sky(p):
    """0=白天 1=黑夜（橫式）。"""
    y = np.linspace(0, 1, H)[:, None]
    stops = [(0, [255, 200, 120], [255, 240, 215]), (.5, [130, 70, 140], [90, 150, 255]), (1, [24, 10, 6], [40, 26, 12])]
    if p < .5: a, b, q = stops[0], stops[1], ease_(p / .5)
    else: a, b, q = stops[1], stops[2], ease_((p - .5) / .5)
    top = np.array(a[1]) * (1 - q) + np.array(b[1]) * q; bot = np.array(a[2]) * (1 - q) + np.array(b[2]) * q
    img = (top[None, :] * (1 - y) + bot[None, :] * y)[:, None, :].repeat(W, 1).astype(np.float32)
    if p > .45:
        rnd = np.random.RandomState(4); al = ease_((p - .45) / .5)
        for _ in range(260):
            x_, y_, b_ = rnd.randint(0, W), rnd.randint(0, int(H * .75)), rnd.rand()
            if b_ * al > .3: cv2.circle(img, (x_, y_), 1 + int(b_ * 2), (255, 245, 235), -1, cv2.LINE_AA)
    sx = W * (.5 + .3 * p); sy = H * .32 + (p ** 1.3) * H * 1.0
    g = np.zeros((H, W, 3), np.float32); cv2.circle(g, (int(sx), int(sy)), 200, (40, 170, 255), -1); g = cv2.GaussianBlur(g, (0, 0), 70)
    img += g * (1 - p) * 1.2
    cv2.circle(img, (int(sx), int(sy)), 95, (120, 225, 255), -1, cv2.LINE_AA)
    mx = W * (.2 + .3 * p); my = H * 1.15 - ease_(min(1, p * 1.2)) * H * .85
    mo = np.zeros((H, W, 3), np.float32); cv2.circle(mo, (int(mx), int(my)), 130, (255, 230, 200), -1); mo = cv2.GaussianBlur(mo, (0, 0), 55)
    img += mo * .6 * p
    cv2.circle(img, (int(mx), int(my)), 80, (235, 245, 250), -1, cv2.LINE_AA)
    cv2.circle(img, (int(mx + 34), int(my - 24)), 74, tuple(float(v) for v in top * .65 + bot * .35), -1, cv2.LINE_AA)
    return np.clip(img, 0, 255).astype(np.uint8)
def ease_(t): t = cl(t); return t * t * (3 - 2 * t)

BW, BCX = 1200, W - 60 - 600   # 大圖卡片：靠右，左邊留給字
def show(fr, f, a, b, img, w, cx, cy, ry=0, rx=0, rz=0, drift=.04, sc=1.0):
    t = seg(f, a, b)
    im, m = mk(img, w)
    quad(fr, im, m, cx, cy, sc * punch(f, a) * (1 + drift * eio(t)), ry=ry * (1 - .4 * eio(t)), rx=rx * (1 - .4 * eio(t)), rz=rz)

def cat(name, t0, speed, f, a): return clip(name).at(t0 + (f - a) / FPS * speed)

# ---------- 時間表（各錄影的關鍵秒數；錄影後對一次）----------
TM = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tm.json')))

# ---------- 分鏡 ----------
def S_intro(f, a, b, logo_at):
    fr = BG_DARK.copy()
    p = eio(seg(f, a, logo_at))
    streak(fr, f, 1540, 120, 520, 300, 160, 40, GREEN, p, 7, 80)
    streak(fr, f, 360, 990, 520, 300, -20, -150, RED, p, 7, 80)
    if f >= logo_at:
        logo(fr, W / 2, H / 2, 1, punch(f, logo_at)); flash(fr, f, logo_at)
    return fr

def S_kline(f, a, b):
    fr = bg_day(); src = cat('d_chart', TM['chart'], 1.0, f, a)
    im, m = mk(crop(src, CHART), 1380)
    rev = eo(seg(f, a, a + (b - a) * .45)); m2 = m.copy(); cut = int(m.shape[1] * rev); m2[:, cut:] = 0
    tt = eio(seg(f, a, b))
    quad(fr, im, m2, BCX, H / 2, lerp(.92, .99, tt) * punch(f, a) * BW / 1380, ry=lerp(-12, -3, tt), rx=lerp(7, 2, tt))
    title(fr, f, a + 4, '即時 K 線', '加密貨幣・美股・台股・期貨・外匯', y=H / 2, dark=True)
    flash(fr, f, a); return fr

def S_watch(f, a, b):
    fr = bg_day()
    show(fr, f, a, b, crop(still('d_chart_light'), WATCH), 470, W / 2 + 330, H / 2, ry=-14)
    title(fr, f, a, '觀察清單', '上市・上櫃・美股・加密貨幣', y=H / 2, dark=True)
    flash(fr, f, a); return fr

def S_menu(f, a, b):
    fr = bg_day()
    src = cat('d_theme', TM['menu'], 1.0, f, a)
    show(fr, f, a, b, crop(src, MENU), 1100, W / 2 + 230, H / 2, ry=-8, rx=4)
    title(fr, f, a, '暗色主題', None, y=H / 2, dark=True)
    flash(fr, f, a); return fr

def S_sky(f, a, b, flip):
    """白天→黑夜：前段淺色圖表卡片上天空變暗，flip 那一拍閃白變暗色圖表。"""
    if f < flip:
        p = seg(f, a, flip) * .62
        fr = sky(p)
        im, m = mk(crop(still('d_chart_light'), FULL), BW)
        quad(fr, im, m, BCX, H / 2, lerp(.95, 1.0, seg(f, a, flip)), ry=-6, rx=4, op=lerp(1, .55, seg(f, a, flip)))
        return fr
    p = .62 + .38 * eo(seg(f, flip, b))
    fr = cv2.addWeighted(sky(min(1, p)), 1 - eo(seg(f, flip, b)) * .8, bg_dark(), eo(seg(f, flip, b)) * .8, 0)
    im, m = mk(crop(still('d_chart_dark'), FULL), BW)
    quad(fr, im, m, BCX, H / 2, lerp(1.08, 1.0, eo(seg(f, flip, flip + 10))), ry=-6, rx=4)
    title(fr, f, flip + 2, '暗色主題', '白天、黑夜都能用', y=H / 2)
    flash(fr, f, flip, .9)
    if f - flip < 8:
        sh = (1 - (f - flip) / 8) * 18; M = np.float32([[1, 0, (np.random.rand() - .5) * sh], [0, 1, (np.random.rand() - .5) * sh]])
        fr = cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
    return fr

def S_ict(f, a, b):
    fr = bg_dark(); src = cat('d_ict', TM['ict'], .8, f, a)
    show(fr, f, a, b, crop(src, ICT), BW, BCX, H / 2, ry=-10, rx=4)
    title(fr, f, a, 'ICT 中期高點', '短、中、長期高低點自動標記', y=H / 2)
    flash(fr, f, a); return fr

def S_draw(f, a, b, t0, speed, sub):
    fr = bg_dark(); src = cat('d_draw', t0, speed, f, a)
    show(fr, f, a, b, crop(src, CHART), BW, BCX, H / 2, ry=-8, rx=4)
    title(fr, f, a, '專業畫線', sub, y=H / 2)
    flash(fr, f, a); return fr

_YY, _XX = np.mgrid[0:H, 0:W].astype(np.float32)
_DG = (_XX / W + (H - _YY) / H) / 2   # 左下 0 → 右上 1
def S_grid(f, a, b):
    """16 圖：全畫面，從左下刷到右上出現。"""
    fr = bg_dark(True); t = seg(f, a, b)
    src = clip('d_grid').at(TM['grid0'] + (f - a) / FPS)
    gw = 1720; gh = int(gw * 1080 / 1920)
    im = cv2.resize(crop(src, FULL), (gw, gh), interpolation=cv2.INTER_AREA)
    cv2.rectangle(im, (0, 0), (gw - 1, gh - 1), (60, 70, 60), 2, cv2.LINE_AA)
    x0 = (W - gw) // 2; y0 = H - gh - 22
    can = fr.copy(); can[y0:y0 + gh, x0:x0 + gw] = im
    p = eio(seg(f, a, a + (b - a) * .45)) * 1.12
    m = np.clip((p - _DG) / .04, 0, 1)[..., None]
    fr = (can * m + fr * (1 - m)).astype(np.uint8)
    if 0 < p < 1.1:
        e = np.exp(-((_DG - p) / .012) ** 2)[..., None] * 1.0
        glow = np.array([150, 255, 170], np.float32)
        fr = np.clip(fr + e * glow, 0, 255).astype(np.uint8)
    ctitle(fr, f, a + 2, '16 圖同屏', None, y=52)
    return fr

def S_search(f, a, b, t0, speed):
    fr = bg_dark(); src = cat('d_search', t0, speed, f, a)
    show(fr, f, a, b, crop(src, SRCH), 1150, W / 2 + 280, H / 2 - 20, ry=-10, rx=4)
    title(fr, f, a, '商品搜尋', '上市・上櫃・美債', y=H / 2 + 20, x=110)
    flash(fr, f, a); return fr

def S_pat(f, a, b, t0, speed, box, w=820, sub='畫一筆，找出相似走勢', big='一筆找形態', nm='d_pat'):
    fr = bg_dark(); src = cat(nm, t0, speed, f, a)
    show(fr, f, a, b, crop(src, box), w, W / 2 + 330, H / 2, ry=-12, rx=3)
    label(fr, f, a, sub, big, y=H / 2)
    flash(fr, f, a); return fr

def S_pick(f, a, b):
    fr = bg_dark(); h = (a + b) // 2
    if f < h: src = clip('d_pick').at(TM['pick0'] + (f - a) / FPS * 1.2); s = a
    else: src = clip('d_pick').at(TM['tab_trad'] + (f - h) / FPS * 1.0); s = h
    show(fr, f, s, b, crop(src, TM['box_pick']), 820, W / 2 + 330, H / 2, ry=-12, rx=3)
    label(fr, f, a, '不用畫也可以', '直接選型態', y=H / 2)
    flash(fr, f, s); return fr

def S_tabs(f, a, b, n=3):
    fr = bg_dark(True)
    L = [('d_pick', TM['tab_trad'], '傳統型態', TM['box_trad']), ('d_harm', TM['tab_harm'], '諧波型態', TM['box_tpl']), ('d_smc', TM['tab_smc'], 'SMC・ICT', TM['box_tpl'])]
    seglen = (b - a) / n; i = min(n - 1, int((f - a) / seglen)); s = int(a + i * seglen)
    nm, t0, big, box = L[i]
    src = clip(nm).at(t0 + (f - s) / FPS * .5)
    im, m = mk(crop(src, box), 820)
    quad(fr, im, m, W / 2 + 330, H / 2, punch(f, s), ry=-12, rx=3)
    label(fr, f, s, '三種型態庫', big, y=H / 2)
    flash(fr, f, s); return fr

def S_mark(f, a, b, nm, t0):
    fr = bg_dark(); src = cat(nm, t0, .6, f, a)
    show(fr, f, a, b, crop(src, (36, 84, 1570, 1060) if nm == 'd_harm' else CHART), BW, BCX, H / 2, ry=-8, rx=4)
    title(fr, f, a, '標在圖上', None, y=H / 2)
    flash(fr, f, a); return fr

def S_still(f, a, b, n, box, w, t1=None, t2=None):
    fr = bg_dark()
    show(fr, f, a, b, crop(still(n), box), BW, BCX, H / 2, ry=-8, rx=4)
    if t1: title(fr, f, a, t1, t2, y=H / 2)
    flash(fr, f, a); return fr

def S_end(f, a, b):
    fr = BG_DARK.copy()
    p = eio(seg(f, a, a + (b - a) * .6))
    streak(fr, f, 1500, 980, 560, 300, 200, 330, GREEN, p, 7, 90)
    streak(fr, f, 420, 100, 560, 300, 20, 150, RED, p, 6, 70)
    logo(fr, W / 2, H / 2 - 40, 1, punch(f, a))
    e2 = eo(seg(f, a + 8, a + 18))
    textc(fr, '看盤・畫線・找形態', 44, W / 2, H / 2 + 100 + (1 - e2) * 20, e2, font=FM, color=GREY)
    flash(fr, f, a)
    if f > NF - 10: fr = (fr * (1 - seg(f, NF - 10, NF))).astype(np.uint8)
    return fr

if which == 'ig':
    SC = [(0, 4, lambda f, a, b: S_intro(f, a, b, bf(2))),
          (4, 8, S_kline), (8, 12, S_watch), (12, 14.6, S_menu),
          (14.6, 18, lambda f, a, b: S_sky(f, a, b, bf(16))),
          (18, 22, S_ict),
          (22, 24, lambda f, a, b: S_draw(f, a, b, TM['fib0'], TM['fibv'], '費波那契・趨勢線')),
          (24, 26, lambda f, a, b: S_draw(f, a, b, TM['long0'], TM['longv'], '多空部位')),
          (26, 30, S_grid),
          (30, 32, lambda f, a, b: S_search(f, a, b, TM['srch0'], TM['srchv'])),
          (32, 36, lambda f, a, b: S_pat(f, a, b, TM['draw0'], TM['drawv_ig'], TM['box_draw'])),
          (36, 39, lambda f, a, b: S_pat(f, a, b, TM['res0'], .8, TM['box_res'], 760, '依相似度排序')),
          (39, 42, S_pick),
          (42, 46, S_tabs),
          (46, 48, lambda f, a, b: S_mark(f, a, b, 'd_harm', TM['mark_harm'])),
          (48, 50, lambda f, a, b: S_mark(f, a, b, 'd_pat', TM['mark_pat'])),
          (50, 52, lambda f, a, b: S_still(f, a, b, 'd_2330', CHART, 0, '台股 2330')),
          (52, 54, lambda f, a, b: S_still(f, a, b, 'd_us10y', CHART, 0, '美債殖利率')),
          (54, 60, S_end)]
else:
    SC = [(0, 4, lambda f, a, b: S_intro(f, a, b, bf(2))),
          (4, 7, S_kline), (7, 9, S_watch), (9, 11, S_menu),
          (11, 15, lambda f, a, b: S_sky(f, a, b, bf(13))),
          (15, 18, S_ict),
          (18, 19.5, lambda f, a, b: S_draw(f, a, b, TM['fib0'], TM['fibv'] * 1.3, '費波那契・趨勢線')),
          (19.5, 21, lambda f, a, b: S_draw(f, a, b, TM['long0'], TM['longv'] * 1.3, '多空部位')),
          (21, 24, S_grid),
          (24, 26, lambda f, a, b: S_search(f, a, b, TM['srch0'], TM['srchv'] * 1.4)),
          (26, 29, lambda f, a, b: S_pat(f, a, b, TM['draw0'], TM['drawv_dy'], TM['box_draw'])),
          (29, 31, lambda f, a, b: S_pat(f, a, b, TM['res0'], .8, TM['box_res'], 760, '依相似度排序')),
          (31, 33, S_pick),
          (33, 36, S_tabs),
          (36, 37.5, lambda f, a, b: S_mark(f, a, b, 'd_harm', TM['mark_harm'])),
          (37.5, 39, lambda f, a, b: S_mark(f, a, b, 'd_pat', TM['mark_pat'])),
          (39, 44, S_end)]

def frame(f):
    np.random.seed(f)
    for a, b, fn in SC:
        if bf(a) <= f < bf(b): return fn(f, bf(a), bf(b))
    a, b, fn = SC[-1]; return fn(f, bf(a), bf(b))

if __name__ == '__main__':
    out = f'/tmp/promo_out/L_{which}'; os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2 and sys.argv[2] == 'at':
        for x in sys.argv[3:]:
            cv2.imwrite(f'/tmp/pc/L{which}_{x}.jpg', cv2.resize(frame(bf(float(x))), (960, 540)))
        sys.exit()
    if len(sys.argv) > 2 and sys.argv[2] == 'check':
        bad = []; CHK[0] = True
        for i in range(0, NF, 4):
            full = frame(i).astype(np.int16)
            NOTXT[0] = True; nt = frame(i).astype(np.int16); NOTXT[0] = False
            NOTXT[0] = NOCARD[0] = True; nc = frame(i).astype(np.int16); NOTXT[0] = NOCARD[0] = False
            tm_ = np.abs(full - nt).max(2) > 40
            cm = (np.abs(nt - nc).max(2) > 12).astype(np.uint8)
            cm = cv2.dilate(cm, np.ones((15, 15), np.uint8)) > 0
            ov = int((tm_ & cm).sum())
            if ov > 30: bad.append((round(i / FPS, 2), round(i / FPS / T, 1), ov))
        for sec, bt, px in bad[::6]:
            pass
        print('overlap frames (sec, beat, px):', bad[:60], len(bad))
        sys.exit()
    if len(sys.argv) > 2 and sys.argv[2] == 'preview':
        ims = [cv2.resize(frame(bf(k + .5)), (320, 180)) for k in range(int(NB))]
        ims += [np.zeros_like(ims[0])] * ((-len(ims)) % 8)
        cv2.imwrite(f'{out}/contact.jpg', np.vstack([np.hstack(ims[r:r + 8]) for r in range(0, len(ims), 8)]))
        sys.exit()
    dst = f'{out}/trading-su-{which}.mp4'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-i', AUD, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p',
                          '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    for i in range(NF):
        p.stdin.write(frame(i).tobytes())
        if i % 90 == 0: print(i, NF, flush=True)
    p.stdin.close(); p.wait(); print(dst)
