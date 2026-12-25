"""python make.py <Dynasty Warriors 2 disc image (.iso or .bin)>: makes games/dw3xl/dw2stages.bin, the eight battlefields, people and Blue, from
your own disc of Dynasty Warriors 2 (USA, SLUS-20079). Needs numpy and Pillow. Run Install.cmd first: it takes what is needed off your DW3XL disc.
What is taken off the DW2 disc stays in games/dw3xl/dw2disc on this PC."""
import hashlib, os, struct, subprocess, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source

PROGRAM = 'SLUS_200.79'
SHA256 = 'bf00877b182803d77ad27f524f27746e5e1187d577973dfb4af5c2b43cbf5abd'


class Disc:
    """The files of a disc image: 2048 bytes a sector (.iso) or a raw track (.bin)."""
    def __init__(self, path):
        self.f = source.image(path, 'dw2')
        for self.stride, self.skip in ((2048, 0), (2352, 24), (2352, 16)):
            self.f.seek(16 * self.stride + self.skip)
            if self.f.read(6) == b'\x01CD001': break
        else: sys.exit('This is not a disc image this program can read (it must be an .iso or a .bin):\n  ' + str(path))
        self.files = {}
        self.folder(*struct.unpack_from('<I4xI', self.read(16, 2048), 158), '')

    def read(self, sector, size, start=0):
        """size bytes from `start` on, counted from the beginning of a sector"""
        sector += start // 2048; start %= 2048; out = bytearray()
        while len(out) < start + size:
            many = (start + size - len(out) + 2047) // 2048 if self.stride == 2048 else 1
            self.f.seek(sector * self.stride + self.skip); b = self.f.read(2048 * many); sector += many
            if not b: sys.exit('The disc image ends too early.')
            out += b
        return bytes(out[start:start + size])

    def folder(self, sector, size, at):
        d = self.read(sector, size); o = 0
        while o < size:
            n = d[o]
            if not n: o = (o // 2048 + 1) * 2048; continue
            where, long = struct.unpack_from('<I4xI', d, o + 2); name = d[o + 33:o + 33 + d[o + 32]]
            if name not in (b'\0', b'\1'):
                name = at + name.decode('latin1').split(';')[0]
                if d[o + 25] & 2: self.folder(where, long, name + '/')
                else: self.files[name] = (where, long)
            o += n

    def get(self, name, start=0, size=None):
        if name not in self.files: sys.exit(f'{name} is not on this disc: it is not Dynasty Warriors 2 (USA, SLUS-20079).')
        w, n = self.files[name]
        return self.read(w, n if size is None else size, start)


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)


def take(image):
    """The program, and the files dw2files.txt names (each where it is in the disc's one big archive), into WORK."""
    d = Disc(image); program = d.get(PROGRAM); n = 0
    if hashlib.sha256(program).hexdigest() != SHA256: sys.exit('This is another version of Dynasty Warriors 2: only the USA release (SLUS-20079) works.')
    put(source.WORK / 'assets/disc' / PROGRAM, program)
    for line in (Path(__file__).parent / 'dw2files.txt').read_text(encoding='ascii').split('\n'):
        if line and line[0] != '#':
            name, sector, size = line.split(); put(source.WORK / 'assets/extracted' / name, d.get('LINKDATA.BNS', int(sector) * 2048, int(size))); n += 1
    print(n, 'files taken off the disc')
    return d, program


def body():
    """The battle's body BOSS2 without the five pieces Blue does not have in the opening film."""
    import numpy as np
    from collections import defaultdict
    import dw2chara as c
    src = (c.CH / 'BOSS2.PS2').read_bytes(); out = bytearray(src); m = c.model('BOSS2.PS2'); W = c.pose(m); up = {}; T = []

    def find(a):
        up.setdefault(a, a)
        while up[a] != a: up[a] = up[up[a]]; a = up[a]
        return a
    for bi, b in enumerate(m['batches']):      # triangles that share corners are one piece
        p = c.skin(b, W)[0]
        for ti, t in enumerate(c.tris(b)):
            k = [tuple(np.round(p[i] * 5).astype(int)) for i in t]; up[find(k[0])] = find(k[1]); up[find(k[1])] = find(k[2]); T.append((bi, ti, k[0], p[list(t)].mean(0)))
    G = defaultdict(list); gone = set()
    for bi, ti, k, q in T: G[find(k)].append((bi, ti, q))
    P = [([(b, t) for b, t, _ in g], np.mean([q for *_, q in g], 0)) for g in G.values()]
    for at in ((0, -88, -15), (0, -123, -17), (0, -175, -10), (9, -173, -6), (-9, -173, -6)): gone |= set(min(P, key=lambda x: np.linalg.norm(x[1] - at))[0])
    _, mo = struct.unpack_from('<II', src, 4); o = mo + 16; where = []
    for _ in range(struct.unpack_from('<I', src, mo)[0]):
        _, qw, step, _ = struct.unpack_from('<4I', src, o); p, e = o + 16, o + 16 + qw * 16
        while p < e:
            code = struct.unpack_from('<I', src, p)[0]; p += 4
            if code >> 24 & 0x7F == 0x6C: where.append(p); p += (code >> 16 & 255) * 16
        o += step * 16
    for bi, (o, b) in enumerate(zip(where, m['batches'])):
        n = len(b['uv'])
        for ti, t in enumerate(c.tris(b)):
            if (bi, ti) not in gone: continue
            if b['prim'] & 7 == 3:      # separate triangles: all three corners in one place
                first = o + (4 + n + 4 * t[0]) * 16
                for k in t[1:]:
                    out[o + (4 + k) * 16 + 8:o + (4 + k) * 16 + 16] = src[o + (4 + t[0]) * 16 + 8:o + (4 + t[0]) * 16 + 16]
                    v = o + (4 + n + 4 * k) * 16; out[v + 32:v + 64] = src[first + 32:first + 64]
            else: struct.pack_into('<f', out, o + (4 + n + 4 * max(t)) * 16 + 12, 2048.0)      # strips: no triangle ends here
    return bytes(out)


def texture(d, program):
    """What he wears there: a picture of the opening film's own file, found by the tables in the program, in the form of BOSS2's."""
    import numpy as np
    from PIL import Image
    import dw2chara as c
    ph, = struct.unpack_from('<I', program, 0x1C); nh, = struct.unpack_from('<H', program, 0x2C); seg = [struct.unpack_from('<6I', program, ph + 32 * i) for i in range(nh)]
    w = lambda a: next(struct.unpack_from('<I', program, s[1] + a - s[2])[0] for s in seg if s[0] == 1 and s[2] <= a < s[2] + s[4])
    row = w(0x3D9DA8) + 8 * 34; t = d.get('DATA/SCENE.SDF', w(row) * 2048, w(row + 4) * 2048)
    base = struct.unpack_from('<I', t, 4)[0] * 16; mips, cluts, psm, _, tw, th = struct.unpack_from('<6H', t, base); offs = struct.unpack_from(f'<{mips + 1 + cluts}I', t, base + 0x50)
    assert psm == 0x13 and (tw, th) == (256, 256)
    order = np.arange(256).reshape(8, 4, 8).copy(); order[:, [1, 2]] = order[:, [2, 1]]
    colours = np.frombuffer(t, 'u1', 1024, base + offs[mips + 1] * 16 + 16).reshape(256, 4)[order.ravel()]
    im = Image.fromarray(colours[np.frombuffer(t, 'u1', tw * th, base + offs[0] * 16 + 16).reshape(th, tw)][..., :3].copy())
    q = im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE); pal = np.array((q.getpalette()[:768] + [0] * 768)[:768]).reshape(256, 3)
    five = np.round(pal * 31 / 255).astype('<u2'); src = (c.CH / 'BOSS2.TIM').read_bytes(); out = bytearray(src); ln, _, _, _, rows = struct.unpack_from('<IHHHH', src, 8)
    out[20:20 + 512 * rows] = np.tile(five[:, 0] | five[:, 1] << 5 | five[:, 2] << 10, rows).astype('<u2').tobytes()
    out[8 + ln + 12:8 + ln + 12 + tw * th] = np.array(q, 'u1').tobytes()
    return bytes(out)


if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    try: import numpy, PIL
    except ImportError: sys.exit('This needs numpy and Pillow:  python -m pip install numpy pillow')
    if not source.XL_PROGRAM.exists() or not Path(source.XL_DISC or '-').is_file(): sys.exit('Run Install.cmd first: the Dynasty Warriors 3: Xtreme Legends disc is needed too.')
    disc = take(sys.argv[1])
    put(source.WORK / 'assets/blue/BLUE.PS2', body()); put(source.WORK / 'assets/blue/BLUE.TIM', texture(*disc)); print('Blue made')
    sys.exit(subprocess.call([sys.executable, '-X', 'utf8', '-W', 'ignore', str(Path(__file__).parent / 'pack.py'), str(source.OUT)]))
