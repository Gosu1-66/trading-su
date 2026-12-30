# Trading SU 專案說明

最後更新：2026-12-11 21:15（台北時間）

這份文件說明 Trading SU 看盤網站目前的狀態、程式結構、已完成的功能和待辦事項。

---

## 1. 專案是什麼

- **網站**：https://gosu1-66.github.io/trading-su/
- **原始碼**：https://github.com/Gosu1-66/trading-su （分支 `main`，GitHub Pages 自動部署，推上去約 1 分鐘生效）
- **定位**：仿 **TradingView（TV）** 和 **OX Trading** 的看盤網站。
- **使用者的最高要求**：
  1. 功能、畫線工具、介面、圖示、大小都要跟 TV / OX 一樣（電腦版、手機版都要）。
  2. 每個按鈕都要**真的能用**，不能只是裝飾；做不到真的就**拿掉**，不要放假的。
  3. **不能有假資料**，行情要**即時**。延遲的資料（例如 Yahoo）使用者不要。
  4. 電腦版和手機版是**不同大小、不同排版**，電腦上絕對不能出現窄的手機頁。
  5. **不要模擬交易**（已全部拿掉，不要加回來）。

---

## 2. 檔案結構

```
index.html        主程式（單一檔案，約 6,500 行；HTML + CSS + 15 段 <script>）
privacy.html      隱私權政策（Google 品牌驗證需要）
intro.html        介紹首頁（第一次來的人先看到；手機和電腦兩種排版在同一個檔）
intro/            介紹首頁的字型（只含頁面用到的字）
manifest.json     PWA 設定（名稱 Trading SU）
sw.js             Service Worker（PWA）
icon-192/512.png  圖示
data/yk/          Yahoo 延遲資料（GitHub Actions 產生，給台股等用）
scripts/bingx.py  BingX 行情快照（BingX REST 不能從瀏覽器直接打，CORS）
scripts/fetch.py  Yahoo、台股清單、美債等資料抓取
scripts/tw_hist.py 台股 60 分 K 歷史 → tw-data 分支（live.sh 每天一次）
.github/workflows/bingx.yml  每 5 分鐘跑 bingx.py → 推到 bingx-data 分支
.github/workflows/data.yml   Yahoo 資料
.github/workflows/jin10.yml  財經日曆（檔名是舊的；抓 ForexFactory → data/cal_ff.json，首頁日曆的備援）
```

另一個倉庫 **Gosu1-66/Gosu1-66.github.io**：只放 Google Search Console 驗證檔 `google2e606869ca9d16f1.html` 和一個轉址到 /trading-su/ 的 index.html。**不要刪**，Google 品牌驗證靠它。

### 介紹首頁（intro.html，2026-12-24 上線）
- **誰會看到**：`index.html` 最上面的小段程式把第一次來的人（沒有 `localStorage.tradingsu`）轉去 `intro.html`。用過的人、裝成 App 的、帶參數的網址都直接進圖表。從圖表回去：電腦按左上角 logo 旁邊的房子（`#bIntro`）或 SU 選單「介紹首頁」；手機在「⋯」分析中心和「個人資料」。
- **連到圖表的網址**：`?open=1` 直接看圖、`?s=交易所|類型|代號&tf=4h` 開指定商品、`?q=文字` 打開商品搜尋。這三種在手機上不會自動跳出首頁。
- **行情**：`scripts/bingx.py` 完整更新時寫 `bingx-data` 分支的 `bx/intro.json`（約 30 分鐘一次）；最新價接 `list.json` 和 BingX WebSocket；點開的圖另外抓 `_t.json`。改 `INTRO_16`／`INTRO_WL` 可以換 16 張圖和清單的商品。
- **排版**：寬 780 以上是電腦版（`html.pc`），以下是手機版。金線的路線在 `buildA()`，跟著區塊位置算，改版面後它會自己對齊。
- **黑金「金線」開頭（電腦版）**：`heroPC()` 畫整個第一屏：`flow()` 是背景的 30 條金線和流星（在 WebGL 著色器裡算，**不要搬回 2D 畫布**，大螢幕會卡）、K 線和價格畫在 `#hs`，內容有變才重畫、`pace()` 發現太慢會自動降線的解析度、`geo()` 把手畫的範圍換算成價格、`cards()` 是下面三個配對。地面高度在 CSS 的 `--fl`（62svh），和 `heroPC()` 的 `H*.62` 要一起改。系統設成減少動態時不會動。最下面一排報價是 `.tk`。整頁顏色都是黑金，漲跌的綠紅不動。
- **沒有顯示卡加速時（`LOW`）**：用 WebGL 的顯示卡名稱判斷（Basic Render／SwiftShader…），或降線條細度後還是超過 45 毫秒一格。這時流星和線條停住，只有滑動、畫線、點擊後 2.5 秒內才重畫。`intro.html#motion` 可強制開動畫（只給測試用）。
- **四個賣點（`#more`）**：第一屏下面那段。Gosu 要求不提 TradingView、不寫別家價格；不要寫「免費」。
- **字型**：`intro/*.woff2` 只含頁面上有的字（Noto Sans TC、DM Mono，都是 OFL 授權）。改文案用到新的字，要用 `pyftsubset` 重新產生，不然新字會變成系統字型。
- Gosu 的要求：不要學 OX 的樣子、不要 3D；沒有的東西（會員方案、社群連結、教學影片…）不要放假的。

---

## 3. 開發流程

1. **直接編輯 `index.html`**。檔案是 **CRLF 換行**：用程式改時先把 `\r\n` 轉 `\n`，改完再轉回 `\r\n` 寫回。
2. 新程式碼通常插在主 script 裡 `window.TSU={get R()...` 這一行**之前**。那裡可以直接用這些內部函式／變數：
   `$ $$ S R T save setSym setTab row coin nm meta ex mk sy fmt toast tvMenu tvMenuEl tvMenuHide openSet renderSet applyCf CF CFD mergeD selUI curD editD openDSet dsApply dsRender tvPal c2a a2c refreshAll redrawSym toolUI setMode TL TI LW mobile uiApply askP`
3. 想包一層既有的全域函式：`{const _x=fn;fn=function(){_x.apply(this,arguments);...}}`。
4. **語法檢查**：把每段 inline `<script>` 抽出來跑 `node --check`，全部通過才推。
   （`scripts/check.sh`：`bash scripts/check.sh`，會：把 `const BUILD='時間戳'` 換成新的 → 抽出所有 script → `node --check`，印出 SYNTAX OK / FAIL。）
5. 改 `const BUILD='...'`：網站偵測到新版本會**自動重新整理**。
6. commit → `git pull --rebase` → `git push`。
7. 確認部署：`fetch('/trading-su/?r='+Date.now(),{cache:'no-store'})` 內容含新的 BUILD 字串。
8. **實際在瀏覽器點過**再回報。手機版用 390×780 的 iframe 或瀏覽器手機模式測。

### 很容易踩的坑
- **商品代號一定要完整**（`交易所|類型|代號`）。只有股票代號（`NVDA`）時先用 `await symFix('NVDA')` 換成有 K 線的商品再開；直接存會變成「USD · / U.S. Dollar」空白圖。`setSym`、`load` 都有擋。
- **`#hp`（手機首頁容器）在電腦版是 `display:none`**。放在它裡面的視窗電腦上永遠打不開。已把 `mSym`（商品搜尋）、`mKey`（快捷鍵）、`mScr`（選股器）、`hps` 搬到 body。新做的視窗**不要放進 #hp**。
- **class／id 撞名**：全站很多短名字（`.cd`、`.r`、`#shC`…）已經被用掉。新元件請加前綴（例如首頁用 `h-`、`#suHome`）。
- **`prompt()` 在 App 內瀏覽器（Claude 桌面版等）不能用** → 一律用 `await askP(標題, 預設值)`（網頁內輸入框，已做好），呼叫它的函式要改成 `async`。
- 資料都存在 `localStorage['tradingsu']`（物件 `S`），登入後同步到 Firebase。
- 商品代號格式：`交易所|類型|代號`，例如 `BINGX|P|BTC-USDT`（P=永續、S=現貨、F=外匯、D=延遲）。

---

## 4. 主要資料結構（S）

| 欄位 | 說明 |
|---|---|
| `S.panes[]` | 各分割圖：`sym`、`tf` |
| `S.draws[商品]` | 畫線陣列。每條 `{id,k(工具),pts:[{t,p}],c,w,st,...}` |
| `S.wls` | 觀察清單 `{清單名: [代號或 '#分組']}`，順序：💵Crypto虛擬幣 → 📊 Stock → 🇬🇧Forex外匯 → 觀察清單 |
| `S.tpl[工具]` | 使用者存的**畫線模板** |
| `S.ctpl[名稱]` | 使用者存的**圖表設定範本**（跟畫線模板分開，以前混在一起是 bug） |
| `S.tdef[工具]` | 每個工具最後一次用的樣式（新畫的線沿用） |
| `S.cf` | 圖表設定（背景、網格、K 棒顏色…），預設值 `CFD` |
| `S.th` | 主題 `dark` / `light` |
| `S.favT` | 最愛工具列（順序同 TV） |
| `S.mag` | 磁鐵：0 關、1 弱、2 強 |
| `S.hide` | 隱藏畫線 |
| `S.ui` | 介面狀態（`ltOff` 繪圖面板關閉、`mdX/mdY` 手機畫線工具列位置…） |
| `S.alerts` | 快訊 |

一次性搬移旗標（**不要重複執行**）：`gbFix1`、`favOrd1`、`bxMig1` 等。

---

## 5. 行情來源（全部即時）

| 來源 | 用途 |
|---|---|
| **BingX**（使用者首選） | 加密幣、美股永續（`NCSK...2USD-USDT`）、指數（`NCSI...`）、商品（`NCCO...`）、外匯（`NCFX...`）。即時走 WebSocket；歷史 K 線來自 `bingx-data` 分支（GitHub Actions 每 5 分鐘抓）。**新加 BingX 商品要把代號加進 `scripts/bingx.py` 的 `MY_PX` / `MY_P` / `MY_S`**，不然沒有歷史 K 線。 |
| BingX 其餘商品 | `bingx.py` 沒抓的（冷門美股、外匯、指數合約，和 Bitget／Binance 沒有同名交易對的幣，約 680 檔）由 `scripts/bx_all.py`（`bx-all.yml` 自己迴圈）→ `bingx-all` 分支，約 5 分鐘更新；同名交易對的幣直接用 Bitget／Binance 的歷史。 |
| Bitget | 首頁報價（`/api/v2/mix/market/tickers`）、資金費率、熱門清單 |
| Binance / OKX / Bybit / Gate / Hyperliquid / Kraken | 各自商品的 K 線與即時 |
| CoinGecko `/api/v3/global` | 加密貨幣總市值、BTC/ETH 市佔 |
| alternative.me | 恐懼貪婪指數 |
| **上市／上櫃**（`TWSE|S|代號`、`TPEX|S|代號`，指數 `TAIEX`、`TWOI`） | 鉅亨網 `ws.api.cnyes.com`（瀏覽器可直接連、即時）：報價、1/5 分（只有當天）、日週月 K。清單名稱來自 `data/tw.json`。60 分歷史（約 3 個月）由 `scripts/tw_hist.py`（Yahoo）在 live 迴圈收盤後每天跑一次 → `tw-data` 分支，網頁把它和當天即時拼起來。成交量統一成「股」（鉅亨網是張 ×1000）。 |
| **美債**（`UST|D|US10Y` 等 6 檔） | 美國財政部每日殖利率（`fetch.py` 的 `treasury()` → `data/ust/`），**收盤後資料**，跟 OX 一樣標示。日 K 開盤用前一天收盤。 |
| Pionex 派網 | **還沒做**：REST 和 WebSocket 都擋瀏覽器（CORS），Actions 一次只能打約 13 次/秒，780 個商品的 K 線沒辦法即時。要像 OX 一樣即時需要一個中繼站（OX 用 Supabase 函式）。按鈕先不放。 |
| Yahoo（`yk-data` 分支，每 5 分鐘，含 1／5／15 分；抓不到才用 data/yk） | **延遲**，只剩台股等 BingX 沒有的商品在用 |

BingX 代號顯示：`meta()` 已把 `NCSKNVDA2USD-USDT` 顯示成 `NVDAUSD.P`、`NCSINASDAQ1002USD` → `NAS100`、`NCCOGOLD2USD` → `XAUUSD` 等。

---

## 6. 帳號登入（Firebase）

- 專案：`trading-su-sync`（在專案擁有者的 Google 帳號底下）
- 只開 Google 登入，**只用 popup**（redirect 在新瀏覽器會失敗）。
- Firestore（asia-east1）規則：
  - `users/{uid}`：只有本人可讀寫（存整份 S）。
  - `square/{id}`：廣場聊天，公開可讀；登入者可發 1–300 字；只有本人可刪。
- 換帳號保護：新帳號沒有雲端資料、而這台裝置的資料屬於另一個帳號時，會先問要不要帶進來。
- **Google 登入畫面顯示「trading-su-sync.firebaseapp.com」的問題（進行中）**：
  - 已做：Search Console 驗證 gosu1-66.github.io、品牌頁填好首頁／隱私權網址／已授權網域（gosu1-66.github.io、trading-su-sync.firebaseapp.com）、網站底部加「Trading SU · 隱私權政策」。
  - 第一次送審被退：網域擁有權要等 24 小時生效。
  - **待辦：2026-12-12 20:28 以後**到 Google Cloud 主控台 → trading-su-sync → Google Auth Platform → 品牌 → 右上「驗證狀態」→ 查看問題 → 選「我已解決問題」→ 繼續，重新送審。

---

## 7. 已完成（重點）

### 畫線工具
- 江恩箱照 TV 重做：價格／時間水平各 7 組、標籤、背景透明度、使用一個顏色、角度、反轉；TV 帳號的 2 個模板（折價溢價區間、神奇小箱子）完整匯入。
- 使用者 TV 帳號的**畫線模板全部匯入**（19 種工具、117 個），包含固定範圍成交量分布「6」、圖示「8」。
- 選畫圖工具時若畫線是隱藏狀態，自動恢復顯示。
- 最後用過的樣式會記住（`S.tdef`）。
- 畫線同步：沒有同步／同步到所有圖表／全局同步（`x.sync` 0/1/2，預設全局）。
- 實測過：趨勢線、水平線、費波那契、矩形、平行通道、多頭部位、日期價格範圍、江恩箱、垂直線、價格標籤、選取、拖端點、雙擊設定、Delete、Ctrl+Z。

### 工具列
- **最愛工具列**：用 TV 原本的 17 個圖示（28px、#b8b8b8、38px 高、#131313 底），順序同 TV。
- **左側工具列**：OX 風格群組圖示。
- **浮動畫線工具列**：淺色主題已修成深色圖示（原本白底淡灰看不到）。
- **手機畫線工具列**（照 TV 手機）：把手、範本、顏色、文字顏色、粗細、線型、刪除、更多；預設在上方、可拖動並記住位置；「更多」是底部清單（快訊、範本、視覺順序、時間週期的可見性、物件樹、克隆、同步三選一、鎖定、隱藏、移除、設定）。手機畫完線**不自動選取**（同 TV，點線才出工具列）。

### 手機畫線
- 弱磁鐵加強（60px，在 K 棒範圍內直接吸高低開收），拖動十字時就顯示吸附後位置。
- 拿掉藍色圈圈和底部說明文字（多點工具只留「完成」按鈕）。

### 介面
- **左上角 SU 主選單**（照 TV）：帳號、首頁、暗色主題、繪圖面板開關、語言、鍵盤快捷鍵（Ctrl+/）、獲取電腦版（PWA 安裝）、登入／登出。
- **電腦版首頁**（`#suHome`，2026-12-24 改成黑金「金線全景」，Gosu 選的）：第一屏滿版大圖（那斯達克 100／日經 225／美元指數／比特幣，1 天～1 年，滑鼠移上去看價格）＋下面一排主要指標；往下是美股、加密貨幣（總市值等一行字、漲跌幅榜）、期貨和商品、外匯。每 10 秒更新，點了直接開圖。
  - 大小都用 `--u`（2560×1281 時 1px）等比縮，另外有最小值；淺色主題有自己的顏色。不要加圓角框。
  - `draw()` 畫金線（只在資料或大小有變時畫一次；線會壓到左邊價格時，自動壓低或改從價格右邊開始）。`FL` 是會動的背景線（WebGL2，跑在 Worker，**不要搬回主程式或 2D 畫布**），關掉、捲走、減少動態時會停；Chrome 沒開圖形加速（Basic Render／SwiftShader）或實測太慢時改成靜止。
  - 首頁開著時，後面的圖表停止重畫（`requestAnimationFrame` 先收著），關掉再補畫。
  - 字型 `intro/home.woff2` 只含首頁用到的字（Noto Sans TC），改文案用到新字要重新 `pyftsubset`。
- 點商品名稱跳出搜尋（Ctrl+K）。
- **圖表設定範本**：設定視窗左下「範本」（套用預設值、另存為…、清單），含 TV 帳號 4 個範本：AiM、白多紅跌、白多黑跌、黃漲黑跌。
- 捲軸照 TV：平常隱藏，滑鼠移上去才出現細灰捲軸。
- 全站 19 處 `prompt()` 改成網頁內輸入框。
- 觀察清單盡量換成 BingX，順序：加密 → 美股 → 外匯（同 TV）。

### 拿掉的（使用者要求，不要加回）
- 模擬交易全部：圖上買入／賣出、交易面板、交易日誌、設定的交易頁、重播下單、模擬持倉線。
- AI 面板。
- SU 選單的「幫助」「最新消息」。
- 首頁底部資料來源提示。

### 其他已修
- 廣場聊天打字被每 5 秒清空。
- 快訊方向提示與實際不一致。
- 繪圖面板關閉時版面錯位。

### 2026-12 後期新增
- **名人持倉**（原「大師持倉」）：投資人／機構用 SEC 13F 真資料（`scripts/guru.py` → `guru-data` 分支，每天）；企業家（馬斯克、黃仁勳、祖克柏、貝佐斯…14 位）用 SEC Form 3/4/5 內部人持股 × Yahoo 股價（`scripts/insider.py` → `insider-data` 分支，每 10 分鐘），網頁每 2 分鐘重抓。電腦版與手機版都有排序按鈕（預設／市值／漲幅／跌幅／最新申報／名字）。頭像：使用者自己上傳（只存在本機）或 `img/guru/<代號>.jpg`（名單寫在 `GUIMG`）；不可從網路抓真人照片。
- 商品圖示全部用 TV 的 logo CDN（`logos.json` 由 `scripts/logos.py` 每週更新）；外匯雙國旗。
- 搜尋：左上商品框開 TV 樣式搜尋（會帶入目前商品），旗標 7 色調色盤（搜尋、清單、圖例都能標）。
- 新交易所：HTX、Crypto.com；CME 期貨（延遲，`scripts/cme.py` → `cme-data` 分支），放在使用者 TV 清單的同位置。
- 旗標照 TV（登入後實際操作過）：書籤形（`FLG`），每個顏色＝一個清單，**一個商品只在一個顏色清單裡**。`flSet`：標色＝放進該顏色清單（沒有就建立），換色＝搬過去，取消＝移出；`flSync` 每次畫清單時讓旗標和清單一致（在藍色清單按「＋」就自動有藍旗）。圓鈕只有清單裡有商品而且 ★ 沒取消才出現（`S.ui.wlStar`）。
- 觀察清單和 ⋯ 選單（電腦版）尺寸都是量 TV 來的，在最後一段 `<style>`；欄寬在 `wlApplyCols`。圓點 `mkdRow`：橙＝盤前、藍＝盤後、灰＝休市，開盤中沒有點；D＝延遲。⛶ 進階視圖＝`advOpen`（TV 的財務數據、風險、技術分析、收益、股息、新聞沒有資料來源，沒放）。
- 延長時段（Ext）：`scripts/us_ext.py` 由 `us-ext.yml` 自己迴圈，盤前盤後每分鐘抓 Yahoo → `us-ext` 分支 `ext0～5.json`（內容一樣，輪流讀避開 5 分鐘快取；`tp` 是 Yahoo 給的時段，休假和提早收盤都對）。只在盤前盤後有數字；股票永續顯示它追蹤的那檔美股。
- **直接打數字＝變更週期**（照 TV，`tfAsk`／`tfParse`）：圖表上打 0–9 或「,」跳出「變更週期」，Enter 選第一個；打英文字母才是商品搜尋。首頁開著時打數字照舊找商品（台股代號）。TV 的 ticks／範圍沒有真資料，沒列。
- **快訊線**（2026-12-30，照 TV）：預設色是 TV 原廠（深色 `#dbdbdb`、淺色黑，`alDefC`），**不要用橘色**。顏色順序：這條自己的 `a.c`（快訊視窗「線條顏色」）→ 圖表設定 → 原廠。線可以上下拖（`attachDrag` 裡的 `alDrag`），放開跳「編輯快訊」，按儲存才改，取消／Esc／關閉都回原價；雙擊線也能編輯。編輯是原地更新（同一個 id）。移動 % 和副圖指標的快訊不畫線（數值不是價格）。
- **快訊音效**（2026-12-30）：84 個、7 類（`SCAT`），選單上面橫的分頁、每類 12 個一頁看完，**不要變回要往下滾的長清單**。聲音都是程式合成的（`sndOnce`、`SX`），沒有音檔。代號存在快訊裡，不要改名。快訊線右邊的標籤是鬧鐘圖示（`AL_T`：標題放空白字，`fillText` 改畫圖示）。聲音在第一次點擊或按鍵時悄悄打開（`acInit`），**不要再放「點一下開啟快訊聲音」這種提示**。
- **選取／滑過的底色**（2026-12-30，量 TV 來的）：上方列、週期、下方列、右側欄、最愛工具列都是圓角底（往內縮 2、圓角 6；右側欄縮 3、圓角 8；`--sbg` 深 #303030、淺 #ebebeb），畫在 `::before`，**不要直接給按鈕 background**（會變回直角方塊）。
- **圖表背景圖片**（2026-12-30，TV 沒有）：設定 → 版面 → 背景「圖片」。圖用圖表的 primitive 畫在畫布最底層（`bgAtt`），右邊價格和下面時間維持純色（`cdMask` 靠它判斷底色，**不要把圖表底色改透明**）。不透明度預設由 `bgAuto` 照圖片亮度和 K 棒顏色算，暗色 K 棒才看得到。圖壓到 340 KB 以內放 `localStorage.tradingsu_bg`，`S.bgId` 記用哪張；登入時存在 `users/{uid}` 的 `bg`／`bgm`／`bgId`，換圖才上傳。文件上限 1 MB，放不下時不放圖、畫線照樣同步。背景的狀態另外記在 `bgk`／`bgt`，不看整份 `s`：別台的舊分頁存檔不會蓋掉背景；頁面回到前景時（`bgChk`）會抓最新背景，不用重新整理。手機入口：圖表右下「⋯」→ 最下面「背景圖片」（放在「更多」最後的空格，**不要動其他按鈕的排法**，2026-12-31 Gosu 抱怨「改個圖片其他東西也跟著變了」）。模糊照圖畫出來的寬度算（`bgLay`），手機和電腦同樣 % 看起來才一樣；手機的圖在價格刻度和日期列旁邊淡掉，不切出一條線。
- **手機價格刻度的字距**（2026-12-31 Gosu：「那個間距不一樣」）：`axPut` 一個字一個字畫，數字寬度用字型量的（`axD`），要跟右邊現價標籤一樣寬。iPhone 字級 10 時一格 20px（3 倍截圖）、粗體 22px，跟 TV App 一樣。不要寫死倍率。欄寬照 Gosu 的 TV App 截圖量：6 位價格 162px（3 倍截圖）；倒數是時:分:秒時只留剛好放得下的寬度（`updCd` 的 `mw`；TV App 這種情況沒有截圖，是推的）。現價標籤四角圓 3px、離欄邊 1px。
- **設定視窗可拖移**（2026-12-30 Gosu 要求）：電腦版拉 `#mSet h3` 移動（游標 grab／grabbing），背後不變暗，調顏色時看得到 K 線；至少留 120px 在畫面內，同一次開網頁會記住位置。手機維持底部面板。
- **設定視窗的下拉不要用瀏覽器原生選單**（2026-12-30 Gosu 指出不一致）：`#setBody` 裡照常寫 `<select>`，`renderSet` 之後會自動換成 `.ssb` 按鈕＋`#ssPop` 清單，跟浮水印那種多選下拉同樣式。
- **手機：圖表專用的浮動工具只能出現在圖表上**（2026-12-31 Gosu 回報畫線工具列跑到「個人資料」）：清單／探索／個人資料是蓋在圖表上的 `#tvm`（z-index 28），浮動工具（`#dtb` 35、重播列、最愛列…）層級比較高會透出來。`html.tvm-on`／`tvm-sub` 時用 `visibility:hidden` 藏起來；以後新增圖表上的浮動元件，要加進同一條規則。
- 圖表左鍵上下左右拖曳、滾輪平滑縮放；經濟日曆改 TV 樣式；左側工具可長按拖曳排序（`S.ui.railOrd`）。
- 形態（傳統／諧波／SMC）標在圖上的連線改紅色 `#f23645`。
- 新 Logo：黑底白 SU＋綠色折線箭頭（icon-192/512、favicon）。
- 宣傳片腳本在 `promo/`（render4.py 是最新的諧波版，素材由 `scripts/promo_cap.py` 在 Action 拍到 `promo-cap` 分支）；腳本內路徑是舊環境的 /home/claude/promo，要用需改路徑。
- 拿掉：市場總覽、T1/T2/T3 假訊號、廣場、彈幕。

---

## 8. 還沒做 / 待辦（建議順序）

1. **Google 品牌驗證**：已於 2026-12-12 送人工審核，等結果（Google Cloud 主控台 → 品牌）。
2. **TV 圖表設定視窗逐頁比對**（商品、狀態列、比例和線條、版面、快訊、事件），每個選項都要有作用。
3. TV 電腦版還有、我們沒有的功能，逐一補（要真的能用、資料即時）。
4. OX 功能：右側欄分上下兩區。（T1/T2/T3 已拿掉，要做必須是真的計算）
5. 舊審查留下的小問題：
   - SB 指標部分輸入沒畫出來（swl、tgMode/tgH/tgL、keep、mss、trend、obj1/obj2）
   - 指標設定 `prec`／`sval`／`sin` 沒作用
   - 浮水印 cw/ch、#mIS 直方圖顏色
   - 重播在特殊 K 線類型（XFORM、成交量 K 線、柱狀）會卡住；重播中切週期會結束重播
   - 快訊「收盤價」觸發、指標快訊的索引不穩
   - 成交量欄位沒即時更新
   - 兩套商品搜尋並存（#mSrch 與 #mSym）、首頁舊搜尋 #hpd 會錯配到 BITGET
   - 右鍵「表格視圖」開成策略測試
6. 名人照片：等使用者提供照片放到 img/guru/；佩吉、戴爾、塞勒、提爾因 SEC 資料不完整沒放。
7. 多分割畫面（4／8／16 張）效能測試。
8. Facebook / Apple 登入（Facebook 需要 Meta 開發者 App；Apple 一年 99 美元）— 使用者還沒決定。
9. BingX 沒有、目前保留原來源的商品：台股（2330、2317、2303、2327、0050、00878、00631L、加權指數）、VOO、QLD、GGLL、CME BTC1、TON、AUDNZD、AUDCHF、AUDCAD。

---

## 9. 專案擁有者的偏好

- 回答用繁體中文，短，直接說結果；不要一大堆解釋。
- 使用者常傳 TV / OX 的截圖或錄影：**照著做到一模一樣**（圖示、大小、顏色、順序、位置）。
- 「跟 TV 一樣」是最高標準；不確定 TV 怎麼做時，**自己打開 TV 看**。
- 做不到真的就拿掉，不要放裝飾品。
- 改完自己測，拍照確認，再回報。
