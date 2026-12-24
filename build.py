"""video -> badapple.py, a one-line Python file whose only visible content is an apple.
The player (player.py) and both streams hide after it, one byte per Unicode variation selector.

usage: python build.py bad_apple_1080p.mp4 [--height 720] [--crf 39] [--crop auto]
"""
import argparse, os, shutil, subprocess, sys, tempfile
from player import A, dec, vsize

ap = argparse.ArgumentParser()
ap.add_argument('src')
ap.add_argument('--crf', type=int, default=39)
ap.add_argument('--height', type=int, default=720)
ap.add_argument('--crop', default='auto', help='auto, none, or W:H:X:Y')
ap.add_argument('--audio-bitrate', default='20k')
a = ap.parse_args()
here = os.path.dirname(os.path.abspath(__file__))


def detect_crop(path, mode):
    if mode == 'none': return None
    if mode != 'auto': return mode
    sw, sh = vsize(path)
    if sw / sh <= 4 / 3 + 0.05: return None
    cw = round(sh * 4 / 3) & ~1
    cx = (sw - cw) // 2
    if cx < 8: return None
    # Verify outer left/right pillarbox strips are pure black on a bright early frame
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-ss', '5', '-i', path, '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
        capture_output=True, check=True,
    ).stdout
    if len(raw) != sw * sh: return None
    margin = max(1, cx - 4)
    for y in range(0, sh, max(1, sh // 24)):
        row = raw[y * sw:(y + 1) * sw]
        if max(row[:margin]) > 16 or max(row[sw - margin:]) > 16:
            return None
    return f'{cw}:{sh}:{cx}:0'


crop = detect_crop(a.src, a.crop)
vf = []
if crop: vf.append(f'crop={crop}')
vf.append(f'scale=-2:{a.height}:flags=lanczos,format=gray,format=yuv420p')

tmp = tempfile.mkdtemp()
v, u = os.path.join(tmp, 'v.mp4'), os.path.join(tmp, 'a.opus')
try:
    # Monochrome silhouette tuning: zero psy-rd/aq-mode avoids wasting bits on flat black/white blocks
    subprocess.run([
        'ffmpeg', '-v', 'error', '-y', '-i', a.src, '-an', '-vf', ','.join(vf), '-r', '30',
        '-c:v', 'libx264', '-preset', 'veryslow', '-crf', str(a.crf),
        '-x264-params', 'keyint=300:min-keyint=30:bframes=8:psy-rd=0.0,0.0',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', v,
    ], check=True)
    subprocess.run([
        'ffmpeg', '-v', 'error', '-y', '-i', a.src, '-vn', '-ac', '1', '-ar', '48000',
        '-c:a', 'libopus', '-b:a', a.audio_bitrate, u,
    ], check=True)
    VID, AUD = (open(p, 'rb').read() for p in (v, u))
    w, h = vsize(v)
finally:
    shutil.rmtree(tmp, ignore_errors=True)


def enc(data):                          # 54 bytes -> 55 base-235 digits, all legal inside a string literal
    data += bytes(-len(data) % 54); o = bytearray()
    for i in range(0, len(data), 54):
        val = int.from_bytes(data[i:i + 54], 'big')
        for _ in range(55): val, r = divmod(val, 235); o.append(A[r])
    return o.decode('latin-1')


ev, eu = enc(VID), enc(AUD)
assert (dec(ev, len(VID)), dec(eu, len(AUD))) == (VID, AUD), 'stream packing does not round-trip'

# Hidden program is Python source parsed as latin-1; player.py must stay pure ASCII.
source = open(os.path.join(here, 'player.py'), 'rb').read().replace(b'\r\n', b'\n')
assert max(source) < 128, 'player.py must stay ASCII'
prog = (
    '# -*- coding: latin-1 -*-\nV=\'%s\'\nU=\'%s\'\nNV=%d\nNU=%d\nVW=%d\nVH=%d\nAR=%d/%d\n'
    % (ev, eu, len(VID), len(AUD), w, h, w, h)
).encode('latin-1') + source
assert max(prog) < 240                  # every byte maps to a real variation selector: U+FE00..FE0F / U+E0110..E01EF
apple = '\U0001f34e' + ''.join(chr(0xFE00 + c) if c < 16 else chr(0xE0100 + c) for c in prog)
assert apple.encode('u32')[8::4] == prog
out = os.path.join(here, 'badapple.py')
open(out, 'wb').write(('exec("' + apple + '".encode(\'u32\')[8::4])\n').encode('utf-8-sig'))
subprocess.run([sys.executable, out, '--selftest'], check=True)
print(
    f'{out}: {os.path.getsize(out) / 1e6:.2f} MB, one line: exec("apple".encode(\'u32\')[8::4]) - '
    f'video {w}x{h} {len(VID) / 1e3:.0f} KB (crop={crop or "none"}), '
    f'audio {len(AUD) / 1e3:.0f} KB, player {len(source) / 1e3:.1f} KB'
)
