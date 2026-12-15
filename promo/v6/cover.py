import sys; sys.argv=['lt.py','ig']
sys.path.insert(0,'/home/user/promo'); __file__='/home/user/promo/lt.py'
exec(open('/home/user/promo/lt.py').read().split("if __name__ == '__main__':")[0])
import lhelp
def rad(w,h,cx,cy,r,col):
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32); d=np.sqrt((xx-cx)**2+(yy-cy)**2)/r
    k=np.clip(1-d,0,1)**2; return (k[...,None]*np.array(col,np.float32)).astype(np.uint8)
def make(w,h,out,ls):
    lhelp.W,lhelp.H=w,h
    g=globals(); g['W'],g['H']=w,h
    fr=np.full((h,w,3),(6,8,6),np.uint8); fr=cv2.add(fr,rad(w,h,w/2,h*.52,max(w,h)*.75,(18,30,16)))
    fr=cv2.add(fr,rad(w,h,w/2,h/2,w*.6,(14,34,10)))
    streak(fr,0,w*.56,h/2-h*.06,w*.40,h*.16,200,300,GREEN,1.0,7,90)
    streak(fr,0,w*.44,h/2+h*.04,w*.40,h*.16,20,120,RED,1.0,6,80)
    logo(fr,w/2,h/2-50*ls,1,ls)
    textc(fr,'看盤・畫線・找形態',int(64*ls),w/2,h/2+90*ls,1,font=FM,color=GREY)
    cv2.imwrite(out,fr,[cv2.IMWRITE_JPEG_QUALITY,95])
make(1080,1440,'/tmp/pc/cover_ig.jpg',1.0)
make(1080,1920,'/tmp/pc/cover_dy.jpg',1.0)
