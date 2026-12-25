"""The two maps of a DW2 stage: the picture in the corner, and the briefing's map in relief (picture, mesh, heights, materials)."""
import sys,os,struct,numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import dw2stage as d, dw2conv as c, export_dw2 as ex
import part2
from PIL import Image

def corner(st,side=1):
    """MAP/<name>.tim, 160 x 160 with 16 colours: the same size and scale as DW3XL's. Only colour 0 is see-through here."""
    name=d.STAGES[st][1]+('2' if st==6 and side==0 else '')      # Yi Ling has a picture for each side
    b=open(d.EX/'MAP'/(name+'.tim'),'rb').read(); w,h,bits,px,pal=c.tim(b,0)
    pal=np.where(pal==0,0x8000,pal&0x7fff).astype('<u2')
    return c.tim2(w,h,bits,px,np.concatenate([pal,pal]))   # (some maps are drawn with the second sixteen)

def ground(S,px):
    """height of the highest floor or hill at px x px places (nan = none)"""
    z=np.full((px,px),np.nan); k=px/80000
    for key,v in S.items():
        if key[1] not in ('floor','hills'): continue
        for T in v[0].reshape(-1,3,3):
            x,y=T[:,0]*k-.5,T[:,2]*k-.5; ar=(x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0])
            if abs(ar)<1e-6: continue
            x0,x1=max(0,int(np.ceil(x.min()))),min(px,int(np.floor(x.max()))+1); y0,y1=max(0,int(np.ceil(y.min()))),min(px,int(np.floor(y.max()))+1)
            if x1<=x0 or y1<=y0: continue
            Y,X=np.mgrid[y0:y1,x0:x1]; a=((X-x[0])*(y[2]-y[0])-(x[2]-x[0])*(Y-y[0]))/ar; b=((x[1]-x[0])*(Y-y[0])-(X-x[0])*(y[1]-y[0]))/ar
            ok=(a>=-1e-4)&(b>=-1e-4)&(a+b<=1.0001); h=T[0,1]*(1-a-b)+T[1,1]*a+T[2,1]*b; Q=z[y0:y1,x0:x1]; Q[ok]=np.fmin(Q[ok],h[ok])
    return z

def relief(st):
    S=ex.soup(st); tex=d.tis(d.read(st,'tis'))
    big=ex.top(S,tex,512).resize((256,256),Image.BOX).transpose(Image.FLIP_TOP_BOTTOM).quantize(256)   # v = 1 - z
    pal=np.array(big.getpalette()+[0]*768,'u1')[:768].reshape(256,3); px=np.array(big,'u1').ravel()
    five=pal.astype('u2')>>3; t=c.tim2(256,256,8,px,(five[:,0]|five[:,1]<<5|five[:,2]<<10).astype('<u2'))
    picture=struct.pack('<8I',1,0x10440,0x20,0,0x00058001,0,0,0)+t
    z=ground(S,160); g=np.zeros((33,33))
    low=np.nanmax(z)
    for i in range(33):
        for j in range(33):
            q=z[max(0,i*5-2):i*5+3,max(0,j*5-2):j*5+3]; g[i,j]=(low if np.isnan(q).all() else np.nanmean(q))
    g/=110.0
    heights=struct.pack('<4I',0x10,0x100,0,1)+struct.pack('<3I',32,32,0)+g.astype('<f4').tobytes()
    def strip(P,uv,shade): return dict(pos=np.array(P,'<f4'),uv=np.array(uv,'<f4'),col=np.full((len(P),3),shade,'<f4'),prim=0x25c,tex=0,clamp=0)
    uv=lambda i,j:(j/32,1-i/32); top=[]
    for i in range(32):
        P=[];U=[]
        for j in range(32,-1,-1):
            for k in (i+1,i): P.append((j*25,g[k,j],k*25)); U.append(uv(k,j))
        top.append(strip(P[:34],U[:34],128)); top.append(strip(P[32:],U[32:],128))
    rim=[]; bottom=float(g.max())+24
    for side in range(4):
        P=[];U=[]
        for n in range(33):
            i,j=[(0,n),(32,32-n),(32-n,0),(n,32)][side]
            for y in (bottom,g[i,j]): P.append((j*25,y,i*25)); U.append(uv(min(max(i,1),31),min(max(j,1),31)))
        rim.append(strip(P[:34],U[:34],70)); rim.append(strip(P[32:],U[32:],70))
    a,na=part2.packets(top,0); b,nb=part2.packets(rim,0); head=lambda m,n:struct.pack('<iIIi',-1,m,n,-1)
    a=head(0,na)+a; b=head(1,nb)+b
    mesh=struct.pack('<8I',0x20,0x100,0,0xcccccccc,0x20+len(a),0x80000200,0,0xcccccccc)+a+b
    mats=b''
    for i in range(2):
        m=bytearray(struct.pack('<10Q',0x1000000000008004,0xe,0,0x35,0x60,0x15,5,9,0,7))
        if i==1: struct.pack_into('<I',m,0x1c,0xffff)
        mats+=bytes(m)
    return mats,picture,mesh,heights
