"""DW2 .ub0/.ub1 -> DW3XL army files (255 records of 32 bytes). army(stage) gives (side 0, side 1)."""
import sys,struct,numpy as np
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import dw2stage as d, elf
DW2=(d.ROOT/'assets/disc/SLUS_200.79').read_bytes()
_ph,=struct.unpack_from('<I',DW2,0x1c); _n,=struct.unpack_from('<H',DW2,0x2c); _S=[struct.unpack_from('<6I',DW2,_ph+32*i) for i in range(_n)]
def rd2(a,k):
    for t,o,v,p,fs,ms in _S:
        if t==1 and v<=a<v+fs: return DW2[o+a-v:o+a-v+k]
    return b'\0'*k
z=lambda b:b.split(b'\0')[0].decode('latin1')
names2=[z(rd2(x,40)) for x in struct.unpack('<256I',rd2(3573408,1024))]
names3=[z(elf.rd(x,40) or b'') for x in elf.w(0x252930,256)]
people3=[names3[elf.rd(0x253b80+15*p,1)[0]] for p in range(250)]
def person(n):
    """the same officer by name; soldiers are the same sets of 21, 122 further on"""
    if n>=128: return n+122
    if n<28: return n
    same=[p for p in range(28,250) if people3[p]==names2[n]]
    if names2[n]=='Zhang Bao': return same[0] if n==32 else same[-1]
    return same[0] if same else 62
def morale(st):
    """scenario_data (0x36EB00, 0x110 a stage) +0x52: what each of the 12 armies a side starts with, side 0 then side 1"""
    v=struct.unpack('<24h',rd2(0x36EB00+0x110*st+0x52,48)); return v[:12],v[12:]
# DW2's attack and defence are on another scale. What is usual for a rank there becomes what is usual for it in DW3XL's own battles
# (all 144 armies), and who is stronger or weaker than usual in DW2 is by as much here.
USUAL2={2:(92,92),3:(91,92),4:(97,88),5:(82,82),6:(75,76),7:(70,70)}
USUAL3={2:(62,54),3:(58,50),4:(60,52),5:(54,45),6:(40,36),7:(34,30)}
def power(rank,attack,defence):
    if rank not in USUAL2: return 10800
    a,b=(max(1,min(255,round(v*n/o))) for v,n,o in zip((attack,defence),USUAL3[rank],USUAL2[rank])); return a|b<<8
NOBODY=404      # DW3XL's mark for a record nobody has: with 0, Zhao Yun was found in the first empty one and began at 0, 0
def army(st):
    out=[]
    for f,spirit in zip(('ub0','ub1'),morale(st)):
        n=0
        a=np.frombuffer(d.read(st,f),'u1')[:8160].reshape(255,32); o=b''
        for i,r in enumerate(a):
            x,zz,turn,go,home,hp=struct.unpack_from('<2H2B2H',r.tobytes(),0); kind=int(r[16])+1 if (hp and r[16]) else 0
            who=person(int(r[10])) if r[10]!=255 and r[14] else NOBODY; men=person(int(r[11])) if r[11]!=255 else NOBODY
            strong=power(kind,int(r[12]),int(r[13])) if r[14] else 7714
            start=0
            if r[14] and r[15]==i: start=spirit[min(n,11)]; n+=1      # an army's leader: the armies count in this order
            o+=struct.pack('<2H2B5H8B3H H',x,zz,turn,go,home,hp,who,men,strong,r[14],r[15],kind,r[17],r[18],r[19],r[21],r[22],int(r[23]),*struct.unpack_from('<2H',r.tobytes(),24),start)
        assert len(o)==255*32,len(o); out.append(o)
    return out
if __name__=='__main__':
    miss=sorted({names2[n] for n in range(28,125) if names2[n] and not any(p==names2[n] for p in people3)}); print('without a DW3XL namesake:',miss)
    for s in range(8):
        for i,b in enumerate(army(s)):
            r=[struct.unpack_from('<2H2B5H8B4H',b,32*k) for k in range(255)]; q=[x for x in r if x[5] and x[9]]
            print(d.STAGES[s][4],i,'squads on the field',len(q),'people',sum(x[9] for x in q),'first',q[0])
