"""20 秒卡點版 v2：加長「手畫找形態 + SMC」段落，全部是線上網站實拍畫面。"""
import sys, glob, os
arg = sys.argv[1] if len(sys.argv) > 1 else 'all'
sys.argv = [sys.argv[0], '0']
from render2 import *  # noqa

SQ = '/home/claude/promo/p3/cap/seq/'
def sq(pat): return [cv2.imread(f) for f in sorted(glob.glob(SQ + pat))]
DRAW = sq('*_open.jpg') + sq('*_draw.jpg') + sq('*_drawn.jpg')
SCANA = sq('*_scanA.jpg')
RESA = sq('*_resA.jpg')[0][:1500]
SMC = [sq('*_smc_結構轉變.jpg')[0][500:1430], sq('*_smc_流動性掃.jpg')[0][500:1430], sq('*_smc_訂單塊回.jpg')[0][500:1430], sq('*_smc_FVG*.jpg')[0][:930]]
SMCN = ['結構轉變 CHoCH', '流動性掃蕩', '訂單塊 OB', 'FVG 回補']
RESB = sq('*_resB.jpg')[0][:1500]
MARK = [m[80:1960, 0:3120] for m in sq('*_mark0.jpg')][2:11]

_ns = cv2.imread('/home/claude/promo/p4/cap/d_search2.jpg')[0:900]
search_c = card(_ns, 1040, 26)
guru_c = card(cv2.imread('/home/claude/promo/p4/cap/m_guru2.jpg'), 470, 52, (80, 90, 80))
_mc = {}
def mcard(key, img, w, r=22):
    if key not in _mc: _mc[key] = card(img, w, r)
    return _mc[key]

def frame3(f):
    # 0-3 開場
    if f < B[3]:
        return frame2(f)
    # 3-5 K 線
    if f < B[5]:
        fr = bgd(f); a = B[3]
        im, m = chart_c
        rev = eo(seg(f, a, B[4] + 8))
        m2 = m.copy(); cut = int(m.shape[1] * rev); m2[:, cut:] = 0
        sc = lerp(0.92, 0.98, eio(seg(f, a, B[5]))); cx = W / 2 + 60
        quad(fr, im, m2, cx, H / 2 - 50, sc * punch(f, a), ry=lerp(-12, -4, eio(seg(f, a, B[5]))), rx=lerp(7, 2, eio(seg(f, a, B[5]))))
        if rev < 1:
            x = cx + (cut - m.shape[1] / 2) * sc
            lay = np.zeros((H // 4, W // 4, 3), np.uint8)
            cv2.line(lay, (int(x / 4), 30), (int(x / 4), H // 4 - 30), GREEN, 4, cv2.LINE_AA)
            gg = cv2.resize(cv2.GaussianBlur(lay, (0, 0), 6), (W, H)); fr[:] = cv2.add(fr, cv2.add(gg, gg))
            cv2.line(fr, (int(x), 140), (int(x), H - 140), (200, 255, 200), 2, cv2.LINE_AA)
        fr[:] = (fr * (1 - 0.8 * KB)).astype(np.uint8)
        title(fr, f, a + 4, '即時 K 線', f'BingX {NSYM:,} 個商品・資料即時更新')
        flash(fr, f, a); return fr
    # 5 繪圖工具
    if f < B[6]:
        fr = bgd(f); a = B[5]
        im, m = cc('fav', FAV, 1700, 16)
        panel(fr, f, a, B[6], im, m, W / 2, H / 2 - 60, 1.0, rx=10)
        ctitle(fr, f, a, '專業繪圖工具', '趨勢線・斐波那契・江恩箱・測量', y=H / 2 + 120)
        flash(fr, f, a); return fr
    # 6 搜尋
    if f < B[7]:
        fr = bgd(f); a = B[6]
        im, m = search_c
        panel(fr, f, a, B[7], im, m, W / 2, H / 2 - 70, 1.12, rx=10)
        title(fr, f, a, '一鍵搜尋任何商品', '加密貨幣・美股・外匯・期貨')
        flash(fr, f, a); return fr
    # 7 報價
    if f < B[8]:
        fr = bgd(f); a = B[7]
        im, m = cc('quote', QUOTE, 760)
        panel(fr, f, a, B[8], im, m, W / 2 - 330, H / 2, 1.0, ry=14)
        title(fr, f, a, '報價一目了然', '24h 高低・成交額・績效', x=1130, y=H / 2)
        flash(fr, f, a); return fr
    # ===== 手畫找形態 8-18 =====
    # 8-10 畫一個形狀（逐格實拍）
    if f < B[10]:
        fr = bgd(f, True); a = B[8]
        t = seg(f, a, B[10] - 2)
        im = DRAW[min(len(DRAW) - 1, int(t * (len(DRAW) - 1) + .5))]
        w = 1000; h = int(im.shape[0] * w / im.shape[1])
        img = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = rr_mask(w, h, 22)
        quad(fr, img, m, 1300, H / 2, 1.0 * punch(f, a) * (1 + .03 * t), ry=-10 + 4 * t, rx=3)
        textl(fr, '最強功能', 40, 110, 340, eo(seg(f, a, a + 8)), color=(150, 235, 150))
        textl(fr, '手畫形態', 110, 104, 450, eo(seg(f, a, a + 8)), glow=GREEN)
        textl(fr, '畫出你想要的走勢', 44, 110, 580, eo(seg(f, a + 6, a + 14)), font=FM)
        textl(fr, '自動幫你找出最像的幣', 44, 110, 645, eo(seg(f, a + 10, a + 18)), font=FM)
        flash(fr, f, a); return fr
    # 10 掃描 + 結果
    if f < B[11]:
        fr = bgd(f, True); a = B[10]
        t = seg(f, a, B[11])
        im = SCANA[min(len(SCANA) - 1, int(t * 2 * len(SCANA)))] if t < .5 else RESA
        w = 900 if t < .5 else 680; h = int(im.shape[0] * w / im.shape[1])
        img = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = rr_mask(w, h, 22)
        quad(fr, img, m, 1300, H / 2, .95 * punch(f, a) if t < .5 else .95 * punch(f, a + int((B[11] - a) / 2)), ry=-8, rx=3)
        textl(fr, '幾秒掃完 100 個合約', 64, 110, 470, 1)
        textl(fr, '依相似度排名', 40, 112, 560, .85, font=FM, color=(170, 235, 170))
        if t >= .5: flash(fr, f, a + int((B[11] - a) / 2))
        flash(fr, f, a); return fr
    # 11-15 SMC / ICT 型態，每拍換一個
    if f < B[15]:
        fr = bgd(f); fr[:] = cv2.add(fr, radial(W * .7, H * .5, 900, (12, 50, 10)))
        j = max(0, min(3, [f >= B[11 + i] for i in range(4)].count(True) - 1))
        a = B[11 + j]
        im, m = mcard('smc%d' % j, SMC[j], 960)
        quad(fr, im, m, 1300, H / 2, .98 * punch(f, a), ry=-9, rx=3)
        textl(fr, 'SMC / ICT', 54, 110, 330, 1, color=(150, 235, 150))
        textl(fr, '一鍵套用型態', 76, 106, 430, 1)
        textl(fr, SMCN[j], 62, 110, 590 + (1 - eo(seg(f, a, a + 6))) * 20, eo(seg(f, a, a + 6)), glow=GREEN)
        textl(fr, '結構轉變・流動性掃蕩・訂單塊・FVG', 32, 112, 700, .75, font=FM, color=(170, 235, 170))
        flash(fr, f, a); return fr
    # 15 SMC 結果
    if f < B[16]:
        fr = bgd(f, True); a = B[15]
        im, m = mcard('resb', RESB, 680)
        quad(fr, im, m, 1300, H / 2, .95 * punch(f, a) * (1 + .03 * seg(f, a, B[16])), ry=-8, rx=4)
        textl(fr, '找到了', 100, 104, 440, 1, glow=GREEN)
        textl(fr, '結構轉變 CHoCH（多）', 44, 110, 560, .95, font=FM)
        textl(fr, 'Bitget 成交量前 100・4 小時線', 32, 112, 630, .75, font=FM, color=(170, 235, 170))
        flash(fr, f, a); return fr
    # 16-18 圖上自動標出形態（實拍）
    if f < B[18]:
        fr = bgd(f); a = B[16]
        t = seg(f, a, B[18])
        im = MARK[min(len(MARK) - 1, int(t * 1.6 * (len(MARK) - 1)))]
        w = 1700; h = int(im.shape[0] * w / im.shape[1])
        img = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); m = rr_mask(w, h, 22)
        quad(fr, img, m, W / 2 + 40, H / 2 - 40, lerp(.92, 1.0, eio(t)) * punch(f, a), ry=lerp(-6, -2, t), rx=lerp(5, 2, t))
        fr[:] = (fr * (1 - 0.85 * KB)).astype(np.uint8)
        title(fr, f, a, '自動標在圖上', 'OPENAIUSDT.P・相似度 65%・直接看形態位置')
        flash(fr, f, a); return fr
    # 18-20 名人持倉
    if f < B[20]:
        fr = bgd(f, True); a = B[18]
        im, m = guru_c
        quad(fr, im, m, 1400, 540, 1.02 * punch(f, a), ry=-16 + 6 * seg(f, a, B[20]), rx=4)
        textl(fr, '名人持倉', 54, 120, 330, 1, color=(200, 240, 200))
        n = int(BUF_V * eo(seg(f, a, a + 24)))
        textl(fr, f'{n:,}', 168, 112, 470, 1, glow=GREEN)
        textl(fr, '億美元・巴菲特 2026 Q3', 40, 120, 615, .9, font=FM)
        textl(fr, f'{NG} 位名人與機構・SEC 13F 真實申報', 34, 120, 700, eo(seg(f, a + 8, a + 18)) * .8, font=FM, color=(170, 230, 170))
        flash(fr, f, a); return fr
    # 20 手機
    if f < B[21]:
        fr = bgd(f, True); a = B[20]; t = seg(f, a, B[21])
        for (im, m), cx, cy, sc, ry, rz in [(mhome_c, 1250, 540, .86, -22, -3), (mchart_c, 1650, 520, .76, -30, 3), (guru_c, 960, 540, 1.0, -14, -2)]:
            quad(fr, im, m, cx - 40 * t, cy, sc * punch(f, a), ry=ry + 6 * t, rx=4, rz=rz)
        title(fr, f, a, '手機也能看盤', '電腦・手機 版面各自最佳化', x=110, y=H / 2)
        flash(fr, f, a); return fr
    # 21 市場摘要
    if f < B[22]:
        fr = bgd(f); a = B[21]; t = seg(f, a, B[22])
        fr[:] = cv2.add(fr, radial(W * .5, H * .3, 1000, (10, 40, 8)))
        im, m = home_c
        quad(fr, im, m, W / 2 + 120, H / 2 + 160, .84 * punch(f, a), rx=22, ry=-6)
        k = np.clip((np.arange(H) - 600) / 380, 0, 1)[:, None, None]
        fr[:] = (fr * (1 - .85 * k)).astype(np.uint8)
        title(fr, f, a, '整個市場，一頁看完', '美股・加密・期貨・外匯 即時更新', y=920)
        flash(fr, f, a); return fr
    # 22-24 每拍一張卡
    if f < B[24]:
        fr = bgd(f, True); a = B[22]
        cards = [('fg', FG, 760, 560, 560, -8), ('t123', T123, 760, 1380, 400, 8), ('cal', CAL, 700, 1380, 800, 6)]
        for j, (nm, img, w, cx, cy, rz) in enumerate(cards):
            s = a + int(j * (B[24] - a) / 3)
            if f < s: continue
            im, m = cc(nm + 'x', img, w)
            e = eo(seg(f, s, s + 6))
            quad(fr, im, m, cx, cy + (1 - e) * 60, .9 * lerp(1.15, 1, e), ry=rz, rz=rz * .4, op=e)
            flash(fr, f, s)
        ctitle(fr, f, a, '還有更多', '恐懼貪婪・T1/T2/T3 訊號・財經行事曆', y=110)
        return fr
    return frame2(f)


if __name__ == '__main__':
    if arg != 'all':
        for f in [int(x) for x in arg.split(',')]:
            cv2.imwrite(f'/home/claude/promo/h{f:03d}.jpg', frame3(f), [cv2.IMWRITE_JPEG_QUALITY, 90])
        sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '/home/claude/promo/body3.tmp.mp4'], stdin=subprocess.PIPE)
    for f in range(N): p.stdin.write(frame3(f).tobytes())
    p.stdin.close(); sys.exit(p.wait())
