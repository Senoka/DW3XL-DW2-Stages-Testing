"""Blue, the blue general of DW2's opening, as an officer of DW3XL: body, texture, portrait (64 x 80) and large picture (384 x 320).
Source: BLUE.PS2 and .TIM, which make.py makes from the player's DW2 disc. parts() gives the bytes for pack.py."""
import sys,os,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pathlib import Path
from PIL import Image
import dw2chara as c, bodies, moves, export_chara as ex
import source
HERE=source.WORK/'assets/blue'
TWIN=25      # Gan Ning: Blue's skeleton, movements and weapon in DW3XL

def draw(size,centre,scale,yaw,motion,frame,pitch=0.0,light=(-.45,-.6,-.66),ss=4,sword=True):
    """The model from the front, z-buffered, ss x ss samples a pixel -> RGBA"""
    m=c.model(HERE/'BLUE.PS2'); tex,_=c.texture(HERE/'BLUE.TIM'); T=ex.move_table('SWORD2'); W=c.frame(m,T[motion][0],frame); w=c.model('sword2.ps2'); wt=[ex.wtexture()]*4
    SW,SH=size[0]*ss,size[1]*ss; im=np.zeros((SH,SW,4)); zb=np.full((SH,SW),1e9); cy,sy,cp,sp=np.cos(yaw),np.sin(yaw),np.cos(pitch),np.sin(pitch)
    R=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[1,0,0],[0,cp,sp],[0,-sp,cp]]); L=np.array(light)/np.linalg.norm(light)
    for mod,WW,tx in ((m,W,tex),(w,W[32:33],wt))[:1+sword]:
        for b in mod['batches']:
            p,n=c.skin(b,WW); p=(p-[centre[0],centre[1],0])@R; n=n@R; n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6); t=tx[min(b['pal'],len(tx)-1)]; h,wd=t.shape[:2]
            x=p[:,0]*scale*ss+SW/2; y=p[:,1]*scale*ss+SH/2; lit=.42+.75*np.clip(n@L,0,1)
            for i,j,k in c.tris(b):
                X=x[[i,j,k]]; Y=y[[i,j,k]]; x0,x1=int(max(X.min(),0)),int(min(X.max()+1,SW-1)); y0,y1=int(max(Y.min(),0)),int(min(Y.max()+1,SH-1))
                d=(X[1]-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(Y[1]-Y[0])
                if x1<=x0 or y1<=y0 or abs(d)<1e-6: continue
                gx,gy=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5); u=((gx-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(gy-Y[0]))/d; v=((X[1]-X[0])*(gy-Y[0])-(gx-X[0])*(Y[1]-Y[0]))/d
                z=p[i,2]*(1-u-v)+p[j,2]*u+p[k,2]*v; ok=(u>=0)&(v>=0)&(u+v<=1)&(z<zb[y0:y1,x0:x1])
                if not ok.any(): continue
                s=lambda q:q[i]*(1-u-v)+q[j]*u+q[k]*v; tu=np.clip((s(b['uv'][:,0])*wd).astype(int),0,wd-1); tv=np.clip((s(b['uv'][:,1])*h).astype(int),0,h-1); C=t[tv,tu].astype(float)
                ok&=C[...,3]>0; C[...,:3]=np.clip(C[...,:3]*s(lit)[...,None]*1.35,0,255); im[y0:y1,x0:x1][ok]=np.dstack([C[...,:3],np.full(C.shape[:2],255.)])[ok]; zb[y0:y1,x0:x1][ok]=z[ok]
    a=im.reshape(size[1],ss,size[0],ss,4); al=a[...,3].mean((1,3)); rgb=a[...,:3].sum((1,3))/np.maximum((a[...,3]>0).sum((1,3))[...,None],1); return np.dstack([rgb,al]).round().astype('u1')
def indexed(im):
    """RGBA -> 255 colours + see-through (number 0); a GS palette in its swapped rows, alpha 0..0x80"""
    q=Image.fromarray(im[...,:3]).quantize(248,Image.Quantize.MEDIANCUT,dither=Image.Dither.FLOYDSTEINBERG); p=np.array(q.getpalette()[:744]).reshape(-1,3); i=np.array(q)+1
    i[im[...,3]<110]=0; pal=np.zeros((256,4),'u1'); pal[1:1+len(p),:3]=p; pal[1:,3]=0x80; k=np.arange(256); return i.astype('u1'),pal,pal[(k&~0x18)|((k&8)<<1)|((k&16)>>1)]
FACE=dict(size=(64,80),centre=(-6,-160),scale=1.75,yaw=.38,motion=0,frame=0,sword=False)
WHOLE=dict(size=(384,320),centre=(2,-92),scale=1.62,yaw=.5,motion=6,frame=10)
def name():
    """"Blue" for the game's sheet of names (KANJI.TM2: cells of 128 x 24, two names on each other, two bits each), of the
    letters of other names -> 128 x 24 bytes, 0..3"""
    import struct,dw3files as d; from elf import rd,w
    f,F=d.root(d.XL); at,n=F['KANJI.TM2;1']; f.seek(at*2048); b=f.read(n); hs,=struct.unpack_from('<H',b,28); px=np.frombuffer(b,'u1',1024*640//2,16+hs); I=np.stack([px&15,px>>4],1).reshape(640,1024)
    names=[rd(w(0x252930+4*i),24).split(b'\0')[0].decode('latin1') for i in range(256)]
    def letters(word):      # its cell, cut where a column is empty
        i=names.index(word); c=I[(i>>4)*24:(i>>4)*24+24,((i>>1)&7)*128:((i>>1)&7)*128+128]; c=c>>2 if i&1 else c&3; on=(c>0).any(0); out=[]; x=0
        while x<128:
            if on[x]:
                e=x
                while e<128 and on[e]: e+=1
                out.append(c[:,x:e]); x=e
            else: x+=1
        return out
    B=letters('Bowman')[0]; l=letters('Nanman Elite')[-4]; r=letters('Rogue'); cell=np.zeros((24,128),'u1'); x=1
    for g in (B,l,r[-2],r[-1]): cell[:,x:x+g.shape[1]]=g; x+=g.shape[1]+1
    return cell
def officer_files(at,sectors,count=41):
    import dw3files as d
    f,F=d.root(d.XL); f.seek((86485+at)*2048); return [f.read(sectors*2048) for _ in range(count)]
def tim2_picture(b):
    import struct
    tot,cl,im,hs,cc,_,mip,ct,it,W,H=struct.unpack_from('<3I2H4B2H',b,16); px=np.frombuffer(b,'u1',W*H,16+hs).reshape(H,W); p=np.frombuffer(b,'u1',1024,16+hs+im).reshape(-1,4); k=np.arange(256); return p[(k&~0x18)|((k&8)<<1)|((k&16)>>1)][px],16+hs,im
def refill(b,i,pal):
    """a TIM2 file with another picture of the same size"""
    _,o,im=tim2_picture(b); return b[:o]+i.astype('u1').tobytes()+pal.tobytes()+b[o+im+1024:]
def game_over():
    """The background and the letters are the same for all: what most of the 41 pictures agree on. Blue goes between them."""
    from elf import w
    L=officer_files(w(0x290D30),0x8D); A=np.stack([tim2_picture(b)[0][...,:3] for b in L]); bg=np.median(A,0)
    from PIL import ImageFilter
    lo=np.percentile(A,12,axis=0); text=np.clip((lo.min(2)-60)/90,0,1)      # bright in nearly all of them: the letters
    line=(lo[...,0]>95)&(lo[...,1]<60)&(np.abs(np.arange(448)[:,None]-249)<4); text=np.maximum(text,line*1.)
    fig=draw(size=(640,448),centre=(-52,-118),scale=3.7,yaw=.38,motion=6,frame=10,ss=3).astype(float); a=fig[...,3:]/255; col=fig[...,:3]*[.95,.72,.72]
    im=bg*(1-a)+col*a; t=text[...,None]; im=im*(1-t)+bg*t; im=np.dstack([np.clip(im,0,255),np.full(bg.shape[:2],255)]).astype('u1')
    q=Image.fromarray(im[...,:3]).quantize(256,Image.Quantize.MEDIANCUT,dither=Image.Dither.FLOYDSTEINBERG); p=np.zeros((256,4),'u1'); pp=np.array(q.getpalette()).reshape(-1,3); p[:len(pp),:3]=pp; p[:,3]=0x80; k=np.arange(256)
    return refill(L[TWIN],np.array(q),p[(k&~0x18)|((k&8)<<1)|((k&16)>>1)]),Image.fromarray(im)
def points(g):
    from elf import w
    b=officer_files(w(0x296910),61)[TWIN]; return b[:0x40]+g+b[0x40+len(g):]
def banner(b):
    """A banner's file ("Gan Ning" / "Defeated"): count, lengths in 16 bytes, then TIM2 pictures of 16 colours -> [(numbers, colours, offset of the points)]"""
    import struct
    n,=struct.unpack_from('<I',b,0); o=(4+4*n+15)//16*16; out=[]
    for i in range(n):
        t=b[o:]; tot,cl,im,hs,cc,_,mip,ct,it,W,H=struct.unpack_from('<3I2H4B2H',t,16); px=np.frombuffer(t,'u1',im,16+hs); out.append((np.stack([px&15,px>>4],1).reshape(H,W) if it==4 else px.reshape(H,W),np.frombuffer(t,'u1',cl,16+hs+im).reshape(-1,4),o+16+hs)); o+=struct.unpack_from('<I',b,4+4*i)[0]*16
    return out
def defeated():
    """"Blue" for "Gan Ning" on his banner: letters of the others' banners (the l is the stem of an h), and the glow behind them anew"""
    from elf import w; from PIL import ImageFilter
    L=officer_files(w(0x298C30),9,81); TOP=39
    def letter(k,n):      # the n-th letter of officer k's banner, with its soft edge
        a=banner(L[40+k])[1][0][:TOP].copy(); on=(a>8).any(0); r=[]; x=0
        while x<256:
            if on[x]:
                e=x
                while e<256 and on[e]: e+=1
                r.append((x,e)); x=e
            else: x+=1
        x,e=r[n]; return a[:,x-1:e+1]
    a=banner(L[40+19])[1][0][:TOP].copy(); l=a[:,75:88].copy(); l[13:26,10:]=0; l[:13,10:]=0      # (Ma Chao's h)
    word=np.zeros((TOP,256),'u1'); G=[letter(12,-2),l,letter(12,-1),letter(32,-1)]; x=128-(sum(g.shape[1] for g in G)-3)//2
    for g in G: word[:,x:x+g.shape[1]]=np.maximum(word[:,x:x+g.shape[1]],g); x+=g.shape[1]-1+(g is G[0])
    f=bytearray(L[40+TWIN]); (gi,gp,go),(ti,tp,to)=banner(bytes(f)); soft=lambda t:np.asarray(Image.fromarray(((t>8)*255).astype('u1')).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2.6))).astype(float)
    t=ti.copy(); t[TOP:46,188:]=0; k=(gi*soft(t)).sum()/(soft(t)**2).sum(); t[:TOP]=word; g=np.clip(np.rint(soft(t)*k*1.03),0,15).astype('u1'); g[TOP+8:]=gi[TOP+8:]
    for q,o in ((g,go),(t,to)): f[o:o+64*128]=(q[:,::2]|q[:,1::2]<<4).astype('u1').tobytes()
    return bytes(f)
def parts():
    f,_,fp=indexed(draw(**FACE)); g,_,gp=indexed(draw(**WHOLE)); m,t=bodies.body(HERE/'BLUE',TWIN); whole=g.tobytes()+gp.tobytes(); return [m,t,f.tobytes()+fp.tobytes(),whole,name().tobytes(),game_over()[0],points(whole),defeated(),*moves.dw2_set('SWORD2',TWIN)[:3]]
if __name__=='__main__':
    o=Image.new('RGB',(384*2+20,330),(60,45,40))
    for kw,at,k in ((FACE,(10,5),4),(WHOLE,(390,5),1)):
        i,p,_=indexed(draw(**kw)); a=Image.fromarray(np.dstack([p[i][...,:3],(i>0)*np.uint8(255)])); a=a.resize((a.width*k,a.height*k),0); o.paste(a,at,a)
    o.save(sys.argv[1])
