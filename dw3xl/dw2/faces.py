"""Portraits (64 x 80, 256 colours) of DW2's 39 bodies for DW3XL's panels, drawn from the bodies themselves as Blue's is, in every colour set.
DW2 has small pictures of its own (MARK/marker.tim), but only 32 x 32 with 16 colours, and in one colour for all armies.
all() -> 39 x {u16 number of the first portrait, u16 colour sets}, padded to 0x100, then 5120 bytes of picture + 1024 of palette each."""
import sys,os,struct,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import dw2chara as c, export_chara as ex
SIZE=(64,80); SS=4; YAW=.38; LIGHT=np.array((-.45,-.6,-.66)); LIGHT/=np.linalg.norm(LIGHT); HEAD=11; MID,UP=0,27
def points(name):
    """which texel is seen at each of SS x SS points a pixel, and how lit: palette row (-1 = nothing), number, light. The head fills the picture."""
    m=c.model(name+'.PS2'); T=ex.move_table('SWORD2'); W=c.frame(m,T[0][0],0)
    cy,sy=np.cos(YAW),np.sin(YAW); R=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]); B=[]
    for b in m['batches']:
        p,n=c.skin(b,W); p=p@R; n=n@R; n=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-6); B.append((b,p,n))
    joint=W[HEAD][3,:3]@R; scale=2.15; SW,SH=SIZE[0]*SS,SIZE[1]*SS; mid=joint[0]+MID; y0_=joint[1]-UP      # by the joint of the head: hair and feathers hang anywhere
    pal=np.full((SH,SW),-1); tex=np.zeros((SH,SW),int); lit_=np.zeros((SH,SW)); zb=np.full((SH,SW),1e9)
    raw=np.frombuffer((c.CH/(name+'.TIM')).read_bytes(),'u1'); ln,_,_,w,h=struct.unpack_from('<I4H',raw.tobytes(),8); q=8+ln; _,_,_,w,h=struct.unpack_from('<I4H',raw.tobytes(),q); px=raw[q+12:q+12+w*2*h].reshape(h,w*2)
    for b,p,n in B:
        x=(p[:,0]-mid)*scale*SS+SW/2; y=(p[:,1]-y0_)*scale*SS+7*SS; lit=.42+.75*np.clip(n@LIGHT,0,1)
        for i,j,k in c.tris(b):
            X=x[[i,j,k]]; Y=y[[i,j,k]]; x0,x1=int(max(X.min(),0)),int(min(X.max()+1,SW)); y0,y1=int(max(Y.min(),0)),int(min(Y.max()+1,SH)); d=(X[1]-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(Y[1]-Y[0])
            if x1<=x0 or y1<=y0 or abs(d)<1e-6: continue
            gx,gy=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5); u=((gx-X[0])*(Y[2]-Y[0])-(X[2]-X[0])*(gy-Y[0]))/d; v=((X[1]-X[0])*(gy-Y[0])-(gx-X[0])*(Y[1]-Y[0]))/d
            z=p[i,2]*(1-u-v)+p[j,2]*u+p[k,2]*v; ok=(u>=0)&(v>=0)&(u+v<=1)&(z<zb[y0:y1,x0:x1])
            if not ok.any(): continue
            s=lambda q:q[i]*(1-u-v)+q[j]*u+q[k]*v; tu=np.clip((s(b['uv'][:,0])*w*2).astype(int),0,w*2-1); tv=np.clip((s(b['uv'][:,1])*h).astype(int),0,h-1)
            for a,val in ((pal,min(b['pal'],3)),(tex,px[tv,tu]),(lit_,s(lit)),(zb,z)): a[y0:y1,x0:x1][ok]=val if np.isscalar(val) else val[ok]
    return pal,tex,lit_
def portraits(i):
    """body i in each of its colour sets (the officers have one)"""
    from blue import indexed
    name=c.BODIES[i]; pal,tex,lit=points(name); sets=c.texture(name+'.TIM')[1]//4 if i>=28 else 1; out=[]
    for k in range(max(1,sets)):
        T=palettes(name,k); C=np.clip(T[np.maximum(pal,0),tex]*lit[...,None]*1.35,0,255); on=pal>=0
        s=lambda q:q.reshape(SIZE[1],SS,SIZE[0],SS,-1).sum((1,3)); n=s(on); rgb=s(C*on[...,None])/np.maximum(n,1); a=n/SS/SS*255
        px,_,p=indexed(np.dstack([rgb,a]).round().astype('u1')); out.append(px.tobytes()+p.tobytes())
    return out
def palettes(name,k):
    b=(c.CH/(name+'.TIM')).read_bytes(); h,=struct.unpack_from('<H',b,18); p=np.frombuffer(b,'<u2',256*h,20).reshape(h,256)[4*k:4*k+4].astype(int); return np.stack([(p>>s&31)*255/31 for s in (0,5,10)],-1)
def pack(P):
    head=b''; n=0
    for q in P: head+=struct.pack('<2H',n,len(q)); n+=len(q)
    return head.ljust(0x100,b'\0')+b''.join(b''.join(q) for q in P)
if __name__=='__main__':      # a sheet of them all
    from PIL import Image; from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor() as e: P=list(e.map(portraits,range(39)))
    print(sum(map(len,P)),len(pack(P))); L=[q for i,q in enumerate(P) for q in (q if i>=28 else q[:1])]; W=Image.new('RGB',(20*66,((len(L)+19)//20)*82),(120,90,60)); k=np.arange(256); sw=(k&~0x18)|((k&8)<<1)|((k&16)>>1)
    for n,b in enumerate(L):
        im=np.frombuffer(b,'u1',1024,5120).reshape(256,4)[sw][np.frombuffer(b,'u1',5120).reshape(80,64)]; a=Image.fromarray(im[...,:3]); W.paste(a,(n%20*66,n//20*82),Image.fromarray(im[...,3]*np.uint8(2)-(im[...,3]>0)))
    W.save(sys.argv[1])
