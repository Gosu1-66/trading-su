"""Trading SU 15 秒宣傳片：真實網站截圖 + 暗色綠光風格。輸出 1920x1080 30fps。"""
import cv2, numpy as np, subprocess, sys, math, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1920, 1080, 30
N = 15 * FPS
C = '/home/claude/promo/c/cap/'
FB = '/tmp/fonts/NotoSansTC-Bold.otf'
FM = '/tmp/fonts/NotoSansTC-Medium.otf'
GREEN = (122, 224, 34)   # BGR
RED = (79, 59, 255)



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
    f = ImageFont.truetype(font, size)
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

