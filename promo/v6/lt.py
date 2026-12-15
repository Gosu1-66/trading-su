"""Trading SU 橫式宣傳片（諧波版風格）：python lt.py ig|dy [at b1 b2 ...]"""
import sys, os, json, functools, math, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lhelp import *  # noqa  W,H=1920x1080, text/over/textl/textc/card/quad/radial/BG_*/GRID/streak

CAP = os.environ.get('CAP', '/tmp/pc/capd/cap')
which = sys.argv[1]
if which == 'ig':
    T = 60 / 143; AUD = '/tmp/aud/ig32.wav'
else:
    T = 60 / 102.85; AUD = '/tmp/aud/dy32.wav'
DUR = 32.0; NB = DUR / T
NF = int(round(DUR * FPS))
def bf(k): return int(round(k * T * FPS))
WHITE = (255, 255, 255); GREY = (205, 212, 205)

# ---------- 素材 ----------
CAP3 = os.environ.get('CAP3', '/tmp/pc/cap3/cap')
CAP4 = os.environ.get('CAP4', '/tmp/pc/cap4/cap')
NEW = {'d_pat', 'd_grid', 'd_grid16', 'd_pat_res', 'd_pat_mark'}
NEW4 = {'d_chart', 'd_theme', 'd_ict', 'd_chart_light', 'd_chart_dark'}
CAP5 = os.environ.get('CAP5', '/tmp/pc/cap5/cap')
CAP6 = '/tmp/pc/cap6/cap'; CAP8 = '/tmp/pc/cap8/cap'; CAP9 = '/tmp/pc/cap9/cap'; CAP10 = '/tmp/pc/cap10/cap'
def cdir(n):
    if n == 'd_s1': return '/tmp/pc/cap11/cap'
    if n in ('d_zoom', 'd_t4', 'd_s7'): return CAP10
    if n.startswith('d_g') and os.path.exists(f'{CAP9}/{n}'): return CAP9
    if n.startswith('d_b') and os.path.exists(f'{CAP8}/{n}'): return CAP8
    if n.startswith('d_h') and (os.path.exists(f'{CAP6}/{n}') or os.path.exists(f'{CAP6}/{n}.jpg')): return CAP6
    if n in NEW4: return CAP4
    if n not in ('d_grid', 'd_grid16', 'd_2330', 'd_us10y') and (os.path.exists(f'{CAP5}/{n}') or os.path.exists(f'{CAP5}/{n}.jpg')): return CAP5
    return CAP3 if n in NEW and (os.path.exists(f'{CAP3}/{n}') or os.path.exists(f'{CAP3}/{n}.jpg')) else CAP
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
TXW = 540   # 左邊字區最大寬度
def fit(s, size, font=FB, maxw=TXW):
    while size > 30 and text(s, size, font=font)[1].shape[1] > maxw: size -= 2
    return size
def _lines(fr, t2, x, y0, op, c2, size=50):
    for k, ln in enumerate(t2.split('\n')):
        textl(fr, ln, fit(ln, size, FM), x + 2, y0 + k * size * 1.3, op, font=FM, color=c2)
def title(fr, f, a, t1, t2=None, x=90, y=930, big=112, dark=False):
    op = eo(seg(f, a, a + 8))
    c1 = (30, 30, 30) if dark else WHITE; c2 = (70, 70, 70) if dark else GREY
    nl = t2.count('\n') + 1 if t2 else 0
    y = y - nl * 30
    textl(fr, t1, fit(t1, big), x, y - 40 + (1 - op) * 24, op, color=c1)
    if t2: _lines(fr, t2, x, y + 62 + (1 - op) * 24, op * .9, c2)
def label(fr, f, a, small, big, x=90, y=H / 2):
    op = eo(seg(f, a, a + 6))
    textl(fr, small, fit(small, 50, FM), x, y - 82 + (1 - op) * 20, op * .9, font=FM, color=GREY)
    textl(fr, big, fit(big, 120), x, y + 14 + (1 - op) * 20, op, color=WHITE)
def ctitle(fr, f, a, t1, t2=None, y=120):
    op = eo(seg(f, a, a + 8))
    textc(fr, t1, 100, W / 2, y + (1 - op) * 20, op, color=WHITE)
    if t2: textc(fr, t2, 50, W / 2, y + 90 + (1 - op) * 20, op * .85, font=FM, color=GREY)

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

BW, BCX = 1160, W - 30 - 580   # 大圖卡片：靠右，左邊留給字
def show(fr, f, a, b, img, w, cx, cy, ry=0, rx=0, rz=0, drift=.07, sc=1.0):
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
        logo(fr, W / 2, H / 2, 1, 1.25 * punch(f, logo_at)); flash(fr, f, logo_at)
    return fr

def S_kline(f, a, b):
    fr = bg_day(); src = cat('d_zoom', TM['zoom0'], TM['zoomv_' + which], f, a)
    im, m = mk(crop(src, CHART), 1380)
    rev = eo(seg(f, a, a + (b - a) * .45)); m2 = m.copy(); cut = int(m.shape[1] * rev); m2[:, cut:] = 0
    tt = eio(seg(f, a, b))
    quad(fr, im, m2, BCX, H / 2, lerp(.92, .99, tt) * punch(f, a) * BW / 1380, ry=lerp(-12, -3, tt), rx=lerp(7, 2, tt))
    title(fr, f, a + 4, '即時 K 線', '加密貨幣・美股・台股\n期貨・外匯', y=H / 2, dark=True)
    flash(fr, f, a); return fr

def S_watch(f, a, b):
    fr = bg_day()
    show(fr, f, a, b, crop(still('d_chart_light'), WATCH), 540, W / 2 + 340, H / 2, ry=-14)
    title(fr, f, a, '觀察清單', '超過一萬種商品', y=H / 2, dark=True)
    flash(fr, f, a); return fr

def S_menu(f, a, b):
    fr = bg_day()
    src = cat('d_theme', TM['menu'], 1.0, f, a)
    show(fr, f, a, b, crop(src, MENU), 1100, W / 2 + 230, H / 2, ry=-8, rx=4)
    title(fr, f, a, '暗色主題', None, y=H / 2, dark=True)
    flash(fr, f, a); return fr

def sky2(p, sx=380):
    """左邊太陽落下、月亮升起。p=1 月亮剛好升到頂。"""
    y = np.linspace(0, 1, H)[:, None]
    stops = [(0, [255, 200, 120], [255, 240, 215]), (.5, [130, 70, 140], [90, 150, 255]), (1, [40, 18, 10], [60, 36, 18])]
    if p < .5: A, B, q = stops[0], stops[1], ease_(p / .5)
    else: A, B, q = stops[1], stops[2], ease_((p - .5) / .5)
    top = np.array(A[1]) * (1 - q) + np.array(B[1]) * q; bot = np.array(A[2]) * (1 - q) + np.array(B[2]) * q
    img = (top[None, :] * (1 - y) + bot[None, :] * y)[:, None, :].repeat(W, 1).astype(np.float32)
    if p > .45:
        rnd = np.random.RandomState(4); al = ease_((p - .45) / .5)
        for _ in range(220):
            x_, y_, b_ = rnd.randint(0, W), rnd.randint(0, int(H * .8)), rnd.rand()
            if b_ * al > .3: cv2.circle(img, (x_, y_), 1 + int(b_ * 2), (255, 245, 235), -1, cv2.LINE_AA)
    sy = 330 + ease_(min(1, p * 1.25)) * 1000
    g = np.zeros((H, W, 3), np.float32); cv2.circle(g, (sx, int(sy)), 190, (40, 170, 255), -1); g = cv2.GaussianBlur(g, (0, 0), 70)
    img += g * (1 - p) * 1.2
    cv2.circle(img, (sx, int(sy)), 95, (120, 225, 255), -1, cv2.LINE_AA)
    my = 1330 - ease_(cl((p - .2) / .8)) * 1000
    mo = np.zeros((H, W, 3), np.float32); cv2.circle(mo, (sx, int(my)), 130, (255, 230, 200), -1); mo = cv2.GaussianBlur(mo, (0, 0), 55)
    img += mo * .6 * p
    cv2.circle(img, (sx, int(my)), 82, (235, 245, 250), -1, cv2.LINE_AA)
    cv2.circle(img, (sx + 34, int(my) - 24), 76, tuple(float(v) for v in top * .65 + bot * .35), -1, cv2.LINE_AA)
    return np.clip(img, 0, 255).astype(np.uint8)

def S_theme(f, a, b, flip):
    """不寫字：鏡頭推到 SU 選單的暗色開關，太陽落下、月亮升起，月亮到頂那一拍按下去變暗。"""
    tc0, tcl, tce = TM['th0'], TM['th_click'], TM['th_end']
    if f < flip:
        tc = lerp(tc0, tcl, (f - a) / (flip - a))
        p = (f - a) / (flip - a)
        z = eio(seg(f, a + (flip - a) * .2, a + (flip - a) * .7))
    else:
        tc = min(tce, tcl + (f - flip) / FPS)
        p = 1.0
        z = 1 - eio(seg(f, flip + 6, b))
    fr = sky2(p)
    if f >= flip:
        k = eo(seg(f, flip + 4, b)) * .75
        fr = cv2.addWeighted(fr, 1 - k, bg_dark(), k, 0)
    bx = [lerp(u, v, z) for u, v in zip(FULL, TM['th_box'])]
    src = clip('d_theme').at(tc)
    im, m = mk(crop(src, bx), 1180)
    quad(fr, im, m, W - 80 - 590, H / 2, punch(f, a), ry=-7, rx=3)
    if f >= flip:
        flash(fr, f, flip, .8)
        if f - flip < 8:
            sh = (1 - (f - flip) / 8) * 16; M = np.float32([[1, 0, (np.random.rand() - .5) * sh], [0, 1, (np.random.rand() - .5) * sh]])
            fr = cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
    return fr

def S_ict(f, a, b):
    """ICT 市場結構：拉近看。"""
    fr = bg_dark(); t = seg(f, a, b)
    src = clip('d_ict').at(lerp(TM['ict'], TM['ict1'], t))
    bx = [lerp(p, q, eio(t)) for p, q in zip(TM['ict_box0'], TM['ict_box1'])]
    show(fr, f, a, b, crop(src, bx), BW, BCX, H / 2, ry=-8, rx=3, drift=.06)
    title(fr, f, a, 'ICT 市場結構', '高低點、結構自動標記', y=H / 2)
    flash(fr, f, a); return fr

def S_draw(f, a, b, t0, speed, sub):
    fr = bg_dark(); src = cat('d_draw', t0, speed, f, a)
    show(fr, f, a, b, crop(src, CHART), BW, BCX, H / 2, ry=-8, rx=4)
    title(fr, f, a, '專業畫線', sub, y=H / 2)
    flash(fr, f, a); return fr

_YY, _XX = np.mgrid[0:H, 0:W].astype(np.float32)
_DG = (_XX / W + (H - _YY) / H) / 2   # 左下 0 → 右上 1
GX0, GY0, GX1, GY1 = 50, 45, 1571, 1042   # 16 格圖表區（CSS）
def _cam_H(C, yaw, pitch, fo, s):
    d = np.array([np.cos(pitch) * np.cos(yaw), np.cos(pitch) * np.sin(yaw), -np.sin(pitch)])
    r = np.cross(d, [0, 0, 1.]); r /= np.linalg.norm(r)
    dn = np.cross(d, r)
    r = -r                      # 平面座標是左手系，左右翻回來
    R = np.stack([r, dn, d])
    M = np.stack([R[:, 0], R[:, 1], -R @ C], 1)
    K = np.array([[fo, 0, W / 2], [0, fo, H / 2], [0, 0, 1.]])
    return K @ M @ np.diag([1 / s, 1 / s, 1]), r, dn, d

def _pose(u):
    """u 0→1 的鏡頭位置（世界座標：圖表平面 z=0，單位 CSS px）。"""
    bl = np.array([GX0 + 60., GY1 - 30.]); tr = np.array([GX1 - 120., GY0 + 80.])
    diag = np.arctan2(tr[1] - bl[1], tr[0] - bl[0])
    if u < .15:      # 貼近左下，很低
        q = u / .15; p = bl + (tr - bl) * .03 * q; z = 34; pit = .42; yaw = diag; fo = 900
    elif u < .6:     # 貼著表面斜斜飛到右上
        q = eio((u - .15) / .45); p = bl + (tr - bl) * lerp(.03, .92, q); z = lerp(34, 60, q); pit = .42; yaw = diag; fo = 900
    elif u < .8:     # 往上升、拉遠
        q = eio((u - .6) / .2)
        p0 = bl + (tr - bl) * .92; p1 = np.array([960., 1500.])
        p = p0 + (p1 - p0) * q; z = lerp(60, 1150, q); pit = lerp(.42, .95, q); yaw = lerp(diag, -np.pi / 2, q); fo = lerp(900, 1250, q)
    else:            # 斜斜看全部，慢慢推一點
        q = eo((u - .8) / .2)
        p = np.array([960., lerp(1500, 1420, q)]); z = lerp(1150, 1100, q); pit = .95; yaw = -np.pi / 2; fo = 1250
    return np.array([p[0], p[1], z]), yaw, pit, fo

_XX2, _YY2 = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
def S_grid(f, a, b):
    """16 圖：鏡頭幾乎貼著圖表，從左下斜斜飛到右上，升起來斜看全部，再一道光掃過。"""
    fr = bg_dark(True).astype(np.float32)
    tex = clip('d_grid').at(TM['grid0'] + (f - a) / FPS)
    s = tex.shape[1] / 1920
    n = b - a; u0 = (f - a) / n
    if u0 > .8:      # 光從左下掃到右上
        q = (u0 - .8) / .2
        th, tw = tex.shape[:2]
        yy, xx = np.mgrid[0:th:8, 0:tw:8].astype(np.float32)
        dg = (xx / tw + (th - yy) / th) / 2
        band = np.exp(-((dg - lerp(-.1, 1.1, q)) / .06) ** 2)
        band = cv2.resize(band, (tw, th))[..., None]
        tex = np.clip(tex + band * np.array([60, 110, 40.]), 0, 255).astype(np.uint8)
    subs = np.linspace(-.3, .3, 5) if .15 < u0 < .8 else [0]
    acc = np.zeros((H, W, 3), np.float32); aacc = np.zeros((H, W, 1), np.float32)
    for dd in subs:
        C, yaw, pit, fo = _pose(cl((f - a + dd) / n))
        Hm, r, dn, d = _cam_H(C, yaw, pit, fo, s)
        im = cv2.warpPerspective(tex, Hm, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        dz = r[2] * (_XX2 - W / 2) / fo + dn[2] * (_YY2 - H / 2) / fo + d[2]
        al = cv2.warpPerspective(np.full(tex.shape[:2], 255, np.uint8), Hm, (W, H))[..., None] / 255.0
        al = al * (dz < -1e-3)[..., None]
        acc += im * al; aacc += al
    al = aacc / len(subs)
    img = acc / np.maximum(aacc, 1e-6)
    out = (img * al + fr * (1 - al)).astype(np.uint8)
    if u0 > .8: ctitle(out, f, int(a + n * .8), '16 圖同屏', None, y=78)
    return out

def S_search(f, a, b, t0, speed):
    fr = bg_dark(); src = cat('d_search', t0, speed, f, a)
    show(fr, f, a, b, crop(src, SRCH), 1150, W / 2 + 340, H / 2 - 20, ry=-10, rx=4)
    title(fr, f, a, '商品搜尋', '上市・上櫃・美債', y=H / 2 + 20, x=110)
    flash(fr, f, a); return fr

def S_pat(f, a, b, t0, speed, box, w=900, sub='畫一筆，找出相似走勢', big='一筆找形態', nm='d_pat'):
    fr = bg_dark(); src = cat(nm, t0, speed, f, a)
    show(fr, f, a, b, crop(src, box), w, W / 2 + 350, H / 2, ry=-12, rx=3)
    label(fr, f, a, sub, big, y=H / 2)
    flash(fr, f, a); return fr

def S_pick(f, a, b):
    fr = bg_dark(); h = (a + b) // 2
    if f < h: src = clip('d_pick').at(TM['pick0'] + (f - a) / FPS * 1.2); s = a; bx = TM['box_pick0']
    else: src = clip('d_pick').at(TM['pick1'] + (f - h) / FPS * 1.0); s = h; bx = TM['box_pick']
    show(fr, f, s, b, crop(src, bx), 900, W / 2 + 350, H / 2, ry=-12, rx=3)
    label(fr, f, a, '不用畫也可以', '直接選型態', y=H / 2)
    flash(fr, f, s); return fr

def S_tabs(f, a, b, n=3):
    fr = bg_dark(True)
    L = [('d_pick', TM['tab_trad'], '傳統型態', TM['box_trad']), ('d_h05', TM['tab_h05'], '諧波型態', TM['box_tpl']), ('d_smc', TM['tab_smc'], 'SMC・ICT', TM['box_tpl'])]
    seglen = (b - a) / n; i = min(n - 1, int((f - a) / seglen)); s = int(a + i * seglen)
    nm, t0, big, box = L[i]
    src = clip(nm).at(t0 + (f - s) / FPS * .5)
    im, m = mk(crop(src, box), 900)
    quad(fr, im, m, W / 2 + 350, H / 2, punch(f, s) * (1 + .07 * eio(seg(f, s, s + seglen))), ry=-12 * (1 - .3 * seg(f, s, s + seglen)), rx=3)
    label(fr, f, s, '三種型態庫', big, y=H / 2)
    flash(fr, f, s); return fr

def S_mark(f, a, b, nm, t0, sub=None):
    fr = bg_dark(); src = cat(nm, t0, .6, f, a)
    show(fr, f, a, b, crop(src, (36, 84, 1570, 1060) if nm in ('d_harm', 'd_b1', 'd_g4', 'd_t4', 'd_s7', 'd_s1') else CHART), BW, BCX, H / 2, ry=-8, rx=4)
    title(fr, f, a, '標在圖上', sub, y=H / 2)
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
    logo(fr, W / 2, H / 2 - 50, 1, 1.25 * punch(f, a))
    e2 = eo(seg(f, a + 8, a + 18))
    textc(fr, '看盤・畫線・找形態', 64, W / 2, H / 2 + 130 + (1 - e2) * 20, e2, font=FM, color=GREY)
    flash(fr, f, a)
    if f > NF - 10: fr = (fr * (1 - seg(f, NF - 10, NF))).astype(np.uint8)
    return fr

if which == 'ig':
    SC = [(0, 6, lambda f, a, b: S_intro(f, a, b, bf(4))),
          (6, 10, S_kline), (10, 13, S_watch),
          (13, 19, lambda f, a, b: S_theme(f, a, b, bf(17))),
          (19, 23, S_ict),
          (23, 24.5, lambda f, a, b: S_draw(f, a, b, TM['fib0'], TM['fibv'] * 1.2, '費波那契・趨勢線')),
          (24.5, 26, lambda f, a, b: S_draw(f, a, b, TM['long0'], TM['longv'] * 1.2, '多空部位')),
          (26, 35, S_grid),
          (35, 37, lambda f, a, b: S_search(f, a, b, TM['srch0'], TM['srchv'] * 1.0)),
          (37, 41, lambda f, a, b: S_pat(f, a, b, TM['draw0'], TM['drawv_ig'] * 1.0, TM['box_draw'])),
          (41, 43.5, lambda f, a, b: S_pat(f, a, b, TM['res0'], .7, TM['box_res'], 840, '依相似度排序')),
          (43.5, 47, S_pick),
          (47, 53, S_tabs),
          (53, 56.5, lambda f, a, b: S_mark(f, a, b, 'd_t4', TM['mark_t4'], '傳統型態・頭肩頂')),
          (56.5, 60, lambda f, a, b: S_mark(f, a, b, 'd_g4', TM['mark_g4'], '諧波型態・蝴蝶')),
          (60, 63.5, lambda f, a, b: S_mark(f, a, b, 'd_s1', TM['mark_s1'], 'SMC・AMD 三段式')),
          (63.5, 65.5, lambda f, a, b: S_still(f, a, b, 'd_2330', CHART, 0, '台股 2330')),
          (65.5, 67.5, lambda f, a, b: S_still(f, a, b, 'd_us10y', CHART, 0, '美債殖利率')),
          (67.5, 77, S_end)]
else:
    SC = [(0, 4, lambda f, a, b: S_intro(f, a, b, bf(2))),
          (4, 7.5, S_kline), (7.5, 10, S_watch),
          (10, 15, lambda f, a, b: S_theme(f, a, b, bf(13))),
          (15, 17, S_ict),
          (17, 18, lambda f, a, b: S_draw(f, a, b, TM['fib0'], TM['fibv'] * 1.6, '費波那契・趨勢線')),
          (18, 19, lambda f, a, b: S_draw(f, a, b, TM['long0'], TM['longv'] * 1.6, '多空部位')),
          (19, 25.5, S_grid),
          (25.5, 27, lambda f, a, b: S_search(f, a, b, TM['srch0'], TM['srchv'] * 1.4)),
          (27, 29, lambda f, a, b: S_still(f, a, b, 'd_2330', CHART, 0, '台股 2330')),
          (29, 31.5, lambda f, a, b: S_pat(f, a, b, TM['draw0'], TM['drawv_dy'] * 1.0, TM['box_draw'])),
          (31.5, 33, lambda f, a, b: S_pat(f, a, b, TM['res0'], .8, TM['box_res'], 840, '依相似度排序')),
          (33, 35, S_pick),
          (35, 39, S_tabs),
          (39, 42, lambda f, a, b: S_mark(f, a, b, 'd_t4', TM['mark_t4'], '傳統型態・頭肩頂')),
          (42, 45, lambda f, a, b: S_mark(f, a, b, 'd_g4', TM['mark_g4'], '諧波型態・蝴蝶')),
          (45, 48, lambda f, a, b: S_mark(f, a, b, 'd_s1', TM['mark_s1'], 'SMC・AMD 三段式')),
          (48, 56, S_end)]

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
    if len(sys.argv) > 3 and sys.argv[2] == 'sample':
        n0 = bf(float(sys.argv[4])) if len(sys.argv) > 4 else 0
        n1 = bf(float(sys.argv[3])); dst = f'{out}/sample-{which}.mp4'
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                              '-ss', f'{n0 / FPS:.3f}', '-i', AUD, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p',
                              '-c:a', 'aac', '-b:a', '256k', '-af', f'afade=t=out:st={(n1 - n0) / FPS - 0.4:.2f}:d=0.4', '-shortest', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
        for i in range(n0, n1): p.stdin.write(frame(i).tobytes())
        p.stdin.close(); p.wait(); print(dst); sys.exit()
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
