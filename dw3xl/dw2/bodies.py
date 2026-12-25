"""DW2's people -> DW3XL body files. body(i) gives (model, texture) for DW2 body i (dw2chara.BODIES).

The two games' models differ only in how a strip's points are laid out, and their skeletons stand the same (test/skeletons.py).
So DW2's skin goes on the skeleton of DW3XL's body of the same person or troop, and DW3XL's movements fit it as they are.
Bones from 34 on (face, hair, capes) are other ones in each game: what hangs on them in DW2 is fixed to the nearest of 0-33."""
import sys,struct,os,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from catf import get
from elf import rd
import dw2chara as c, dw2armies as a, stuff
BONES=34; MOST=35; ROWS=179      # points and rows a strip has at most in DW3XL's own files
def twin(i): return i if i<28 else 41+i-28      # DW3XL's body of the same person or troop
def files(s): return struct.unpack('<12H',rd(0x24B170+0x110*s+0xF4,24))

def model(i,on=None):
    """i: a DW2 body's number, or files of our own (path without its ending) with the DW3XL body they go on"""
    name=c.BODIES[i] if on is None else i; m=c.model(f'{name}.PS2'); d=get(files(twin(i) if on is None else on)[0]); so,draw=struct.unpack_from('<2I',d,4); W=c.pose(m); par=m['parents']
    def home(b):
        while b>=BONES: b=int(par[b])
        return b
    H=[home(b) for b in range(len(par))]; X=[W[b]@np.linalg.inv(W[H[b]]) for b in range(len(par))]
    blocks=[[],[]]; made=os.path.basename(str(name)); tex=c.texture(f'{name}.TIM')[0]
    for s in m['batches']:
        n=len(s['uv']); pts=[]; of=[0]*n      # what the triangle that ends at a point is made of, in bits the game does not look at
        for t in c.tris(s): of[max(t)]=0x50|stuff.of(made,[s['uv'][q] for q in t],s['pal'],tex)
        for v in range(n):
            inf={}
            for k in (0,1):
                w=float(s['pos'][v,k,3]); b=int(s['bones'][v,k])
                if w<=1e-5: continue
                p=s['pos'][v,k].astype('f8')@X[b]; q=s['nrm'][v,k,:3].astype('f8')@X[b][:3,:3]; e=inf.setdefault(H[b],[np.zeros(3),np.zeros(4)]); e[0]+=q; e[1]+=p
            t=sum(e[1][3] for e in inf.values()); assert abs(t-1)<.02,t
            b=struct.pack('<2f2I',*s['uv'][v],0,len(inf))
            for bone,(q,p) in sorted(inf.items(),key=lambda z:-z[1][1][3]): b+=struct.pack('<3fI4f',*q,bone*4,*p)
            pts.append(b)
        lst=s['prim']&7==3; at=0; C=blocks[1 if lst else 0]
        while at<n:
            k=at; rows=4
            while k<n and k-at<MOST and rows+len(pts[k])//16<=ROWS: rows+=len(pts[k])//16; k+=1
            if k<n: k-=(k-at)%(3 if lst else 2)      # triangles whole; strips go on at an even point
            P=[]
            for v in range(at,k):
                skip=not lst and (v-at<2 or s['skip'][v]); P.append(pts[v][:8]+struct.pack('<I',(0x8000 if skip else 0)|of[v]<<16)+pts[v][12:])
            if k-at>=3 and (lst or not all(s['skip'][at+2:k])):
                q=struct.pack('<4I',2,0x10000000,0xE,0)+struct.pack('<4I',s['clamp'],0,9,0)+struct.pack('<4I',0x1300000,0x20000000|s['pal']<<7,0x17,0)
                q+=struct.pack('<4I',(k-at)|0x8000,0x30000000|(s['prim']<<15)|0x4000,0x412,0)+b''.join(P)
                C.append(struct.pack('<I',0x6C008000|(len(q)//16)<<16)+q+struct.pack('<I',0x14000002))
            if k>=n: break
            at=k if lst else k-2
    out=struct.pack('<4I',len(blocks),0,0,0)
    for C in blocks:
        q=b''.join(C); q=q.ljust((len(q)+15)//16*16,b'\0'); out+=struct.pack('<4I',1,len(q)//16,len(q)//16+1,0)+q
    return d[:draw]+out

def texture(i,on=None):
    b=(c.CH/((c.BODIES[i] if on is None else str(i))+'.TIM')).read_bytes(); ln,_,_,w,h=struct.unpack_from('<I4H',b,8); pal=np.frombuffer(b,'<u2',256*h,20).reshape(h,256); p=8+ln
    _,_,_,w,h2=struct.unpack_from('<I4H',b,p); px=b[p+12:p+12+w*2*h2]; assert w*2==256 and h2==256
    d=get(105); start=0xA0+0x10000; sets=h//4; col=np.zeros((h,256,4),'u1')
    for k in range(3): v=(pal>>(5*k))&31; col[...,k]=(v<<3)|(v>>2)
    col[...,3]=0x80
    n=np.arange(256); col=col[:,(n&~0x18)|((n&8)<<1)|((n&16)>>1)]      # the GS reads such tables in swapped rows
    out=bytearray(d[:0xA0]); struct.pack_into('<I',out,0x10,sets); out+=px
    for s in range(sets):
        q=np.zeros((32,32,4),'u1')
        for r in range(4): q[(r>>1)*16:(r>>1)*16+16,(r&1)*16:(r&1)*16+16]=col[4*s+r].reshape(16,16,4)
        out+=d[start:start+0x70]+q.tobytes()
    return bytes(out)
def body(i,on=None): return model(i,on),texture(i,on)
def units():
    """DW2's 256 units: body, colour, movements, 0"""
    return b''.join(bytes((u['body'],u['colour'],u['bank'],0)) for u in map(a.unit,range(256)))
if __name__=='__main__':
    for i in range(39): m,t=body(i); print(i,c.BODIES[i],len(m),len(t))
