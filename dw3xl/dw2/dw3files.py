"""DW3 / DW3XL disc files. list|get  usage: python -I dw3files.py list xl|orig ; get xl|orig N out"""
import struct,sys
import source
XL,OR=source.XL_DISC,source.DW3_DISC
def root(path):
    f=source.image(path,'xl'); f.seek(16*2048); p=f.read(2048); lba,=struct.unpack_from('<I',p,158); n,=struct.unpack_from('<I',p,166)
    f.seek(lba*2048); d=f.read(n); o=0; r={}
    while o<n:
        l=d[o]
        if not l: o=(o//2048+1)*2048; continue
        nl=d[o+32]; r[d[o+33:o+33+nl].decode('latin1')]=(struct.unpack_from('<I',d,o+2)[0],struct.unpack_from('<I',d,o+10)[0]); o+=l
    return f,r
if __name__=='__main__':
    for p in (XL,OR):
        f,r=root(p); print(p)
        for k,v in r.items(): print('  ',repr(k),v)
    e=source.XL_PROGRAM.read_bytes()
    for a in range(0x24B120,0x24B1C0,16): print(hex(a),[hex(x) for x in struct.unpack_from('<4I',e,a-0x100000+0x1000)])
