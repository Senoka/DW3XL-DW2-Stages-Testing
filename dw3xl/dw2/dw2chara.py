"""Readers for DW2 characters: .PS2 models, .TIM textures, .MOT motions, .MOV move lists. See dw2-chara.md.
World: x, z ground, up is -y, row vectors (v' = v @ M). Units are world units."""
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import dw2stage as d
from dw2armies import elf

CH = d.EX / 'CHARA'
BODIES = ('CHOUUN KANU CHOUHI KAKOUTON TENI KYOCHO SHUUYU RIKUSON TAISHIJI CHOUSEN KOUMEI SOUSOU RYOFU SHOUKOU RYUUBI SONKEN1 SONKEN2 TOUTAKU ENSHOU '
          'BACHOU KOUCHUU KAKOUEN CHOURYOU SHIBAI RYOMOU KANNEI KYOUI CHOUKAKU SOLD1 SOLD2 SOLD3 SOLD4 ARCHER1 ARCHER2 YELLOW1 YELLOW2 BOSS1 BOSS2 BOSS3').split()
MOTIONS = ('CHOUUN KANU CHOUHI KAKOUTO TENI KYOCHO SHUUYU RIKUSON TAISHIJ CHOUSEN KOUMEI SOUSOU RYOFU SHOUKOU ARCHER GUNNER SWORD1 SWORD2 SWORD3 SWORD4 '
           'SPEAR1 SPEAR2 HAL1 HAL2 HORSE').split()                                # number = 'body' / 'bank' of units.csv


def model(name):
    """init_model_data 230A68, set_draw_model 231670. -> dict(parents, rest [n,3,3] = rotation, scale, move; drawn = bones the skin uses; batches)."""
    b = (CH / name).read_bytes(); assert b[:4] == b'PS2 '
    so, mo = struct.unpack_from('<II', b, 4); n, drawn = struct.unpack_from('<HH', b, so)
    par = np.frombuffer(b, '<i4', n, so + 4); second = np.frombuffer(b, '<i4', n, so + 4 + 4 * n)
    rest = np.frombuffer(b, '<f4', n * 9, so + 4 + 8 * n).reshape(n, 3, 3)
    out, o = [], mo + 16
    for blk in range(struct.unpack_from('<I', b, mo)[0]):
        _, qw, step, _ = struct.unpack_from('<4I', b, o); p, e = o + 16, o + 16 + qw * 16
        while p < e:
            code = struct.unpack_from('<I', b, p)[0]; p += 4; cmd = code >> 24 & 0x7F
            if cmd == 0x6C:
                q = b[p:p + (code >> 16 & 255) * 16]; p += len(q); out.append(_batch(q, blk))
            else: assert cmd in (0, 0x14), hex(code)
        o += step * 16
    return dict(name=name, parents=par, second=second, rest=rest, drawn=drawn, batches=out)


def _batch(q, blk):
    """4 rows of set-up (CLAMP_2, TEX2_2 = palette row, GIF tag), n rows {u, v, bone A x 4, bone B x 4}, then for each vertex
    normal A, normal B, position A, position B: in bone space, already multiplied by the weight; .w of the positions = weight.
    Weapons: the bone field is 128 and there is no B. .w of normal A = 2048: no triangle ends at this vertex."""
    i = np.frombuffer(q, '<u4').reshape(-1, 4); f = np.frombuffer(q, '<f4').reshape(-1, 4)
    assert i[0, 0] == 2 and i[1, 2] == 9 and i[2, 2] == 0x17
    n = int(i[3, 0] & 0x7FFF); prim = int(i[3, 1]) >> 15 & 0x7FF; row = (int(i[2, 1]) >> 5 & 0x3FFF) // 2
    uv, bone = f[4:4 + n, :2], i[4:4 + n, 2:]; r = f[4 + n:]; rigid = bool(bone[0, 0] == 128)
    if rigid:
        assert len(r) == 2 * n; r = r.reshape(n, 2, 4); z = np.zeros((n, 4), 'f4')
        return dict(block=blk, prim=prim, pal=row, clamp=int(i[1, 0]), uv=uv, bones=np.zeros((n, 2), int), nrm=np.stack([r[:, 0], z], 1), pos=np.stack([r[:, 1], z], 1), skip=r[:, 0, 3] == 2048)
    assert len(r) == 4 * n; r = r.reshape(n, 4, 4)
    return dict(block=blk, prim=prim, pal=row, clamp=int(i[1, 0]), uv=uv, bones=(bone // 4).astype(int), nrm=r[:, :2], pos=r[:, 2:], skip=r[:, 0, 3] == 2048)


def euler(r, order='XYZ'):
    """3x3 for row vectors, X first, then Y, then Z (VU0 routine 0x50: matches 2,427 of 2,427 bone matrices in memory)."""
    s, c = np.sin(np.float64(r)), np.cos(np.float64(r)); m = np.eye(3)
    R = dict(X=[[1, 0, 0], [0, c[0], s[0]], [0, -s[0], c[0]]], Y=[[c[1], 0, -s[1]], [0, 1, 0], [s[1], 0, c[1]]], Z=[[c[2], s[2], 0], [-s[2], c[2], 0], [0, 0, 1]])
    for k in order: m = m @ np.array(R[k])
    return m


def pose(m, rot=None, move=None):
    """World matrices [n,4,4] from per-node turns and moves (default: rest pose). Children can come before parents."""
    n = len(m['parents']); rot = m['rest'][:, 0] if rot is None else rot; move = m['rest'][:, 2] if move is None else move
    L = np.tile(np.eye(4), (n, 1, 1)); W = [None] * n
    for k in range(n): L[k, :3, :3] = euler(rot[k]); L[k, 3, :3] = move[k]

    def w(k):
        if W[k] is None: W[k] = L[k] if m['parents'][k] < 0 else L[k] @ w(m['parents'][k])
        return W[k]
    return np.array([w(k) for k in range(n)])


def skin(b, W):
    """positions and normals of a batch under world matrices W."""
    p = np.einsum('nki,nkij->nj', b['pos'], W[b['bones']])[:, :3]
    nr = b['nrm'][..., :3]; return p, np.einsum('nki,nkij->nj', nr, W[b['bones']][..., :3, :3])


def tris(b):
    n = len(b['uv'])
    if b['prim'] & 7 == 3: return [(i, i + 1, i + 2) for i in range(0, n - 2, 3)]
    return [((i - 2, i - 1, i) if i % 2 == 0 else (i - 1, i - 2, i)) for i in range(2, n) if not b['skip'][i]]


def texture(name, colour=0):
    """-> list of RGBA pictures, one for each palette row a batch can name. Soldiers: 4 rows a colour set, 15 sets; colour = units.csv."""
    b = (CH / name).read_bytes(); magic, fl = struct.unpack_from('<II', b); assert magic == 0x10 and fl & 7 == 1
    ln, _, _, w, h = struct.unpack_from('<IHHHH', b, 8); pal = np.frombuffer(b, '<u2', 256 * h, 20).reshape(h, 256); p = 8 + ln      # the width field (128) is wrong
    _, _, _, w, h = struct.unpack_from('<IHHHH', b, p); a = np.frombuffer(b, 'u1', w * 2 * h, p + 12).reshape(h, w * 2)
    c5 = lambda c: np.stack([((c >> s & 31) * 255 // 31) for s in (0, 5, 10)] + [np.full(c.shape, 255)], -1).astype('u1')      # solid: bit 15 is set only in SOLD1's first colours
    return [c5(q)[a] for q in pal[colour * 4:colour * 4 + 4]], len(pal)


# ---------------------------------------------------------------- motions
def mot(name):
    """init_motion_data2 22FBF8: count, sizes; then the motions. -> list of motions (None = empty)."""
    b = (CH / name).read_bytes(); n = struct.unpack_from('<I', b)[0]; sizes = struct.unpack_from(f'<{n}I', b, 4); o = (4 + 4 * n + 15) & ~15; out = []
    for s in sizes:
        out.append(_motion(b, o + 4) if struct.unpack_from('<I', b, o + 4)[0] and s > 16 else None); o += s & ~3
    return out, o


def _motion(b, o):
    """run_frame_motion 212AE8: channel count, length in frames, then channels: word = bone | axis << 8 | stride << 13 | keys << 18."""
    n, length = struct.unpack_from('<II', b, o); o += 8; ch = []
    for _ in range(n):
        w = struct.unpack_from('<I', b, o)[0]; st, k = w >> 13 & 7, w >> 18
        ch.append((w & 255, w >> 8 & 31, np.frombuffer(b, '<f4', st * k, o + 4).reshape(k, st))); o += 4 + 4 * st * k
    return dict(length=length, channels=ch)


def sample(mo, t, rot, move, hip=1.0):
    """Writes frame t into rot / move [n,3]. axis 0-2 = turn x y z, 3-5 = move x y z. Key {end frame, a, b, c, d}: a s^3 + b s^2 + c s + d, s = 0..1 since
    the end frame before. hip scales the height of bone 0 (a body plays another body's motion)."""
    for bone, ax, k in mo['channels']:
        if bone >= len(rot): continue
        if k.shape[1] == 0: v = 0.      # (DW3XL's files only)
        elif k.shape[1] == 1: v = k[0, 0]
        else:
            i = min(int(np.searchsorted(k[:, 0], t, 'right')), len(k) - 1); t0 = k[i - 1, 0] if i else 0.
            s = (t - t0) / (k[i, 0] - t0) if k[i, 0] != t0 else 0.; v = ((k[i, 1] * s + k[i, 2]) * s + k[i, 3]) * s + k[i, 4]
        if ax < 3: rot[bone, ax] = v
        else: move[bone, ax - 3] = v * (hip if bone == 0 and ax == 4 else 1)


def frame(m, mo, t, hip=1.0):
    """World matrices of model m at frame t of motion mo (starting from the rest pose)."""
    r, mv = np.array(m['rest'][:, 0], 'f8'), np.array(m['rest'][:, 2], 'f8'); sample(mo, t, r, mv, hip); return pose(m, r, mv)


def mov(name):
    """.MOV: 16 bytes a move: u32 flags, u32 motion, u32, u32. The row number is the motion number the game uses.
    flags & 0x100000: the motion is in CMNMOT.MOT; else in the set's own .MOT (numbers over 127: minus 23)."""
    b = (CH / name).read_bytes(); out = []
    for i in range(len(b) // 16):
        r = struct.unpack_from('<4I', b, i * 16)
        if any(r): out.append((i,) + r)
    return out
