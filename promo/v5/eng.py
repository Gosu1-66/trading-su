"""直式宣傳短片引擎：1080x1920 30fps。素材＝網站實錄（CDP screencast 每格 + 時間戳）。"""
import json, math, os, functools, random
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
CAP = os.environ.get('CAP', '/tmp/pc/cap/cap')
FONT = '/tmp/fonts/NotoSansTC-Black.otf'
FONTB = '/tmp/fonts/NotoSansTC-Bold.otf'
BLUE = (255, 110, 20)      # BGR of #146eff
BLUE_RGB = (20, 110, 255)
GREEN_RGB = (34, 197, 94)


def ease(t):  # smoothstep-ish ease in out
    t = min(1, max(0, t)); return t * t * (3 - 2 * t)


def eout(t, p=3):
    t = min(1, max(0, t)); return 1 - (1 - t) ** p


def lerp(a, b, t): return a + (b - a) * t


# ---------------- sources ----------------
class Clip:
    def __init__(self, name):
        self.d = os.path.join(CAP, name)
        m = json.load(open(self.d + '/meta.json'))
        t0 = m[0][1]
        self.ts = np.array([x[1] - t0 for x in m]); self.fn = [x[0] for x in m]
        self.dur = self.ts[-1]

    @functools.lru_cache(maxsize=48)
    def img(self, i):
        return cv2.imread(os.path.join(self.d, self.fn[i]))

    def at(self, t):
        i = int(np.searchsorted(self.ts, t, side='right') - 1)
        return self.img(max(0, min(i, len(self.fn) - 1)))


@functools.lru_cache(maxsize=32)
def still(name):
    return cv2.imread(os.path.join(CAP, name + '.jpg'))


_clips = {}
def clip(n):
    if n not in _clips: _clips[n] = Clip(n)
    return _clips[n]


def cam(src, cx, cy, z, rot=0.0, blur=0):
    """把 src 以 (cx,cy) 為中心、縮放 z（1=整張寬度塞滿 1080）放到 1080x1920。"""
    sh, sw = src.shape[:2]
    cx, cy = cx * sw / 960, cy * sw / 960   # 座標用 CSS px（960 寬）
    k = z * W / sw
    a = math.radians(rot); c, s = math.cos(a) * k, math.sin(a) * k
    M = np.array([[c, -s, W / 2 - (c * cx - s * cy)], [s, c, H / 2 - (s * cx + c * cy)]], np.float32)
    out = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT, borderValue=(12, 12, 14))
    if blur:
        out = zoom_blur(out, blur)
    return out


def zoom_blur(img, amt):
    acc = img.astype(np.float32); n = 1
    for i in range(1, 5):
        s = 1 + amt * i / 4
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s)
        acc += cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT).astype(np.float32); n += 1
    return (acc / n).astype(np.uint8)


def rgb_split(img, d):
    d = int(d)
    if d <= 0: return img
    o = img.copy()
    o[:, d:, 2] = img[:, :-d, 2]; o[:, :-d, 0] = img[:, d:, 0]
    return o


def glitch(img, amt, seed):
    rnd = random.Random(seed); o = rgb_split(img, 14 * amt)
    for _ in range(int(6 * amt)):
        y = rnd.randrange(0, H - 80); hh = rnd.randrange(10, 80); dx = rnd.randrange(-60, 60)
        o[y:y + hh] = np.roll(o[y:y + hh], dx, axis=1)
    return o


def vignette():
    y, x = np.mgrid[0:H, 0:W]
    r = np.sqrt(((x - W / 2) / (W * .75)) ** 2 + ((y - H / 2) / (H * .75)) ** 2)
    return np.clip(1 - 0.35 * r ** 2, 0.55, 1).astype(np.float32)[..., None]
VIG = vignette()


# ---------------- text ----------------
@functools.lru_cache(maxsize=256)
def text_img(txt, size, color=(255, 255, 255), glow=BLUE_RGB, font=FONT, stroke=0, track=0):
    """回傳 RGBA numpy（含藍色光暈）。"""
    f = ImageFont.truetype(font, size)
    lines = txt.split('\n')
    bbs = [f.getbbox(l) for l in lines]
    lw = [b[2] - b[0] + track * max(0, len(l) - 1) for b, l in zip(bbs, lines)]
    lh = int(size * 1.22)
    pad = int(size * .6)
    w = max(lw) + pad * 2; h = lh * len(lines) + pad * 2
    base = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(base)

    def draw(dd, fill, sw=0, sf=None):
        for i, l in enumerate(lines):
            x = pad + (max(lw) - lw[i]) / 2 - bbs[i][0]; y = pad + i * lh - int(size * .08)
            if track:
                for ch in l:
                    dd.text((x, y), ch, font=f, fill=fill, stroke_width=sw, stroke_fill=sf); x += f.getlength(ch) + track
            else:
                dd.text((x, y), l, font=f, fill=fill, stroke_width=sw, stroke_fill=sf)
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0)); draw(ImageDraw.Draw(g), glow + (255,), max(2, size // 14), glow + (255,))
        g1 = g.filter(ImageFilter.GaussianBlur(size * .22)); g2 = g.filter(ImageFilter.GaussianBlur(size * .07))
        base = Image.alpha_composite(base, g1); base = Image.alpha_composite(base, g2)
    sh = Image.new('RGBA', (w, h), (0, 0, 0, 0)); draw(ImageDraw.Draw(sh), (0, 0, 0, 170), stroke, (0, 0, 0, 170))
    sh = sh.filter(ImageFilter.GaussianBlur(size * .05))
    base = Image.alpha_composite(sh, base)
    draw(d := ImageDraw.Draw(base), color + (255,), stroke, (0, 0, 0, 255) if stroke else None)
    return np.array(base)


def paste_rgba(dst, rgba, cx, cy, scale=1.0, alpha=1.0, rot=0):
    if alpha <= 0.01: return dst
    im = rgba
    if scale != 1 or rot:
        h, w = im.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, scale)
        nw, nh = int(w * scale * 1.2) + 2, int(h * scale * 1.2) + 2
        M[0, 2] += nw / 2 - w / 2; M[1, 2] += nh / 2 - h / 2
        im = cv2.warpAffine(im, M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    h, w = im.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    ax0, ay0 = max(0, x0), max(0, y0); ax1, ay1 = min(W, x0 + w), min(H, y0 + h)
    if ax1 <= ax0 or ay1 <= ay0: return dst
    s = im[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0].astype(np.float32)
    a = s[..., 3:4] / 255 * alpha
    rgb = s[..., 2::-1]  # RGBA -> BGR
    reg = dst[ay0:ay1, ax0:ax1].astype(np.float32)
    dst[ay0:ay1, ax0:ax1] = (reg * (1 - a) + rgb * a).astype(np.uint8)
    return dst


def caption(fr, txt, lt, y=1500, size=104, color=(255, 255, 255), glow=BLUE_RGB, dur=None, pop=True, stroke=0, track=0, font=FONT):
    """lt=出現後秒數。彈出：1.35→1（0.16 秒），尾巴 0.08 秒淡出。"""
    if lt < 0: return fr
    im = text_img(txt, size, color, glow, font, stroke, track)
    sc = 1.0; al = 1.0
    if pop:
        p = eout(lt / 0.16, 3); sc = lerp(1.45, 1.0, p); al = min(1, lt / 0.06)
    if dur is not None and lt > dur - 0.07:
        al *= max(0, (dur - lt) / 0.07)
    return paste_rgba(fr, im, W / 2, y, sc, al)


def tag(fr, txt, lt, y, size=46, bg=(20, 110, 255), fg=(255, 255, 255), dur=None):
    """藍底圓角小標籤（滑入）。"""
    if lt < 0: return fr
    f = ImageFont.truetype(FONTB, size); b = f.getbbox(txt)
    w, h = b[2] - b[0] + size, int(size * 1.6)
    im = Image.new('RGBA', (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), radius=h // 2, fill=bg + (235,))
    d.text((20 + size / 2 - b[0], 20 + (h - (b[3] - b[1])) / 2 - b[1]), txt, font=f, fill=fg + (255,))
    p = eout(lt / 0.18)
    al = p
    if dur is not None and lt > dur - 0.07: al *= max(0, (dur - lt) / 0.07)
    return paste_rgba(fr, np.array(im), W / 2, y + (1 - p) * 40, 1, al)


# ---------------- logo ----------------
SU_PTS = [(12.00, 57.50), (30.00, 42.39), (36.50, 51.89), (51.29, 39.49)]
SU_HEAD = [(54.50, 36.79), (52.11, 43.89), (47.09, 37.92)]


def logo(fr, cx, cy, size, prog=1.0, box=True, alpha=1.0, glow=True):
    """畫 SU Logo；prog 0→1 綠線從左到右長出來（最後出箭頭）。size=方塊邊長(px)。"""
    S = size / 64.0
    L = Image.new('RGBA', (int(size * 1.6), int(size * 1.6)), (0, 0, 0, 0))
    o = size * .3
    d = ImageDraw.Draw(L)
    if box:
        d.rounded_rectangle((o + 1 * S, o + 1 * S, o + 63 * S, o + 63 * S), radius=14 * S, fill=(11, 15, 14, 255), outline=(43, 53, 49, 255), width=max(1, int(2 * S)))
    f = ImageFont.truetype(FONT, int(25 * S))
    tb = f.getbbox('SU')
    d.text((o + 32 * S - (tb[2] - tb[0]) / 2 - tb[0], o + 35 * S - 25 * S * .78), 'SU', font=f, fill=(255, 255, 255, 255))
    # 綠線
    segs = [(SU_PTS[i], SU_PTS[i + 1]) for i in range(3)]
    ln = [math.dist(a, b) for a, b in segs]; tot = sum(ln) + 6
    rem = prog * tot
    G = Image.new('RGBA', L.size, (0, 0, 0, 0)); g = ImageDraw.Draw(G)
    P = lambda p: (o + p[0] * S, o + p[1] * S)
    pts = [P(SU_PTS[0])]
    for (a, b), l in zip(segs, ln):
        if rem <= 0: break
        t = min(1, rem / l); pts.append(P((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))); rem -= l
    if len(pts) > 1:
        g.line(pts, fill=GREEN_RGB + (255,), width=max(2, int(3.4 * S)), joint='curve')
        r = 1.7 * S; g.ellipse((pts[0][0] - r, pts[0][1] - r, pts[0][0] + r, pts[0][1] + r), fill=GREEN_RGB + (255,))
    if rem > 0:
        g.polygon([P(p) for p in SU_HEAD], fill=GREEN_RGB + (255,))
    if glow:
        gl = G.filter(ImageFilter.GaussianBlur(4 * S))
        L = Image.alpha_composite(L, gl)
    L = Image.alpha_composite(L, G)
    return paste_rgba(fr, np.array(L), cx, cy, 1, alpha)


# ---------------- sky (day -> night) ----------------
def sky(p, seed=3):
    """p 0=正午 1=深夜：天空漸層、太陽落下、月亮升起、星星。回傳 BGR。"""
    y = np.linspace(0, 1, H)[:, None]
    day_top, day_bot = np.array([255, 190, 90]), np.array([255, 240, 205])    # BGR
    dusk_top, dusk_bot = np.array([120, 60, 120]), np.array([80, 140, 255])
    nig_top, nig_bot = np.array([40, 12, 4]), np.array([90, 38, 16])
    if p < .5:
        q = ease(p / .5); top = lerp(day_top, dusk_top, q); bot = lerp(day_bot, dusk_bot, q)
    else:
        q = ease((p - .5) / .5); top = lerp(dusk_top, nig_top, q); bot = lerp(dusk_bot, nig_bot, q)
    img = (top[None, :] * (1 - y) + bot[None, :] * y)[:, None, :].repeat(W, 1).astype(np.float32)
    # 星星
    if p > .45:
        rnd = np.random.RandomState(seed); n = 220
        xs, ys, br = rnd.randint(0, W, n), rnd.randint(0, int(H * .7), n), rnd.rand(n)
        a = ease((p - .45) / .45)
        for x, yy, b in zip(xs, ys, br):
            r = 1 + int(b * 2.5); cv2.circle(img, (int(x), int(yy)), r, (255, 245, 235), -1, cv2.LINE_AA) if b * a > .3 else None
    # 太陽 / 月亮沿弧線
    ov = np.zeros((H, W, 3), np.float32)
    sx = lerp(W * .5, W * .9, p); sy = H * .28 + (p ** 1.4) * H * .9
    cv2.circle(ov, (int(sx), int(sy)), 230, (40, 170, 255), -1, cv2.LINE_AA); ov = cv2.GaussianBlur(ov, (0, 0), 70)
    img += ov * (1 - p) * 1.2
    cv2.circle(img, (int(sx), int(sy)), 110, (120, 225, 255), -1, cv2.LINE_AA)
    my = H * 1.1 - ease(min(1, p * 1.25)) * H * .85; mx = lerp(W * .15, W * .5, p)
    mo = np.zeros((H, W, 3), np.float32)
    cv2.circle(mo, (int(mx), int(my)), 150, (255, 230, 200), -1, cv2.LINE_AA); mo = cv2.GaussianBlur(mo, (0, 0), 60)
    img += mo * .6 * p
    cv2.circle(img, (int(mx), int(my)), 95, (235, 245, 250), -1, cv2.LINE_AA)
    cv2.circle(img, (int(mx + 40), int(my - 28)), 88, tuple(float(v) for v in (top * .6 + bot * .4)), -1, cv2.LINE_AA)
    return np.clip(img, 0, 255).astype(np.uint8)


def blend(a, b, t):
    return cv2.addWeighted(a, 1 - t, b, t, 0)


def card(fr, src, cx, cy, w, radius=34, shadow=True, alpha=1.0, rot=0):
    """把 src 縮成寬 w 的圓角卡片貼到 fr。"""
    h = int(src.shape[0] * w / src.shape[1])
    im = cv2.resize(src, (int(w), h), interpolation=cv2.INTER_AREA)
    rgba = np.zeros((h + 80, int(w) + 80, 4), np.uint8)
    mask = np.zeros((h, int(w)), np.uint8)
    cv2.rectangle(mask, (radius, 0), (int(w) - radius, h), 255, -1); cv2.rectangle(mask, (0, radius), (int(w), h - radius), 255, -1)
    for (x, y) in [(radius, radius), (int(w) - radius, radius), (radius, h - radius), (int(w) - radius, h - radius)]:
        cv2.circle(mask, (x, y), radius, 255, -1, cv2.LINE_AA)
    if shadow:
        sm = np.zeros(rgba.shape[:2], np.uint8); sm[40:40 + h, 40:40 + int(w)] = mask
        sm = cv2.GaussianBlur(sm, (0, 0), 18)
        rgba[..., 3] = (sm * .75).astype(np.uint8)
    rgba[40:40 + h, 40:40 + int(w), :3] = im[..., ::-1]
    sl = rgba[40:40 + h, 40:40 + int(w)]
    sl[..., 3] = np.maximum(sl[..., 3], mask)
    # 藍色細框
    cv2.rectangle(rgba, (40, 40), (40 + int(w) - 1, 40 + h - 1), (0, 0, 0, 0), 0)
    return paste_rgba(fr, rgba, cx, cy + 20, 1, alpha, rot)


def bg_blur(src, dark=.45):
    b = cv2.resize(src, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    b = cv2.GaussianBlur(b, (0, 0), 4)
    b = cv2.resize(b, (W, H), interpolation=cv2.INTER_LINEAR)
    return (b * dark).astype(np.uint8)
