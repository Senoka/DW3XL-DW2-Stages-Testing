import struct,source
E=source.XL_PROGRAM.read_bytes()
ph,=struct.unpack_from('<I',E,0x1c); n,=struct.unpack_from('<H',E,0x2c)
segs=[]
for i in range(n):
    t,o,v,p,fs,ms=struct.unpack_from('<6I',E,ph+32*i)
    if t==1: segs.append((v,o,fs,ms))
def rd(a,s):
    for v,o,fs,ms in segs:
        if v<=a<v+fs: return E[o+a-v:o+a-v+s]
def w(a,n=1):
    r=struct.unpack('<%dI'%n,rd(a,4*n)); return r[0] if n==1 else r
