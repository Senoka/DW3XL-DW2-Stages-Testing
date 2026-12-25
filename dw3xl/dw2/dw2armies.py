"""Readers for DW2's armies: .ub0/.ub1 squads, unit table, gates, route grids, minimap. See dw2-armies.md.
Run it to write dw2-armies/squads.csv (every squad of all 8 stages) and dw2-armies/units.csv."""
import csv
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import dw2stage as d

_elf = (d.ROOT / 'assets/disc/SLUS_200.79').read_bytes()
_o, _n = struct.unpack_from('<I', _elf, 0x1C)[0], struct.unpack_from('<H', _elf, 0x2C)[0]
_seg = [struct.unpack_from('<5I', _elf, _o + i * 32) for i in range(_n)]


def elf(a, n):
    """n bytes at a program address."""
    for t, o, v, _, f in _seg:
        if t == 1 and v <= a < v + f: return _elf[o + a - v:o + a - v + n]


WEAPON = {14: 'bow', 15: 'crossbow', 16: 'sword', 17: 'sword', 18: 'sword', 19: 'sword', 20: 'spear', 21: 'spear', 22: 'halberd', 23: 'halberd'}
ROLE = {0: 'player', 1: 'commander', 2: 'sub-commander', 3: 'officer', 4: 'gate/guard captain', 5: 'squad leader', 6: 'squad (comes back)'}
ORDER = {1: 'attack enemy #target', 2: 'hold until enemy #target falls', 3: 'follow ally #target', 4: 'fixed post', 5: 'gate captain', 6: 'attack enemy #target, hits harder', 7: 'guard', 8: 'guard'}


def unit(i):
    """unit_data_table 0x341E90 row, name table 0x3686A0."""
    r = elf(0x341E90 + i * 7, 7); p = struct.unpack('<I', elf(0x3686A0 + r[0] * 4, 4))[0]; s = elf(p, 48) if p else None
    return dict(id=i, name=s.split(b'\0')[0].decode('latin1') if s else '', body=r[2], colour=r[3], bank=r[4], weapon=WEAPON.get(r[4], 'own' if i < 28 else '?'))


def squads(stage, side):
    """side 0 = .ub0, 1 = .ub1. 255 records; those without men are left out. target / leader are record numbers."""
    b = d.read(stage, f'ub{side}'); out = []
    for i in range(255):
        r = b[i * 32:i * 32 + 32]; x, z = struct.unpack_from('<HH', r); hp, delay, score = (struct.unpack_from('<H', r, o)[0] for o in (8, 24, 26))
        if not hp or not r[14]: continue
        out.append(dict(rec=i, x=x * 100, z=z * 100, turn=r[4], dest=(r[5] >> 4, r[5] & 15), home=(r[6] >> 4, r[6] & 15), b7=r[7], hp=hp, unit=r[10], troop=r[11],
                        attack=r[12], defence=r[13], men=r[14], leader=r[15], role=r[16], kind=r[17], order=r[18], appear=r[19], b20=r[20], target=r[21], b22=r[22],
                        ai_low=r[23] & 15, ai_high=r[23] >> 4, delay=delay, score=score))
    return out


def gates(stage):
    """scenario_data 0x36EB00 + stage * 0x110: gates that open when their captain falls. wall = [row][column] in .sb."""
    b = elf(0x36EB00 + stage * 0x110, 0x110); out = []
    for i in range(b[2]):
        x, z = struct.unpack_from('<hh', b, 4 + 4 * i); s, cap, wx, wz, msg, fl = b[0x1C + 6 * i:0x22 + 6 * i]
        if fl: out.append(dict(x=x * 100, z=z * 100, open_for_side=s, captain=cap, wall=(wx, wz), message=msg, flag=fl - 10))
    return out


def bases(stage):
    """(blocks each side holds at the start: .sb 0x10 side 0, 0x20 side 1), (reinforcement points: home blocks of gate captains, order 5)."""
    w = d.al(stage)['wall']
    g = [dict(side=s, rec=q['rec'], unit=q['unit'], block=q['home'], x=q['x'], z=q['z'], appear=q['appear']) for s in (0, 1) for q in squads(stage, s) if q['order'] == 5]
    return [dict(block=(x, z), bits=int(w[2 * x + 1, 2 * z + 1]) & 0x30) for x in range(16) for z in range(16) if w[2 * x + 1, 2 * z + 1] & 0x30], g


MOVER = 'door_cw door_ccw slide_h slide_v bridge falling up_down broken connected appear vanish ship'.split()


def movers(stage):
    """Everything that moves: SetCobj2Others 255F48. Rows of .cob with moving = 1 or 6; type and event flag come from the first drawn .gob with the
    same number, or from the .cob itself when no .gob has it. gob / cob = row numbers in the files."""
    first, out = {}, []
    for i, g in enumerate(d.gob(stage)):
        if g['sid'] == -1 and g['pid'] == -1 and not g['flags'] & 1: first.setdefault(int(g['cob']), (i, g))
    for ci, c in enumerate(d.cob(stage)[0]):
        if c['moving'] not in (1, 6): continue
        i, g = first.get(c['ident'], (None, None)); t, f = (int(g['sub']), int(g['b17'])) if g is not None else (c['u11'], c['u10'])
        out.append(dict(flag=f, type=MOVER[t], gob=i, cob=ci, pos=[float(v) for v in c['pos']], solid_at_start=c['moving'] == 1 and t != 5,
                        links=(int(g['b15']), int(g['b22']), int(g['b23'])) if g is not None else None))
    return out


def water_settings(stage):
    """3 layers of (du, dv a frame, alpha 0..128). Table 0x350280; init_water_object 227598."""
    f = struct.unpack('<9f', elf(0x350280 + stage * 36, 36)); return [f[i:i + 3] for i in (0, 3, 6)]


def map_pixel(x, z):
    """World -> pixel in the 160 x 160 picture MAP/<name>.tim (x right, z down)."""
    return x * 1.975 / 1000 + 1, z * 1.975 / 1000 + 1


if __name__ == '__main__':
    out = Path(__file__).parent / 'dw2-armies'; out.mkdir(exist_ok=True); U = [unit(i) for i in range(256)]
    with open(out / 'units.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, U[0].keys()); w.writeheader(); w.writerows(U)
    R = []
    for st in range(8):
        for s in (0, 1):
            for q in squads(st, s):
                R.append(dict(stage=st, side=s, name=U[q['unit']]['name'], weapon=U[q['unit']]['weapon'], troop_name=U[q['troop']]['name'], troop_weapon=U[q['troop']]['weapon'],
                              role_text=ROLE.get(q['role'], ''), order_text=ORDER.get(q['order'], ''), **q))
    with open(out / 'squads.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, R[0].keys()); w.writeheader(); w.writerows(R)
    print(len(R), 'squads')
