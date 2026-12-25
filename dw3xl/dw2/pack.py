"""python pack.py OUT  -> dw2stages.bin with all eight DW2 stages (format: dw3_dw2.cpp)"""
import sys,struct
from concurrent.futures import ProcessPoolExecutor
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from part2 import build
from army import army
from maps import corner,relief
import bodies, blue, faces, arms, dw2stage as d
PARTS=['tex','terrain','cells','mat','model','cob','gob','fob','wallA','wallB','tiles','ways','ub0','ub1','corner','map_mat','map_tex','map_mesh','map_heights','corner_0','water','gates','who0','who1']
def gates(s):
    """8 bytes a gate: the captain's side and record, flag, row and column in the ways, 1 = a drawbridge, 0, 0.
    The first byte of DW2's rows is the captain's side: he stands at his gate on that side only (Wu Zhang, Guan Du's third)."""
    import dw2armies as a
    kind={m['flag']:m['type'] for m in a.movers(s) if m['type'] in ('door_cw','bridge')}
    G=[(g['open_for_side'],g['captain'],g['flag'],*g['wall'],int(kind[g['flag']]=='bridge')) for g in a.gates(s)]
    if s==2: G+=[(o,c,f,10,29,b) for o,c,f,x,z,b in G if f==1]      # this flag opens two gates
    return b''.join(struct.pack('<8B',*q,0,0) for q in G)
def one(s):
    r=build(s); r['ub0'],r['ub1']=army(s); r['gates']=gates(s); r['who0'],r['who1']=[b''.join(d.read(s,f'ub{k}')[32*i+10:32*i+12] for i in range(255)) for k in (0,1)]; r['corner']=corner(s); r['corner_0']=corner(s,0); r['map_mat'],r['map_tex'],r['map_mesh'],r['map_heights']=relief(s); return [r[k] for k in PARTS]
if __name__=='__main__':
    with ProcessPoolExecutor(8) as p: S=list(p.map(one,range(8))); B=list(p.map(bodies.body,range(39),chunksize=5)); F=list(p.map(faces.portraits,range(39),chunksize=3)); Q=list(p.map(arms.one,range(32)))
    S=S+[[x for b in B for x in b]+[bodies.units()]+blue.parts()+[faces.pack(F)]+arms.weapons()+[x for q in Q for x in q]]      # after the stages: each body's model and texture, the units, Blue, the portraits, DW2's weapons, moves of officers and troops
    head=(8+8*len(PARTS)*8+8*len(S[-1])+2047)//2048*2048; tab=b''; body=bytearray()
    for parts in S:
        for b in parts: tab+=struct.pack('<2I',head+len(body),len(b)); body+=b; body+=b'\0'*(-len(body)%2048)
    open(sys.argv[1],'wb').write((b'DW2S'+struct.pack('<I',8)+tab).ljust(head,b'\0')+body); print(sys.argv[1],head+len(body))
