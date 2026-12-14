"""Trading SU 15 秒宣傳片：真實網站截圖 + 暗色綠光風格。輸出 1920x1080 30fps。"""
import cv2, numpy as np, subprocess, sys, math, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1920, 1080, 30
N = 15 * FPS
C = '/home/claude/promo/c/cap/'
FB = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
FM = '/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc'
GREEN = (122, 224, 34)   # BGR
RED = (79, 59, 255)

ONLY = None
if len(sys.argv) > 1 and sys.argv[1] != 'all':
    ONLY = [int(x) for x in sys.argv[1].split(',')]

# ---------- helpers ----------
def cl(x, a=0, b=1): return max(a, min(b, x))
def eo(t): t = cl(t); return 1 - (1 - t) ** 3
def eio(t): t = cl(t); return 3 * t * t - 2 * t * t * t
def seg(f, a, b): return cl((f - a) / max(1, b - a))
def lerp(a, b, t): return a + (b - a) * t

_tc = {}
def text(s, size, font=FB, color=(255, 255, 255), spacing=0, glow=None):
    k = (s, size, font, color, spacing, glow)
    if k in _tc: return _tc[k]
    f = ImageFont.truetype(font, size, index=3)
    if spacing:
        ws = [f.getbbox(ch)[2] for ch in s]
        tw = int(sum(ws) + spacing * (len(s) - 1))
    else:
        bb = f.getbbox(s); tw = bb[2]
    th = int(size * 1.35)
    pad = int(size * 0.6) if glow else 4
    im = Image.new('RGBA', (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rgb = (color[2], color[1], color[0])
    def draw(dd, fill):
        x = pad
        if spacing:
            for ch, w in zip(s, ws): dd.text((x, pad), ch, font=f, fill=fill); x += w + spacing
        else:
            dd.text((pad, pad), s, font=f, fill=fill)
    if glow:
        g = Image.new('RGBA', im.size, (0, 0, 0, 0)); draw(ImageDraw.Draw(g), (glow[2], glow[1], glow[0], 200))
        g = g.filter(ImageFilter.GaussianBlur(size * 0.22)); im = Image.alpha_composite(im, g); d = ImageDraw.Draw(im)
    draw(d, rgb + (255,))
    a = np.array(im); out = (a[..., [2, 1, 0]], a[..., 3])
    _tc[k] = out
    return out

def over(fr, rgb, a, x, y, op=1.0):
    """alpha 疊圖（uint8），左上角 (x,y)。"""
    h, w = a.shape
    x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1 or op <= 0: return
    s = (slice(y0 - y, y1 - y), slice(x0 - x, x1 - x))
    al = a[s]
    if op < 1: al = (al.astype(np.uint16) * int(op * 255) // 255).astype(np.uint8)
    al3 = cv2.merge([al, al, al])
    roi = fr[y0:y1, x0:x1]
    fr[y0:y1, x0:x1] = cv2.add(cv2.multiply(rgb[s], al3, scale=1 / 255), cv2.multiply(roi, 255 - al3, scale=1 / 255))

def textc(fr, s, size, cx, cy, op=1, **kw):
    rgb, a = text(s, size, **kw); h, w = a.shape
    over(fr, rgb, a, cx - w / 2, cy - h / 2, op)

def textl(fr, s, size, x, cy, op=1, **kw):
    rgb, a = text(s, size, **kw); h, w = a.shape
    pad = int(size * 0.6) if kw.get('glow') else 4
    over(fr, rgb, a, x - pad, cy - h / 2, op)

def rr_mask(w, h, r):
    m = np.zeros((h, w), np.uint8)
    cv2.rectangle(m, (r, 0), (w - r, h), 255, -1); cv2.rectangle(m, (0, r), (w, h - r), 255, -1)
    for cx, cy in [(r, r), (w - r - 1, r), (r, h - r - 1), (w - r - 1, h - r - 1)]:
        cv2.circle(m, (cx, cy), r, 255, -1, cv2.LINE_AA)
    return m

def card(img, w, r=28, border=(60, 70, 60)):
    h = int(img.shape[0] * w / img.shape[1])
    im = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    m = rr_mask(w, h, r)
    cv2.rectangle(im, (0, 0), (w - 1, h - 1), border, 2, cv2.LINE_AA)
    return im, m

def quad(fr, src, mask, cx, cy, scale, ry=0, rx=0, rz=0, op=1.0, shadow=True):
    """把一張卡片以 3D 旋轉投影到畫面上。ry/rx 度數。"""
    h, w = mask.shape
    pts = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]], float) * scale
    a, b, c = math.radians(rx), math.radians(ry), math.radians(rz)
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    P = pts @ (Rz @ Ry @ Rx).T
    fz = 2200.0
    dst = np.float32([[cx + p[0] * fz / (fz + p[2]), cy + p[1] * fz / (fz + p[2])] for p in P])
    S = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    M = cv2.getPerspectiveTransform(S, dst)
    x0, y0 = np.floor(dst.min(0)).astype(int) - 60; x1, y1 = np.ceil(dst.max(0)).astype(int) + 60
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x0 >= x1 or y0 >= y1: return
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], float) @ M
    sz = (x1 - x0, y1 - y0)
    wi = cv2.warpPerspective(src, T, sz, flags=cv2.INTER_LINEAR)
    wm = cv2.warpPerspective(mask, T, sz, flags=cv2.INTER_LINEAR)
    roi = fr[y0:y1, x0:x1]
    if shadow:
        sm = cv2.GaussianBlur(cv2.resize(wm, (sz[0] // 4 + 1, sz[1] // 4 + 1)), (0, 0), 6)
        sm = cv2.resize(sm, sz)
        sm = np.roll(sm, 24, axis=0)
        sm = (sm.astype(np.uint16) * int(150 * op) // 255).astype(np.uint8)
        roi[:] = cv2.multiply(roi, cv2.merge([255 - sm] * 3), scale=1 / 255)
    if op < 1: wm = (wm.astype(np.uint16) * int(op * 255) // 255).astype(np.uint8)
    m3 = cv2.merge([wm] * 3)
    roi[:] = cv2.add(cv2.multiply(wi, m3, scale=1 / 255), cv2.multiply(roi, 255 - m3, scale=1 / 255))

# ---------- backgrounds ----------
yy, xx = np.mgrid[0:H, 0:W]
def radial(cx, cy, rad, color, k=1.0):
    d = np.sqrt(((xx - cx) / rad) ** 2 + ((yy - cy) / rad) ** 2)
    v = np.clip(1 - d, 0, 1) ** 2 * k
    return (v[..., None] * np.array(color, float)).astype(np.uint8)

BG_DARK = np.full((H, W, 3), (6, 8, 6), np.uint8)
BG_DARK = cv2.add(BG_DARK, radial(W / 2, H * 0.55, 1300, (18, 30, 16)))
BG_GREEN = np.full((H, W, 3), (8, 16, 6), np.uint8)
BG_GREEN = cv2.add(BG_GREEN, radial(W * 0.55, H * 0.5, 1150, (40, 120, 30)))
BG_GREEN = cv2.add(BG_GREEN, radial(W * 0.15, H * 0.9, 700, (20, 70, 10)))
# 背景細格線
KB = np.clip((np.arange(H) - 700) / 300, 0, 1)[:, None, None]
GRID = np.zeros((H, W, 3), np.uint8)
for x in range(0, W, 80): cv2.line(GRID, (x, 0), (x, H), (14, 18, 14), 1)
for y in range(0, H, 80): cv2.line(GRID, (0, y), (W, y), (14, 18, 14), 1)

def streak(fr, f, cx, cy, rx, ry, a0, a1, color, prog, width=6, tail=70):
    """發光弧線：prog 0..1 從 a0 掃到 a1，帶漸淡尾巴。"""
    lay = np.zeros((H // 4, W // 4, 3), np.uint8)
    core = np.zeros((H, W, 3), np.uint8)
    head = lerp(a0, a1, prog)
    steps = 40
    for i in range(steps):
        t0 = head - (a1 - a0) * 0 - tail * (i / steps) * (1 if a1 > a0 else -1)
        t1 = head - tail * ((i + 1) / steps) * (1 if a1 > a0 else -1)
        k = (1 - i / steps) ** 1.6
        col = tuple(int(c * k) for c in color)
        lo, hi = sorted([t0, t1])
        cv2.ellipse(lay, (int(cx / 4), int(cy / 4)), (int(rx / 4), int(ry / 4)), 0, lo, hi, col, max(2, int(width * 1.8 / 4 * 4)), cv2.LINE_AA)
        cv2.ellipse(core, (int(cx), int(cy)), (int(rx), int(ry)), 0, lo, hi, tuple(int(lerp(c, 255, 0.55) * k) for c in color), max(1, int(width * k)), cv2.LINE_AA)
    lay = cv2.GaussianBlur(lay, (0, 0), 5)
    g = cv2.resize(lay, (W, H), interpolation=cv2.INTER_LINEAR)
    fr[:] = cv2.add(fr, cv2.add(g, g))
    fr[:] = cv2.add(fr, core)

# ---------- assets ----------
def ld(n): return cv2.imread(C + n + '.jpg')
CHART = ld('d_chart')[76:1948, 104:3028]
SEARCH = ld('d_search')[238:712, 1400:2440]
HOME = ld('d_home')[40:2060, 560:3280]
GURU = ld('m_guru')
MHOME = ld('m_home')
MCHART = ld('m_chart')
MHOME2 = ld('m_home2')

g = json.load(open('/tmp/gud/guru/guru.json'))['g']
BUF = next(x for x in g if x['k'] == 'buffett')
BUF_V = round(BUF['eq'] / 1e8)           # 億美元
NG = len(g)
BX = json.load(open('/tmp/bxd/bx/list.json')); NSYM = len(BX['P']) + len(BX['S'])

search_c = card(SEARCH, 1040, 26)
chart_c = card(CHART, 1380, 22)
home_c = card(HOME, 1500, 26)
ph = lambda im: card(im, 470, 52, (80, 90, 80))
guru_c, mhome_c, mchart_c, mhome2_c = ph(GURU), ph(MHOME), ph(MCHART), ph(MHOME2)

def logo(fr, cx, cy, op, scale=1.0, blur=0):
    """SU 方塊 + Trading SU 字樣。"""
    s = int(150 * scale)
    ic = cv2.imread('/home/claude/trading-su/icon-512.png', cv2.IMREAD_UNCHANGED)
    ic = cv2.resize(ic, (s, s), interpolation=cv2.INTER_AREA)
    badge, m = ic[..., :3].copy(), ic[..., 3].copy()
    nrgb, na = text('Trading SU', int(118 * scale), glow=GREEN)
    tw = s + int(36 * scale) + na.shape[1] - int(118 * scale * 1.2)
    x = cx - tw / 2
    if blur:
        k = int(blur) * 2 + 1
        nrgb = cv2.GaussianBlur(nrgb, (k, k), 0); na = cv2.GaussianBlur(na, (k, k), 0)
    over(fr, badge, m, x, cy - s / 2, op)
    over(fr, nrgb, na, x + s + 36 * scale - int(118 * scale * 0.6), cy - na.shape[0] / 2, op)

def caption(fr, f, a, title, sub, x=110, y=930):
    t = seg(f, a, a + 14)
    op = eo(t)
    textl(fr, title, 62, x, y - 36 + (1 - op) * 30, op)
    if sub: textl(fr, sub, 30, x + 2, y + 30 + (1 - op) * 30, op * 0.75, font=FM, color=(200, 220, 200))

# ---------- scenes ----------
def frame(f):
    # S1 0-66 光線 + 標誌
    if f < 66:
        fr = BG_DARK.copy()
        p = eio(seg(f, 0, 40))
        streak(fr, f, 1540, 120, 520, 300, 160, 40, GREEN, p, 7, 80)
        streak(fr, f, 360, 990, 520, 300, -20, -150, RED, p, 7, 80)
        t = seg(f, 26, 56)
        if t > 0:
            logo(fr, W / 2, H / 2, eo(t), 1.0 + 0.12 * (1 - eo(t)), blur=12 * (1 - eo(t)))
        if f > 56:
            o = seg(f, 56, 66); fr[:] = cv2.addWeighted(fr, 1 - o * 0.85, np.zeros_like(fr), 0, 0)
        return fr
    # S2 66-150 真實 K 線由左往右亮起
    if f < 150:
        fr = cv2.add(BG_DARK, GRID)
        t = seg(f, 66, 150)
        sc = lerp(0.90, 0.99, eio(t))
        im, m = chart_c
        rev = eo(seg(f, 66, 118))
        m2 = m.copy(); cut = int(m.shape[1] * rev)
        m2[:, cut:] = 0
        quad(fr, im, m2, W / 2 + 60 + 30 * t, H / 2 - 50, sc, ry=lerp(-14, -3, eio(t)), rx=lerp(8, 2, eio(t)), op=eo(seg(f, 66, 78)))
        if rev < 1:  # 亮綠掃描邊
            x = W / 2 + 60 + 30 * t + (cut - m.shape[1] / 2) * sc
            lay = np.zeros((H // 4, W // 4, 3), np.uint8)
            cv2.line(lay, (int(x / 4), 30), (int(x / 4), H // 4 - 30), GREEN, 4, cv2.LINE_AA)
            lay = cv2.GaussianBlur(lay, (0, 0), 6)
            gg = cv2.resize(lay, (W, H)); fr[:] = cv2.add(fr, cv2.add(gg, gg))
            cv2.line(fr, (int(x), 140), (int(x), H - 140), (200, 255, 200), 2, cv2.LINE_AA)
        fr[:] = (fr * (1 - 0.8 * KB)).astype(np.uint8)
        caption(fr, f, 92, '即時 K 線，看得比別人清楚', f'BingX {NSYM:,} 個商品・TradingView 級繪圖工具')
        if f > 140: fr[:] = cv2.addWeighted(fr, 1 - seg(f, 140, 150) * 0.7, np.zeros_like(fr), 0, 0)
        return fr
    # S3 150-222 搜尋
    if f < 222:
        fr = cv2.add(BG_DARK, GRID)
        bg = cv2.GaussianBlur(cv2.resize(CHART, (W // 4, H // 4)), (0, 0), 4)
        fr[:] = cv2.addWeighted(fr, 1, cv2.resize(bg, (W, H)), 0.28, 0)
        t = seg(f, 150, 222)
        im, m = search_c
        quad(fr, im, m, W / 2, lerp(H / 2 + 180, H / 2 - 60, eo(seg(f, 150, 176))), lerp(1.05, 1.22, eio(t)),
             rx=lerp(24, 0, eo(seg(f, 150, 182))), ry=lerp(-10, 4, eio(t)), op=eo(seg(f, 150, 164)))
        caption(fr, f, 170, '一鍵搜尋任何商品', '加密貨幣・美股・外匯・期貨')
        if f > 212: fr[:] = cv2.addWeighted(fr, 1 - seg(f, 212, 222) * 0.6, np.zeros_like(fr), 0, 0)
        return fr
    # S4 222-330 綠光 + 手機卡片 + 大師持倉
    if f < 330:
        fr = BG_GREEN.copy()
        t = seg(f, 222, 330)
        drift = eio(t)
        lay = [(mhome_c, 1320, 560, 0.86, -22, 6, -4, 222), (mchart_c, 1700, 520, 0.74, -30, 4, 3, 230),
               (guru_c, 1060, 540, 1.0, -16, 4, -2, 226)]
        for (im, m), cx, cy, sc, ry, rx, rz, st in lay:
            e = eo(seg(f, st, st + 22))
            quad(fr, im, m, cx + (1 - e) * 500 - 50 * drift, cy + (1 - e) * 120 - 20 * drift, sc * lerp(0.92, 1.0, e),
                 ry=ry + 8 * drift, rx=rx, rz=rz, op=e)
        e = eo(seg(f, 238, 262))
        textl(fr, '大師持倉', 54, 120, 330 + (1 - e) * 30, e, color=(200, 240, 200))
        n = int(BUF_V * eo(seg(f, 244, 292)))
        textl(fr, f'{n:,}', 168, 112, 470 + (1 - e) * 30, e, glow=GREEN)
        textl(fr, '億美元・巴菲特 2026 Q3', 40, 120, 615, e * 0.9, font=FM)
        e2 = eo(seg(f, 268, 290))
        textl(fr, f'{NG} 位投資大師・SEC 13F 真實申報', 34, 120, 700, e2 * 0.8, font=FM, color=(170, 230, 170))
        if f > 320: fr[:] = cv2.addWeighted(fr, 1 - seg(f, 320, 330) * 0.6, np.zeros_like(fr), 0, 0)
        return fr
    # S5 330-396 首頁市場摘要
    if f < 396:
        fr = cv2.add(BG_DARK, GRID)
        fr[:] = cv2.add(fr, radial(W * 0.5, H * 0.3, 1000, (10, 40, 8)))
        t = seg(f, 330, 396)
        im, m = home_c
        quad(fr, im, m, W / 2 + 120, lerp(H / 2 + 260, H / 2 + 120, eio(t)), lerp(0.80, 0.88, eio(t)),
             rx=lerp(30, 18, eio(t)), ry=-6, op=eo(seg(f, 330, 344)))
        fade = np.zeros((H, W), np.uint8); fade[:] = np.clip((yy[:, 0:1] - 560) * 0.9, 0, 255).astype(np.uint8).repeat(1, 1)
        # 下方淡出，讓字清楚
        k = np.clip((np.arange(H) - 600) / 380, 0, 1)[:, None, None]
        fr[:] = (fr * (1 - 0.85 * k)).astype(np.uint8)
        caption(fr, f, 340, '整個市場，一頁看完', '美股・加密・期貨・外匯 即時更新', y=920)
        if f > 386: fr[:] = cv2.addWeighted(fr, 1 - seg(f, 386, 396) * 0.85, np.zeros_like(fr), 0, 0)
        return fr
    # S6 396-450 結尾
    fr = BG_DARK.copy()
    p = eio(seg(f, 396, 430))
    streak(fr, f, 1500, 980, 560, 300, 200, 330, GREEN, p, 7, 90)
    streak(fr, f, 420, 100, 560, 300, 20, 150, RED, p, 6, 70)
    e = eo(seg(f, 402, 426))
    logo(fr, W / 2, H / 2 - 50, e, 1.0 + 0.08 * (1 - e), blur=10 * (1 - e))
    e2 = eo(seg(f, 418, 436))
    textc(fr, '免費看盤・現在就開始', 44, W / 2, H / 2 + 90 + (1 - e2) * 20, e2, font=FM)
    textc(fr, 'gosu1-66.github.io/trading-su', 32, W / 2, H / 2 + 160, e2 * 0.7, font=FM, color=(160, 230, 160))
    return fr


if __name__ == '__main__':
    if ONLY:
        for f in ONLY:
            cv2.imwrite(f'/home/claude/promo/f{f:03d}.jpg', frame(f), [cv2.IMWRITE_JPEG_QUALITY, 90])
        sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                          '/home/claude/promo/body.tmp.mp4'], stdin=subprocess.PIPE)
    for f in range(N):
        p.stdin.write(frame(f).tobytes())
        if f % 50 == 0: print(f, flush=True)
    p.stdin.close(); sys.exit(p.wait())
