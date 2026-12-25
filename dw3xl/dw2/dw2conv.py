"""DW2 stage -> DW3XL stage files. python dw2conv.py KKN koukin  -> dict of parts (see build())"""
import struct, numpy as np
import source; B=str(source.WORK/'assets/extracted')+'/'
def load(code,name,ext): return open(f'{B}ST_{code}/{name}.{ext}','rb').read()

def tim(d,o):
    """PS1-style TIM -> (w,h,bits,indices,palette rgba16)"""
    magic,fl=struct.unpack_from('<2I',d,o); assert magic==0x10; p=o+8; pal=None
    if fl&8:
        n,_,_,cw,ch=struct.unpack_from('<I4H',d,p); pal=np.frombuffer(d,'<u2',cw*ch,p+12).copy(); p+=n
    n,_,_,w,h=struct.unpack_from('<I4H',d,p); bits={0:4,1:8,2:16,3:24}[fl&7]
    px=np.frombuffer(d,'u1',w*2*h,p+12)
    return w*16//bits,h,bits,px,pal
def tim2(w,h,bits,px,pal):
    """indexed picture -> TIM2 with 32-bit colours"""
    c=np.zeros((len(pal),4),'u1')
    for k in range(3): v=(pal>>(5*k))&31; c[:,k]=(v<<3)|(v>>2)
    c[:,3]=np.where(pal>>15,0,0x80)      # DW2: the top bit of a colour = see-through
    if bits==8:
        i=np.arange(256); q=c.copy(); q[(i&~0x18)|((i&8)<<1)|((i&16)>>1)]=c; c=q   # the GS reads 256-colour tables in swapped rows
    lg=lambda v:int(v).bit_length()-1
    psm=0x13 if bits==8 else 0x14
    tex0=(psm<<20)|(lg(w)<<26)|(lg(h)<<30)|(1<<34)
    clut=c.tobytes(); img=px.tobytes()
    img+=b'\0'*(-len(img)%16)
    head=struct.pack('<4sBBH8x',b'TIM2',4,0,1)
    pic=struct.pack('<3I2H4B2H2Q2I',48+len(img)+len(clut),len(clut),len(img),48,len(pal),0,1,3,5 if bits==8 else 4,w,h,tex0,0x260,0,0)
    return head+pic+img+clut

def textures(d):
    n,=struct.unpack_from('<I',d,0); rows=[];body=b'';base=(4+16*n+15)//16*16; mips=set(); info={}
    for i in range(n):
        L,o,num,grp,kind,_=struct.unpack_from('<2I4H',d,4+16*i)
        if kind==6:      # already TIM2
            t=d[o:o+L]; bits=8 if t[16+0x13]==5 else 4 if t[16+0x13]==4 else 32; info.setdefault(num,(*struct.unpack_from('<2H',t,16+0x14),bits))
            t=t.ljust((len(t)+15)//16*16,b'\0'); rows.append(struct.pack('<2I4H',len(t),base+len(body),num,grp,0x8001,5 if bits==8 else 4)); body+=t; continue
        w,h,bits,px,pal=tim(d,o)
        if kind==5: mips.add(num); k=0x8003
        elif kind==4: k=0xa002
        else: k=0x8001; assert kind==1,(i,kind)
        t=tim2(w,h,bits,px,pal); info.setdefault(num,(w,h,bits))
        rows.append(struct.pack('<2I4H',len(t),base+len(body),num,grp,k,5 if bits==8 else 4)); body+=t
    return (struct.pack('<I',n)+b''.join(rows)).ljust(base,b'\0')+body, mips, info

class Materials:
    def __init__(s,mips): s.m={}; s.mips=mips
    def get(s,tex,clamp=0,alpha=None): return s.m.setdefault((tex,clamp),len(s.m))
    def file(s):
        out=b''; L=list(s.m)
        for i,(t,c) in enumerate(L):
            t1=(0x00000f6600000168 if t in s.mips else 0x60)
            out+=struct.pack('<10Q',0x1000000000008004,0xe,0,0x35,t1,0x15,c,9,t,7)
        out=bytearray(out); struct.pack_into('<I',out,80*(len(L)-1)+0x1c,0xffff)
        return bytes(out)

V=np.dtype([('n','<f4',3),('h','<f4'),('c','u1',4),('i','<u2'),('f','<u2')])
P=np.dtype([('h','<f4'),('t','<u4'),('uv','<u4'),('f','<u4'),('c','<u2',4)])
def terrain(d,mat):
    v=np.frombuffer(d,V,161*161); k=int(v['i'].max())+1; o=161*161*24
    uv=[];tx=[]
    for i in range(k):
        t,_,cl=struct.unpack_from('<2IQ',d,o+48*i); uv.append(d[o+48*i+16:o+48*i+48]); tx.append(mat.get(t,cl))
    A=sorted(set(tx)); assert len(A)<128
    col,ci=np.unique(v['c'][:,:3],axis=0,return_inverse=True); ci=ci.reshape(161,161); assert len(col)<65536
    p=np.zeros(161*161,P); p['h']=v['h']; row=np.array([A.index(x) for x in tx],'u4')
    p['t']=row[v['i']]|0x800; p['uv']=v['i']; p['f']=(v['f']&7)!=0
    e=np.pad(ci,((0,1),(0,1)),'edge')
    # Squares along a row are drawn in one go, as long as the word at +4 stays the same. Each takes only its left corners'
    # place in the picture: where the next one's does not begin where this one's ends, bit 0x400 changes and ends the run.
    U=np.frombuffer(b''.join(uv),'<f4').reshape(-1,4,2)[v['i'].astype(int)].reshape(161,161,4,2)
    cut=~(np.abs(U[:,1:,:2]-U[:,:-1,2:])<.02).all((2,3)); p['t']|=(np.pad(np.cumsum(cut,1)&1,((0,0),(1,0)))<<10).astype('u4').ravel()
    p['c']=np.stack([e[:-1,:-1],e[1:,:-1],e[:-1,1:],e[1:,1:]],-1).reshape(-1,4)
    c=np.full((len(col),4),128,'<f4'); c[:,:3]=col
    a=b''.join(struct.pack('<2i4i2i2f',m,1,0,0,1,1,8,8,0,0) for m in A)
    return struct.pack('<2I2H',160,160,len(A),k)+p.tobytes()+a+b''.join(uv)+c.tobytes()
def build(code,name):
    r={}; r['tex'],mips,info=textures(load(code,name,'tis')); m=Materials(mips)
    r['terrain']=terrain(load(code,name,'stg'),m); r['cells']=b'\0'*4096
    r['mat']=m.file(); r['info']=info
    return r
