import numpy as np, wave, sys
w=wave.open('song4.wav');sr=w.getframerate();x=np.frombuffer(w.readframes(w.getnframes()),np.int16).reshape(-1,2).mean(1)/32768
hop=441;n=2048
fr=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]*np.hanning(n)
S=np.abs(np.fft.rfft(fr,axis=1));L=np.log1p(S*10)
flux=np.maximum(0,np.diff(L,axis=0)).sum(1);flux=np.r_[0,flux]
low=np.maximum(0,np.diff(L[:,:60],axis=0)).sum(1);low=np.r_[0,low]
env=flux-np.convolve(flux,np.ones(50)/50,'same');env=np.maximum(env,0)
fps=sr/hop
rms=np.sqrt((fr**2).mean(1))
print('dur',len(x)/sr)
# loudness per second
print('rms/s',[round(float(rms[int(i*fps):int((i+1)*fps)].mean()),3) for i in range(int(len(x)/sr))])
ac=np.correlate(env,env,'full')[len(env)-1:]
lags=np.arange(len(ac))/fps
best=[]
for bpm in np.arange(60,190,0.25):
    T=60/bpm; s=0
    for k in (1,2,4):
        l=T*k*fps; i=int(l); f=l-i
        if i+1<len(ac): s+=ac[i]*(1-f)+ac[i+1]*f
    best.append((s,bpm))
best.sort(reverse=True);print('tempo',best[:6])
bpm=best[0][1];T=60/bpm
ph=[];t=np.arange(len(env))/fps
for p in np.arange(0,T,0.005):
    idx=((np.arange(p,len(x)/sr,T))*fps).astype(int);idx=idx[idx<len(env)]
    ph.append((env[idx].sum()+0.5*low[idx].sum(),p))
ph.sort(reverse=True);print('T',T,'phase',ph[:3])
# strong onsets list
pk=[i for i in range(1,len(env)-1) if env[i]>env[i-1] and env[i]>=env[i+1] and env[i]>np.percentile(env,93)]
print('peaks',[round(i/fps,2) for i in pk][:80])
