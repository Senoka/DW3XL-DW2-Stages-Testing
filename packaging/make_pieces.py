"""Notes which sectors of the two discs the converter reads: python make_pieces.py <Dynasty Warriors 2 image> <Xtreme Legends image> <the disc's own SLUS_206.17>

Writes dw3xl/dw2/pieces.txt, lines of "<xl or dw2> <first sector> <sectors>": places only, nothing of a game. Run it again when
the converter reads something new. The setup window takes these sectors off the player's images, whatever kind those are.
"""
import glob
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CONVERT = os.path.join(os.path.dirname(HERE), 'dw3xl', 'dw2')
with tempfile.TemporaryDirectory() as t:
    env = dict(os.environ, DW2_NOTE=t + '/note', DW2_WORK=t + '/files', DW2_OUT=t + '/out.bin', DW3XL_DISC=sys.argv[2], DW3XL_PROGRAM=sys.argv[3])
    subprocess.run([sys.executable, '-W', 'ignore', CONVERT + '/make.py', sys.argv[1]], check=True, env=env)
    read = {'xl': set(), 'dw2': set()}
    for path in glob.glob(t + '/note.*'):
        for line in open(path):
            name, first, many = line.split()
            read[name].update(range(int(first), int(first) + int(many)))
with open(CONVERT + '/pieces.txt', 'w', newline='\n') as f:
    for name in ('xl', 'dw2'):
        s = sorted(read[name])
        begin = [x for i, x in enumerate(s) if not i or s[i - 1] != x - 1]
        end = [x for i, x in enumerate(s) if i + 1 == len(s) or s[i + 1] != x + 1]
        for a, b in zip(begin, end):
            f.write('%s %d %d\n' % (name, a, b - a + 1))
        print(name, len(begin), 'pieces,', len(s) * 2048 / 1e6, 'MB')
