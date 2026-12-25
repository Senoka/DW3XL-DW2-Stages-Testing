"""Readers for the stage files of Dynasty Warriors 2 (USA, SLUS_200.79). Read-only; needs numpy.
Formats come from the game's own loaders (named in each docstring). See dw2-format.md for what is proven."""
import struct
from pathlib import Path
import numpy as np

import source
ROOT = source.WORK
EX = ROOT / 'assets/extracted'
# id: (folder, file name, AL folder, sky, English name)
STAGES = {
    0: ('ST_KKN', 'koukin', 'AL_KOUK', 'sky1', 'Yellow Turban Rebellion'),
    1: ('ST_KRK', 'koroukan', 'AL_KORO', 'sky2', 'Hu Lao Gate'),
    2: ('ST_KNT', 'kanto', 'AL_KANT', 'sky3', 'Guan Du'),
    3: ('ST_CHN', 'chouhan', 'AL_CHOU', 'sky4', 'Chang Ban'),
    4: ('ST_SKK', 'sekiheki', 'AL_SEKI', 'sky5', 'Chi Bi'),
    5: ('ST_GPI', 'gappi', 'AL_GAPP', 'sky6', 'He Fei'),
    6: ('ST_IRY', 'iryou', 'AL_IRYO', 'sky7', 'Yi Ling'),
    7: ('ST_GJN', 'gojougen', 'AL_GOJO', 'sky8', 'Wu Zhang Plains'),
}
GRID = 161          # floor grid points a side
CELL = 500.0        # world units between them: the world is 0..80000 in x and z, up is -y


def read(stage, ext):
    d, n, al, sky, _ = STAGES[stage]
    p = {'sky': EX / d / f'{sky}.tis', 'minimap': EX / d / f'{n}_minimap.obj'}.get(ext)
    if p is None:
        p = EX / (al if ext in ('bb', 'sb', 'pb', 'ub0', 'ub1') else d) / f'{n}.{ext}'
    return p.read_bytes() if p.exists() else None


# ---------------------------------------------------------------- draw packets (.obj .ob2 .ob3 .van, minimap)
def packets(b, off, count):
    """count draw packets at off -> (list of strips, end offset).
    Packet: 3 header quadwords {qwc,..} {.., VIF STCYCL+UNPACK} {material count,..}, then materials:
    quadword {strips, 1 = sets texture, size in quadwords, 0}, GIF tag + CLAMP_2, TEX0_2 (texture number), strips.
    Strip: quadword GIF tag {vertices | 0x8000 on the last, prim, 0x412}, V3-32 x 3n (positions, normals, colours),
    V2-32 x n (UVs)."""
    out = []
    for pk in range(count):
        qwc = struct.unpack_from('<I', b, off)[0]
        p, end = off + 24, off + 16 + qwc * 16     # DMA payload starts at +16; first VIF codes sit at +24
        tex, clamp, n, prim, vec, plain = -1, 0, 0, 0, None, False
        nmat = struct.unpack_from('<I', b, off + 32)[0]
        seen = 0
        while p + 4 <= end:
            code = struct.unpack_from('<I', b, p)[0]; p += 4
            cmd, num, imm = code >> 24 & 0x7F, code >> 16 & 0xFF, code & 0xFFFF
            if cmd in (0x00, 0x01, 0x17, 0x14, 0x10, 0x11):
                continue
            if cmd == 0x6C:                        # V4-32: header, materials, GIF tags
                q = np.frombuffer(b, '<u4', num * 4, p).reshape(-1, 4); p += num * 16
                i = 0
                while i < num:
                    r = q[i]
                    if r[2] == 0xE and r[1] == 0x10000000:                       # A+D writes
                        for k in range(int(r[0] & 0x7FFF)):
                            a = q[i + 1 + k]
                            if a[2] == 9: clamp = int(a[0]) | int(a[1]) << 32
                            elif a[2] == 7: tex = int(a[0]); seen += 1
                        i += 1 + int(r[0] & 0x7FFF)
                    elif r[2] in (0x412, 0x41) and r[1] >> 28 in (2, 3):         # 0x41: no texture (briefing map)
                        n, prim, plain = int(r[0] & 0x7FFF), int(r[1]) >> 15 & 0x7FF, bool(r[2] == 0x41); i += 1
                    else:
                        i += 1
            elif cmd == 0x68:                      # V3-32
                assert num == 3 * n, (hex(off), num, n)
                vec = np.frombuffer(b, '<f4', num * 3, p).reshape(3, n, 3); p += num * 12
                if plain:
                    out.append(dict(tex=-1, clamp=0, prim=prim, pos=vec[0], nrm=vec[1], col=vec[2], uv=np.zeros((n, 2), '<f4'))); vec = None; seen = nmat
            elif cmd == 0x64:                      # V2-32
                assert num == n and vec is not None
                uv = np.frombuffer(b, '<f4', num * 2, p).reshape(n, 2); p += num * 8
                out.append(dict(tex=tex, clamp=clamp, prim=prim, pos=vec[0], nrm=vec[1], col=vec[2], uv=uv)); vec = None
            else:
                raise ValueError(f'VIF {code:08x} at {p - 4:#x} (packet {off:#x})')
        assert seen == nmat, (hex(off), seen, nmat)
        off = end
    return out, off


def wrap(u, size, mode, lo, hi):
    """GS CLAMP for one axis. u in texels (float) -> whole texel. 0 repeat, 1 clamp, 2 clamp to lo..hi, 3 (u & lo) | hi."""
    i = np.floor(u).astype(int)
    return i % size if mode == 0 else np.clip(i, 0, size - 1) if mode == 1 else np.clip(i, lo, hi) % size if mode == 2 else ((i & lo) | hi) % size


def clamp_fields(c):
    """CLAMP register -> (mode u, lo, hi), (mode v, lo, hi)."""
    return (c & 3, c >> 4 & 1023, c >> 14 & 1023), (c >> 2 & 3, c >> 24 & 1023, c >> 34 & 1023)


def tris(s):
    """Vertex triples of one strip dict. prim & 7: 4 = triangle strip, 3 = separate triangles."""
    n = len(s['pos'])
    if s['prim'] & 7 == 3: return [(i, i + 1, i + 2) for i in range(0, n - 2, 3)]
    assert s['prim'] & 7 == 4
    return [(i, i + 1, i + 2) if i % 2 == 0 else (i + 1, i, i + 2) for i in range(n - 2)]


# ---------------------------------------------------------------- .stg: floor grid + floor tiles
def stg(stage):
    """init_stage_data / draw_one_cell / get_height2 / mark_field2."""
    b = read(stage, 'stg')
    g = np.frombuffer(b, np.dtype([('n', '<f4', 3), ('h', '<f4'), ('rgb', 'u1', 3), ('pad', 'u1'), ('tile', '<u2'), ('flags', '<u2')]),
                      GRID * GRID).reshape(GRID, GRID)                           # [z][x]
    off = GRID * GRID * 24
    n = int(g['tile'][(g['flags'] & 7) != 0].max()) + 1
    t = np.frombuffer(b, np.dtype([('tex', '<i4'), ('junk', '<u4'), ('clamp', '<u8'), ('uv', '<f4', (4, 2))]), n, off)
    return g, t


# ---------------------------------------------------------------- .fob + .obj: hills / slopes drawn and stood on
def fob(stage):
    """OpenFobjectFile / SetFobject: walkable ground polygons where the floor grid has no cell."""
    b = read(stage, 'fob'); heap, n = struct.unpack_from('<II', b, 8); p = 16; out = []
    for _ in range(n):
        cx, cz, ident, nv = struct.unpack_from('<4I', b, p); p += 16
        v = np.frombuffer(b, '<f4', nv * 3, p).reshape(-1, 3); p += nv * 12
        nb = struct.unpack_from('<I', b, p)[0]; p += 4; blocks = []
        for _ in range(nb):
            np_, extra = struct.unpack_from('<HH', b, p); p += 4; polys = []
            for _ in range(np_):
                k, a0, a1, a2, a3, *pl = struct.unpack_from('<I4H4f', b, p); p += 28
                polys.append(((a0, a1, a2, a3)[:k], pl))
            blocks.append((extra, polys))
        out.append(dict(block=(cx, cz), ident=ident, verts=v, blocks=blocks))
    return out, p


def obj(stage, count):
    """OpenFobjectData: {offset, packets} rows, one for each .fob object, same order. World space."""
    b = read(stage, 'obj')
    rows = [struct.unpack_from('<IB', b, i * 8) for i in range(count)]
    return [packets(b, o, n)[0] if n else [] for o, n in rows]


# ---------------------------------------------------------------- .ob2 models + .gob placements
def ob2(stage):
    """init_all_free_object_data: count, offsets; model = part count, {offset, flags}; flags & 255 = packets."""
    b = read(stage, 'ob2'); n = struct.unpack_from('<I', b)[0]; out = []
    for m in range(n):
        o = struct.unpack_from('<I', b, 4 + m * 4)[0]
        parts = []
        for k in range(struct.unpack_from('<i', b, o)[0]):
            po, fl = struct.unpack_from('<II', b, o + 4 + k * 8)
            special = bool(fl & 0x30000000)
            parts.append(dict(flags=fl, special=special, strips=[] if special else packets(b, o + po, fl & 255)[0]))
        out.append(parts)
    return out


GOB = np.dtype([('model', '<u2'), ('sid', '<i2'), ('sval', '<u2'), ('group', '<i2'), ('pid', '<i2'), ('cob', '<u2'), ('flags', '<u2'),
                ('b14', 'u1'), ('b15', 'u1'), ('b16', 'u1'), ('b17', 'u1'), ('type', 'u1'), ('sub', 'u1'), ('light', 'u1'), ('alpha', 'u1'),
                ('b22', 'u1'), ('b23', 'u1'), ('pos', '<f4', 3), ('rot', '<f4', 3), ('v48', '<f4', 3), ('v60', '<f4', 3),
                ('bmin', '<f4', 3), ('bmax', '<f4', 3)])


def gob(stage):
    """OpenGobjectFile. Kind: 'S' if sid != -1, 'P' if pid != -1, else 'G' = drawn object (flags & 1: not created)."""
    b = read(stage, 'gob'); heap, n = struct.unpack_from('<4xI4xI', b)
    return np.frombuffer(b, GOB, n, 16)


def rot(r):
    """sceVu0RotMatrix as 3x3 for row vectors: v' = v @ R (Z, then Y, then X)."""
    (sx, sy, sz), (cx, cy, cz) = np.sin(np.float64(r)), np.cos(np.float64(r))
    X = np.array([[1, 0, 0], [0, cx, sx], [0, -sx, cx]]); Y = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])
    Z = np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X


# ---------------------------------------------------------------- collision
def cob(stage):
    """OpenCobjectFile / SetCobjPoly: convex-ish solids in local space + position + rotation."""
    b = read(stage, 'cob'); heap, n = struct.unpack_from('<8xIh', b); p = 16; out = []
    for _ in range(n):
        npoly, ident, flags, u6, kind, moving, u10, u11 = struct.unpack_from('<4H4B', b, p)
        f = np.frombuffer(b, '<f4', 6, p + 12); p += 36; polys = []
        for _ in range(npoly):
            nv = struct.unpack_from('<I', b, p)[0]; p += 4
            polys.append(np.frombuffer(b, '<f4', nv * 3, p).reshape(-1, 3)); p += nv * 12
        out.append(dict(ident=ident, flags=flags, u6=u6, kind=kind, moving=moving, u10=u10, u11=u11, pos=f[:3], rot=f[3:], polys=polys))
    return out, p


def lb(stage):
    """OpenLineFile / SetLine: border lines (camera / unit walls) as polylines."""
    b = read(stage, 'lb'); heap, n = struct.unpack_from('<8xII', b); p = 16; out = []
    for _ in range(n):
        k = struct.unpack_from('<I', b, p)[0]; p += 4; i, nxt, heads, pts = 0, 0, [], []
        while i < k:
            if i == 0:
                h = struct.unpack_from('<6H', b, p); p += 12; heads.append(h); nxt = h[2]
                pts.append(struct.unpack_from('<3f', b, p)); p += 12; i = 1
            elif i == nxt:
                h = struct.unpack_from('<6H', b, p); p += 12; heads.append(h); nxt = i + h[2]
            pts.append(struct.unpack_from('<3f', b, p)); p += 12; i += 1
        out.append(dict(heads=heads, pts=np.array(pts, 'f8').reshape(-1, 3)))
    return out, p


def ulb(stage):
    """OpenULineFile / SetULine: one-sided walls for units; block 5000 (16x16), cell 1000 (5x5 a block)."""
    b = read(stage, 'ulb'); heap, n, nf, nb = struct.unpack_from('<4I', b); p = 16; out = []
    for _ in range(n):
        k = struct.unpack_from('<I', b, p)[0]; p += 4; pts, blocks, cells, fn, cn = [], [], [], 0, 0
        for i in range(k):
            if i == fn:
                h = struct.unpack_from('<4h', b, p); p += 8; blocks.append((i, h)); fn = i + h[2]; cn = i
            if i == cn:
                h = struct.unpack_from('<4h', b, p); p += 8; cells.append((i, h)); cn = i + h[2]
            pts.append(struct.unpack_from('<3f', b, p)); p += 12
        out.append(dict(pts=np.array(pts), blocks=blocks, cells=cells))
    return out, p


# ---------------------------------------------------------------- textures
def tim(b, o):
    """PS1-style TIM, 4 / 8 / 16 bit; colours 15 bit + bit 15. -> RGBA8; bit 15 set = see-through
    (set_stage_draw_env: TEXA = 0x80 -> alpha 0x80 without bit 15, 0 with it; TEST_2 draws alpha != 0)."""
    magic, fl = struct.unpack_from('<II', b, o); assert magic == 0x10; p = o + 8; clut = None
    if fl & 8:
        ln, _, _, w, h = struct.unpack_from('<IHHHH', b, p)
        clut = np.frombuffer(b, '<u2', w * h, p + 12); p += ln & ~3
    ln, _, _, w, h = struct.unpack_from('<IHHHH', b, p); raw = b[p + 12:p + 12 + w * h * 2]; mode = fl & 7
    if mode == 2:
        c = np.frombuffer(raw, '<u2').reshape(h, w)
    else:
        a = np.frombuffer(raw, 'u1').reshape(h, w * 2)
        if mode == 0: a = np.stack([a & 15, a >> 4], -1).reshape(h, w * 4)
        c = clut[a]
    five = lambda s: ((c >> s & 31) * 255 // 31).astype('u1')
    return np.stack([five(0), five(5), five(10), np.where(c >> 15, 0, 255).astype('u1')], -1), (c >> 15).astype('u1'), 'TIM%d' % (4 << mode)


def tim2(b, o):
    al = b[o + 5]; p = o + (0x80 if al else 0x10)
    tot, cs, ims, hs, cc, fmt, mips, ct, it, w, h = struct.unpack_from('<IIIHHBBBBHH', b, p)
    img, cl = p + hs, p + hs + ims
    five = lambda c: np.stack([(c >> s & 31) * 255 // 31 for s in (0, 5, 10)] + [np.where(c >> 15, 0, 255)], -1).astype('u1')
    if it == 1: return five(np.frombuffer(b, '<u2', w * h, img)).reshape(h, w, 4), None, 'TIM2-16'
    if it == 3: return np.frombuffer(b, 'u1', w * h * 4, img).reshape(h, w, 4), None, 'TIM2-32'
    if it == 5: a = np.frombuffer(b, 'u1', w * h, img)
    else:
        a = np.frombuffer(b, 'u1', w * h // 2, img); a = np.stack([a & 15, a >> 4], -1).reshape(-1)
    n = cc
    pal = np.frombuffer(b, 'u1', n * 4, cl).reshape(-1, 4) if ct & 0x1F == 3 else five(np.frombuffer(b, '<u2', n, cl))
    if it == 5 and not ct & 0x80:                                                # CSM1 order
        i = np.arange(n); i = (i & ~0x18) | (i & 8) << 1 | (i & 0x10) >> 1; pal = pal[i]
    return pal[a].reshape(h, w, 4), None, f'TIM2-{4 if it == 4 else 8}'


def tis(b):
    """load_stage_texture: count, {bytes, offset, texture number, palette slot, kind, cdcd}.
    kind 1 = picture, 4 = picture with a half-size copy right after it (kind 5 = that mip level), 6 = TIM2."""
    n = struct.unpack_from('<I', b)[0]; out = {}
    for i in range(n):
        sz, off, tid, slot, kind, _ = struct.unpack_from('<IIHHHH', b, 4 + i * 16)
        im = tim2(b, off) if kind == 6 else tim(b, off)
        if kind == 5: out[tid]['mip1'] = im[0]
        else: out[tid] = dict(rgba=im[0], stp=im[1], fmt=im[2], slot=slot, kind=kind)
    return out


# ---------------------------------------------------------------- moving things
def ob3(stage):
    """init_water_object / renew_water_anim: water surfaces, 1-3 layers each, UVs scroll. World space."""
    b = read(stage, 'ob3')
    if b is None: return []
    n = struct.unpack_from('<I', b)[0]; out = []
    for i in range(n):
        layers = []
        for k in range(3):
            o = 0x64 + i * 0x60 + k * 0x20
            x0, x1, z0, z1, nptr, _ = struct.unpack_from('<6h', b, o); up, po, np_ = struct.unpack_from('<III', b, o + 0x14)
            if np_: layers.append(dict(layer=k, cells=(x0, x1, z0, z1), strips=packets(b, po, np_ & 255)[0]))
        out.append(layers)
    return out


def van(stage):
    """init_vertex_anim: flags / banners bent by code; n-th entry belongs to the n-th drawn .gob with flag 0x10."""
    b = read(stage, 'van')
    if b is None: return []
    out = []
    for i in range(struct.unpack_from('<I', b)[0]):
        o = struct.unpack_from('<I', b, 4 + i * 4)[0]
        fl, np_, po, vo = struct.unpack_from('<HHII', b, o)
        out.append(dict(flags=fl, strips=packets(b, o + po, np_)[0], rows=struct.unpack_from('<HH', b, o + 0x10)))
    return out


# ---------------------------------------------------------------- AL_*: routes and troops
def al(stage):
    """Index order: block, wall and target_index are [x][z]. Squads: use dw2armies.squads()."""
    u = np.dtype([('x', '<u2'), ('z', '<u2'), ('turn', 'u1'), ('post', 'u1'), ('w6', '<u2'), ('hp', '<u2'), ('unit', 'u1'), ('b11', 'u1'),
                  ('b12', 'u1'), ('b13', 'u1'), ('men', 'u1'), ('b15', 'u1'), ('rest', 'u1', 16)])
    return dict(block=np.frombuffer(read(stage, 'bb'), 'u1', 6400).reshape(80, 80), wall=np.frombuffer(read(stage, 'sb'), 'u1', 1089).reshape(33, 33),
                target_index=np.frombuffer(read(stage, 'pb'), '<u2', 512).reshape(16, 16, 2), target_data=np.frombuffer(read(stage, 'pb'), 'u1', 2560, 1024),
                side0=np.frombuffer(read(stage, 'ub0'), u, 256), side1=np.frombuffer(read(stage, 'ub1'), u, 256))
