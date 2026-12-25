"""Collects what the setup needs to make the Dynasty Warriors 2 battlefields on the player's PC, into <out> (the package's game\\dw2).

  python make_dw2.py <out>

  python/      a small Python with numpy and Pillow, from the one that runs this script: what the converter loads, and Python's own library
  convert/dw2  the converter (dw3xl/dw2)
  pieces.txt   which sectors of the two discs it reads (make_pieces.py): the setup window takes those off the player's images
  id.txt       changes when any of this does: the battlefields are then made again

Nothing of any game goes in.
"""
import hashlib
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONVERT = os.path.join(os.path.dirname(HERE), 'dw3xl', 'dw2')
out = os.path.abspath(sys.argv[1])
HOME = sys.base_prefix
if os.path.isdir(out):
    shutil.rmtree(out)


def copy(source, *name):
    target = os.path.join(out, *name)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copyfile(source, target)


for name in sorted(os.listdir(CONVERT)):
    if name.endswith('.py') or name == 'dw2files.txt':
        copy(os.path.join(CONVERT, name), 'convert', 'dw2', name)
copy(os.path.join(CONVERT, 'pieces.txt'), 'pieces.txt')

# What the converter loads: asked of Python itself, by loading all of it.
ask = r'''
import sys
sys.argv = ['x']
import numpy, numpy.linalg, numpy.fft, numpy.random, PIL.Image, PIL.ImageDraw, PIL.ImageFilter, PIL.PngImagePlugin, PIL._imaging
import csv, collections, concurrent.futures.process, hashlib, io, json, math, multiprocessing, multiprocessing.connection, multiprocessing.popen_spawn_win32, multiprocessing.pool, multiprocessing.queues
import multiprocessing.reduction, multiprocessing.resource_sharer, multiprocessing.spawn, multiprocessing.synchronize, pathlib, queue, runpy, socket, struct, subprocess, tempfile, traceback, zlib
import encodings.ascii, encodings.cp1252, encodings.latin_1, encodings.utf_8, encodings.utf_8_sig, encodings.cp437, encodings.mbcs, encodings.idna, encodings.utf_16_le
for m in list(sys.modules.values()):
    f = getattr(m, '__file__', None)
    if f: print(f)
'''
found = subprocess.run([sys.executable, '-X', 'frozen_modules=off', '-c', ask], capture_output=True, text=True, check=True).stdout.split('\n')
import numpy
import PIL
site = [os.path.dirname(os.path.dirname(os.path.abspath(m.__file__))) for m in (numpy, PIL)]
lib, dlls = os.path.join(HOME, 'Lib'), os.path.join(HOME, 'DLLs')
for path in sorted({os.path.abspath(p) for p in found if p.strip()}):
    if os.path.basename(path) in ('_hashlib.pyd', '_wmi.pyd'):   # (they need more libraries, and nothing here needs them)
        continue
    for root, to in [(s, 'site') for s in site] + [(dlls, ''), (lib, 'lib')]:
        if path.lower().startswith(root.lower() + os.sep):
            copy(path, 'python', *([to] if to else []), *os.path.relpath(path, root).split(os.sep))
            break
    else:
        sys.exit('from an unexpected place: ' + path)
# (Python loads some of its own library only when it comes to it: all of that goes along, without its tests and windows)
for at, folders, names in os.walk(lib):
    folders[:] = sorted(f for f in folders if f not in ('__pycache__', 'site-packages', 'test', 'tests', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'pydoc_data', 'venv', 'lib2to3', '_pyrepl', '__phello__'))
    for name in names:
        if name.endswith('.py'):
            copy(os.path.join(at, name), 'python', 'lib', *os.path.relpath(os.path.join(at, name), lib).split(os.sep))
for package, s in (('numpy', site[0]), ('PIL', site[1])):   # (the same with these two)
    for at, folders, names in os.walk(os.path.join(s, package)):
        folders[:] = sorted(f for f in folders if f not in ('__pycache__', 'tests', 'f2py', 'include', '_pyinstaller', 'typing', 'testing'))
        for name in names:
            if name.endswith(('.py', '.pyd')) and not name.startswith(('_imagingtk', '_avif', '_webp', '_multiarray_tests', '_operand_flag', '_rational_tests', '_struct_ufunc', '_umath_tests')):
                copy(os.path.join(at, name), 'python', 'site', *os.path.relpath(os.path.join(at, name), s).split(os.sep))
for name in ('python.exe', 'python3.dll', 'python%d%d.dll' % sys.version_info[:2], 'vcruntime140.dll', 'vcruntime140_1.dll'):
    copy(os.path.join(HOME, name), 'python', name)
copy(os.path.join(dlls, 'libffi-8.dll'), 'python', 'libffi-8.dll')   # (_ctypes.pyd)
for folder in ('numpy.libs', 'pillow.libs'):   # libraries these two load, where they have any
    for s in set(site):
        if os.path.isdir(os.path.join(s, folder)):
            for name in os.listdir(os.path.join(s, folder)):
                if name.endswith('.dll'):
                    copy(os.path.join(s, folder, name), 'python', 'site', folder, name)
# Only its own folders, and nothing of a Python the player has.
open(os.path.join(out, 'python', 'python%d%d._pth' % sys.version_info[:2]), 'w', newline='\r\n').write('.\nlib\nsite\n')

# Licences.
copy(os.path.join(HOME, 'LICENSE.txt'), 'python', 'LICENSE-Python.txt')
for s in set(site):
    for folder in os.listdir(s):
        if folder.lower().startswith(('numpy-', 'pillow-')) and folder.endswith('.dist-info'):
            for at, _, names in os.walk(os.path.join(s, folder)):
                for name in names:
                    if name.upper().startswith(('LICENSE', 'LICENCE', 'COPYING', 'NOTICE')):
                        rel = os.path.relpath(os.path.join(at, name), os.path.join(s, folder)).replace(os.sep, '-')
                        copy(os.path.join(at, name), 'python', 'licenses', folder.split('-')[0].lower() + '-' + (rel if '.' in name else rel + '.txt'))

digest = hashlib.sha256()
size = count = 0
for at, folders, names in os.walk(out):
    folders.sort()
    for name in sorted(names):
        data = open(os.path.join(at, name), 'rb').read()
        size, count = size + len(data), count + 1
        digest.update(name.encode() + hashlib.sha256(data).digest())
open(os.path.join(out, 'id.txt'), 'w', newline='\n').write(digest.hexdigest() + '\n')
print('%d files, %.0f MB to make the Dynasty Warriors 2 battlefields with' % (count, size / 1e6))
