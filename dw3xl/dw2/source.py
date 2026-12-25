"""Where the converter finds things: DW2's files (make.py takes them off the player's own disc), and the Dynasty Warriors 3: Xtreme Legends disc
Install.cmd was given. Nothing of either game comes with this program."""
import os
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
GAME = KIT / 'ps2-web-recomp/games/dw3xl'
WORK = Path(os.environ.get('DW2_WORK') or GAME / 'dw2disc')      # what make.py takes off the DW2 disc
XL_PROGRAM = GAME / 'disc/SLUS_206.17'
OUT = GAME / 'dw2stages.bin'


def disc(name, env):
    """a disc image Install.cmd has noted (kit/<name>), or the one the environment names"""
    p = os.environ.get(env)
    if not p and (KIT / 'kit' / name).exists(): p = (KIT / 'kit' / name).read_text(encoding='ascii').split('\n')[0].strip()
    return p or ''


XL_DISC = disc('disc_path.txt', 'DW3XL_DISC')
DW3_DISC = disc('original_disc_path.txt', 'DW3_DISC')
