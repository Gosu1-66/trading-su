# 直式宣傳短片 v5（IG / 抖音，2026-12-14）

1. 錄影：推 `scripts/promo_cap2.py` 到分支會跑 `.github/workflows/promo2.yml`，網站實錄（960x1707 電腦版、2 倍解析度、CDP screencast 每格含時間戳）推到 `promo-cap2` 分支。
2. 音樂：從使用者手機錄影抽音軌，照拍子剪（IG：ENOUGH! Sped Up 143 BPM，從 4.25 秒剪 56 拍；抖音：公牛队出场 111.5 BPM，4.26→18.25 秒再接一次 11.79→18.25 的 drop）。
3. 算圖：`CAP=<promo-cap2 的 cap 資料夾> python render.py ig|dy`（preview＝每拍縮圖，at 拍數…＝單張）。字型 Noto Sans CJK TC Black/Bold 放 /tmp/fonts。
