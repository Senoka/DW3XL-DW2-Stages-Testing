"""How DW2's people fight: its weapons (models and their picture), the officers' moves, and those of the troops that differ.

The two games share most of it: of the 77 moves of a set (moves.PAIRS) 60 to 70 are the same motion (test/setcmp.py, test/officercmp.py).
So a set here is DW3XL's own, with DW2's motion wherever that is another one, and DW2's timing everywhere.
parts() -> weapon models 0-23, their picture, their rows (64 bytes each: boxes, hand), 28 officers x {list, attacks, own motions}, 4 styles x {motions, list, attacks}."""
import sys,os,struct,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from elf import rd,w
import moves as m, dw2chara as c, dw2armies as a, bodies
WEAPONS='rindou seiryuu dabou kiringa gozu shiyuu kotei r_hien ourou r_sui usen iten gageki kenkonken bow bowgun sword1 sword2 sword3 sword4 spear1 spear2 halberd1 halberd2'.split()      # by DW2's motion set (table 0x372450; its sizes fit only this order: check())
STYLES=(17,18,21,23)      # SWORD2, SWORD3, SPEAR2, HAL2: the troops' sets with other motions than DW3XL's of the same number
ROWS=0x283270; BOWS=0x2852F0
def row_of(k):
    """DW3XL's weapon row that does the same work: the officer's own (48 + his number), the bow, the crossbow, the troops' by style"""
    if k<14: return ROWS+0x40*(48+k)
    return {14:BOWS,15:BOWS+0x40}.get(k) or ROWS+0x40*{16:0,17:1,18:3,19:2,20:6,21:7,22:8,23:9}[k]

# ---------------------------------------------------------------- weapons
MOST=33      # points a piece has at most in DW3XL's own weapons (DW2: 39; what follows a larger one is lost)
def model(k):
    """The same form in both games, but for the palette (32-bit colours here), the mark of a point no triangle ends at (as in bodies.py) and
    the size of the pieces."""
    b=(c.CH/(WEAPONS[k]+'.ps2')).read_bytes(); mo,=struct.unpack_from('<I',b,8); o=mo+16; out=b[:mo+16]
    for _ in range(struct.unpack_from('<I',b,mo)[0]):
        kind,qw,step,_=struct.unpack_from('<4I',b,o); p,e=o+16,o+16+qw*16; C=b''
        while p<e:
            code,=struct.unpack_from('<I',b,p); p+=4
            if code>>24&0x7F!=0x6C: assert code in (0,0x1400000A),hex(code); continue
            q=b[p:p+(code>>16&255)*16]; p+=len(q); n,hi=struct.unpack_from('<2I',q,0x30); n&=0x7FFF; lst=hi>>15&7==3; assert struct.unpack_from('<I',q,0x28)[0]==0x17 and (lst or n<=MOST) and len(q)==16*(4+3*n)
            for at in range(0,n,MOST):
                m_=min(MOST,n-at); r=bytearray(q[:0x40]+q[0x40+16*at:0x40+16*(at+m_)]+q[0x40+16*(n+2*at):0x40+16*(n+2*(at+m_))]); struct.pack_into('<I',r,0x24,0x20000000); struct.pack_into('<I',r,0x30,m_|0x8000)
                for v in range(m_): z=16*(4+m_+2*v)+12; struct.pack_into('<I',r,z,0x8000 if struct.unpack_from('<I',r,z)[0] else 0)      # 2048.0 in DW2
                C+=struct.pack('<I',0x6C008000|(len(r)//16)<<16)+r+struct.pack('<I',0x1400000A)
        C=C.ljust((len(C)+15)//16*16,b'\0'); out+=struct.pack('<4I',kind,len(C)//16,len(C)//16+1,0)+C; o+=step*16
    return out
def check():
    """DW2's table of weapon files: {sector, sectors, 0, 0} for each motion set"""
    t=[struct.unpack('<4I',a.elf(0x372450+16*k,16)) for k in range(24)]; own=[(c.CH/(n+'.ps2')).stat().st_size for n in WEAPONS]
    return [(n,x[0],x[1],z/2048) for n,x,z in zip(WEAPONS,t,own) if x[1]!=z//2048]
def points(b):
    mo,=struct.unpack_from('<I',b,8); out=[]; o=mo+16
    for _ in range(struct.unpack_from('<I',b,mo)[0]):
        _,qw,step,_=struct.unpack_from('<4I',b,o); p,e=o+16,o+16+qw*16
        while p<e:
            code,=struct.unpack_from('<I',b,p); p+=4
            if code>>24&0x7F==0x6C: q=b[p:p+(code>>16&255)*16]; p+=len(q); out.append(c._batch(q,0)['pos'][:,0,:3])
        o+=step*16
    return np.concatenate(out)
def picture():
    """WEAPON.TIM as the game's TIM2 of one 256 x 256 picture; the palette in the GS's swapped rows"""
    b=(c.CH/'WEAPON.TIM').read_bytes(); ln,_,_,x,h=struct.unpack_from('<I4H',b,8); pal=np.frombuffer(b,'<u2',256,20); p=8+ln; _,_,_,x,h=struct.unpack_from('<I4H',b,p); px=b[p+12:p+12+x*2*h]; assert x*2==256 and h==256
    col=np.zeros((256,4),'u1'); col[:,:3]=np.stack([(pal>>s&31)<<3|(pal>>s&31)>>2 for s in (0,5,10)],-1); col[:,3]=0x80; n=np.arange(256); col=col[(n&~0x18)|((n&8)<<1)|((n&16)>>1)]
    d=m.FILE(0x21D); hs,=struct.unpack_from('<H',d,0x1C); head=bytearray(d[:0x10+hs]); struct.pack_into('<3I',head,0x10,hs+0x10000+0x400,0x400,0x10000); struct.pack_into('<2H',head,0x24,256,256)
    return bytes(head)+px+col.tobytes()
def rows():
    """DW3XL's row of the weapon that does the same work, its two boxes (the striking part, the shaft) stretched to DW2's weapon"""
    out=b''
    for k in range(24):
        r=rd(row_of(k),0x40); f=list(struct.unpack('<12f',r[:48])); n,=struct.unpack_from('<h',r,0x38); P=points(m.FILE(w(0x283070+4*(n if n<0x57 else n-9)))); Q=points(model(k)); lo,hi,Lo,Hi=P.min(0),P.max(0),Q.min(0),Q.max(0)
        for q in (0,6):
            x0,x1=[Lo[0]+(v-lo[0])*(Hi[0]-Lo[0])/(hi[0]-lo[0]) for v in (f[q],f[q]+f[q+3])]; f[q],f[q+3]=float(x0),float(x1-x0)
        out+=struct.pack('<12f',*f)+b'\0'*8+r[56:]      # (the 8 bytes: 0x10000 = five blows, 0x20000 = six. DW2 has four)
    return out

# ---------------------------------------------------------------- moves
SHOT={0x40,0x41,0x42}      # the bow is drawn in another way here: these stay
SAME_FIELDS=((9,7),(10,8),(12,10),(13,11),(14,13),(16,16),(17,17),(23,21),(24,22),(25,23),(26,24))      # DW3XL's byte of an attack, DW2's (equal in 87 to 100 % of 594 rows)
TIMES=((12,10),(13,11),(14,13),(24,22),(25,23),(26,24))      # those that are times: also for a motion both games have
def apart(p,q):
    out=[]
    for f in np.linspace(0,1,6):
        P=[]
        for z in (p,q): r=np.zeros((34,3)); v=np.zeros((34,3)); c.sample(z,f*(z['length']-1),r,v); P.append([c.euler(x) for x in r])
        out.append([np.degrees(np.arccos(np.clip((np.trace(x@y.T)-1)/2,-1,1))) for x,y in zip(*P)])
    return np.array(out).mean(0)[:20].mean()
def convert(name,V,A,own,gen,flag):
    """V, A: a list and its attacks; own, gen: the motions its rows with and without flag 0x200 mean; flag: what a new row gets (0x200: `own` grows, 0: `gen`)
    -> list, attacks, the motions that grew, the moves that are others now"""
    V,A=bytearray(V),bytearray(A); M=m.mot((c.CH/(name+'.MOT')).read_bytes()); D={r[0]:r for r in c.mov(name+'.MOV')}; K=m.rows((c.CH/(name+'.ATK')).read_bytes(),32); number={y:x for x,y in m.PAIRS}; grow=list(own if flag else gen); at={}; new=[]
    for x,y in m.PAIRS:
        r=D.get(y)
        if x in SHOT or r is None or 16*x+16>len(V): continue
        j=r[2]-23 if r[2]>127 else r[2]
        if r[1]&0x100000 or j>=len(M) or not m.info(M[j])[0]: continue
        fl,i,nx,fr=struct.unpack_from('<4I',V,16*x); s=None if fl&0x10100000 else own if fl&0x200 else gen; q=c._motion(M[j],4)
        other=s is None or i>=len(s) or not m.info(s[i])[0]
        if not other: p=c._motion(s[i],4); other=abs(p['length']-q['length'])>1 or apart(p,q)>1.5
        if other:
            if j not in at: at[j]=len(grow); grow.append(M[j])
            fl,i=(fl&~0x10100200)|flag,at[j]; new.append(x)
            if x>=0x96: nx=(r[3]&~0xFF)|number.get(r[3]&0xFF,nx&0xFF) if r[3]&0xFF else nx&~0xFF
        if x>=0x96: fr=0xFFFF if r[4]==0xFF else r[4]
        if x==0x99: nx&=~0xFF      # DW2 has no fifth blow
        struct.pack_into('<4I',V,16*x,fl,i,nx,fr)
        if x>=0x96 and 32*(x-0x96)+32<=len(A):
            k=K[y-0x80]; o=32*(x-0x96)
            for d,e in SAME_FIELDS if other else TIMES:
                if (d,e)==(26,24) and not k[24] and k[22]!=0xFF: continue
                A[o+d]=k[e]
    return bytes(V),bytes(A),grow,new
def pack_mot(L):
    sz=struct.pack('<%dI'%(len(L)+1),len(L),*[len(q) for q in L]); return sz.ljust((len(sz)+15)//16*16,b'\0')+b''.join(q[:len(q)&~3] for q in L)
def style_files(s): return struct.unpack('<9H',rd(0x28AEC0+18*s,18))[3:6]
BASE={23:18,27:18}      # Sima Yi and Zhang Jiao have a sword in DW2: what DW2 has no move for they take from Yuan Shao, not from their own fans and staves
def officer(b,log=False):
    n=BASE.get(b,b); F=bodies.files(n); style=rd(0x253B80+15*n+4,1)[0]; name=c.MOTIONS[a.unit(b)['bank']]
    V,A,own,new=convert(name,m.FILE(F[6]),m.FILE(F[7]),m.mot(m.FILE(F[8])),m.mot(m.FILE(style_files(style)[0])),0x200)
    if log: return name,len(own),['%02x'%x for x in new]
    return V,A,pack_mot(own)
def style(s,log=False):
    T,L,K=style_files(s); V,A,gen,new=convert(c.MOTIONS[s],m.FILE(L),m.FILE(K),[],m.mot(m.FILE(T)),0)
    if log: return c.MOTIONS[s],len(gen),['%02x'%x for x in new]
    return pack_mot(gen),V,A
def one(j): return officer(j) if j<28 else style(STYLES[j-28])
def weapons(): return [model(k) for k in range(24)]+[picture(),rows()]
if __name__=='__main__':
    print('not as in DW2\'s table:',check())
    if len(sys.argv)>1: sys.exit()
    for b in range(28): print(b,c.BODIES[b],*officer(b,True))
    for s in STYLES: print(s,*style(s,True))
    for k in range(24): r=rows()[64*k:64*k+64]; print(k,WEAPONS[k],[round(x) for x in struct.unpack('<12f',r[:48])],'hand',r[0x3A],len(model(k)))
