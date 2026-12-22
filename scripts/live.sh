#!/usr/bin/env bash
# 常駐更新：GitHub 的 cron 實際一天只跑約 2 次，所以改成一個 job 自己迴圈，跑滿 RUN_MIN 分鐘後
# 由 live.yml 最後一步觸發下一輪接力。
#   BingX：每 60 秒抓各週期最後 90 根（<代號>_t.json），每 30 分鐘抓一次完整歷史
#   CME：每 5 分鐘　　美股（Yahoo 延遲）：完整每 2 小時、盤中每 3 分鐘　　名人持股：每 10 分鐘
# 各自推到 *-data 分支。完整更新時重開單一 commit；中間的小更新疊在上面（git 只送差異，分支不會無限長大）。
set -u
END=$(( $(date +%s) + ${RUN_MIN:-340} * 60 ))
REPO="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
RAW="https://raw.githubusercontent.com/${GITHUB_REPOSITORY}"

push() { # 目錄 分支 訊息 [new=重開單一 commit]
  ( cd "$1" || exit 1
    if [ "${4:-}" = new ] || [ ! -d .git ]; then
      rm -rf .git && git init -q -b "$2" && git config user.name "trading-su-bot" \
        && git config user.email "trading-su-bot@users.noreply.github.com"
    fi
    git add -A && git commit -q --allow-empty -m "$3" && git push -qf "$REPO" "$2" ) || echo "推 $2 失敗"
}
ok_json() { # 檔案 欄位：欄位是非空陣列才推（抓失敗時保留分支上的舊資料）
  python3 -c "import json,sys;d=json.load(open('$1'));sys.exit(0 if d.get('$2') else 1)" 2>/dev/null
}

mkdir -p /tmp/bx/bx/P /tmp/cm/cme /tmp/ins/ins
# 先放回分支上自選 NC 合約（美股／外匯／指數）的歷史檔：週末或 BingX 一時抓不到時沿用，圖表不會整個空掉
( git clone -q --depth 1 -b bingx-data "$REPO" /tmp/bxold 2>/dev/null \
  && for f in /tmp/bxold/bx/P/NC*.json; do [ -e "$f" ] && cp -n "$f" /tmp/bx/bx/P/ 2>/dev/null; done; rm -rf /tmp/bxold ) || true
curl -sfL "$RAW/insider-data/ins/f4cache.json" -o /tmp/ins/ins/f4cache.json || true

nf=0; nt=0; nc=0; ni=0
while [ "$(date +%s)" -lt "$END" ]; do
  now=$(date +%s)
  # 目錄不清空：某檔這輪抓失敗時沿用上一輪的
  if [ "$now" -ge "$nf" ]; then
    nf=$((now + 1800)); nt=$((now + 60))
    timeout 600 python scripts/bingx.py /tmp/bx/bx && ok_json /tmp/bx/bx/list.json P \
      && push /tmp/bx bingx-data "BingX 完整 $(date -u +%H:%M)" new
  elif [ "$now" -ge "$nt" ]; then
    nt=$((now + 60))
    timeout 240 python scripts/bingx.py /tmp/bx/bx tail && ok_json /tmp/bx/bx/list.json P \
      && push /tmp/bx bingx-data "BingX $(date -u +%H:%M)"
  fi
  if [ "$now" -ge "$nc" ]; then
    nc=$((now + 300))
    timeout 300 python scripts/cme.py /tmp/cm/cme && ok_json /tmp/cm/cme/list.json rows \
      && push /tmp/cm cme-data "CME $(date -u +%H:%M)" new
  fi
  # 名人持股在背景跑（SEC 偶爾很慢，不要卡住 BingX）
  if [ "$now" -ge "$ni" ] && { [ -z "${ipid:-}" ] || ! kill -0 "$ipid" 2>/dev/null; }; then
    ni=$((now + 600))
    ( timeout 1500 python scripts/insider.py /tmp/ins/ins && ok_json /tmp/ins/ins/insider.json p \
      && push /tmp/ins insider-data "insider $(date -u +'%Y-%m-%d %H:%M')" new ) &
    ipid=$!
  fi
  # 美股延遲 K 線（Yahoo，NASDAQ／NYSE…）：完整每 2 小時；美股盤中每 3 分鐘接今天的 1 分 K。背景跑
  if [ -z "${upid:-}" ] || ! kill -0 "$upid" 2>/dev/null; then
    nyd=$(TZ=America/New_York date +%u); nym=$((10#$(TZ=America/New_York date +%H) * 60 + 10#$(TZ=America/New_York date +%M)))
    if [ "$now" -ge "${nuf:-0}" ]; then
      nuf=$((now + 7200)); nut=$((now + 180))
      ( mkdir -p /tmp/us/us && timeout 1500 python scripts/us.py /tmp/us/us && ok_json /tmp/us/us/list.json rows \
        && push /tmp/us us-data "美股 完整 $(date -u +%H:%M)" new ) &
      upid=$!
    elif [ "$now" -ge "${nut:-0}" ] && [ "$nyd" -le 5 ] && [ "$nym" -ge 565 ] && [ "$nym" -le 980 ]; then
      nut=$((now + 180))
      ( timeout 600 python scripts/us.py /tmp/us/us tail && ok_json /tmp/us/us/list.json rows \
        && push /tmp/us us-data "美股 $(date -u +%H:%M)" ) &
      upid=$!
    fi
  fi
  # 台股 60 分 K 歷史：收盤後（UTC 6 點後）一天跑一次，在背景跑
  if [ "$now" -ge "${ntw:-0}" ] && { [ -z "${tpid:-}" ] || ! kill -0 "$tpid" 2>/dev/null; }; then
    ntw=$((now + 1800))
    today=$(date -u +%Y-%m-%d)
    stamp=$(curl -sfL "$RAW/tw-data/tw/stamp.txt" || echo none)
    if [ "$stamp" != "$today m" ] && { [ "$(date -u +%H)" -ge 6 ] || [ "$stamp" = none ]; }; then
      ( mkdir -p /tmp/tw/tw && timeout 1700 python scripts/tw_hist.py /tmp/tw/tw \
        && push /tmp/tw tw-data "台股 60/5/1 分 $today" new ) &
      tpid=$!
    fi
  fi
  sleep 5
done
wait
echo "本輪結束，交給下一輪"
