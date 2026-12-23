"""Terminal video player, written to be hidden: build.py copies this file verbatim behind the two streams in
badapple.py. That copy is read as latin-1, so keep this file pure ASCII (other characters go in as \\u escapes)
and stdlib-only: it is the only thing the viewer runs.

    python player.py movie.mp4     play any video file without building anything
    python player.py --selftest    exercise the renderer
"""
import os, re, shutil, subprocess as P, sys, tempfile, threading, time

FPS, CONTRAST = 30, 1.5    # the art has soft motion-blurred edges; this keeps them crisp at terminal resolution
CELL = 2                   # a terminal cell is about twice as tall as it is wide; this sets the grid that keeps the aspect ratio
G = ' \u2598\u259d\u2580\u2596\u258c\u259e\u259b\u2597\u259a\u2590\u259c\u2584\u2599\u259f\u2588'     # quadrant blocks; index = TL | TR<<1 | BL<<2 | BR<<3

# The hidden streams sit in string literals as base-235 digits: every byte but NUL, LF, CR, quote and backslash.
A = bytes(c for c in range(1, 240) if c not in (10, 13, 39, 92)); R = [0] * 256
for i, c in enumerate(A): R[c] = i


def dec(s, n):                          # 55 base-235 digits <-> 54 bytes
    s = s.encode('latin-1'); b = bytearray()
    for i in range(0, len(s), 55):
        v = 0
        for c in reversed(s[i:i + 55]): v = v * 235 + R[c]
        b += v.to_bytes(54, 'big')
    return bytes(b[:n])


def vsize(path):
    """(width, height) of the video track in a file."""
    w, h = P.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path],
                 stdin=P.DEVNULL, capture_output=True, text=True, check=True).stdout.strip().split(',')
    return int(w), int(h)


if 'V' in globals():                    # inside badapple.py: the streams and AR were written in front of this file
    V, U = dec(V, NV), dec(U, NU)
elif __name__ == '__main__' and any(os.path.isfile(a) for a in sys.argv[1:]):     # python player.py movie.mp4
    src = next(a for a in sys.argv[1:] if os.path.isfile(a))
    V = U = open(src, 'rb').read()
    AR = vsize(src)[0] / vsize(src)[1]


def pick_mode():
    """0: two colours per cell with quadrant blocks (the font needs U+2596..U+259F), 1: one colour per cell half with
    the basic half blocks (every console font has them), 2: one colour per cell."""
    if '--plain' in sys.argv: return 2
    if '--half' in sys.argv: return 1
    if '--quad' in sys.argv or sys.platform != 'win32' or 'WT_SESSION' in os.environ or 'TERM_PROGRAM' in os.environ: return 0
    return 1             # a legacy Windows console: fonts like Consolas or NSimSun have the half blocks but not the quadrants


def make(w, h, top, left, mode=0):
    """2x2 video pixels per cell (see pick_mode). draw(frame) returns what changed since the previous frame."""
    W3, cells, memo, pf = 6 * w, [0] * (w * h), {}, [b'']

    def run(base, y, s, e):
        o = ['\x1b[%d;%dH' % (top + y + 1, left + s + 1)]; lf = lb = -1
        for v in cells[base + s:base + e + 1]:
            fg, bg = v >> 28, v >> 4 & 0xFFFFFF
            if fg != lf: o.append('\x1b[38;2;%d;%d;%dm' % (fg >> 16, fg >> 8 & 255, fg & 255)); lf = fg
            if bg != lb: o.append('\x1b[48;2;%d;%d;%dm' % (bg >> 16, bg >> 8 & 255, bg & 255)); lb = bg
            o.append(G[v & 15])
        return ''.join(o)

    def draw(f):
        out, prev = [], pf[0]
        for y in range(h):
            i = 2 * W3 * y
            if f[i:i + 2 * W3] == prev[i:i + 2 * W3]: continue           # nothing moved in this cell row
            a, b, base, ch = f[i:i + W3], f[i + W3:i + 2 * W3], y * w, []
            for x in range(w):
                x6 = 6 * x; p = a[x6:x6 + 6]; q = b[x6:x6 + 6]
                c = memo.get(p) if q == p else None
                if c is None:
                    r0, g0, b0, r1, g1, b1 = p; r2, g2, b2, r3, g3, b3 = q
                    if mode == 2:              # one colour per cell, painted as the background of a blank
                        c = ((r0 + r1 + r2 + r3) // 4 << 16 | (g0 + g1 + g2 + g3) // 4 << 8 | (b0 + b1 + b2 + b3) // 4) << 4
                    elif r0 == r1 == r2 == r3 and g0 == g1 == g2 == g3 and b0 == b1 == b2 == b3:
                        c = (r0 << 16 | g0 << 8 | b0) * 0x10000010 | 15
                    elif mode == 1:            # one colour per cell half, the lower one as the background
                        hi = (r0 + r1) // 2 << 16 | (g0 + g1) // 2 << 8 | (b0 + b1) // 2; lo = (r2 + r3) // 2 << 16 | (g2 + g3) // 2 << 8 | (b2 + b3) // 2
                        c = hi * 0x10000010 | 15 if hi == lo else hi << 28 | lo << 4 | 3
                    else:                     # split at the mean luma: bright quadrants = fg, rest = bg
                        l0, l1, l2, l3 = r0 + 2 * g0 + b0, r1 + 2 * g1 + b1, r2 + 2 * g2 + b2, r3 + 2 * g3 + b3
                        m = (l0 + l1 + l2 + l3) >> 2            # floored: a non-flat cell always has a bright and a dark quadrant
                        k = R = Gr = B = n = 0
                        if l0 > m: k, R, Gr, B, n = 1, r0, g0, b0, 1
                        if l1 > m: k |= 2; R += r1; Gr += g1; B += b1; n += 1
                        if l2 > m: k |= 4; R += r2; Gr += g2; B += b2; n += 1
                        if l3 > m: k |= 8; R += r3; Gr += g3; B += b3; n += 1
                        if not n:              # equal luma across distinct hues: average into a flat cell
                            c = ((r0 + r1 + r2 + r3) // 4 << 16 | (g0 + g1 + g2 + g3) // 4 << 8 | (b0 + b1 + b2 + b3) // 4) * 0x10000010 | 15
                        else:
                            fg = R // n << 16 | Gr // n << 8 | B // n
                            bg = (r0 + r1 + r2 + r3 - R) // (4 - n) << 16 | (g0 + g1 + g2 + g3 - Gr) // (4 - n) << 8 | (b0 + b1 + b2 + b3 - B) // (4 - n)
                            c = fg << 28 | bg << 4 | k
                    if q == p and len(memo) < 1 << 16: memo[p] = c
                j = base + x
                if c != cells[j]: cells[j] = c; ch.append(x)
            if ch:
                s = e = ch[0]
                for x in ch[1:]:
                    if x - e > 3: out.append(run(base, y, s, e)); s = x
                    e = x
                out.append(run(base, y, s, e))
        pf[0] = f
        return ''.join(out)
    return draw, cells


def vt_on():                     # legacy conhost needs a nudge; Windows Terminal, mintty and pipes cope already
    if sys.platform == 'win32':
        import ctypes
        k, m = ctypes.windll.kernel32, ctypes.c_uint()
        if k.GetConsoleMode(k.GetStdHandle(-11), ctypes.byref(m)): k.SetConsoleMode(k.GetStdHandle(-11), m.value | 4)


def termsize():
    try: return os.get_terminal_size(sys.__stdout__.fileno())
    except OSError:              # stdout is a pipe (mintty, tmux...): ask the terminal itself
        if sys.platform != 'win32':
            import select
            sys.stdout.buffer.write(b'\x1b[18t'); sys.stdout.buffer.flush()
            data = os.read(0, 64) if select.select([0], [], [], .05)[0] else b''
        else:
            q = []
            def listen():
                try: q.append(os.read(0, 64))
                except Exception: pass
            threading.Thread(target=listen, daemon=True).start()
            sys.stdout.buffer.write(b'\x1b[18t'); sys.stdout.buffer.flush(); time.sleep(.05)
            data = q[0] if q else b''
        m = re.search(rb'\x1b\[8;(\d+);(\d+)t', data)
        return os.terminal_size((int(m[2]), int(m[1]))) if m else shutil.get_terminal_size()


def block_width():
    """Columns a block character takes in this terminal: 1, 2 (CJK-locale terminals draw them wide) or 0 if it keeps quiet."""
    if not sys.stdin.isatty(): return 0
    o = sys.stdout.buffer
    if sys.platform == 'win32':          # the answer arrives as if typed: ESC [ 1 ; 2 R
        import msvcrt
        o.write(b'\x1b[1;1H\xe2\x96\x88\x1b[6n'); o.flush()   # a full block, then "where is the cursor?"
        r = ''
        for _ in range(60):
            if msvcrt.kbhit():
                r += msvcrt.getwch()
                if r.endswith('R'): break
            else: time.sleep(.005)
    else:
        import select, termios
        t = termios.tcgetattr(0); r = ''
        try:
            termios.tcsetattr(0, termios.TCSANOW, [t[0], t[1], t[2], t[3] & ~(termios.ICANON | termios.ECHO), *t[4:]])
            o.write(b'\x1b[1;1H\xe2\x96\x88\x1b[6n'); o.flush()
            for _ in range(60):
                if select.select([0], [], [], .005)[0]: r += os.read(0, 32).decode('latin-1')
                if 'R' in r: break
        finally: termios.tcsetattr(0, termios.TCSANOW, t)
    o.write(b'\x1b[1;1H  \x1b[1;1H'); o.flush()
    m = re.search(r'1;(\d+)R', r)
    return int(m[1]) - 1 if m else 0


def sink(path):
    """Start the soundtrack. Returns (clock in seconds, stop, clock_freezes_at_end)."""
    if sys.platform == 'win32':  # ffmpeg decodes to PCM, waveOut plays it; the clock is the sample being heard
        import ctypes as C, struct
        from ctypes import wintypes as W
        sr = 44100
        pcm = P.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vn', '-f', 's16le', '-ac', '1', '-ar', str(sr), '-'], stdin=P.DEVNULL, capture_output=True, check=True).stdout

        class F(C.Structure): _fields_ = [('tag', W.WORD), ('ch', W.WORD), ('rate', W.DWORD), ('bps', W.DWORD), ('align', W.WORD), ('bits', W.WORD), ('extra', W.WORD)]
        class H(C.Structure): _fields_ = [('data', C.c_void_p), ('len', W.DWORD), ('recorded', W.DWORD), ('user', C.c_void_p), ('flags', W.DWORD), ('loops', W.DWORD), ('next', C.c_void_p), ('reserved', C.c_void_p)]
        m, buf, h, t = C.windll.winmm, C.create_string_buffer(pcm), C.c_void_p(), C.create_string_buffer(32)
        hd = H(C.cast(buf, C.c_void_p), len(pcm), 0, None, 0, 0, None, None)
        if m.waveOutOpen(C.byref(h), -1, C.byref(F(1, 1, sr, 2 * sr, 2, 16, 0)), 0, 0, 0): raise OSError('no wave-out device')
        m.waveOutPrepareHeader(h, C.byref(hd), C.sizeof(hd)); m.waveOutWrite(h, C.byref(hd), C.sizeof(hd))

        def raw():
            struct.pack_into('<I', t, 0, 2); m.waveOutGetPosition(h, t, 32)
            return struct.unpack_from('<II', t.raw)[1]

        # the unit label can't be trusted (current Windows reports samples as TIME_BYTES and bytes as type 4), so a
        # background thread measures the rate once and picks the unit it matches; until then the wall clock is used
        unit = []; t0 = time.perf_counter()

        def calibrate():
            w0 = time.perf_counter()
            while raw() == 0 and time.perf_counter() - w0 < 1.5: time.sleep(.01)
            time.sleep(.03)                                      # skip the start-up jump
            a, w = raw(), time.perf_counter(); time.sleep(.1)
            rate = (raw() - a) / max(time.perf_counter() - w, 1e-6)
            if rate > 100: unit.append(sr if abs(rate / sr - 1) < .3 else 1e3 if abs(rate - 1e3) < 300 else 2 * sr)

        threading.Thread(target=calibrate, daemon=True).start()

        def stop(): m.waveOutReset(h); m.waveOutUnprepareHeader(h, C.byref(hd), C.sizeof(hd)); m.waveOutClose(h)
        stop.pcm = buf                              # the device plays straight from this buffer: keep it alive
        end = len(pcm) / (2 * sr)

        def clock():
            t = raw() / unit[0] if unit else time.perf_counter() - t0
            return 1e9 if t >= end - .01 else t     # past the last sample the position freezes: say the track is over instead
        return clock, stop, True
    if sys.platform == 'darwin':  # AVAudioPlayer called through the Objective-C runtime, straight from Apple's documentation
        try:
            import ctypes as C
            objc = C.CDLL('/usr/lib/libobjc.A.dylib'); C.CDLL('/System/Library/Frameworks/AVFoundation.framework/AVFoundation')
            sel, msg = objc.sel_registerName, objc.objc_msgSend
            sel.restype = objc.objc_getClass.restype = msg.restype = C.c_void_p

            def call(x, op, *args, types=(), ret=C.c_void_p):     # [x op:args], with the argument types spelled out
                msg.restype, msg.argtypes = ret, [C.c_void_p, C.c_void_p, *types]
                return msg(x, sel(op), *args)
            ubuf = C.create_string_buffer(U, len(U))
            data = call(objc.objc_getClass(b'NSData'), b'dataWithBytes:length:', C.cast(ubuf, C.c_void_p), len(U), types=(C.c_void_p, C.c_ulong))
            a = call(call(objc.objc_getClass(b'AVAudioPlayer'), b'alloc'), b'initWithData:error:', data, None, types=(C.c_void_p, C.c_void_p))
            if a and call(a, b'play', ret=C.c_bool):
                end = call(a, b'duration', ret=C.c_double)

                def clock():
                    t = call(a, b'currentTime', ret=C.c_double)
                    return 1e9 if t >= end - .01 else t
                return clock, (lambda: call(a, b'stop')), True
        except OSError: pass
    if sys.platform.startswith('linux'):  # PulseAudio / PipeWire / WSLg: real audio latency clock via libpulse-simple
        try:
            import ctypes as C
            pa = C.CDLL('libpulse-simple.so.0')
            sr = 44100
            class SS(C.Structure): _fields_ = [('fmt', C.c_int), ('rate', C.c_uint32), ('ch', C.c_uint8)]
            class BA(C.Structure): _fields_ = [('max', C.c_uint32), ('tlen', C.c_uint32), ('pre', C.c_uint32), ('min', C.c_uint32), ('frag', C.c_uint32)]
            pa.pa_simple_new.restype = C.c_void_p
            pa.pa_simple_new.argtypes = [C.c_char_p, C.c_char_p, C.c_int, C.c_char_p, C.c_char_p, C.POINTER(SS), C.c_void_p, C.POINTER(BA), C.POINTER(C.c_int)]
            pa.pa_simple_write.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_int)]
            pa.pa_simple_flush.argtypes = pa.pa_simple_drain.argtypes = [C.c_void_p, C.POINTER(C.c_int)]
            pa.pa_simple_free.argtypes = [C.c_void_p]
            pcm = P.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vn', '-f', 's16le', '-ac', '1', '-ar', str(sr), '-'], stdin=P.DEVNULL, capture_output=True, check=True).stdout
            err = C.c_int(0); u = 0xFFFFFFFF; tlen = sr * 2 // 25
            s = pa.pa_simple_new(None, b'badapple', 1, None, b'audio', C.byref(SS(3, sr, 1)), None, C.byref(BA(u, tlen, u, u, u)), C.byref(err))
            if s:
                pos, halt = [None], [False]
                def feed():                         # single thread owns s; write-pacing tracks hardware consumption without pa_simple_get_latency drift
                    e2 = C.c_int(0); written = 0; step = sr * 2 // 50
                    for off in range(0, len(pcm), step):
                        if halt[0]: break
                        ch = pcm[off:off + step]
                        if pa.pa_simple_write(s, ch, len(ch), C.byref(e2)) < 0: break
                        written += len(ch)
                        if written > tlen: pos[0] = ((written - tlen) / (2 * sr), time.perf_counter())
                    if halt[0]: pa.pa_simple_flush(s, C.byref(e2))
                    else: pa.pa_simple_drain(s, C.byref(e2)); pos[0] = (1e9, 0.0)
                    pa.pa_simple_free(s)
                th = threading.Thread(target=feed, daemon=True); th.start()
                def clock():
                    p = pos[0]
                    if p is None: return -.01
                    return 1e9 if p[0] >= 1e9 else p[0] + (time.perf_counter() - p[1])
                def stop(): halt[0] = True; th.join(1.0)
                return clock, stop, True
        except OSError: pass
    if shutil.which('ffplay'):
        p = P.Popen(['ffplay', '-nodisp', '-autoexit', '-loglevel', 'info', '-stats', path], stdin=P.DEVNULL, stdout=P.DEVNULL, stderr=P.PIPE)
        pos = [None]
        def track():
            try:
                fd = p.stderr.fileno()
                while True:
                    b = os.read(fd, 4096)
                    if not b: break
                    m = re.findall(rb'(\d+\.\d+)\s+M-A:', b)
                    if m: pos[0] = (float(m[-1]), time.perf_counter())
            except OSError: pass
        threading.Thread(target=track, daemon=True).start()
        def clock():
            if p.poll() is not None: return 1e9
            v = pos[0]
            return -.01 if v is None else v[0] + (time.perf_counter() - v[1])
        return clock, p.terminate, True
    for args in (['mpv', '--no-video', '--really-quiet', path], ['afplay', path]):
        if shutil.which(args[0]): p = P.Popen(args, stdin=P.DEVNULL, stdout=P.DEVNULL, stderr=P.DEVNULL); break
    else: raise OSError('nothing to play audio with: install ffmpeg')
    t0 = time.perf_counter()     # ponytail: wall clock fallback only when neither PulseAudio nor ffplay is available
    return lambda: time.perf_counter() - t0, p.terminate, False


def main():
    if '--selftest' in sys.argv: return selftest()
    vt_on(); cols, rows = termsize()
    if '--check' in sys.argv: return check(cols, rows)
    tmp = tempfile.mkdtemp(); fv, fu = os.path.join(tmp, 'v.mp4'), os.path.join(tmp, 'a.m4a')
    open(fv, 'wb').write(V); open(fu, 'wb').write(U)
    ch = min(rows, int(cols / (CELL * AR))); cw = round(ch * AR * CELL)        # the cell grid that keeps the aspect ratio, centred
    w, h = 2 * cw, 2 * ch; top, left = (rows - ch) // 2, (cols - cw) // 2
    try:
        ff = P.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-i', fv, '-an', '-vf', f'scale={w}:{h},eq=contrast={CONTRAST}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdin=P.DEVNULL, stdout=P.PIPE)
    except FileNotFoundError: sys.exit('needs ffmpeg')
    n, rd, o, stop = w * h * 3, ff.stdout.read, sys.stdout.buffer, lambda: None
    try:
        f = rd(n)                                    # decode the first frame before the sound starts
        o.write(b'\x1b[?1049h\x1b[?25l')
        mode = pick_mode()
        if mode != 2 and (block_width() == 2 or '@cjkwide' in os.environ.get('LANG', '')):         # a CJK-locale terminal draws block characters two cells wide
            print('block characters are double width in this terminal: falling back to --plain', file=sys.stderr); mode = 2
        o.write(b'\x1b[2J'); o.flush()
        if '--mute' in sys.argv:
            t0 = time.perf_counter(); clock, ends = (lambda: time.perf_counter() - t0), False
        else: clock, stop, ends = sink(fu)
        draw = make(cw, ch, top, left, mode)[0]; i = 0
        while f:
            c = clock()
            if c >= 1e9: break
            t = i / FPS; d = t - c
            if d > 0:
                if d > .002: time.sleep(d - .001)
                w0 = time.perf_counter()
                while True:
                    c = clock()
                    if c >= t: break
                    if time.perf_counter() - w0 > 3: sys.exit('audio stalled')   # never spin forever on a frozen clock
                    if t - c > .002: time.sleep(.001)
            elif d < -.04: i += 1; f = rd(n); continue                  # too late to be worth showing: drop the frame
            o.write(draw(f).encode()); o.flush(); i += 1; f = rd(n)
        while ends:                                  # let the tail of the soundtrack finish
            t = clock(); time.sleep(.05)
            if clock() == t: break
    finally:
        ff.kill(); o.write(b'\x1b[0m\x1b[?1049l\x1b[?25h'); o.flush(); stop()
        ff.wait(); shutil.rmtree(tmp, ignore_errors=True)


def check(cols, rows):
    """Print what this terminal says about itself, to tell a terminal problem from a bug."""
    o = sys.stdout.buffer
    bw, mode = block_width(), pick_mode()
    o.write(('%d x %d cells, block characters are %s column(s) wide, playing with %s\r\n' % (
        cols, rows, bw or '?', ('quadrant blocks', 'half blocks', 'one colour per cell')[mode])).encode())
    o.write(b'\x1b[38;2;255;0;0m\x1b[48;2;0;0;255m red on blue \x1b[0m same colour as the text around it? then no truecolor here\r\n')
    o.write(b'\x1b[38;2;255;255;255m\x1b[48;2;0;0;0m' + ' '.join(G[1:]).encode() + b'\x1b[0m\r\n15 block glyphs above; if any shows as a missing-glyph box, use --half or --plain\r\n')
    o.write(b'\x1b[38;2;255;255;255m\x1b[48;2;0;0;0m' + (G[3] * 16).encode() + b'\x1b[0m\r\n' + b'\x1b[38;2;255;255;255m\x1b[48;2;0;0;0m' + (G[12] * 16).encode() + b'\x1b[0m\r\ntwo half-block rows above should align with no double-width drift\r\n')


def selftest():
    if 'NV' in globals(): assert (len(V), len(U), V[4:8], U[4:8]) == (NV, NU, b'ftyp', b'ftyp'), 'hidden streams did not decode'
    assert [hex(ord(c)) for c in G] == ['0x20', '0x2598', '0x259d', '0x2580', '0x2596', '0x258c', '0x259e', '0x259b', '0x2597', '0x259a', '0x2590', '0x259c', '0x2584', '0x2599', '0x259f', '0x2588'], 'glyph table'
    assert dec(chr(A[0]) * 54 + chr(A[1]), 54) == (235 ** 54).to_bytes(54, 'big'), 'base-235 (least significant digit first)'
    fr = lambda *rows: bytes(v for r in rows for v in r for _ in range(3))     # gray rows -> rgb24 frame
    cell = lambda g, f, b: f << 28 | b << 4 | g
    W, K = 0xFFFFFF, 0
    draw, cells = make(2, 2, 0, 0)
    out = draw(fr((9,) * 4, (9,) * 4, (9,) * 4, (9,) * 4))
    assert cells == [cell(15, 0x90909, 0x90909)] * 4, cells
    out += draw(fr((0, 255, 0, 255),) * 4)                                            # black | white in every cell
    assert cells == [cell(10, W, K)] * 4 and G[10] == '\u2590', cells
    out += draw(fr((255, 0, 0, 0), (0, 0, 100, 110), (0, 0, 120, 130), (0, 0, 0, 0)))
    assert cells == [cell(1, W, K), cell(12, 0x696969, K), cell(15, K, K), cell(3, 0x7D7D7D, K)], cells   # corner, bottom pair, flat, top pair
    f4 = fr((100, 101, 0, 0), (100, 101, 0, 0), (0,) * 4, (0,) * 4)              # mean would round up to the brighter pixels
    out += draw(f4)
    assert cells[0] == cell(10, 0x656565, 0x646464) and cells[1] == cell(15, K, K), cells
    assert draw(f4) == ''                                                     # nothing changed: nothing to send
    r = c = fg = bg = 0; scr = [None] * 4             # replay the stream through a 2x2 screen
    for m in re.finditer(r'\x1b\[(\d+);(\d+)H|\x1b\[(\d+);2;(\d+);(\d+);(\d+)m|[^\x1b]', out):
        if m[1]: r, c = int(m[1]) - 1, int(m[2]) - 1
        elif m[3]:
            if m[3] == '38': fg = int(m[4]) << 16 | int(m[5]) << 8 | int(m[6])
            else: bg = int(m[4]) << 16 | int(m[5]) << 8 | int(m[6])
        else: scr[r * 2 + c] = cell(G.index(m[0]), fg, bg); c += 1
    seen = lambda v: (v & 15, v >> 28) if v & 15 == 15 else (v & 15, v >> 28, v >> 4 & 0xFFFFFF)
    assert list(map(seen, scr)) == list(map(seen, cells)), (scr, cells)
    draw, cells = make(2, 2, 0, 0, 1); draw(fr((0, 255, 0, 255), (0, 0, 0, 0), (0,) * 4, (0,) * 4))   # half: one colour per cell half
    assert cells == [cell(3, 0x7F7F7F, K)] * 2 + [cell(15, K, K)] * 2, cells
    draw, cells = make(2, 2, 0, 0, 2); draw(fr((0, 255, 0, 255), (0, 255, 0, 255), (9,) * 4, (9,) * 4))   # plain: never emits block glyphs
    assert cells == [cell(0, 0, 0x7F7F7F)] * 2 + [cell(0, 0, 0x090909)] * 2, cells
    draw, cells = make(1, 1, 0, 0); draw(fr((255, 255), (255, 0)))             # 3 bright + 1 dark: dark corner must keep bg colour
    assert cells == [cell(7, W, K)], cells
    draw, cells = make(1, 1, 0, 0); draw(bytes([200, 0, 0, 0, 100, 0, 200, 0, 0, 0, 100, 0]))  # equal luma, distinct hues: no div-by-zero
    assert cells == [cell(15, 0x643200, 0x643200)], cells
    draw, cells = make(6, 1, 0, 0); draw(fr((0,) * 12, (0,) * 12))
    s = draw(fr((255,) * 2 + (0,) * 8 + (255,) * 2,) * 2)                  # only cells 0 and 5 change
    assert s.count('H') == 2 and s.startswith('\x1b[1;1H') and '\x1b[1;6H' in s, s
    print('selftest ok')


if __name__ == '__main__':
    if 'V' in globals(): sys.excepthook = lambda t, v, tb: print(f'{t.__name__}: {v}', file=sys.stderr)
    try: main()
    except KeyboardInterrupt: pass
