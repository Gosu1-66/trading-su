"""卡點版 v4（新音樂 143 BPM）：諧波＋傳統找形態、SMC、新版名人持倉、經濟日曆。全部是線上網站實拍。"""
import sys, glob, os, json, subprocess
os.environ['BEAT'] = '0.83916'; os.environ['PH'] = '0.425'
arg = sys.argv[1] if len(sys.argv) > 1 else 'all'
sys.argv = [sys.argv[0], '0']
from render2 import *  # noqa
import render2 as R2

HB = 0.41958
def hb(j): return int(round((0.425 + HB * j) * FPS))
B = {k: hb(2 * k) for k in range(0, 40)}
N = B[27] + 24  # 約 23.9 秒

S6 = '/home/claude/promo/p6/cap/seq/'; S5 = '/home/claude/promo/p5/cap/seq/'; S3 = '/home/claude/promo/p3/cap/seq/'
def im6(n): return cv2.imread(glob.glob(S6 + n)[0])
_HD = cv2.imread(S6 + '059_trad_tpl_2.jpg')[10:80, 0:560]
def dlg(im, hgt=945):
    r = cv2.matchTemplate(im, _HD, cv2.TM_CCOEFF_NORMED); y = cv2.minMaxLoc(r)[3][1] - 10
    y = max(0, y); return im[y:y + hgt]
def sq3(pat): return [cv2.imread(f) for f in sorted(glob.glob(S3 + pat))]
DRAW = sq3('*_open.jpg') + sq3('*_draw.jpg') + sq3('*_drawn.jpg')
SCANA = sq3('*_scanA.jpg'); RESA = sq3('*_resA.jpg')[0][:1500]
SMC = [sq3('*_smc_結構轉變.jpg')[0][500:1430], sq3('*_smc_流動性掃.jpg')[0][500:1430], sq3('*_smc_訂單塊回.jpg')[0][500:1430], sq3('*_smc_FVG*.jpg')[0][:930]]
SMCN = ['結構轉變 CHoCH', '流動性掃蕩', '訂單塊 OB', 'FVG 回補']
HTPL = [im6(f'00{i+2}_harm_tpl_{i}.jpg') for i in (0, 1, 2, 4)]
HTN = ['Gartley 加特利', '蝙蝠 Bat', '蝴蝶 Butterfly', 'Cypher 賽福']
TTPL = [dlg(im6(f'0{57+i}_trad_tpl_{i}.jpg')) for i in range(5)]
TTN = ['頭肩底', '雙底 W底', '杯柄', '三角收斂', '上升楔形']
HRES = dlg(im6('012_harm_res.jpg'), 1500); TRES = dlg(im6('063_trad_res.jpg'), 1500)
def mk(p): return cv2.imread(p)[40:1900, 40:2420]
HMARK = [mk(S6 + '014_harm_mark0.jpg'), mk(S6 + '036_harm_mark2.jpg'), mk(S6 + '033_harm_mark1.jpg')]
HMN = ['HYPE・Gartley ✓比例符合', 'EWY・Gartley ✓比例符合', 'KORU・Gartley ✓比例符合']
TMARK = [mk(S6 + '065_trad_mark0.jpg'), mk(S5 + '077_trad_mark2.jpg'), mk(S6 + '098_trad_mark3.jpg')]
TMN = ['HYPE・頭肩底', 'PEPE・頭肩底', 'ARB・頭肩底']
GDESK = im6('108_guru_desk.jpg')[:1900]
CALD = im6('110_cal_desk.jpg')[:1700]
ph4 = lambda im: card(im, 470, 52, (80, 90, 80))
MCH, MGL, MGO = ph4(im6('111_m_home.jpg')), ph4(im6('112_m_guru_list.jpg')), ph4(im6('113_m_guru_open.jpg'))
INS = json.load(open('/tmp/insd/ins/insider.json'))['p']
MUSK = next(p for p in INS if p['k'] == 'musk'); MUSK_V = round(MUSK['sh'] * MUSK['px'] / 1e8)
NINS = len(INS)

_mc = {}
def mc(key, img, w, r=22):
    if key not in _mc: _mc[key] = card(img, w, r)
    return _mc[key]
def which(f, starts):
    j = 0
    for i, s in enumerate(starts):
        if f >= s: j = i
    return j

def tpl_scene(fr, f, a, b, tpls, names, key, head, sub, res):
    """每半拍換一個範本，最後一拍跳到掃描結果。"""
    starts = [hb(2 * a + i) for i in range(len(tpls))] + [hb(2 * a + len(tpls))]
    j = which(f, starts)
    s = starts[j]
    if j < len(tpls):
        im, m = mc(f'{key}{j}', tpls[j], 820)
        quad(fr, im, m, 1340, H / 2, .98 * punch(f, s), ry=-9, rx=3)
        textl(fr, names[j], 66, 110, 580 + (1 - eo(seg(f, s, s + 5))) * 18, eo(seg(f, s, s + 5)), glow=GREEN)
    else:
        im, m = mc(key + 'res', res, 640)
        quad(fr, im, m, 1340, H / 2, .95 * punch(f, s) * (1 + .03 * seg(f, s, B[b])), ry=-8, rx=4)
        textl(fr, '找到了', 90, 110, 580, eo(seg(f, s, s + 5)), glow=GREEN)
    textl(fr, head, 40, 112, 340, 1, color=(150, 235, 150))
    textl(fr, sub, 76, 106, 440, 1)
    flash(fr, f, s)

def mark_scene(fr, f, a, b, marks, names, t1):
    starts = [B[a] + int(i * (B[b] - B[a]) / len(marks)) for i in range(len(marks))]
    j = which(f, starts); s = starts[j]
    im = marks[j]; w = 1620; h = int(im.shape[0] * w / im.shape[1])
    img = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = rr_mask(w, h, 22)
    t = seg(f, s, starts[j + 1] if j + 1 < len(starts) else B[b])
    quad(fr, img, m, W / 2 + 40, H / 2 - 30, lerp(.96, 1.02, eio(t)) * punch(f, s), ry=lerp(-5, -2, t), rx=lerp(4, 2, t))
    fr[:] = (fr * (1 - 0.85 * KB)).astype(np.uint8)
    op = eo(seg(f, B[a], B[a] + 8))
    textl(fr, t1, 62, 110, 900, op)
    textl(fr, names[j], 34, 112, 965, eo(seg(f, s, s + 5)) * .85, font=FM, color=(170, 235, 170))
    flash(fr, f, s)

def frame4(f):
    # 0-4：安靜前奏，光線→標誌
    if f < B[4]:
        fr = BG_DARK.copy()
        p = eio(seg(f, 0, B[2]))
        streak(fr, f, 1540, 120, 520, 300, 160, 40, GREEN, p, 7, 80)
        streak(fr, f, 360, 990, 520, 300, -20, -150, RED, p, 7, 80)
        if f >= B[2]:
            logo(fr, W / 2, H / 2 - 20, eo(seg(f, B[2], B[2] + 8)), punch(f, B[2]) * lerp(1, 1.06, seg(f, B[2], B[4])))
            e = eo(seg(f, B[3], B[3] + 8))
            textc(fr, '專業看盤・免費使用', 42, W / 2, H / 2 + 110 + (1 - e) * 16, e * .85, font=FM, color=(170, 235, 170))
            flash(fr, f, B[2])
        return fr
    # 4：即時 K 線（drop）
    if f < B[5]:
        fr = bgd(f); a = B[4]
        im, m = chart_c
        rev = eo(seg(f, a, a + 14)); m2 = m.copy(); cut = int(m.shape[1] * rev); m2[:, cut:] = 0
        quad(fr, im, m2, W / 2 + 60, H / 2 - 50, .95 * punch(f, a), ry=-6, rx=4)
        fr[:] = (fr * (1 - 0.8 * KB)).astype(np.uint8)
        title(fr, f, a, '即時 K 線', '10 家加密交易所・CME 期貨・美股')
        flash(fr, f, a); return fr
    if f < B[6]:
        fr = bgd(f); a = B[5]
        im, m = search_c
        panel(fr, f, a, B[6], im, m, W / 2, H / 2 - 70, 1.12, rx=10)
        title(fr, f, a, '一鍵搜尋任何商品', '加密貨幣・美股・外匯・CME 期貨')
        flash(fr, f, a); return fr
    if f < B[7]:
        fr = bgd(f); a = B[6]
        im, m = cc('fav', FAV, 1700, 16)
        panel(fr, f, a, B[7], im, m, W / 2, H / 2 - 60, 1.0, rx=10)
        ctitle(fr, f, a, '專業繪圖工具', '趨勢線・斐波那契・江恩箱・測量', y=H / 2 + 120)
        flash(fr, f, a); return fr
    # 7-9：手畫一個形狀
    if f < B[9]:
        fr = bgd(f, True); a = B[7]
        t = seg(f, a, B[9] - 2)
        im = DRAW[min(len(DRAW) - 1, int(t * (len(DRAW) - 1) + .5))]
        w = 1000; h = int(im.shape[0] * w / im.shape[1])
        img = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = rr_mask(w, h, 22)
        quad(fr, img, m, 1300, H / 2, punch(f, a) * (1 + .03 * t), ry=-10 + 4 * t, rx=3)
        textl(fr, '最強功能', 40, 110, 340, eo(seg(f, a, a + 8)), color=(150, 235, 150))
        textl(fr, '手畫找形態', 104, 104, 450, eo(seg(f, a, a + 8)), glow=GREEN)
        textl(fr, '畫出你想要的走勢', 44, 110, 580, eo(seg(f, a + 6, a + 14)), font=FM)
        textl(fr, '自動找出最像的幣', 44, 110, 645, eo(seg(f, a + 10, a + 18)), font=FM)
        flash(fr, f, a); return fr
    # 9：掃描
    if f < B[10]:
        fr = bgd(f, True); a = B[9]; t = seg(f, a, B[10])
        im = SCANA[min(len(SCANA) - 1, int(t * 2 * len(SCANA)))] if t < .5 else RESA
        w = 900 if t < .5 else 680; h = int(im.shape[0] * w / im.shape[1])
        img = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = rr_mask(w, h, 22)
        s2 = hb(19)
        quad(fr, img, m, 1300, H / 2, .95 * (punch(f, a) if t < .5 else punch(f, s2)), ry=-8, rx=3)
        textl(fr, '幾秒掃完 100 個合約', 64, 110, 470, 1)
        textl(fr, '依相似度排名', 40, 112, 560, .85, font=FM, color=(170, 235, 170))
        flash(fr, f, a); flash(fr, f, s2); return fr
    # 10-13：傳統型態（每半拍一個）→ 結果
    if f < B[13]:
        fr = bgd(f); fr[:] = cv2.add(fr, radial(W * .7, H * .5, 900, (12, 50, 10)))
        tpl_scene(fr, f, 10, 13, TTPL, TTN, 'tt', '傳統型態', '25 種經典形態', TRES); return fr
    if f < B[15]:
        fr = bgd(f); mark_scene(fr, f, 13, 15, TMARK, TMN, '自動標在圖上'); return fr
    # 15-18：諧波型態
    if f < B[18]:
        fr = bgd(f); fr[:] = cv2.add(fr, radial(W * .7, H * .5, 900, (12, 50, 10)))
        tpl_scene(fr, f, 15, 18, HTPL, HTN, 'ht', '諧波型態 XABCD', '自動驗證斐波比例', HRES); return fr
    if f < B[20]:
        fr = bgd(f); mark_scene(fr, f, 18, 20, HMARK, HMN, '諧波比例一次標好'); return fr
    # 20-22：SMC（每半拍一個）
    if f < B[22]:
        fr = bgd(f); fr[:] = cv2.add(fr, radial(W * .7, H * .5, 900, (12, 50, 10)))
        starts = [hb(40 + i) for i in range(4)]
        j = which(f, starts); s = starts[j]
        im, m = mc('smc%d' % j, SMC[j], 960)
        quad(fr, im, m, 1300, H / 2, .98 * punch(f, s), ry=-9, rx=3)
        textl(fr, 'SMC / ICT', 54, 110, 330, 1, color=(150, 235, 150))
        textl(fr, '一鍵套用型態', 76, 106, 430, 1)
        textl(fr, SMCN[j], 62, 110, 590 + (1 - eo(seg(f, s, s + 5))) * 20, eo(seg(f, s, s + 5)), glow=GREEN)
        flash(fr, f, s); return fr
    # 22：名人持倉
    if f < B[23]:
        fr = bgd(f, True); a = B[22]
        im, m = mc('gdesk', GDESK, 560)
        quad(fr, im, m, 1380, H / 2 + 10, 1.0 * punch(f, a) * (1 + .03 * seg(f, a, B[23])), ry=-14, rx=3)
        textl(fr, '名人持倉', 54, 120, 330, 1, color=(200, 240, 200))
        n = int(MUSK_V * eo(seg(f, a, a + 18)))
        textl(fr, f'{n:,}', 168, 112, 470, 1, glow=GREEN)
        textl(fr, '億美元・馬斯克持有特斯拉', 40, 120, 615, .9, font=FM)
        textl(fr, '黃仁勳・祖克柏・巴菲特… 即時股價計算', 32, 120, 695, eo(seg(f, a + 6, a + 14)) * .8, font=FM, color=(170, 230, 170))
        flash(fr, f, a); return fr
    # 23：手機
    if f < B[24]:
        fr = bgd(f, True); a = B[23]; t = seg(f, a, B[24])
        for (im, m), cx, cy, sc, ry, rz, st in [(MCH, 1250, 540, .86, -22, -3, 0), (MGO, 1650, 520, .76, -30, 3, 2), (MGL, 960, 540, 1.0, -14, -2, 1)]:
            e = eo(seg(f, a + st * 2, a + st * 2 + 8))
            quad(fr, im, m, cx + (1 - e) * 400 - 40 * t, cy + (1 - e) * 80, sc * lerp(.92, 1, e) * punch(f, a), ry=ry + 6 * t, rx=4, rz=rz, op=e)
        title(fr, f, a, '手機也能看盤', '排序・即時更新・點了直接看圖', x=110, y=H / 2)
        flash(fr, f, a); return fr
    # 24-26：每半拍跳一張卡
    if f < B[26]:
        fr = bgd(f, True); a = B[24]
        cards = [('fg', FG, 720, 520, 620, -8), ('cald', CALD[:1100], 380, 1210, 640, 6), ('gdesk2', GDESK[:1300], 360, 1640, 650, 8)]
        for j, (nm, img, w, cx, cy, rz) in enumerate(cards):
            s = hb(48 + j)
            if f < s: continue
            im, m = cc(nm + 'x', img, w)
            e = eo(seg(f, s, s + 5))
            quad(fr, im, m, cx, cy + (1 - e) * 60, .9 * lerp(1.15, 1, e), ry=rz, rz=rz * .4, op=e)
            flash(fr, f, s)
        ctitle(fr, f, a, '還有更多', '恐懼貪婪・經濟日曆・名人持倉', y=110)
        return fr
    # 結尾
    fr = BG_DARK.copy(); a = B[26]
    p = eio(seg(f, a, N))
    streak(fr, f, 1500, 980, 560, 300, 200, 330, GREEN, p, 7, 90)
    streak(fr, f, 420, 100, 560, 300, 20, 150, RED, p, 6, 70)
    logo(fr, W / 2, H / 2 - 50, 1, punch(f, a))
    e2 = eo(seg(f, a + 6, a + 16))
    textc(fr, '免費看盤・現在就開始', 46, W / 2, H / 2 + 90 + (1 - e2) * 20, e2, font=FM)
    textc(fr, 'gosu1-66.github.io/trading-su', 32, W / 2, H / 2 + 160, e2 * .7, font=FM, color=(160, 230, 160))
    flash(fr, f, a)
    if f > N - 12: fr[:] = (fr * (1 - seg(f, N - 12, N))).astype(np.uint8)
    return fr


if __name__ == '__main__':
    if arg != 'all':
        for f in [int(x) for x in arg.split(',')]:
            cv2.imwrite(f'/home/claude/promo/k{f:03d}.jpg', frame4(f), [cv2.IMWRITE_JPEG_QUALITY, 88])
        sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '/home/claude/promo/body4.tmp.mp4'], stdin=subprocess.PIPE)
    for f in range(N): p.stdin.write(frame4(f).tobytes())
    p.stdin.close(); r = p.wait()
    if r == 0: os.replace('/home/claude/promo/body4.tmp.mp4', '/home/claude/promo/body4.mp4')
    sys.exit(r)
