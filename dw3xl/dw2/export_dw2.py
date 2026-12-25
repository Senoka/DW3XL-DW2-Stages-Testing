"""export_dw2.py <stage id> <out dir> [--glb]: top view picture (always), and a .glb with textures (y up, 1 unit = 100 game units)."""
import io
import json
import struct
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
import dw2stage as d


def soup(st):
    """All drawn triangles in world space, grouped by (texture, layer, CLAMP register): pos, uv, colour (128 = 1.0), normal."""
    out = {}

    def add(key, P, U, C, N): out.setdefault(key, []).append((P, U, C, N))
    g, t = d.stg(st)
    zs, xs = np.nonzero(g['flags'] & 7); m = (zs < 160) & (xs < 160); zs, xs = zs[m], xs[m]
    q = [(0, 0), (0, 1), (1, 0), (1, 1)]                                          # strip order: (dx, dz)
    P = np.stack([np.stack([(xs + a) * 500., g['h'][zs + b, xs + a], (zs + b) * 500.], -1) for a, b in q], 1)
    C = np.stack([g['rgb'][zs + b, xs + a] for a, b in q], 1).astype('f4'); N = np.stack([g['n'][zs + b, xs + a] for a, b in q], 1)
    T = t[g['tile'][zs, xs]]; I = [0, 1, 2, 2, 1, 3]
    for tex, cl in {(int(a), int(b)) for a, b in zip(T['tex'], T['clamp'])}:
        k = (T['tex'] == tex) & (T['clamp'] == cl)
        add((tex, 'floor', cl), P[k][:, I].reshape(-1, 3), T['uv'][k][:, I].reshape(-1, 2), C[k][:, I].reshape(-1, 3), N[k][:, I].reshape(-1, 3))

    def strips(L, name, R=None, pos=0):
        for s in L:
            i = np.array(d.tris(s)).reshape(-1); p, n = s['pos'][i], s['nrm'][i]
            if R is not None: p, n = p @ R + pos, n @ R
            add((s['tex'], name, s['clamp']), p, s['uv'][i], s['col'][i], n)
    for o in d.obj(st, len(d.fob(st)[0])): strips(o, 'hills')
    M = d.ob2(st)
    for r in d.gob(st):
        if r['sid'] != -1 or r['pid'] != -1 or r['flags'] & 1: continue
        R = d.rot(r['rot'])
        for part in M[r['model']]: strips(part['strips'], 'objects', R, r['pos'])
    for w in d.ob3(st):
        for l in w: strips(l['strips'], 'water%d' % l['layer'])
    return {k: [np.concatenate(x) for x in zip(*v)] for k, v in out.items()}


def top(S, tex, px=1000):
    """Straight-down view, x right, z down. Point-sampled, highest surface wins."""
    img = np.zeros((px, px, 3), 'f4'); zb = np.full((px, px), 1e9, 'f4'); k = px / 80000
    for (tid, name, cl), (P, U, C, N) in S.items():
        T = tex[tid]['rgba'].astype('f4'); h, w = T.shape[:2]; cu, cv = d.clamp_fields(cl)
        A = P.reshape(-1, 3, 3); uv = U.reshape(-1, 3, 2); col = C.reshape(-1, 3, 3)
        x, y = A[:, :, 0] * k - .5, A[:, :, 2] * k - .5
        ar = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
        x0 = np.clip(np.ceil(x.min(1)), 0, px).astype(int); x1 = np.clip(np.floor(x.max(1)) + 1, 0, px).astype(int)
        y0 = np.clip(np.ceil(y.min(1)), 0, px).astype(int); y1 = np.clip(np.floor(y.max(1)) + 1, 0, px).astype(int)
        for i in np.nonzero((np.abs(ar) > 1e-6) & (x1 > x0) & (y1 > y0))[0]:
            Y, X = np.mgrid[y0[i]:y1[i], x0[i]:x1[i]]; a, b = x[i], y[i]
            w1 = ((X - a[0]) * (b[2] - b[0]) - (a[2] - a[0]) * (Y - b[0])) / ar[i]
            w2 = ((a[1] - a[0]) * (Y - b[0]) - (X - a[0]) * (b[1] - b[0])) / ar[i]
            w0 = 1 - w1 - w2; ok = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not ok.any(): continue
            W = np.stack([w0[ok], w1[ok], w2[ok]], -1); ry, rx = Y[ok], X[ok]; z = W @ A[i, :, 1]; c = W @ uv[i]
            s = T[d.wrap(c[:, 1] * h, h, *cv), d.wrap(c[:, 0] * w, w, *cu)]
            v = (z < zb[ry, rx]) & (s[:, 3] > 0)
            zb[ry[v], rx[v]] = z[v]; img[ry[v], rx[v]] = s[v, :3] * (W[v] @ col[i]) / 128
    return Image.fromarray(np.clip(img * 1.3, 0, 255).astype('u1'))


def glb(S, tex, path):
    F = np.array([1, -1, -1]); B = bytearray(); views, acc, prims, mats, images, textures = [], [], {}, [], [], []

    def view(data, target=None):
        while len(B) % 4: B.append(0)
        views.append(dict(buffer=0, byteOffset=len(B), byteLength=len(data), **({'target': target} if target else {})))
        B.extend(data); return len(views) - 1

    def ac(a, ty):
        a = np.ascontiguousarray(a, '<f4')
        acc.append(dict(bufferView=view(a.tobytes(), 34962), componentType=5126, count=len(a), type=ty, min=a.min(0).tolist(), max=a.max(0).tolist()))
        return len(acc) - 1
    tm = {}
    for (tid, name, cl), (P, U, C, N) in sorted(S.items(), key=lambda x: (x[0][1], x[0][0], x[0][2])):
        md = (cl & 3 in (1, 2)) + 2 * (cl >> 2 & 3 in (1, 2)); key = (tid, md)          # sub-regions (modes 2, 3) are only approximated here
        if key not in tm:
            f = io.BytesIO(); Image.fromarray(tex[tid]['rgba']).save(f, 'PNG')
            images.append(dict(bufferView=view(f.getvalue()), mimeType='image/png', name=f'tex{tid:03d}'))
            textures.append(dict(source=len(images) - 1, sampler=md))
            mats.append(dict(name=f'tex{tid:03d}_{md}', alphaMode='MASK', alphaCutoff=.5, doubleSided=True,
                             pbrMetallicRoughness=dict(baseColorTexture=dict(index=len(textures) - 1), metallicFactor=0, roughnessFactor=1)))
            tm[key] = len(mats) - 1
        ln = np.linalg.norm(N, axis=1, keepdims=True); N = np.where(ln > 1e-6, N / np.maximum(ln, 1e-6), [0, -1, 0])
        prims.setdefault(name, []).append(dict(material=tm[key], attributes=dict(
            POSITION=ac(P * F / 100, 'VEC3'), NORMAL=ac(N * F, 'VEC3'), TEXCOORD_0=ac(U, 'VEC2'), COLOR_0=ac(np.clip(C / 128, 0, 1), 'VEC3'))))
    while len(B) % 4: B.append(0)
    J = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=list(range(len(prims))))],
             nodes=[dict(mesh=i, name=k) for i, k in enumerate(prims)], meshes=[dict(name=k, primitives=v) for k, v in prims.items()],
             materials=mats, textures=textures, images=images, samplers=[dict(wrapS=33071 if i & 1 else 10497, wrapT=33071 if i & 2 else 10497) for i in range(4)],
             accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(B))])
    j = json.dumps(J).encode(); j += b' ' * (-len(j) % 4)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(B)) + struct.pack('<I4s', len(j), b'JSON') + j
                           + struct.pack('<I4s', len(B), b'BIN\0') + B)


if __name__ == '__main__':
    st, out = int(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True); n = d.STAGES[st][1]
    S, tex = soup(st), d.tis(d.read(st, 'tis')); cnt = {}
    for (t, k, _), v in S.items(): cnt[k] = cnt.get(k, 0) + len(v[0]) // 3
    print(st, n, 'triangles', cnt)
    if '--glb' in sys.argv:
        glb(S, tex, out / f'{n}.glb'); (out / 'textures').mkdir(exist_ok=True)
        for t, v in tex.items(): Image.fromarray(v['rgba']).save(out / 'textures' / f'{t:03d}.png')
        for t, v in d.tis(d.read(st, 'sky')).items(): Image.fromarray(v['rgba'][..., :3]).save(out / 'textures' / f'sky{t}.png')
    top(S, tex).save(out / f'{st}-{n}-top.png')
