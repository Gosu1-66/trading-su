"""兩支直式宣傳片：python render.py ig|dy [preview]"""
import sys, os, subprocess, math, random
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
from eng import *

which = sys.argv[1]
PREV = len(sys.argv) > 2 and sys.argv[2] == 'preview'
AT = [float(x) for x in sys.argv[3:]] if len(sys.argv) > 2 and sys.argv[2] == 'at' else None
if which == 'ig':
    T = 60 / 143; NB = 56; AUD = '/tmp/aud/ig_cut.wav'; DROP = 16
else:
    T = 60 / 111.5; NB = 38; AUD = '/tmp/aud/dy_cut.wav'; DROP = 14
DUR = NB * T
NF = int(round(DUR * FPS))
OUT = f'/tmp/promo_out/{which}'
os.makedirs(OUT, exist_ok=True)

# ---- 鏡頭定義 ----
# 來源像素座標（1440x2561）
CH = (331, 857)          # 圖表中心
PAD = (480, 928)         # 手畫板
MOD = (480, 853)         # 形態視窗
RES = (480, 1253)         # 結果清單


def C(name, t0, speed, c0, z0, c1=None, z1=None, rot0=0, rot1=0, ez=ease):
    """回傳 shot(lt, d)：影片片段，從 t0 秒開始，以 speed 倍速，鏡頭由 (c0,z0) 推到 (c1,z1)。"""
    c1 = c1 or c0; z1 = z1 or z0
    def f(lt, d):
        p = ez(lt / d) if d else 0
        src = clip(name).at(t0 + lt * speed)
        return cam(src, lerp(c0[0], c1[0], p), lerp(c0[1], c1[1], p), lerp(z0, z1, p), lerp(rot0, rot1, p))
    return f


def St(name, c0, z0, c1=None, z1=None, ez=ease):
    c1 = c1 or c0; z1 = z1 or z0
    def f(lt, d):
        p = ez(lt / d)
        return cam(still(name), lerp(c0[0], c1[0], p), lerp(c0[1], c1[1], p), lerp(z0, z1, p))
    return f


def Logo(day=True, url=False):
    def f(lt, d):
        if day:
            fr = np.full((H, W, 3), 255, np.uint8)
            y = np.linspace(0, 1, H)[:, None, None]
            fr = (np.array([255, 236, 214]) * (1 - y) + np.array([255, 255, 255]) * y).astype(np.uint8).repeat(W, 1)
        else:
            fr = np.zeros((H, W, 3), np.uint8)
            g = np.zeros((H, W, 3), np.float32); cv2.circle(g, (W // 2, int(H * .42)), 420, (255, 90, 20), -1); g = cv2.GaussianBlur(g, (0, 0), 160)
            fr = np.clip(fr + g * .35, 0, 255).astype(np.uint8)
        p = eout(lt / 0.22)
        sz = lerp(560, 420, p) if not url else 400
        logo(fr, W / 2, H * .42, sz, prog=min(1, lt / (d * .75 if not url else .55)), alpha=min(1, lt / .06))
        if url:
            caption(fr, 'Trading SU', lt - .25, y=H * .62, size=120, glow=BLUE_RGB)
            caption(fr, '看盤・畫線・找形態', lt - .5, y=H * .69, size=60, glow=None, color=(200, 210, 230), font=FONTB)
            tag(fr, 'gosu1-66.github.io/trading-su', lt - .75, H * .77, size=48)
        return fr
    return f


def Sky(light_name, dark_name, cdark, zdark, fp=.62):
    """天亮→天黑：前 55% 淺色圖表淡入天空、太陽落下月亮升起；中間閃白；後段暗色圖表從夜空中浮現。"""
    def f(lt, d):
        p = lt / d
        sk = sky(min(1, p / fp))
        if p < fp:
            base = cam(still(light_name), CH[0], CH[1] - 67, lerp(1.15, 1.3, p))
            a = ease(p / (fp * .45))
            return blend(base, sk, min(.92, a))
        q = (p - fp) / (1 - fp)
        base = cam(still(dark_name), cdark[0], cdark[1], lerp(zdark * 1.25, zdark, eout(q)))
        return blend(sk, base, ease(min(1, q * 1.6)))
    return f


def Grid():
    """一張圖 → 16 張圖：用錄影（版面選單點下去）。"""
    def f(lt, d):
        p = lt / d
        src = clip('d_grid').at(lerp(1.2, 10.2, eout(p, 1.6)))
        return cam(src, lerp(333, 480, ease(p)), lerp(800, 853, ease(p)), lerp(1.5, 1.0, eout(p)))
    return f


def Tabs(names):
    """三大類：傳統 / 諧波 / SMC 快切（每段帶各自畫好的範本）。"""
    def f(lt, d):
        n = len(names); i = min(n - 1, int(lt / d * n)); l2 = lt - i * d / n
        nm, t0, cy = names[i]
        return cam(clip(nm).at(t0 + l2 * .5), PAD[0], cy - 60, lerp(1.75, 1.6, ease(l2 / (d / n))))
    return f


# ---- 時間軸（拍）----
# 每項：(起拍, 拍數, 鏡頭, 字幕清單[(拍偏移, 文字, y, size, 長度拍)], 特效{'flash','glitch','shake'})
LT_CH = (767, 373)   # 觀察清單（亮）


def wl_punch(seq):
    """每拍一個觀察清單分類的特寫（淺色）。seq=[(cy, 文字)]"""
    def f(lt, d):
        n = len(seq); i = min(n - 1, int(lt / d * n)); l2 = lt - i * d / n
        cy = seq[i][0]
        z = lerp(2.75, 2.5, eout(l2 / (d / n)))
        half = 1707 / z / 2 * (H / W) * (W / 1707) * (1707 / 960) if False else (960 / z) * (H / W) / 2
        cc = max(cy, half + 2)
        fr = cam(still('d_chart_light'), 775, cc, z)
        k = z * W / 960; yc = int(H / 2 + (cy - 10 - cc) * k)
        hh = int(15 * k)
        ov = fr.copy(); cv2.rectangle(ov, (30, yc - hh), (W - 30, yc + hh), (255, 110, 20), 6, cv2.LINE_AA)
        g = cv2.GaussianBlur(ov.astype(np.float32) - fr.astype(np.float32), (0, 0), 10)
        return np.clip(ov.astype(np.float32) + g * 1.5, 0, 255).astype(np.uint8)
    return f


THEME = (240, 430)
ICTC = (260, 440)
if which == 'ig':
    TL = [
        (0, 2, C('d_pat', 4.6, 4.6, PAD, 1.78, (PAD[0], PAD[1] - 13), 1.75), [(0, '畫一筆', 1450, 150, 1), (1, '找遍全市場', 1450, 130, 1)], {'glitch': 1}),
        (2, 2, Logo(day=True), [], {'flash': 1}),
        (4, 4, C('d_chart', 0.3, 2.5, (347, 767), 1.2, (373, 800), 1.5), [(0, '專業看盤', 1560, 130, 2), (2, '打開網址就能用', 1560, 96, 2)], {'flash': 1}),
        (8, 4, wl_punch([(260, '台股'), (169, '美股'), (427, '期貨'), (633, '加密幣')]), [(0, '台股', 1500, 150, 1), (1, '美股指數', 1500, 150, 1), (2, '期貨', 1500, 150, 1), (3, '加密幣', 1500, 150, 1)], {'flash': 1}),
        (12, 2.6, C('d_theme', 2.15, 0.95, THEME, 2.0, (THEME[0] - 20, THEME[1] - 20), 2.15), [(0, '白天看盤…', 1500, 110, 2.6)], {}),
        (14.6, 3.4, Sky('d_chart_light', 'd_chart_dark', CH, 1.1, 1.4 / 3.4), [(1.4, '一秒入夜', 1500, 170, 2.0)], {'flash_at': [1.4], 'shake_at': [1.4]}),
        (18, 4, C('d_ict', 2.7, .9, ICTC, 2.1, (ICTC[0] + 20, ICTC[1] + 40), 1.85), [(0, 'ICT 中期高點', 1450, 120, 2), (2, '短中長期高低點 自動標', 1450, 80, 2)], {'flash': 1}),
        (22, 2, C('d_draw', 3.4, 4.2, (330, 520), 1.45, (340, 640), 1.35), [(0, '費波那契・趨勢線', 1550, 96, 2)], {'glitch': 1}),
        (24, 2, C('d_draw', 16.8, 5.0, (380, 1100), 1.4, (400, 1180), 1.5), [(0, '多空部位 一拉就好', 1550, 96, 2)], {'flash': 1}),
        (26, 4, Grid(), [(1, '一次盯 16 張圖', 1500, 120, 3)], {'flash': 1}),
        (30, 2, C('d_search', 3.0, 6.0, (480, 760), 1.3, (480, 760), 1.45), [(0, '上市・上櫃・美債', 1720, 96, 2)], {'flash': 1}),
        (32, 2, lambda lt, d: bg_blur(clip('d_pat').at(8.0), .5), [(0, '最強功能', 860, 100, 2), (0.5, '手畫找形態', 1060, 170, 1.5)], {'flash': 1}),
        (34, 5, C('d_pat', 4.3, 2.3, PAD, 1.72, (PAD[0], PAD[1] - 13), 1.6), [(0, '隨手畫出你要的走勢', 1720, 84, 5)], {}),
        (39, 3, C('d_pat', 14.9, 1.0, (480, 900), 1.5, (480, 980), 1.4), [(0, '秒找成交量前 100 名', 300, 84, 3), (1, '最像的直接排給你', 400, 70, 2)], {'flash': 1}),
        (42, 4, Tabs([('d_pat', 10.0, 928), ('d_harm', 5.8, 640), ('d_smc', 4.8, 640)]), [(0, '傳統型態', 1650, 130, 1.33), (1.33, '諧波型態', 1650, 130, 1.33), (2.66, 'SMC / ICT', 1650, 130, 1.34)], {'flash': 1, 'beats_flash': [1.33, 2.66]}),
        (46, 2, C('d_harm', 9.0, .7, (330, 760), 1.35, (320, 800), 1.25), [(0, '直接標在圖上', 1650, 110, 2)], {'flash': 1, 'shake_at': [0]}),
        (48, 1, C('d_smc', 8.2, .7, (340, 820), 1.35), [], {'flash': 1}),
        (49, 1, C('d_pat', 19.3, .7, (340, 820), 1.35), [], {'flash': 1}),
        (50, 1, St('d_search_2330', (480, 700), 1.6), [(0, '台積電 2330', 1500, 110, 1)], {'flash': 1}),
        (51, 1, St('d_ict', ICTC, 2.0), [], {'flash': 1}),
        (52, 4, Logo(day=False, url=True), [], {'flash': 1}),
    ]
else:
    TL = [
        (0, 2, C('d_pat', 4.6, 4.0, PAD, 1.78, (PAD[0], PAD[1] - 13), 1.75), [(0, '畫一筆', 1450, 150, 1), (1, '找遍全市場', 1450, 130, 1)], {'glitch': 1}),
        (2, 2, Logo(day=True), [], {'flash': 1}),
        (4, 4, C('d_chart', 0.3, 2.0, (347, 767), 1.2, (373, 800), 1.5), [(0, '專業看盤', 1560, 130, 2), (2, '打開網址就能用', 1560, 96, 2)], {'flash': 1}),
        (8, 4, wl_punch([(260, '台股'), (169, '美股'), (427, '期貨'), (633, '加密幣')]), [(0, '台股', 1500, 150, 1), (1, '美股指數', 1500, 150, 1), (2, '期貨', 1500, 150, 1), (3, '加密幣', 1500, 150, 1)], {'flash': 1}),
        (12, 1.2, C('d_theme', 2.55, 1.0, THEME, 2.0, (THEME[0] - 20, THEME[1] - 20), 2.15), [(0, '白天看盤…', 1500, 110, 1.2)], {}),
        (13.2, 2.8, Sky('d_chart_light', 'd_chart_dark', CH, 1.1, .8 / 2.8), [(0.8, '一秒入夜', 1500, 170, 2.0)], {'flash_at': [0.8], 'shake_at': [0.8]}),
        (16, 2, C('d_ict', 2.8, .9, ICTC, 2.1, (ICTC[0] + 20, ICTC[1] + 40), 1.85), [(0, 'ICT 中期高點', 1450, 120, 2)], {'flash': 1}),
        (18, 1, C('d_draw', 3.6, 3.4, (330, 520), 1.45), [(0, '費波那契', 1550, 110, 1)], {'glitch': 1}),
        (19, 1, C('d_draw', 17.5, 4.0, (380, 1100), 1.4), [(0, '多空部位', 1550, 110, 1)], {'flash': 1}),
        (20, 2, Grid(), [(0, '一次盯 16 張圖', 1500, 120, 2)], {'flash': 1}),
        (22, 4, C('d_pat', 4.3, 2.2, PAD, 1.72, (PAD[0], PAD[1] - 13), 1.6), [(0, '最強：手畫找形態', 1720, 92, 4)], {'flash': 1}),
        (26, 3, Tabs([('d_pat', 10.0, 928), ('d_harm', 5.8, 640), ('d_smc', 4.8, 640)]), [(0, '傳統型態', 1650, 130, 1), (1, '諧波型態', 1650, 130, 1), (2, 'SMC / ICT', 1650, 130, 1)], {'flash': 1, 'shake_at': [0], 'beats_flash': [1, 2]}),
        (29, 1, C('d_pat', 15.2, .9, (480, 950), 1.45), [(0, '秒找最像的', 300, 100, 1)], {'flash': 1}),
        (30, 1, C('d_harm', 9.0, .7, (330, 780), 1.3), [(0, '直接標在圖上', 1650, 110, 1)], {'flash': 1}),
        (31, 1, C('d_search', 7.0, 1.0, (480, 760), 1.4), [(0, '上市・上櫃・美債', 1720, 96, 1)], {'flash': 1}),
        (32, 6, Logo(day=False, url=True), [], {'flash': 1}),
    ]


# ---- 算圖 ----
_sh = {}
def shade(y):
    y = int(y // 20 * 20)
    if y not in _sh:
        yy = np.arange(H)[:, None, None].astype(np.float32)
        _sh[y] = 1 - .55 * np.exp(-((yy - y) / 260) ** 2)
    return _sh[y]

def frame(i):
    t = i / FPS; b = t / T
    sh = None
    for s in TL:
        if s[0] <= b < s[0] + s[1] + 1e-9: sh = s
    if sh is None: sh = TL[-1]
    b0, nb, fn, caps, fx = sh
    lt = t - b0 * T; d = nb * T
    fr = fn(lt, d)
    # 入場：0.12 秒縮放衝擊
    pin = 1 - eout(lt / 0.16)
    shake = 0
    for sa in fx.get('shake_at', []):
        q = lt - sa * T
        if 0 <= q < .35: shake = max(shake, (1 - q / .35))
    if fx.get('shake') and lt < .3: shake = 1 - lt / .3
    if pin > 0.01 or shake > 0:
        rnd = random.Random(i)
        s = 1 + .08 * pin
        dx = (rnd.random() - .5) * 40 * shake; dy = (rnd.random() - .5) * 40 * shake; rot = (rnd.random() - .5) * 2.4 * shake
        M = cv2.getRotationMatrix2D((W / 2, H / 2), rot, s); M[0, 2] += dx; M[1, 2] += dy
        fr = cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        if pin > .4: fr = zoom_blur(fr, .05 * pin)
    # 每拍的小衝擊（鏡頭內部）
    for bf in fx.get('beats_flash', []):
        q = lt - bf * T
        if 0 <= q < .12:
            fr = cv2.addWeighted(fr, 1, np.full_like(fr, 255), .55 * (1 - q / .12), 0)
    if fx.get('glitch') and lt < .14:
        fr = glitch(fr, 1 - lt / .14, i)
    # 字幕底下壓暗，字更清楚
    if caps:
        ys = [c[2] for c in caps]
        fr = (fr.astype(np.float32) * shade(int(sum(ys) / len(ys)))).astype(np.uint8)
    # 字幕
    for (cb, txt, y, size, ln) in caps:
        caption(fr, txt, lt - cb * T, y=y, size=size, dur=ln * T)
    # 閃白
    fl = 0
    if fx.get('flash') and lt < .1: fl = .75 * (1 - lt / .1)
    for fa in fx.get('flash_at', []):
        q = lt - fa * T
        if 0 <= q < .22: fl = max(fl, 1 - q / .22)
    if fl > 0:
        fr = cv2.addWeighted(fr, 1 - fl * .9, np.full_like(fr, 255), fl * .9, 0)
    fr = (fr.astype(np.float32) * VIG).astype(np.uint8)
    return fr


if __name__ == '__main__':
    if AT:
        for b in AT:
            cv2.imwrite(f'/tmp/pc/{which}_{b}.jpg', cv2.resize(frame(int(b * T * FPS)), (540, 960)))
        sys.exit()
    if PREV:
        # 每拍一張縮圖
        ims = []
        for k in range(NB):
            f = frame(int((k + .45) * T * FPS)); ims.append(cv2.resize(f, (216, 384)))
        rows = [np.hstack(ims[r:r + 14] + [np.zeros((384, 216, 3), np.uint8)] * (14 - len(ims[r:r + 14]))) for r in range(0, len(ims), 14)]
        cv2.imwrite(f'{OUT}/contact.jpg', np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 80])
        print('ok', NB)
        sys.exit()
    dst = f'{OUT}/trading-su-{which}.mp4'
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-i', AUD, '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p',
                          '-profile:v', 'high', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
    for i in range(NF):
        p.stdin.write(frame(i).tobytes())
        if i % 60 == 0: print(i, NF, flush=True)
    p.stdin.close(); p.wait()
    print(dst)
