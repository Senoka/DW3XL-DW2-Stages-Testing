"""export_chara.py glb BODY MOTIONSET WEAPON out.glb [colour]   model with skeleton, weapon in hand and main motions (y up, 1 unit = 100 game units)
export_chara.py sheet BODY MOTIONSET WEAPON out.png [colour] every motion number, 3 moments each, seen from the front-left."""
import io
import json
import struct
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).parent))
import dw2chara as c

LEFT = {'bow', 'bowgun', 'kiringa', 'shiyuu'}                                       # drawn in the left hand (node 33); the rest node 32


def move_table(setname):
    """motion number -> (motion, row of .MOV)"""
    M, C = c.mot(setname + '.MOT')[0], c.mot('CMNMOT.MOT')[0]; out = {}
    for r in c.mov(setname + '.MOV'):
        j = r[2] - 23 if r[2] > 127 else r[2]; src = C if r[1] & 0x100000 else M
        if j < len(src) and src[j]: out[r[0]] = (src[j], r)
    return out


def wtexture():
    b = (c.CH / 'WEAPON.TIM').read_bytes(); return c.d.tim(b, 0)[0]


def points(m, W, tex, k=5):
    """textured sample points of all triangles: k*(k+1)/2 a triangle"""
    g = [(i / (k - 1), j / (k - 1)) for i in range(k) for j in range(k - i)]; g = np.array([(1 - a - b, a, b) for a, b in g]); P, C = [], []
    for b in m['batches']:
        t = np.array(c.tris(b)).reshape(-1, 3)
        if not len(t): continue
        p, n = c.skin(b, W); q = np.einsum('gk,tkj->tgj', g, p[t]).reshape(-1, 3); u = np.einsum('gk,tkj->tgj', g, b['uv'][t]).reshape(-1, 2); T = tex[min(b['pal'], len(tex) - 1)]
        h, w = T.shape[:2]; s = T[np.clip((u[:, 1] * h).astype(int), 0, h - 1), np.clip((u[:, 0] * w).astype(int), 0, w - 1)]
        ok = s[:, 3] > 0; P.append(q[ok]); C.append(s[ok, :3])
    return np.concatenate(P), np.concatenate(C)


def picture(P, C, px, scale, centre, yaw=0.6):
    cy, sy = np.cos(yaw), np.sin(yaw); x = P[:, 0] * cy - P[:, 2] * sy; z = P[:, 0] * sy + P[:, 2] * cy
    i, j = ((x - centre[0]) * scale + px / 2).astype(int), ((P[:, 1] - centre[1]) * scale + px / 2).astype(int); ok = (i >= 0) & (i < px) & (j >= 0) & (j < px)
    o = np.argsort(-z[ok], kind='stable'); im = np.full((px, px, 3), 70, 'u1'); im[j[ok][o], i[ok][o]] = np.clip(C[ok][o] * 1.5, 0, 255); return im


def sheet(body, mset, weapon, out, colour):
    m = c.model(body + '.PS2'); tex, _ = c.texture(body + '.TIM', colour); T = move_table(mset); w = c.model(weapon + '.ps2'); wt = [wtexture()] * 4; node = 33 if weapon in LEFT else 32
    px, cols = 110, 6; ids = sorted(T); rows = (len(ids) + cols - 1) // cols; S = Image.new('RGB', (cols * (px * 3 + 6), rows * (px + 14)), (20, 20, 20)); dr = ImageDraw.Draw(S)
    for n, i in enumerate(ids):
        mo = T[i][0]; X, Y = n % cols * (px * 3 + 6), n // cols * (px + 14); dr.text((X + 2, Y + 1), f'{i:#04x} {mo["length"]}f', fill=(255, 255, 90))
        for k, t in enumerate((0, mo['length'] * .5, mo['length'] - 1)):
            W = c.frame(m, mo, max(t, 0)); P, C = points(m, W, tex, 4); Q, D = points(w, W[node:node + 1], wt, 6); P, C = np.concatenate([P, Q]), np.concatenate([C, D])
            S.paste(Image.fromarray(picture(P, C, px, px / 270, (0, -95))), (X + k * px, Y + 13))
    S.save(out)


def quat(R):
    """row-vector 3x3 -> glTF quaternion x y z w"""
    m = R.T; K = np.array([[m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0], [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0], [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
                           [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m.trace()]]) / 3
    v = np.linalg.eigh(K)[1][:, -1]; return v if v[3] >= 0 else -v


def glb(body, mset, weapon, out, colour):
    m = c.model(body + '.PS2'); n = len(m['parents']); tex, _ = c.texture(body + '.TIM', colour); W = c.pose(m); T = move_table(mset); w = c.model(weapon + '.ps2')
    B = bytearray(); views, acc = [], []

    def ac(a, ty, ct=5126, mm=False):
        a = np.ascontiguousarray(a, {5126: '<f4', 5121: 'u1'}[ct])
        while len(B) % 4: B.append(0)
        views.append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes)); B.extend(a.tobytes())
        acc.append(dict(bufferView=len(views) - 1, componentType=ct, count=len(a), type=ty, **(dict(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist()) if mm else {}))); return len(acc) - 1
    images, mats = [], []
    for k, t in enumerate(tex + [wtexture()]):
        f = io.BytesIO(); Image.fromarray(t).save(f, 'PNG')
        while len(B) % 4: B.append(0)
        views.append(dict(buffer=0, byteOffset=len(B), byteLength=len(f.getvalue()))); B.extend(f.getvalue()); images.append(dict(bufferView=len(views) - 1, mimeType='image/png'))
        mats.append(dict(name=['pal0', 'pal1', 'pal2', 'pal3', 'weapon'][k], alphaMode='MASK', doubleSided=True, pbrMetallicRoughness=dict(baseColorTexture=dict(index=k), metallicFactor=0)))

    def prims(mod, WW, rigid, matbase):
        G = {}
        for b in mod['batches']:
            t = np.array(c.tris(b)).reshape(-1)
            if len(t):
                p, nr = c.skin(b, WW); G.setdefault(b['pal'], []).append((p[t], nr[t], b['uv'][t], b['bones'][t], b['pos'][t][..., 3]))
        R = []
        for pal, L in sorted(G.items()):
            p, nr, uv, bo, wg = (np.concatenate(x) for x in zip(*L)); nr = nr / np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-6); a = dict(POSITION=ac(p, 'VEC3', mm=True), NORMAL=ac(nr, 'VEC3'), TEXCOORD_0=ac(uv, 'VEC2'))
            if not rigid:
                z = np.zeros((len(p), 2)); wg = np.where(wg > 0, wg, 0); wg = wg / wg.sum(1, keepdims=True); a.update(JOINTS_0=ac(np.where(np.concatenate([wg, z], 1) > 0, np.concatenate([bo, z], 1), 0), 'VEC4', 5121), WEIGHTS_0=ac(np.concatenate([wg, z], 1), 'VEC4'))
            R.append(dict(attributes=a, material=pal if not rigid else matbase))
        return R
    meshes = [dict(name=body, primitives=prims(m, W, False, 0)), dict(name=weapon, primitives=prims(w, np.eye(4)[None], True, 4))]
    nodes = [dict(name=f'bone{k:02d}', translation=m['rest'][k, 2].astype(float).tolist(), rotation=quat(c.euler(m['rest'][k, 0])).tolist()) for k in range(n)]
    for k, p in enumerate(m['parents']):
        if p >= 0: nodes[p].setdefault('children', []).append(k)
    hand = 33 if weapon in LEFT else 32; nodes[hand].setdefault('children', []).append(n); nodes += [dict(name=weapon, mesh=1), dict(name=body, mesh=0, skin=0),
                                                                                                    dict(name='root', children=[0, n + 1], rotation=[1, 0, 0, 0], scale=[.01, .01, .01])]
    ibm = np.linalg.inv(W); ibm[:, :3, 3] = 0; ibm[:, 3, 3] = 1; skin = dict(joints=list(range(n)), inverseBindMatrices=ac(ibm.reshape(n, 16), 'MAT4'), skeleton=0); anims = []
    for name, i in (('stand', 0), ('run', 5), ('guard', 6), ('attack1', 0x80), ('attack2', 0x81), ('attack3', 0x82), ('attack4', 0x83), ('charge1', 0x84), ('hit', 0x11), ('blown_away', 0x25), ('die', 0x1B), ('lie', 0x2F)):
        if i not in T: continue
        mo = T[i][0]; L = int(mo['length']); F = np.arange(0, max(L, 2), 2); F = np.append(F[F < L - 1], max(L - 1, 1)); tm = ac(F.astype('f4') / 60, 'SCALAR', mm=True); Q, V = [], []
        for t in F:
            r, v = np.array(m['rest'][:, 0], 'f8'), np.array(m['rest'][:, 2], 'f8'); c.sample(mo, float(t), r, v); Q.append([quat(c.euler(x)) for x in r]); V.append(v)
        Q, V = np.array(Q), np.array(V)
        for t in range(1, len(Q)): Q[t] *= np.where((Q[t] * Q[t - 1]).sum(1, keepdims=True) < 0, -1, 1)
        S, H = [], []
        for k in sorted({x[0] for x in mo['channels'] if x[0] < n}):
            for path, D, ty in (('rotation', Q[:, k], 'VEC4'), ('translation', V[:, k], 'VEC3')):
                S.append(dict(input=tm, output=ac(D, ty))); H.append(dict(sampler=len(S) - 1, target=dict(node=int(k), path=path)))
        anims.append(dict(name=f'{name}_{i:#04x}', samplers=S, channels=H))
    J = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[n + 2])], nodes=nodes, meshes=meshes, skins=[skin], animations=anims, materials=mats, textures=[dict(source=k) for k in range(5)], images=images, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(B))])
    while len(B) % 4: B.append(0)
    J['buffers'][0]['byteLength'] = len(B); j = json.dumps(J).encode(); j += b' ' * (-len(j) % 4)
    Path(out).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(B)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(B), b'BIN\0') + B)
    P = np.concatenate([c.skin(b, W)[0] for b in m['batches']]); print(out, 'height at rest', round(float(P[:, 1].max() - P[:, 1].min()), 1), 'motions', [a['name'] for a in anims])


if __name__ == '__main__':
    kind, body, mset, weapon, out = sys.argv[1:6]; (glb if kind == 'glb' else sheet)(body, mset, weapon, out, int(sys.argv[6]) if len(sys.argv) > 6 else 0)
