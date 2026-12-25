import sys,struct; sys.path.insert(0,'.')
from elf import *; import dw3files as d
def table(orig):
    k=2 if orig else 0
    base,tab=(756080,w(0x24b160)) if orig else (86485,w(0x24b168))
    f,_=d.root(d.OR if orig else d.XL); return f,base,tab
def get(n,orig=0,cache={}):
    if orig not in cache: cache[orig]=table(orig)
    f,b,t=cache[orig]; s,c=w(t+16*n,2); f.seek((b+s)*2048); return f.read(c*2048)
if __name__=='__main__':
    for o in (0,1):
        f,b,t=table(o); print('orig' if o else 'xl',b,hex(t))
        out=open('cat_%s.txt'%('orig' if o else 'xl'),'w')
        for n in range(0xc2d):
            try: e=w(t+16*n,4)
            except Exception: break
            f.seek((b+e[0])*2048); h=f.read(48)
            out.write('%d %s %s\n'%(n,e,h.hex(' ',4)))
        print(n)
