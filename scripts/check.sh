#!/usr/bin/env bash
# 用法：bash scripts/check.sh
# 1) 把 index.html 裡的 const BUILD='時間戳' 換成現在時間（網站會自動重新整理到新版）
# 2) 抽出所有 inline <script>，逐段 node --check，全部通過印 SYNTAX OK
set -e
export F="$(cd "$(dirname "$0")/.." && pwd)/index.html"
rm -f /tmp/chk*.js
python3 - <<'P'
import os,re,time
F=os.environ['F']
b=open(F,'rb').read();crlf=b.count(b'\r\n')>b.count(b'\n')//2
h=b.decode().replace('\r\n','\n')
h=re.sub(r"const BUILD='\d+'","const BUILD='%d'"%int(time.time()),h,1)
open(F,'wb').write((h.replace('\n','\r\n') if crlf else h).encode())
scr=re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>',h,re.S)
for i,s in enumerate(scr):open('/tmp/chk%d.js'%i,'w').write(s)
print(len(scr),'scripts')
P
for f in /tmp/chk*.js; do node --check "$f" || { echo "FAIL $f"; exit 1; }; done; echo SYNTAX OK
