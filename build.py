"""video -> badapple.py, a one-line Python file whose only visible content is an apple.
The player (player.py) and both streams hide after it, one byte per Unicode variation selector.

usage: python build.py badapple.mp4 [--crf 38] [--height 270]
"""
import argparse, os, subprocess, sys, tempfile
from player import A, dec, vsize

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('--crf', type=int, default=38); ap.add_argument('--height', type=int, default=270)
a = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(); v, u = os.path.join(tmp, 'v.mp4'), os.path.join(tmp, 'a.m4a')

# psy-rd keeps the "energy" of noise, which only costs bits on flat black-and-white art
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.src, '-an', '-vf', f'scale=-2:{a.height}:flags=lanczos', '-r', '30',
                '-c:v', 'libx264', '-preset', 'veryslow', '-crf', str(a.crf), '-x264-params', 'psy-rd=0.0,psy-rdoq=0',
                '-pix_fmt', 'yuv420p', '-movflags', '+faststart', v], check=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.src, '-vn', '-ac', '1', '-ar', '44100', '-c:a', 'aac', '-b:a', '32k', '-movflags', '+faststart', u], check=True)
VID, AUD = (open(p, 'rb').read() for p in (v, u))
w, h = vsize(v)


def enc(data):                          # 54 bytes -> 55 base-235 digits, all legal inside a string literal
    data += bytes(-len(data) % 54); o = bytearray()
    for i in range(0, len(data), 54):
        v = int.from_bytes(data[i:i + 54], 'big')
        for _ in range(55): v, r = divmod(v, 235); o.append(A[r])
    return o.decode('latin-1')


ev, eu = enc(VID), enc(AUD)
assert (dec(ev, len(VID)), dec(eu, len(AUD))) == (VID, AUD), 'stream packing does not round-trip'

# The hidden program is Python source, so its bytes have to survive being parsed. A latin-1 coding cookie lets the
# streams sit in string literals as any of 235 byte values; the rest is player.py, which has to stay ASCII for that.
source = open(os.path.join(here, 'player.py'), 'rb').read().replace(b'\r\n', b'\n')
assert max(source) < 128, 'player.py must stay ASCII'
prog = ('# -*- coding: latin-1 -*-\nV=\'%s\'\nU=\'%s\'\nNV=%d\nNU=%d\nAR=%d/%d\n' % (ev, eu, len(VID), len(AUD), w, h)).encode('latin-1') + source
assert max(prog) < 240                    # so every byte becomes a real variation selector: 0-15 -> U+FE00..FE0F, 16-239 -> U+E0110..E01EF
apple = '\U0001f34e' + ''.join(chr(0xFE00 + c) if c < 16 else chr(0xE0100 + c) for c in prog)
assert apple.encode('u32')[8::4] == prog
out = os.path.join(here, 'badapple.py')
open(out, 'wb').write(('exec("' + apple + '".encode(\'u32\')[8::4])\n').encode('utf-8-sig'))
subprocess.run([sys.executable, out, '--selftest'], check=True)
print(f'{out}: {os.path.getsize(out) / 1e6:.1f} MB, one line: exec("apple".encode(\'u32\')[8::4]) - '
      f'video {w}x{h} {len(VID) / 1e3:.0f} KB, audio {len(AUD) / 1e3:.0f} KB, player {len(source) / 1e3:.1f} KB')
