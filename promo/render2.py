"""20 秒卡點版：每個切點落在參考影片的節拍格上（0.697 秒一拍，從 0.19 秒起）。"""
import sys, os
sys.argv = [sys.argv[0]] + ['0'] if len(sys.argv) < 2 else sys.argv  # render.py 讀參數用
from render import *  # noqa
import render as R

N = 20 * FPS
BEAT, PH = float(os.environ.get('BEAT', 0.6966)), float(os.environ.get('PH', 0.19))
def bt(k): return int(round((PH + BEAT * k) * FPS))

d = ld('d_chart'); mh = ld('m_home'); mh2 = ld('m_home2'); gl = ld('d_guru_list'); h2 = ld('d_home2')
FAV = d[196:280, 1950:3300]
WATCH = d[80:1330, 3148:3752]
QUOTE = d[1360:2150, 3148:3752]
GLIST = gl[80:2100, 3148:3754]
FG = mh2[52:880, 40:1250]
T123 = mh2[932:1347, 40:1250]
CAL = mh2[1930:2440, 40:1250]
GCARD = mh[230:1070, 0:1290]
PAT = mh[1140:2100, 40:1250]
CRY = h2[260:1960, 560:3280]

C_ = {}
def cc(name, img, w, r=24):
    if name not in C_: C_[name] = card(img, w, r)
    return C_[name]

def punch(f, a):
    """切點的衝擊：前 6 格從 1.07 縮回 1。"""
    return 1 + 0.07 * (1 - eo(seg(f, a, a + 6)))

def flash(fr, f, a):
    t = f - a
    if 0 <= t < 3:
        k = [0.55, 0.25, 0.08][t]
        fr[:] = cv2.addWeighted(fr, 1 - k, np.full_like(fr, 255), k, 0)

def bgd(f, green=False):
    if green: return BG_GREEN.copy()
    fr = cv2.add(BG_DARK, GRID)
    return fr

def title(fr, f, a, t1, t2=None, x=110, y=930, big=62):
    op = eo(seg(f, a, a + 8))
    textl(fr, t1, big, x, y - 36 + (1 - op) * 24, op)
    if t2: textl(fr, t2, 30, x + 2, y + 32 + (1 - op) * 24, op * 0.78, font=FM, color=(200, 225, 200))

def ctitle(fr, f, a, t1, t2=None, y=150):
    op = eo(seg(f, a, a + 8))
    textc(fr, t1, 64, W / 2, y + (1 - op) * 20, op)
    if t2: textc(fr, t2, 30, W / 2, y + 66 + (1 - op) * 20, op * 0.78, font=FM, color=(200, 225, 200))

def panel(fr, f, a, b, im, m, cx, cy, sc, ry=0, rx=0, drift=0.04):
    t = seg(f, a, b)
    quad(fr, im, m, cx, cy, sc * punch(f, a) * (1 + drift * eio(t)), ry=ry * (1 - 0.4 * eio(t)), rx=rx * (1 - 0.4 * eio(t)), op=1)

# ---------- 分鏡（拍號） ----------
B = {k: bt(k) for k in range(0, 30)}

def frame2(f):
    # 0-3 拍：光線，第 2 拍標誌落下
    if f < B[3]:
        fr = BG_DARK.copy()
        p = eio(seg(f, 0, B[2]))
        streak(fr, f, 1540, 120, 520, 300, 160, 40, GREEN, p, 7, 80)
        streak(fr, f, 360, 990, 520, 300, -20, -150, RED, p, 7, 80)
        if f >= B[2]:
            logo(fr, W / 2, H / 2, 1, punch(f, B[2]) * 1.0)
            flash(fr, f, B[2])
        return fr
    # 3-6：K 線掃開
    if f < B[6]:
        fr = bgd(f); a = B[3]
        im, m = chart_c
        rev = eo(seg(f, a, B[5]))
        m2 = m.copy(); cut = int(m.shape[1] * rev); m2[:, cut:] = 0
        sc = lerp(0.92, 0.99, eio(seg(f, a, B[6])))
        cx = W / 2 + 60
        quad(fr, im, m2, cx, H / 2 - 50, sc * punch(f, a), ry=lerp(-12, -3, eio(seg(f, a, B[6]))), rx=lerp(7, 2, eio(seg(f, a, B[6]))))
        if rev < 1:
            x = cx + (cut - m.shape[1] / 2) * sc
            lay = np.zeros((H // 4, W // 4, 3), np.uint8)
            cv2.line(lay, (int(x / 4), 30), (int(x / 4), H // 4 - 30), GREEN, 4, cv2.LINE_AA)
            gg = cv2.resize(cv2.GaussianBlur(lay, (0, 0), 6), (W, H)); fr[:] = cv2.add(fr, cv2.add(gg, gg))
            cv2.line(fr, (int(x), 140), (int(x), H - 140), (200, 255, 200), 2, cv2.LINE_AA)
        fr[:] = (fr * (1 - 0.8 * KB)).astype(np.uint8)
        title(fr, f, a + 4, '即時 K 線', f'BingX {NSYM:,} 個商品・資料即時更新')
        flash(fr, f, a)
        return fr
    # 6：繪圖工具列
    if f < B[7]:
        fr = bgd(f); a = B[6]
        im, m = cc('fav', FAV, 1700, 16)
        panel(fr, f, a, B[7], im, m, W / 2, H / 2 - 60, 1.0, rx=10)
        ctitle(fr, f, a, '專業繪圖工具', '趨勢線・斐波那契・江恩箱・測量', y=H / 2 + 120)
        flash(fr, f, a); return fr
    # 7：自選清單
    if f < B[8]:
        fr = bgd(f); a = B[7]
        im, m = cc('watch', WATCH, 430)
        panel(fr, f, a, B[8], im, m, W / 2 + 330, H / 2, 1.0, ry=-14)
        title(fr, f, a, '自選清單', '加密・美股・外匯 分組管理', y=H / 2)
        flash(fr, f, a); return fr
    # 8：報價面板
    if f < B[9]:
        fr = bgd(f); a = B[8]
        im, m = cc('quote', QUOTE, 760)
        panel(fr, f, a, B[9], im, m, W / 2 - 330, H / 2, 1.0, ry=14)
        title(fr, f, a, '報價一目了然', '24h 高低・成交額・績效', x=1130, y=H / 2)
        flash(fr, f, a); return fr
    # 9-11：搜尋
    if f < B[11]:
        fr = bgd(f); a = B[9]
        bgc = cv2.GaussianBlur(cv2.resize(CHART, (W // 4, H // 4)), (0, 0), 4)
        fr[:] = cv2.addWeighted(fr, 1, cv2.resize(bgc, (W, H)), 0.25, 0)
        im, m = search_c
        panel(fr, f, a, B[11], im, m, W / 2, H / 2 - 70, 1.12, rx=10)
        title(fr, f, a, '一鍵搜尋任何商品', '加密貨幣・美股・外匯・期貨')
        flash(fr, f, a); return fr
    # 11-13：三支手機
    if f < B[13]:
        fr = bgd(f, True); a = B[11]; t = seg(f, a, B[13])
        for (im, m), cx, cy, sc, ry, rz, st in [(mhome_c, 1250, 540, .86, -22, -3, 0), (mchart_c, 1650, 520, .76, -30, 3, 2), (guru_c, 960, 540, 1.0, -14, -2, 1)]:
            e = eo(seg(f, a + st * 2, a + st * 2 + 10))
            quad(fr, im, m, cx + (1 - e) * 400 - 40 * t, cy + (1 - e) * 80, sc * lerp(.92, 1, e) * punch(f, a), ry=ry + 6 * t, rx=4, rz=rz, op=e)
        title(fr, f, a, '手機也能看盤', '電腦・手機 版面各自最佳化', x=110, y=H / 2)
        flash(fr, f, a); return fr
    # 13-15：大師持倉數字
    if f < B[15]:
        fr = bgd(f, True); a = B[13]
        im, m = guru_c
        quad(fr, im, m, 1400, 540, 1.02 * punch(f, a), ry=-16 + 6 * seg(f, a, B[15]), rx=4)
        textl(fr, '大師持倉', 54, 120, 330, 1, color=(200, 240, 200))
        n = int(BUF_V * eo(seg(f, a, a + 26)))
        textl(fr, f'{n:,}', 168, 112, 470, 1, glow=GREEN)
        textl(fr, '億美元・巴菲特 2026 Q3', 40, 120, 615, .9, font=FM)
        textl(fr, f'{NG} 位投資大師・SEC 13F 真實申報', 34, 120, 700, eo(seg(f, a + 8, a + 18)) * .8, font=FM, color=(170, 230, 170))
        flash(fr, f, a); return fr
    # 15：大師清單
    if f < B[16]:
        fr = bgd(f, True); a = B[15]
        im, m = cc('glist', GLIST, 520)
        panel(fr, f, a, B[16], im, m, W / 2 + 300, H / 2 + 20, 1.0, ry=-12)
        title(fr, f, a, '誰在買什麼', '新建倉・加碼・減碼・出清', y=H / 2)
        flash(fr, f, a); return fr
    # 16：恐懼貪婪
    if f < B[17]:
        fr = bgd(f); a = B[16]
        im, m = cc('fg', FG, 900)
        panel(fr, f, a, B[17], im, m, W / 2 + 300, H / 2, 1.0, ry=-10)
        title(fr, f, a, '恐懼貪婪指數', '加密・美股・台股 市場情緒', y=H / 2)
        flash(fr, f, a); return fr
    # 17：形態搜索器
    if f < B[18]:
        fr = bgd(f); a = B[17]
        im, m = cc('pat', PAT, 820)
        panel(fr, f, a, B[18], im, m, W / 2 - 300, H / 2, 1.0, ry=10)
        title(fr, f, a, '形態搜索器', '畫出形狀，找出相似走勢', x=1130, y=H / 2)
        flash(fr, f, a); return fr
    # 18-20：市場摘要
    if f < B[20]:
        fr = bgd(f); a = B[18]; t = seg(f, a, B[20])
        fr[:] = cv2.add(fr, radial(W * .5, H * .3, 1000, (10, 40, 8)))
        im, m = home_c
        quad(fr, im, m, W / 2 + 120, lerp(H / 2 + 230, H / 2 + 130, eio(t)), lerp(.8, .86, eio(t)) * punch(f, a), rx=lerp(28, 18, eio(t)), ry=-6)
        k = np.clip((np.arange(H) - 600) / 380, 0, 1)[:, None, None]
        fr[:] = (fr * (1 - .85 * k)).astype(np.uint8)
        title(fr, f, a, '整個市場，一頁看完', '美股・加密・期貨・外匯 即時更新', y=920)
        flash(fr, f, a); return fr
    # 20-24：每拍跳一張卡（T1/T2/T3、行事曆、行情、漲跌榜）
    if f < B[24]:
        fr = bgd(f, True); a = B[20]
        cards = [('t123', T123, 720, 540, 400, -8), ('cal', CAL, 720, 1390, 410, 8), ('cry', CRY, 760, 560, 800, -6), ('gcard', GCARD, 640, 1390, 810, 6)]
        for j, (nm, img, w, cx, cy, rz) in enumerate(cards):
            s = B[20 + j]
            if f < s: continue
            im, m = cc(nm, img, w)
            e = eo(seg(f, s, s + 6))
            quad(fr, im, m, cx, cy + (1 - e) * 60, .9 * lerp(1.15, 1, e), rz=rz * .4, ry=rz, op=e)
            if f - s < 3: flash(fr, f, s)
        ctitle(fr, f, a, '還有更多', 'T1/T2/T3 訊號・財經行事曆・漲跌排行・大師卡片', y=110)
        return fr
    # 24-：結尾
    fr = BG_DARK.copy(); a = B[24]
    p = eio(seg(f, a, B[27]))
    streak(fr, f, 1500, 980, 560, 300, 200, 330, GREEN, p, 7, 90)
    streak(fr, f, 420, 100, 560, 300, 20, 150, RED, p, 6, 70)
    logo(fr, W / 2, H / 2 - 50, 1, punch(f, a))
    e2 = eo(seg(f, B[25], B[25] + 10))
    textc(fr, '免費看盤・現在就開始', 46, W / 2, H / 2 + 90 + (1 - e2) * 20, e2, font=FM)
    textc(fr, 'gosu1-66.github.io/trading-su', 32, W / 2, H / 2 + 160, e2 * .7, font=FM, color=(160, 230, 160))
    flash(fr, f, a)
    if f > N - 12: fr[:] = cv2.addWeighted(fr, 1 - seg(f, N - 12, N) , np.zeros_like(fr), 0, 0)
    return fr


if __name__ == '__main__':
    arg = sys.argv[1]
    if arg != 'all':
        for f in [int(x) for x in arg.split(',')]:
            cv2.imwrite(f'/home/claude/promo/g{f:03d}.jpg', frame2(f), [cv2.IMWRITE_JPEG_QUALITY, 90])
        sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '/home/claude/promo/body2.tmp.mp4'], stdin=subprocess.PIPE)
    for f in range(N): p.stdin.write(frame2(f).tobytes())
    p.stdin.close(); sys.exit(p.wait())
