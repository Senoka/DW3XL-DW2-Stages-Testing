"""DW2 stage -> all DW3XL stage files. build(stage id) gives {part: bytes}."""
import sys,struct,collections,numpy as np
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import dw2stage as d, dw2conv as c
from catf import get
from elf import w
EOP=0x8000; MAXQW=150; SEA=42      # (water: the most in DW3XL's own files is 42 addresses, 3 strips of at most 13 points)

def short(s,most=12):
    """A strip in pieces of at most 12 points: strips share two points and begin at an even one, so each triangle keeps its side."""
    n=len(s['pos']); step,least=(most,0) if s['prim']&7==3 else (most-2,2)
    return [dict(s,**{k:s[k][i:i+most] for k in ('pos','col','uv')}) for i in range(0,max(n-least,1),step)]

def packets(strips,base,sea=False):
    """strips of one material -> packets. base 5 = scenery in the world, 0 = object model. sea: the colours have a strength of their own and come as four numbers."""
    out=b''; n=0; cur=[]; size=2; addr=base+1
    def flush():
        nonlocal out,n,cur,size,addr
        if not cur: return
        b=b''; a=base+1
        for i,s in enumerate(cur):
            k=len(s['pos']); last=i==len(cur)-1; col=np.minimum(s['col'],255)
            prim=(s['prim']&~0x40) if base and not sea else (s['prim']|0x40)
            tag=struct.pack('<4I',k|(EOP if last and not sea else 0),0x30000000|(prim<<15)|0x4000,0x412,2 if prim&7==3 else 0)   # (2: separate triangles; the clipping program asks)
            if i==0: b+=struct.pack('<I',0x6c028000|base)+bytes(16)+tag
            else: b+=struct.pack('<I',0x6c018000|a)+tag
            a+=1
            if sea: b+=struct.pack('<I',0x68008000|k<<16|a)+s['pos'].astype('<f4').tobytes()+struct.pack('<I',0x6c008000|k<<16|a+k)+np.c_[col[:,:3],np.full(k,128)].astype('<f4').tobytes()
            else: b+=struct.pack('<I',0x68008000|(2*k)<<16|a)+s['pos'].astype('<f4').tobytes()+col.astype('<f4').tobytes()
            a+=2*k
            b+=struct.pack('<I',0x64008000|k<<16|a)+s['uv'].astype('<f4').tobytes(); a+=k
        L=(len(b)+4+15)//16*16
        b=b.ljust(L-4,b'\0')+struct.pack('<I',0x14000450)
        b=b[:4]+struct.pack('<4I',len(cur),2*len(cur)+6*sum(len(q['pos']) for q in cur) if sea else 0,0,L//16)+b[20:]
        out+=b; n+=1; cur=[]; size=2; addr=base+1
    if sea: strips=[t for s in strips for t in short(s)]
    for s in strips:
        k=len(s['pos']); q=1+(16+28*k+8*k+15)//16 if sea else 1+(12+24*k+8*k+15)//16
        if cur and (size+q>MAXQW or addr+1+3*k>(SEA if sea else 201 if base else 210) or len(cur)>=(3 if sea else 15)): flush()
        cur.append(s); size+=q; addr+=1+3*k
    flush()
    return out,n

def chain(strips,mat,base,sea=False):
    by=collections.OrderedDict()
    for s in strips: by.setdefault(mat.get(s['tex'],s['clamp']),[]).append(s)
    parts=[(m,)+packets(v,base,sea) for m,v in by.items()]; b=b''
    for i,(m,p,n) in enumerate(parts): b+=struct.pack('<iIIi',-1 if i==len(parts)-1 else 16+len(p),m,n,-1)+p
    return b

def water(st,mat):
    """DW2's three layers -> pieces (set, triangles) and file 637. Its layers 1 and 2 are one mesh drawn twice, as here: set 0.
    Layer 0 is the solid bed below them: set 1, whose second pass is invisible. A pass: 3 numbers for waves, du, dv, u, v, strength."""
    W=d.ob3(st)
    if not W: return [],b''
    import dw2armies as a
    S=a.water_settings(st); out=[]
    for q in W:
        for l in q:
            if l['layer']<2: out.append((1-l['layer'],l['strips']))
    out.sort(key=lambda x:-x[0])      # the bed first
    P=lambda k,al:struct.pack('<8f',0,0,0,S[k][0],S[k][1],0,0,al)
    two={2 for q in W for l in q if l['layer']==2}
    return out,struct.pack('<2I',2,0)+struct.pack('<I',1)+P(1,S[1][2]/128)+P(2,S[2][2]/128 if two else 0)+struct.pack('<I',0x80000001)+P(0,1)+P(0,0)

def cells(hills,mat,gobs,sea=()):
    """file 635: 32 x 32 blocks of 2500 -> {scenery list, object list, water list}"""
    L1=collections.defaultdict(list); L2=collections.defaultdict(list); L3=collections.defaultdict(list); body=[]
    def blocks(lo,hi):
        a=np.clip(np.floor(np.array([lo[0],lo[2],hi[0]-1,hi[2]-1])/2500),0,31).astype(int)
        return [(x,z) for z in range(a[1],a[3]+1) for x in range(a[0],a[2]+1)]
    for s in hills:
        if not s: continue
        P=np.concatenate([t['pos'] for t in s]); lo,hi=P.min(0),P.max(0)
        for b in blocks(lo,hi): L1[b].append(len(body))
        body.append(struct.pack('<4I',0,0,0,0)+struct.pack('<8f',*lo,1,*hi,1)+chain(s,mat,5))
    for i,(lo,hi) in enumerate(gobs):
        for b in blocks(lo,hi): L2[b].append(i)
    for k,s in sea:
        P=np.concatenate([t['pos'] for t in s]); lo,hi=P.min(0),P.max(0)
        for b in blocks(lo,hi): L3[b].append(len(body))
        body.append(struct.pack('<4I',0,k,0,0)+struct.pack('<8f',*lo,1,*hi,1)+chain(s,mat,0,True))
    head=np.zeros(1024,'<u4'); keys=[(x,z) for z in range(32) for x in range(32) if (x,z) in L1 or (x,z) in L2 or (x,z) in L3]
    p0=(4096+12*len(keys)+15)//16*16; off=[]; o=p0
    for b in body: off.append(o); o+=len(b)
    lists=b''; rec=b''; base=o
    for k,(x,z) in enumerate(keys):
        head[z*32+x]=4096+12*k; r=[0,0,0]
        for j,L in enumerate((L1,L2)):
            if (x,z) in L:
                v=L[(x,z)]; r[j]=base+len(lists)
                lists+=struct.pack('<%dI'%(len(v)+1),len(v),*([off[q] for q in v] if j==0 else v))
        if (x,z) in L3:
            v=L3[(x,z)]; q=base+len(lists); lists+=struct.pack('<%dI'%(len(v)+1),len(v),*[off[i] for i in v])
            r[2]=base+len(lists); lists+=struct.pack('<2I',q,0)
        rec+=struct.pack('<3I',*r)
    return (head.tobytes()+rec).ljust(p0,b'\0')+b''.join(body)+lists

G3=np.dtype([('m','<f4',(4,4)),('p2','<f4',4),('r','<f4',4),('b0','<f4',4),('b1','<f4',4),('w80','<u4',3),('model','<u2'),('u8e','<u2'),
             ('fl','<u4'),('k','u1',4),('f98','<f4'),('k2','u1',4)])
def hidden(g):
    """What DW2 does not show until a script or a blow does (dw2-format.md 4a): events, flying pieces, things that fall.
    A box or pot (kind 2) is always there: b17 is the flag it waits for, 100 or 0 = there from the start (0x29D850, and DW2's
    memory in battle); b16 is what is in it (0x29D354)."""
    return g['type'] in (3,4,6) or (g['type']==1 and g['sub']==5)
def waits(g):
    """the flag a box waits for; 0 = none (only one waits: Chang Ban's, for 3)"""
    return 0 if g['b17']==100 else int(g['b17'])
def bridge(m,r):
    """A drawbridge's points while it is up (80 degrees about x)."""
    return np.concatenate([x['pos'] for p in m for x in p['strips']])@TILT@d.rot(r['rot'])+r['pos']
TILT=d.rot([np.radians(80),0,0])      # before the turn about y: up, whichever way the bridge faces
def objects(st,mat,donor):
    """files 633 (models) and 645 (placements). The donor map gives the pool of item objects (kind 4) the game expects."""
    M=d.ob2(st); g=[]
    for r in d.gob(st):
        if r['sid']!=-1 or r['pid']!=-1 or r['flags']&1 or hidden(r): continue
        if not any(p['strips'] for p in M[r['model']]): continue
        o=np.zeros(1,G3)[0]; o['m'][:3,:3]=d.rot(r['rot']); o['m'][3]=[*r['pos'],1]; o['p2']=o['m'][3]; o['r']=[*r['rot'],1]
        V=np.concatenate([x['pos'] for p in M[r['model']] for x in p['strips']])@d.rot(r['rot'])+r['pos']
        o['b0']=[*np.minimum(V.min(0),r['bmin']),1]; o['b1']=[*np.maximum(V.max(0),r['bmax']),1]      # the whole mesh: the game cuts off what is behind the camera only if the box reaches there
        o['model']=r['model']; o['f98']=128; o['u8e']=r['cob']
        if r['type']==1 and r['sub'] in (0,1): o['k']=[1,r['sub'],r['b17'],0]      # a gate's leaf: the same two kinds here
        if r['type']==2: o['k']=[2,r['sub'],waits(r),0]      # a box (0) or a pot (1) that breaks: the same kinds here
        if r['type']==1 and r['sub']==4: V=bridge(M[r['model']],r); o['k'][2]=r['b17']; o['b0'][1]=min(o['b0'][1],V.min(0)[1]); o['b1'][1]=max(o['b1'][1],V.max(0)[1])
        g.append(o)
    models=[chain([s for p in m for s in p['strips']],mat,0) for m in M]; flags=[0]*len(models); nd=len(g)
    gb=get(w(0x250be0+4*donor)); dg=np.frombuffer(gb,G3,struct.unpack_from('<I',gb,12)[0],16); dm=get(w(0x24aec0+4*donor)); new={}
    for o in dg:
        if o['k'][0]!=4 or o['k'][1] not in (0,1,6): continue
        m=int(o['model'])
        if m not in new:
            p,fl=struct.unpack_from('<2I',dm,16*m); b=b''
            while True:
                nx,mt,n,s2=struct.unpack_from('<iIIi',dm,p); q=p+16
                for _ in range(n): q+=16*struct.unpack_from('<I',dm,q+16)[0]
                b+=struct.pack('<iIIi',nx,mat.donor(donor,mt),n,s2)+dm[p+16:q]
                if nx==-1: break
                assert p+nx==q; p=q
            new[m]=len(models); models.append(b); flags.append(fl)
        o=o.copy(); o['model']=new[m]; o['u8e']=0; g.append(o)
    head=16*len(models); f=b''; tab=b''
    for b,fl in zip(models,flags): tab+=struct.pack('<4I',head+len(f),fl,0xcccccccc,0xcccccccc); f+=b
    a=np.array(g,G3)
    return tab+f,b'gb2\0'+struct.pack('<3I',1,len(a)*0xa0+0x100,len(a))+a.tobytes(),[(o['b0'][:3],o['b1'][:3]) for o in a[:nd]]

def solid(f):
    """DW2's 0x10 = a deck or bridge people walk on: 0x1000 here (ground at any height). 0x400 = no ground for squads."""
    return (f&1)|(0x1000 if f&0x10 else 0x400)

def cob(st):
    L,_=d.cob(st); b=b''; heap=0
    G=[g for g in d.gob(st) if g['sid']==-1 and g['pid']==-1 and not g['flags']&1 and g['cob']!=0xffff]
    gone={int(g['cob']) for g in G if hidden(g)}-{int(g['cob']) for g in G if not hidden(g)}
    L=[q for q in L if q['ident'] not in gone and q['moving']!=6]      # (6: not solid at the start)
    import dw2armies as a
    # A box or pot: {2, box or pot, flag it waits for, what is in it + 1, -}. The things have the same numbers in both games up to 22;
    # DW2's 25 = nothing. The byte before the flag names the kind, as at DW3XL's own.
    box={int(g['cob']):(2,int(g['sub']),waits(g),0 if g['b16']>=25 else int(g['b16'])+1,0) for g in G if g['type']==2}
    how={}      # {what, which leaf, flag, -, 3 = there from its flag on / 4 = until its flag}
    for m in a.movers(st):
        c=d.cob(st)[0][m['cob']]['ident']; t=m['type']
        if t=='door_cw' or t=='door_ccw': how[c]=(1,int(t=='door_ccw'),m['flag'],0,0)
        if t=='bridge': how[c]=(0,0,m['flag']+10,0,3)
        if t=='vanish': how[c]=(0,0,m['flag'],0,4)
    for q in L:
        polys=[p for p in q['polys'] if len(p)>=3]
        b+=struct.pack('<3H6B6f',len(polys),q['ident'],0x211 if q['ident'] in box else solid(q['flags']),q['kind'],*how.get(q['ident'],box.get(q['ident'],(0,0,0,0,0))),*q['pos'],*q['rot'])
        for p in polys: b+=struct.pack('<I',len(p))+p.astype('<f4').tobytes(); heap+=64+48*len(p)
        heap+=0x60+64
    return b'cb2\0'+struct.pack('<3I',0,heap*2,len(L))+b

def grid_file(points,reg,recs,magic):
    """counts per 1000-unit cell + points + 32-byte rows; reg = the cells each row is put in"""
    g=np.zeros((80,80),int)
    for r in reg:
        for x,z in r: g[z,x]+=1
    assert g.max()<128
    n=sum(1 for z in range(16) for x in range(16) if g[z*5:z*5+5,x*5:x*5+5].any())
    P=np.ones((len(points),4),'<f4'); P[:,:3]=points
    return magic+struct.pack('<4I',n,int((g[g>0]+1).sum()),len(P),len(recs))+g.astype('u1').tobytes()+P.tobytes()+b''.join(recs)

def fob(st):
    pts={};reg=[];rec=[]
    hole=(d.stg(st)[0]['flags'][:160,:160]&7)==0      # only where the floor grid has no ground is the fob asked
    for o in d.fob(st)[0]:
        for _,polys in o['blocks']:
            for ix,pl in polys:
                v=o['verts'][list(ix)]; ce=v.mean(0); x,z=int(ce[0]//1000),int(ce[2]//1000)
                if not(0<=x<80 and 0<=z<80): continue
                cs=[(x,z)]; mask=0x10; lo,hi=v.min(0),v.max(0)
                q=np.clip([lo[0]//500,np.ceil(hi[0]/500),lo[2]//500,np.ceil(hi[2]/500)],0,160).astype(int)
                if not hole[q[2]:max(q[3],q[2]+1),q[0]:max(q[1],q[0]+1)].any(): continue
                for dz in (-1,0,1):
                    for dx in (-1,0,1):
                        if not(dx or dz) or not(0<=x%5+dx<5 and 0<=z%5+dz<5): continue
                        if lo[0]<(x+dx+1)*1000 and hi[0]>(x+dx)*1000 and lo[2]<(z+dz+1)*1000 and hi[2]>(z+dz)*1000:
                            mask|=1<<((dz+1)*3+dx+1); cs.append((x+dx,z+dz))
                n=len(ix); i=[pts.setdefault(tuple(t),len(pts)) for t in v.tolist()]; i+=[i[0]]*(4-n); assert len(pts)<65536
                rec.append(struct.pack('<4fI6H',*pl,1,n,*i,mask)); reg.append(cs)
    return grid_file(np.array(list(pts)),reg,rec,struct.pack('<4s3I',b'fob\0',0,0,0))

def walls(lines,kind,types=None):
    """Rows: plane, two points, type | which end << 16 (1 first, 2 last, 3 both), flags (1 = a closed loop). In the player's list
    (0x250630) DW2's types mean the same (0x24F598): 0 stops everybody, 2 only riders (it lies across the foot of every staircase),
    1 only some. The soldiers' list (0x250750) has DW2's own types, one for
    each point: 1 and 2 stop every squad (one can shoot over 2), 4 those of side 0, 5 those of side 1.
    The game looks for a row only in the square of 1000 its middle is in: rows are cut where they cross into another."""
    pts=[];reg=[];rec=[]
    for n,L in enumerate(lines):
        if len(L)<2: continue
        L=np.asarray(L,'f8'); P=[L[0]]; T=[]; loop=len(L)>2 and np.hypot(*(L[0]-L[-1])[[0,2]])<1; first=len(rec)
        for j,q in enumerate(L[1:]):
            a=P[-1]; at={1.0}
            for k in (0,2):
                lo,hi=sorted((a[k],q[k]))
                if hi-lo>1e-3: at|={(g*1000-a[k])/(q[k]-a[k]) for g in range(int(lo//1000)+1,int(np.ceil(hi/1000)))}
            for t in sorted(at):
                e=a+(q-a)*t
                if t<1 and (np.hypot(*(e-P[-1])[[0,2]])<1 or np.hypot(*(e-q)[[0,2]])<1): continue
                P.append(e); T.append(kind if types is None else types[n][j])
        b=len(pts); pts+=P
        for i in range(len(P)-1):
            a,q=P[i],P[i+1]; dx,dz=q[0]-a[0],q[2]-a[2]; l=np.hypot(dx,dz)
            if l<1: continue
            nx,nz=-dz/l,dx/l; m=(a+q)/2; x,z=[int(np.clip(m[k]//1000,0,79)) for k in (0,2)]
            rec.append(struct.pack('<4f3I2H',nx,0,nz,-(nx*a[0]+nz*a[2]),b+i,b+i+1,T[i],int(loop),0)); reg.append([(x,z)])
        if len(rec)>first:
            for at,bit in ((first,1),(len(rec)-1,2)):
                q=bytearray(rec[at]); q[26]|=bit; rec[at]=bytes(q)
    return grid_file(np.array(pts),reg,rec,b'')

class Mats(c.Materials):
    def donor(s,m,i): return s.m.setdefault(('d',m,i),len(s.m))

def build(st,donor=0):
    code,name=d.STAGES[st][0][3:],d.STAGES[st][1]; r={}
    tex,mips,_=c.textures(c.load(code,name,'tis')); m=Mats(mips)
    r['terrain']=c.terrain(c.load(code,name,'stg'),m)
    n=len(d.fob(st)[0]); r['model'],r['gob'],bb=objects(st,m,donor); sea,r['water']=water(st,m); r['cells']=cells(d.obj(st,n),m,bb,sea)
    r['cob']=cob(st); r['fob']=fob(st)
    of=lambda x:[h[3] for h in x['heads'] for _ in range(h[2])]      # the type of each point's stretch
    a=d.lb(st)[0]; r['wallA']=walls([x['pts'] for x in a],0,[of(x) for x in a]); u=d.ulb(st)[0]; r['wallB']=walls([x['pts'] for x in u],1,[[next(h[3] for i,h in reversed(x['cells']) if i<=j) for j in range(len(x['pts']))] for x in u])
    r['tiles']=d.read(st,'bb')[:6400]; r['ways']=d.read(st,'sb')[:1089]
    # the donor's textures, then the material rows
    dt=get(w(0x24ac80+4*donor)); dmf=get(w(0x24ae60+4*donor)); n,=struct.unpack_from('<I',tex,0)
    rows=[struct.unpack_from('<2I4H',tex,4+16*i) for i in range(n)]; old=rows[0][1]; body=tex[old:]
    num=max(x[2] for x in rows)+1; tmap={}; extra=[]; dn,=struct.unpack_from('<I',dt,0)
    for key in m.m:
        if key[0]!='d': continue
        t,=struct.unpack_from('<I',dmf,80*key[2]+0x40)
        if t in tmap: continue
        tmap[t]=num; num+=1
        for i in range(dn):
            L,o,q,g,k,x=struct.unpack_from('<2I4H',dt,4+16*i)
            if q==t: extra.append((dt[o:o+L],tmap[t],k,x))
    base=(4+16*(n+len(extra))+15)//16*16; out=b''
    for L,o,q,g,k,y in rows: out+=struct.pack('<2I4H',L,o-old+base,q,g,k,y)
    for b,q,k,y in extra: out+=struct.pack('<2I4H',len(b),base+len(body),q,q,k,y); body+=b
    r['tex']=(struct.pack('<I',n+len(extra))+out).ljust(base,b'\0')+body
    mats=b''; ks=list(m.m)
    for i,key in enumerate(ks):
        if key[0]=='d':
            b=bytearray(dmf[80*key[2]:80*key[2]+80]); struct.pack_into('<I',b,0x40,tmap[struct.unpack_from('<I',b,0x40)[0]]); struct.pack_into('<I',b,0x1c,0)
        else: b=bytearray(struct.pack('<10Q',0x1000000000008004,0xe,0,0x35,0xf6600000168 if key[0] in mips else 0x60,0x15,key[1],9,key[0],7))
        if i==len(ks)-1: struct.pack_into('<I',b,0x1c,0xffff)
        mats+=bytes(b)
    r['mat']=mats; r['stats']=dict(materials=len(ks),textures=num)
    return r

if __name__=='__main__':
    for s in ([int(x) for x in sys.argv[1:]] or range(8)):
        r=build(s); print(d.STAGES[s][1],{k:(len(v) if isinstance(v,bytes) else v) for k,v in r.items()})
