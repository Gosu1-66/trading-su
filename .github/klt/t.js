/* 用真的網頁程式（TSU.kl＝圖表用的同一個函式）把每個交易所清單上的每個商品都載一次 K 線 */
const{chromium}=require('playwright-core'),{spawn}=require('child_process');
(async()=>{const sv=spawn('python3',['-m','http.server','8123'],{stdio:'ignore'});await new Promise(r=>setTimeout(r,1500));
const b=await chromium.launch({channel:'chrome'}),p=await b.newPage();p.on('console',m=>{const t=m.text();if(t.startsWith('@@'))console.log(t)});
const fs=require('fs');for(const[br,dir]of[['bingx-all','/tmp/gen/bxall/'],['yk-data','/tmp/gen/ykr/'],['us-data','/tmp/gen/usr/'],['cme-data','/tmp/gen/cmr/']])await p.route('https://raw.githubusercontent.com/Gosu1-66/trading-su/'+br+'/**',r=>{const f=dir+decodeURIComponent(new URL(r.request().url()).pathname.split('/').slice(4).join('/')),h={'access-control-allow-origin':'*'};if(fs.existsSync(f))r.fulfill({body:fs.readFileSync(f),headers:h,contentType:'text/plain'});else if(br==='us-data'||br==='cme-data')r.continue();else r.fulfill({status:404,body:'',headers:h})});
await p.goto('http://localhost:8123/index.html',{waitUntil:'domcontentloaded'});await p.waitForFunction(()=>window.TSU&&TSU.ADP);
for(const id of process.env.ID.split(' ')[0].split(','))await p.evaluate(async([id,sh,ns])=>{
 const a=TSU.ADP[id],small=/^(BINGX|KRAKEN|UST|CME|YAHOO|NASDAQ|NYSE|AMEX|CBOE)/.test(id),TF=small?['1d','1h','5m','1m','1w','4h']:['1d','1h'];
 let L=[],le='';for(let i=0;i<4&&!L.length;i++){try{L=await a.lst()}catch(e){le=String(e)}if(!L.length)await new Promise(r=>setTimeout(r,2000))}
 console.log('@@LIST',id,L.length,le);
 const con=/^BITGET/.test(id)?6:/^(KRAKEN|HL)/.test(id)?1:/^(OKX|CDC|HTX)/.test(id)?3:8,gap=/^(HL)/.test(id)?250:/^(OKX|CDC)/.test(id)?100:20;
 const Q=[];L=L.filter((_,i)=>i%ns===sh);for(const t of L)for(const tf of TF)Q.push([t.s,tf,t.v]);const bad={},n0=Q.length,st={};
 const one=async(s,tf,v)=>{let er='';for(let i=0;i<3;i++){try{const d=await Promise.race([TSU.kl(id.slice(0,-1)+'|'+id.slice(-1)+'|'+s,tf,300),new Promise((_,j)=>setTimeout(()=>j(new Error('timeout')),20000))]);if(d.length){st[tf]=(st[tf]||0)+1;const age=(Date.now()/1e3-d[d.length-1].time)/86400;if(d.length<3||age>6)(st.warn=st.warn||[]).push(s+' '+tf+' n'+d.length+' '+age.toFixed(0)+'d');return}er='0 bars'}catch(e){er=String(e.message||e)}await new Promise(r=>setTimeout(r,/429|fetch/.test(er)?2500*(i+1):300))}
  (bad[tf+' '+er]=bad[tf+' '+er]||[]).push(s)};
 await Promise.all(Array.from({length:con},async()=>{while(Q.length){const q=Q.shift();await one(...q);await new Promise(r=>setTimeout(r,gap))}}));
 const w=st.warn||[];delete st.warn;console.log('@@OK',id,n0,JSON.stringify(st));for(const k in bad)console.log('@@BAD',id,k,bad[k].length,bad[k].join(' '));if(w.length)console.log('@@WARN',id,w.length,w.slice(0,60).join(' ; '))},[id,+(process.env.ID.split(' ')[1]||0),+(process.env.ID.split(' ')[2]||1)]);
await b.close();sv.kill();process.exit(0)})().catch(e=>{console.log('@@ERR',e);process.exit(1)});
