"""Where the converter finds things: DW2's files (make.py takes them off the player's own disc), and the Dynasty Warriors 3: Xtreme Legends disc
Install.cmd was given. Nothing of either game comes with this program."""
import os, struct
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
GAME = KIT / 'ps2-web-recomp/games/dw3xl'
WORK = Path(os.environ.get('DW2_WORK') or GAME / 'dw2disc')      # what make.py takes off the DW2 disc
XL_PROGRAM = Path(os.environ.get('DW3XL_PROGRAM') or GAME / 'disc/SLUS_206.17')
OUT = Path(os.environ.get('DW2_OUT') or GAME / 'dw2stages.bin')


def disc(name, env):
    """a disc image Install.cmd has noted (kit/<name>), or the one the environment names"""
    p = os.environ.get(env)
    if not p and (KIT / 'kit' / name).exists(): p = (KIT / 'kit' / name).read_text(encoding='ascii').split('\n')[0].strip()
    return p or ''


XL_DISC = disc('disc_path.txt', 'DW3XL_DISC')
DW3_DISC = disc('original_disc_path.txt', 'DW3_DISC')


class Parts:
    """The parts of a disc image the setup window took off it (launcher/src/discs.cpp, take; which ones: pieces.txt), read as if it were the image."""
    def __init__(self, path):
        self.f = open(path, 'rb'); n, = struct.unpack('<I', self.f.read(12)[8:]); at = 12 + 8 * n; self.parts = {}; self.at = 0
        for sector, many in struct.iter_unpack('<II', self.f.read(8 * n)):
            for i in range(many): self.parts[sector + i] = at + 2048 * i
            at += 2048 * many

    def seek(self, at): self.at = at

    def read(self, size):
        out = bytearray()
        while size > 0:
            sector, skip = divmod(self.at, 2048); n = min(2048 - skip, size)
            if sector not in self.parts: raise SystemExit(f'sector {sector} was not taken off the disc')
            self.f.seek(self.parts[sector] + skip); out += self.f.read(n); self.at += n; size -= n
        return bytes(out)


class Noted:
    """notes which sectors are read, for pieces.txt (make_pieces.py)"""
    def __init__(self, path, name): self.f = open(path, 'rb'); self.name = name; self.at = 0
    def seek(self, at): self.at = at

    def read(self, size):
        self.f.seek(self.at); d = self.f.read(size)
        if size:
            with open(f"{os.environ['DW2_NOTE']}.{os.getpid()}", 'a') as t: t.write(f'{self.name} {self.at // 2048} {(self.at + size + 2047) // 2048 - self.at // 2048}\n')
        self.at += size; return d


def image(path, name):
    if os.environ.get('DW2_NOTE'): return Noted(path, name)
    f = open(path, 'rb')
    if f.read(8) == b'DW2PARTS': return Parts(path)
    f.seek(0); return f
