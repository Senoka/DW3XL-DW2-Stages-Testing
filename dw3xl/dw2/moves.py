"""DW3XL's movement files, which are DW2's kinds of files: .MOT motions, .MOV the list by number, .ATK the attacks."""
import sys,struct,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from catf import get
from elf import w,rd
import dw2chara as c, bodies
FILE=lambda n:get(n)[:w(0x290cf0+16*n+8)]
def mot(b):
    n,=struct.unpack_from('<I',b,0); sz=struct.unpack_from('<%dI'%n,b,4); o=(4+4*n+15)//16*16; out=[]
    for s in sz: out.append(b[o:o+s]); o+=s&~3
    return out
def info(m): return struct.unpack_from('<2I',m,4) if len(m)>16 and struct.unpack_from('<I',m,4)[0] else (0,0)      # channels, frames
def rows(b,k=16): return [b[i:i+k] for i in range(0,len(b)//k*k,k)]
# DW3XL's number, DW2's: the moves both games have (test/movecmp.py says how far apart they are). DW3XL's own are the 5th and
# 6th blow (9A, 9B), charges 5 and 6 (A2-A4, D1), the opening moves (9C, 9D) and the Musou with somebody else (AD-BD).
PAIRS=[(n,n) for n in list(range(0,0x17))+[0x31]]+[(0x70+i,0x70+i) for i in range(4)]+[(0x78,0x7b),(0x79,0x7c),(0x34,0x34),(0x6d,0x6c),(0x6e,0x6d),(0x6f,0x6e)]+[(0x86,0x78),(0x87,0x79)]
PAIRS+=[(0x40,0x43),(0x41,0x44),(0x42,0x45),(0x4e,0x51),(0x50,0x53),(0x51,0x54),(0x52,0x55),(0x53,0x56),(0x54,0x57),(0x55,0x58),(0x56,0x59),(0x57,0x5a),(0x58,0x5b),(0x59,0x60)]
PAIRS+=[(0x96,0x80),(0x97,0x81),(0x98,0x82),(0x99,0x83),(0x9e,0x84),(0x9f,0x85),(0xa0,0x86),(0xa1,0x87),(0xa5,0x89),(0xa6,0x8a),(0xa7,0x8b),(0xa8,0x8c),(0xa9,0x8d),(0xaa,0x9c),(0xab,0x9e),(0xac,0x8e)]
PAIRS+=[(0xbe,0x8f),(0xbf,0x90),(0xc0,0x91),(0xc5,0x94),(0xc6,0x95),(0xc7,0x96),(0xcc,0x99),(0xcd,0x9a),(0xce,0x9b),(0xcf,0xa0),(0xd0,0xa1)]
CHANGED={0x99,0x9F,0xA0,0xA1,0xA6,0xA7,0xA8,0xA9,0xAA,0xAB,0xAC}      # what really is another move
def dw2_set(name,body):
    """The movement files of an officer of DW3XL (list, attacks, extra motions) with DW2's moves in the place of his -> three files"""
    F=bodies.files(body); V=bytearray(FILE(F[6])); A=bytearray(FILE(F[7])); own=mot(FILE(F[8])); M=mot((c.CH/(name+'.MOT')).read_bytes()); D={r[0]:r for r in c.mov(name+'.MOV')}; K=rows((c.CH/(name+'.ATK')).read_bytes(),32); number={y:x for x,y in PAIRS}; at={}; done=[]
    for x,y in PAIRS:
        r=D[y]; j=r[2]-23 if r[2]>127 else r[2]
        if r[1]&0x100000 or j>=len(M) or not info(M[j])[0]: continue
        if j not in at: at[j]=len(own); own.append(M[j])
        fl,_,nx,fr=struct.unpack_from('<4I',V,16*x)
        if x in CHANGED:      # what follows it, and from which frame on the next blow or another move may begin
            nx=(r[3]&~0xFF)|number.get(r[3]&0xFF,nx&0xFF) if r[3]&0xFF else nx&~0xFF|0; fr=0xFFFF if r[4]==0xFF else r[4]
        elif 0x96<=x: fr=0xFFFF if r[4]==0xFF else r[4]
        struct.pack_into('<4I',V,16*x,(fl&~0x10000000)|0x200,at[j],nx,fr); done.append(x)
        if x>=0x96:      # the frames in which it hits, and those of its sounds and its trail
            k=K[y-0x80]; o=32*(x-0x96); A[o+12:o+14]=k[10:12]; A[o+24:o+27]=bytes((k[22],k[23],k[24] if k[24] or k[22]==0xFF else A[o+26]))
    sz=struct.pack('<%dI'%(len(own)+1),len(own),*[len(q) for q in own]); b=sz.ljust((len(sz)+15)//16*16,b'\0')+b''.join(q[:len(q)&~3] for q in own)
    return bytes(V),bytes(A),b,done
if __name__=='__main__':
    F=bodies.files(25); common=mot(FILE(w(0x24b0f0))) if 0 else None
    V=rows(FILE(F[6])); G=rows(FILE(454)); own=mot(FILE(F[8])); ex=mot(FILE(F[9])); gen=mot(FILE(453)); print(len(V),len(G),len(own),len(ex),len(gen),'attacks',len(FILE(F[7]))/32,len(FILE(455))/32)
    M=c.mot('SWORD2.MOT')[0]; D={r[0]:r for r in c.mov('SWORD2.MOV')}; A=(c.CH/'SWORD2.ATK').read_bytes(); print('dw2',len(M),max(D),len(A)/32); CM=c.mot('CMNMOT.MOT')[0]
    def d2(n):
        if n not in D: return ''
        r=D[n]; j=r[2]-23 if r[2]>127 else r[2]; s=CM if r[1]&0x100000 else M; m=s[j] if j<len(s) else None
        return '%08x %3d %08x %08x %s'%(r[1],r[2],r[3],r[4],(len(m['channels']),m['length']) if m else None)
    for n in range(max(len(V),200)):
        if n>=len(V) or not any(V[n]) and n not in D: continue
        fl,i,x,y=struct.unpack('<4I',V[n]); s=None if fl&0x100000 else own if fl&0x200 else ex if fl&0x10000000 else gen; q=info(s[i]) if s and i<len(s) else 'common' if s is None else None
        print('%02x | %08x %3d %08x %08x %s | %s'%(n,fl,i,x,y,q,d2(n)))
