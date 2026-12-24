"""Monochrome HD terminal video player, written to be hidden inside badapple.py.
build.py copies this file verbatim behind the encoded streams as latin-1, so keep this file pure ASCII
(non-ASCII glyphs go in as \\u escapes or chr()) and stdlib-only.

    python player.py movie.mp4     play any video file directly (monochrome HD pipeline)
    python player.py --check       inspect terminal pixel/protocol capabilities
    python player.py --selftest    exercise decoders and all renderers
"""
import base64, math, os, re, shutil, struct, subprocess as P, sys, tempfile, threading, time, zlib

FPS, CONTRAST = 30, 1.35    # contrast boost is only applied in character modes, never in pixel protocols
G = ' \u2598\u259d\u2580\u2596\u258c\u259e\u259b\u2597\u259a\u2590\u259c\u2584\u2599\u259f\u2588'


def _sextants():
    """64 Unicode 13.0 2x3 sextant glyphs; bitmask = TL|TR<<1|ML<<2|MR<<3|BL<<4|BR<<5."""
    out, cp = [], 0x1FB00
    for m in range(64):
        if m == 0: out.append(' ')
        elif m == 21: out.append('\u258c')
        elif m == 42: out.append('\u2590')
        elif m == 63: out.append('\u2588')
        else: out.append(chr(cp)); cp += 1
    return ''.join(out)


SX = _sextants()

# Hidden streams sit in string literals as base-235 digits: every byte 1..239 except LF, CR, quote, backslash.
A = bytes(c for c in range(1, 240) if c not in (10, 13, 39, 92))
R = [0] * 256
for _i, _c in enumerate(A): R[_c] = _i


def dec(s, n):                          # 55 base-235 digits -> 54 bytes
    s = s.encode('latin-1'); b = bytearray()
    for i in range(0, len(s), 55):
        v = 0
        for c in reversed(s[i:i + 55]): v = v * 235 + R[c]
        b += v.to_bytes(54, 'big')
    return bytes(b[:n])


def vsize(path):
    """(width, height) of the first video stream in a media file."""
    w, h = P.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path],
        stdin=P.DEVNULL, capture_output=True, text=True, check=True,
    ).stdout.strip().split(',')
    return int(w), int(h)


if 'V' in globals():                    # inside badapple.py: streams and metadata precede this source
    V, U = dec(V, NV), dec(U, NU)
elif __name__ == '__main__' and any(os.path.isfile(a) for a in sys.argv[1:]):
    _src = next(a for a in sys.argv[1:] if os.path.isfile(a))
    V = U = open(_src, 'rb').read()
    VW, VH = vsize(_src)
    AR = VW / VH


def _arg_int(flag, default, lo, hi):
    for i, a in enumerate(sys.argv[1:]):
        if a == flag and i + 2 < len(sys.argv):
            try: return max(lo, min(hi, int(sys.argv[i + 2])))
            except ValueError: pass
        elif a.startswith(flag + '='):
            try: return max(lo, min(hi, int(a.split('=', 1)[1])))
            except ValueError: pass
    return default


def vt_on():                            # enable VT processing on legacy Windows consoles
    if sys.platform == 'win32':
        import ctypes
        k, m = ctypes.windll.kernel32, ctypes.c_uint()
        if k.GetConsoleMode(k.GetStdHandle(-11), ctypes.byref(m)):
            k.SetConsoleMode(k.GetStdHandle(-11), m.value | 4)


def _vt_query(seq, done_re, timeout=.12):
    """Write a VT query sequence and collect the terminal reply until done_re matches or timeout expires."""
    if not sys.stdin.isatty(): return ''
    o = sys.stdout.buffer
    if sys.platform == 'win32':
        import msvcrt
        o.write(seq); o.flush()
        r, end = '', time.perf_counter() + timeout
        while time.perf_counter() < end:
            if msvcrt.kbhit():
                r += msvcrt.getwch()
                if done_re.search(r): break
            else: time.sleep(.003)
        return r
    import select, termios
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd); r = ''
    try:
        termios.tcsetattr(fd, termios.TCSANOW, [old[0], old[1], old[2], old[3] & ~(termios.ICANON | termios.ECHO), *old[4:]])
        o.write(seq); o.flush()
        end = time.perf_counter() + timeout
        while True:
            rem = end - time.perf_counter()
            if rem <= 0: break
            if select.select([fd], [], [], min(.01, rem))[0]:
                chunk = os.read(fd, 256)
                if not chunk: break
                r += chunk.decode('latin-1')
                if done_re.search(r): break
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, old)
    return r


def probe():
    """Return (cols, rows, win_w, win_h, cell_w, cell_h, has_kitty, has_sixel)."""
    cols = rows = win_w = win_h = 0
    cell_w = cell_h = 0.0
    if sys.platform != 'win32':
        try:
            import fcntl, termios
            rows, cols, win_w, win_h = struct.unpack('HHHH', fcntl.ioctl(sys.__stdout__.fileno(), termios.TIOCGWINSZ, b'\x00' * 8))
        except Exception: pass
    if not cols or not rows:
        try: cols, rows = os.get_terminal_size(sys.__stdout__.fileno())
        except OSError:
            cols, rows = shutil.get_terminal_size()

    # Send size queries + Kitty graphics probe + DA1 last (DA1 reply ends the wait immediately).
    q = b'\x1b[18t\x1b[14t\x1b[16t\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\\x1b[c'
    rep = _vt_query(q, re.compile(r'\x1b\[\?[\d;]*c'), .15)

    m = re.search(r'\x1b\[8;(\d+);(\d+)t', rep)
    if m and (not cols or not rows):
        rows, cols = int(m[1]), int(m[2])
    m = re.search(r'\x1b\[4;(\d+);(\d+)t', rep)
    if m and int(m[1]) > 0 and int(m[2]) > 0:
        win_h, win_w = int(m[1]), int(m[2])
    m = re.search(r'\x1b\[6;(\d+);(\d+)t', rep)
    if m and int(m[1]) > 0 and int(m[2]) > 0:
        cell_h, cell_w = float(m[1]), float(m[2])

    has_kitty = '\x1b_Gi=31;OK' in rep
    da = re.search(r'\x1b\[\?([\d;]*)c', rep)
    has_sixel = bool(da and '4' in da[1].split(';'))

    if win_w > 0 and win_h > 0 and (cell_w <= 0 or cell_h <= 0):
        cell_w, cell_h = win_w / cols, win_h / rows
    elif cell_w > 0 and cell_h > 0 and (win_w <= 0 or win_h <= 0):
        win_w, win_h = int(cell_w * cols), int(cell_h * rows)
    elif win_w <= 0 or win_h <= 0:
        cell_w, cell_h = 8.0, 16.0
        win_w, win_h = cols * 8, rows * 16
    return cols, rows, win_w, win_h, cell_w, cell_h, has_kitty, has_sixel


def block_width():
    """Columns a block character takes in this terminal: 1, 2 (CJK-wide) or 0 if silent."""
    if not sys.stdin.isatty(): return 0
    rep = _vt_query(b'\x1b7\x1b[1;1H\xe2\x96\x88\x1b[6n', re.compile(r'1;\d+R'), .12)
    o = sys.stdout.buffer
    o.write(b'\x1b[1;1H  \x1b8'); o.flush()
    m = re.search(r'1;(\d+)R', rep)
    return int(m[1]) - 1 if m else 0


def pick_mode(has_kitty, has_sixel):
    """Select renderer: kitty, sixel, iterm, sextant, quad, half, or plain."""
    for name in ('kitty', 'sixel', 'iterm', 'sextant', 'quad', 'half', 'plain'):
        if '--' + name in sys.argv: return name
    if has_kitty: return 'kitty'
    if has_sixel: return 'sixel'
    if os.environ.get('TERM_PROGRAM') in ('iTerm.app', 'WezTerm', 'Tabby'): return 'iterm'
    if sys.platform != 'win32' or 'WT_SESSION' in os.environ or 'TERM_PROGRAM' in os.environ: return 'quad'
    return 'half'


def make_png_encoder(w, h):
    """Return fast pure-stdlib 8-bit grayscale PNG encoder reusing its scanline buffer."""
    buf = bytearray((w + 1) * h)
    mv = memoryview(buf)
    ihdr_data = struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0)
    ihdr = struct.pack('>I', 13) + b'IHDR' + ihdr_data + struct.pack('>I', zlib.crc32(b'IHDR' + ihdr_data) & 0xFFFFFFFF)
    iend = b'\x00\x00\x00\x00IEND\xaeB`\x82'
    sig = b'\x89PNG\r\n\x1a\n' + ihdr
    row_dst = w + 1
    pack_i = struct.pack
    crc32 = zlib.crc32
    compress = zlib.compress

    def encode(f):
        fmv = memoryview(f)
        for y in range(h):
            off = y * row_dst + 1
            mv[off:off + w] = fmv[y * w:(y + 1) * w]
        idat = compress(buf, 1)
        return sig + pack_i('>I', len(idat)) + b'IDAT' + idat + pack_i('>I', crc32(idat, crc32(b'IDAT')) & 0xFFFFFFFF) + iend

    return encode


def make_kitty(w, h, top, left):
    """Kitty Graphics Protocol renderer (256-level grayscale PNG, in-place id=1 replacement)."""
    enc = make_png_encoder(w, h)
    pos = ('\x1b[?2026h\x1b[%d;%dH' % (top, left)).encode()
    tail = b'\x1b[?2026l'
    b64e = base64.b64encode
    pf = [b'']

    def draw(f):
        if f == pf[0]: return b''
        pf[0] = f
        data = b64e(enc(f))
        n = len(data)
        if n <= 4096:
            return pos + b'\x1b_Ga=T,f=100,i=1,q=2,C=1,m=0;' + data + b'\x1b\\' + tail
        out = [pos, b'\x1b_Ga=T,f=100,i=1,q=2,C=1,m=1;', data[:4096], b'\x1b\\']
        for i in range(4096, n, 4096):
            m = b'1' if i + 4096 < n else b'0'
            out.append(b'\x1b_Gm=' + m + b';' + data[i:i + 4096] + b'\x1b\\')
        out.append(tail)
        return b''.join(out)

    return draw


def make_iterm(w, h, top, left):
    """iTerm2 OSC 1337 inline image renderer using 8-bit grayscale PNG."""
    enc = make_png_encoder(w, h)
    hdr = ('\x1b[?2026h\x1b[%d;%dH\x1b]1337;File=inline=1;width=%dpx;height=%dpx;preserveAspectRatio=0:' % (top, left, w, h)).encode()
    tail = b'\x07\x1b[?2026l'
    b64e = base64.b64encode
    pf = [b'']

    def draw(f):
        if f == pf[0]: return b''
        pf[0] = f
        return hdr + b64e(enc(f)) + tail

    return draw


def make_sixel(w, h, top, left, levels=6):
    """Monochrome Sixel encoder using whole-scanline big-int bit packing + RLE + empty-plane pruning."""
    levels = max(2, min(16, levels))
    quant = bytes(round(v * (levels - 1) / 255) for v in range(256))
    masks = [bytes(1 if x == k else 0 for x in range(256)) for k in range(levels)]
    add63 = bytes(range(63, 63 + 64)) + bytes(192)
    pal = ''.join('#%d;2;%d;%d;%d' % (k, round(k * 100 / (levels - 1)), round(k * 100 / (levels - 1)), round(k * 100 / (levels - 1))) for k in range(levels)).encode()
    hdr = ('\x1b[?2026h\x1b[%d;%dH\x1bP0;0;0q"1;1;%d;%d' % (top, left, w, h)).encode() + pal
    tail = b'\x1b\\\x1b[?2026l'
    solid_bg = ('#0!%d~' % w).encode()
    solid_fg = ('#%d!%d~' % (levels - 1, w)).encode()
    zero_band = b'\x00' * (w * 6)
    max_band = bytes([levels - 1]) * (w * 6)
    ktags = [('$#%d' % k).encode() for k in range(levels)]
    kbytes = [bytes([k]) for k in range(levels)]
    rle_re = re.compile(rb'(.)\1{3,}')
    stride = w * 6
    last_y = (h // 6 - 1) * stride
    pf = [b'']

    def rle_sub(m):
        s = m.group(0)
        return b'!' + str(len(s)).encode() + s[:1]

    def draw(f):
        if f == pf[0]: return b''
        pf[0] = f
        qf = f.translate(quant)
        out = [hdr]
        for y in range(0, h * w, stride):
            band = qf[y:y + stride]
            if band == zero_band:
                out.append(solid_bg)
            elif band == max_band:
                out.append(solid_fg)
            else:
                out.append(solid_bg)
                for k in range(1, levels):
                    kb = kbytes[k]
                    if kb not in band: continue
                    mt = masks[k]
                    acc = 0
                    for dy in range(6):
                        r = band[dy * w:(dy + 1) * w]
                        if kb in r:
                            acc |= int.from_bytes(r.translate(mt), 'big') << dy
                    if not acc: continue
                    s = acc.to_bytes(w, 'big').translate(add63).rstrip(b'?')
                    if s:
                        out.append(ktags[k])
                        out.append(rle_re.sub(rle_sub, s))
            if y < last_y: out.append(b'-')
        out.append(tail)
        return b''.join(out)

    return draw


def make_char(cw, ch, top, left, mode='quad'):
    """Grayscale character renderer for sextant (2x3), quad (2x2), half (1x2), and plain (1x1)."""
    glyphs = SX if mode == 'sextant' else G
    full_k = 63 if mode == 'sextant' else 15
    sx = 2 if mode in ('sextant', 'quad') else 1
    sy = 3 if mode == 'sextant' else (2 if mode in ('quad', 'half') else 1)
    fw = cw * sx
    row_step = fw * sy
    cells, memo, pf = [-1] * (cw * ch), {}, [b'']

    def emit_run(base, y, s, e):
        o = ['\x1b[%d;%dH' % (top + y + 1, left + s + 1)]
        lf = lb = -1
        for v in cells[base + s:base + e + 1]:
            fg, bg, k = v >> 14, v >> 6 & 255, v & 63
            if fg != lf: o.append('\x1b[38;2;%d;%d;%dm' % (fg, fg, fg)); lf = fg
            if bg != lb: o.append('\x1b[48;2;%d;%d;%dm' % (bg, bg, bg)); lb = bg
            o.append(glyphs[k])
        return ''.join(o)

    def draw(f):
        if f == pf[0]: return b''
        out, prev = [], pf[0]
        for y in range(ch):
            i = row_step * y
            if f[i:i + row_step] == prev[i:i + row_step]: continue
            base, changed = y * cw, []
            if mode == 'plain':
                row = f[i:i + fw]
                for x in range(cw):
                    g = row[x]
                    c = g << 6
                    j = base + x
                    if c != cells[j]: cells[j] = c; changed.append(x)
            elif mode == 'half':
                r0, r1 = f[i:i + fw], f[i + fw:i + 2 * fw]
                for x in range(cw):
                    hi, lo = r0[x], r1[x]
                    c = (hi << 14 | hi << 6 | 15) if hi == lo else (hi << 14 | lo << 6 | 3)
                    j = base + x
                    if c != cells[j]: cells[j] = c; changed.append(x)
            elif mode == 'quad':
                r0, r1 = f[i:i + fw], f[i + fw:i + 2 * fw]
                for x in range(cw):
                    x2 = x * 2
                    p0, p1 = r0[x2], r0[x2 + 1]
                    p2, p3 = r1[x2], r1[x2 + 1]
                    if p0 == p1 == p2 == p3:
                        c = p0 << 14 | p0 << 6 | 15
                    else:
                        key = p0 << 24 | p1 << 16 | p2 << 8 | p3
                        c = memo.get(key)
                        if c is None:
                            m = (p0 + p1 + p2 + p3) >> 2
                            k = s = n = 0
                            if p0 > m: k = 1; s = p0; n = 1
                            if p1 > m: k |= 2; s += p1; n += 1
                            if p2 > m: k |= 4; s += p2; n += 1
                            if p3 > m: k |= 8; s += p3; n += 1
                            fg = s // n
                            bg = (p0 + p1 + p2 + p3 - s) // (4 - n)
                            c = fg << 14 | bg << 6 | k
                            if len(memo) < 65536: memo[key] = c
                    j = base + x
                    if c != cells[j]: cells[j] = c; changed.append(x)
            else:                       # sextant: 2x3 pixels per cell
                r0, r1, r2 = f[i:i + fw], f[i + fw:i + 2 * fw], f[i + 2 * fw:i + 3 * fw]
                for x in range(cw):
                    x2 = x * 2
                    p0, p1 = r0[x2], r0[x2 + 1]
                    p2, p3 = r1[x2], r1[x2 + 1]
                    p4, p5 = r2[x2], r2[x2 + 1]
                    if p0 == p1 == p2 == p3 == p4 == p5:
                        c = p0 << 14 | p0 << 6 | full_k
                    else:
                        key = (p0, p1, p2, p3, p4, p5)
                        c = memo.get(key)
                        if c is None:
                            tot = p0 + p1 + p2 + p3 + p4 + p5
                            m = tot // 6
                            k = s = n = 0
                            if p0 > m: k = 1; s = p0; n = 1
                            if p1 > m: k |= 2; s += p1; n += 1
                            if p2 > m: k |= 4; s += p2; n += 1
                            if p3 > m: k |= 8; s += p3; n += 1
                            if p4 > m: k |= 16; s += p4; n += 1
                            if p5 > m: k |= 32; s += p5; n += 1
                            fg = s // n
                            bg = (tot - s) // (6 - n)
                            c = fg << 14 | bg << 6 | k
                            if len(memo) < 65536: memo[key] = c
                    j = base + x
                    if c != cells[j]: cells[j] = c; changed.append(x)
            if changed:
                s = e = changed[0]
                for x in changed[1:]:
                    if x - e > 3: out.append(emit_run(base, y, s, e)); s = x
                    e = x
                out.append(emit_run(base, y, s, e))
        pf[0] = f
        if not out: return b''
        return ('\x1b[?2026h' + ''.join(out) + '\x1b[?2026l').encode()

    return draw, cells


def sink(path):
    """Start soundtrack playback. Returns (clock_sec, stop_fn, clock_freezes_at_end)."""
    if sys.platform == 'win32':
        import ctypes as C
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

        unit = []; t0 = time.perf_counter()

        def calibrate():
            w0 = time.perf_counter()
            while raw() == 0 and time.perf_counter() - w0 < 1.5: time.sleep(.01)
            time.sleep(.03)
            a, w = raw(), time.perf_counter(); time.sleep(.1)
            rate = (raw() - a) / max(time.perf_counter() - w, 1e-6)
            if rate > 100: unit.append(sr if abs(rate / sr - 1) < .3 else 1e3 if abs(rate - 1e3) < 300 else 2 * sr)

        threading.Thread(target=calibrate, daemon=True).start()

        def stop(): m.waveOutReset(h); m.waveOutUnprepareHeader(h, C.byref(hd), C.sizeof(hd)); m.waveOutClose(h)
        stop.pcm = buf
        end = len(pcm) / (2 * sr)

        def clock():
            t = raw() / unit[0] if unit else time.perf_counter() - t0
            return 1e9 if t >= end - .01 else t
        return clock, stop, True
    if sys.platform == 'darwin':
        try:
            import ctypes as C
            wav = P.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vn', '-f', 'wav', '-ac', '1', '-ar', '44100', '-'], stdin=P.DEVNULL, capture_output=True, check=True).stdout
            objc = C.CDLL('/usr/lib/libobjc.A.dylib'); C.CDLL('/System/Library/Frameworks/AVFoundation.framework/AVFoundation')
            sel, msg = objc.sel_registerName, objc.objc_msgSend
            sel.restype = objc.objc_getClass.restype = msg.restype = C.c_void_p

            def call(x, op, *args, types=(), ret=C.c_void_p):
                msg.restype, msg.argtypes = ret, [C.c_void_p, C.c_void_p, *types]
                return msg(x, sel(op), *args)
            ubuf = C.create_string_buffer(wav, len(wav))
            data = call(objc.objc_getClass(b'NSData'), b'dataWithBytes:length:', C.cast(ubuf, C.c_void_p), len(wav), types=(C.c_void_p, C.c_ulong))
            a = call(call(objc.objc_getClass(b'AVAudioPlayer'), b'alloc'), b'initWithData:error:', data, None, types=(C.c_void_p, C.c_void_p))
            if a and call(a, b'play', ret=C.c_bool):
                end = call(a, b'duration', ret=C.c_double)

                def clock():
                    t = call(a, b'currentTime', ret=C.c_double)
                    return 1e9 if t >= end - .01 else t
                def stop(): call(a, b'stop')
                stop.buf = ubuf
                return clock, stop, True
        except OSError: pass
    if sys.platform.startswith('linux'):
        try:
            import ctypes as C
            pa = C.CDLL('libpulse-simple.so.0')
            sr = 48000
            class SS(C.Structure): _fields_ = [('fmt', C.c_int), ('rate', C.c_uint32), ('ch', C.c_uint8)]
            class BA(C.Structure): _fields_ = [('max', C.c_uint32), ('tlen', C.c_uint32), ('pre', C.c_uint32), ('min', C.c_uint32), ('frag', C.c_uint32)]
            pa.pa_simple_new.restype = C.c_void_p
            pa.pa_simple_new.argtypes = [C.c_char_p, C.c_char_p, C.c_int, C.c_char_p, C.c_char_p, C.POINTER(SS), C.c_void_p, C.POINTER(BA), C.POINTER(C.c_int)]
            pa.pa_simple_write.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.POINTER(C.c_int)]
            pa.pa_simple_get_latency.restype = C.c_uint64
            pa.pa_simple_get_latency.argtypes = [C.c_void_p, C.POINTER(C.c_int)]
            pa.pa_simple_flush.argtypes = pa.pa_simple_drain.argtypes = [C.c_void_p, C.POINTER(C.c_int)]
            pa.pa_simple_free.argtypes = [C.c_void_p]
            pcm = P.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-vn', '-f', 's16le', '-ac', '1', '-ar', str(sr), '-'], stdin=P.DEVNULL, capture_output=True, check=True).stdout
            err = C.c_int(0); u = 0xFFFFFFFF; tlen = sr * 2 // 10; step = sr * 2 // 50
            s = pa.pa_simple_new(None, b'badapple', 1, None, b'audio', C.byref(SS(3, sr, 1)), None, C.byref(BA(tlen * 2, tlen, tlen, step, u)), C.byref(err))
            if s:
                pos, halt = [None], [False]
                def feed():
                    e2 = C.c_int(0); written = 0
                    for off in range(0, len(pcm), step):
                        if halt[0]: break
                        ch = pcm[off:off + step]
                        if pa.pa_simple_write(s, ch, len(ch), C.byref(e2)) < 0: break
                        written += len(ch)
                        if written < tlen: continue
                        e2.value = 0
                        lat = pa.pa_simple_get_latency(s, C.byref(e2))
                        now = time.perf_counter()
                        if e2.value == 0 and 0 < lat < 5000000:
                            heard = written / (2 * sr) - lat / 1e6
                        else:
                            heard = (written - tlen) / (2 * sr)
                        p = pos[0]
                        if p is None or heard <= .05:
                            pos[0] = (heard, now)
                        else:
                            pred = p[0] + (now - p[1])
                            diff = heard - pred
                            if abs(diff) > .25:
                                pos[0] = (heard, now)
                            else:
                                nxt = pred + diff * .2
                                pos[0] = (nxt if nxt > pred - .005 else pred, now)
                    if halt[0]: pa.pa_simple_flush(s, C.byref(e2))
                    else: pa.pa_simple_drain(s, C.byref(e2)); pos[0] = (1e9, 0.0)
                    pa.pa_simple_free(s)
                th = threading.Thread(target=feed, daemon=True); th.start()
                def clock():
                    p = pos[0]
                    if p is None: return -.05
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
    t0 = time.perf_counter()
    return lambda: time.perf_counter() - t0, p.terminate, False


def pixel_layout(cols, rows, win_w, win_h, cell_w, cell_h, vw, vh, ar, align6=False):
    """Compute aspect-preserving pixel size (w, h) capped at (vw, vh) and centered 1-based cell (top, left)."""
    max_w = min(win_w, int(cols * cell_w), vw)
    max_h = min(win_h, int(rows * cell_h), vh)
    h = min(max_h, int(max_w / ar))
    if align6:
        h = max(6, (h // 6) * 6)
    else:
        h = max(2, h & ~1)
    w = max(2, round(h * ar) & ~1)
    if w > max_w:
        w = max(2, max_w & ~1)
        h = int(w / ar)
        h = max(6, (h // 6) * 6) if align6 else max(2, h & ~1)
    img_rows = math.ceil(h / cell_h)
    while img_rows > rows and h > (6 if align6 else 2):
        h -= 6 if align6 else 2
        w = max(2, round(h * ar) & ~1)
        img_rows = math.ceil(h / cell_h)
    img_cols = math.ceil(w / cell_w)
    top = max(1, (rows - img_rows) // 2 + 1)
    left = max(1, (cols - img_cols) // 2 + 1)
    return w, h, top, left


def main():
    if '--selftest' in sys.argv: return selftest()
    vt_on()
    info = probe()
    cols, rows, win_w, win_h, cell_w, cell_h, has_kitty, has_sixel = info
    if '--check' in sys.argv: return check(info)

    tmp = tempfile.mkdtemp()
    fv = os.path.join(tmp, 'v.mp4')
    fu = os.path.join(tmp, 'a.opus' if U[:4] == b'OggS' else 'a.m4a')
    open(fv, 'wb').write(V); open(fu, 'wb').write(U)
    vw, vh = (VW, VH) if 'VW' in globals() else vsize(fv)
    mode = pick_mode(has_kitty, has_sixel)
    is_pixel = mode in ('kitty', 'sixel', 'iterm')

    if is_pixel:
        max_h_cap = _arg_int('--max-height', vh, 60, vh)
        w, h, top, left = pixel_layout(cols, rows, win_w, win_h, cell_w, cell_h, vw, min(vh, max_h_cap), AR, align6=(mode == 'sixel'))
        vf = f'scale={w}:{h}:flags=lanczos'
    else:
        cell_ratio = max(1.4, min(2.8, cell_h / cell_w)) if cell_w > 0 and cell_h > 0 else 2.0
        ch = max(1, min(rows, int(cols / (cell_ratio * AR))))
        cw = max(1, min(cols, round(ch * AR * cell_ratio)))
        top, left = (rows - ch) // 2, (cols - cw) // 2
        sx = 2 if mode in ('sextant', 'quad') else 1
        sy = 3 if mode == 'sextant' else (2 if mode in ('quad', 'half') else 1)
        w, h = cw * sx, ch * sy
        vf = f'scale={w}:{h}:flags=lanczos,eq=contrast={CONTRAST}'

    try:
        ff = P.Popen(
            ['ffmpeg', '-nostdin', '-v', 'error', '-i', fv, '-an', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
            stdin=P.DEVNULL, stdout=P.PIPE, stderr=P.DEVNULL,
        )
    except FileNotFoundError:
        sys.exit('needs ffmpeg')

    n, rd, o, stop = w * h, ff.stdout.read, sys.stdout.buffer, lambda: None
    try:
        f = rd(n)
        o.write(b'\x1b[?1049h\x1b[?25l\x1b[?7l')
        if not is_pixel and mode != 'plain' and (block_width() == 2 or '@cjkwide' in os.environ.get('LANG', '')):
            print('block characters are double width in this terminal: falling back to --plain', file=sys.stderr)
            mode = 'plain'
            ff.kill(); ff.wait()
            w, h = cw, ch
            n = w * h
            ff = P.Popen(
                ['ffmpeg', '-nostdin', '-v', 'error', '-i', fv, '-an', '-vf', f'scale={w}:{h}:flags=lanczos,eq=contrast={CONTRAST}', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                stdin=P.DEVNULL, stdout=P.PIPE, stderr=P.DEVNULL,
            )
            rd = ff.stdout.read; f = rd(n)
        o.write(b'\x1b[2J'); o.flush()

        if '--mute' in sys.argv:
            t0 = time.perf_counter(); clock, ends = (lambda: time.perf_counter() - t0), False
        else:
            clock, stop, ends = sink(fu)

        if mode == 'kitty':
            draw = make_kitty(w, h, top, left)
        elif mode == 'sixel':
            draw = make_sixel(w, h, top, left, _arg_int('--levels', 6, 2, 16))
        elif mode == 'iterm':
            draw = make_iterm(w, h, top, left)
        else:
            draw = make_char(cw, ch, top, left, mode)[0]

        sync_s = _arg_int('--sync', 0, -5000, 5000) / 1000.0
        i = 0
        while len(f) == n:
            c = clock()
            if c >= 1e9: break
            c += sync_s
            t = i / FPS; d = t - c
            if d > 0:
                w0 = time.perf_counter(); last_c = c
                while True:
                    c = clock()
                    if c >= 1e9: break
                    c += sync_s
                    if c >= t: break
                    if abs(c - last_c) > 1e-4: last_c = c; w0 = time.perf_counter()
                    if time.perf_counter() - w0 > 3: sys.exit('audio stalled')
                    rem = t - c
                    time.sleep(min(rem - .001, .015) if rem > .002 else .0005)
                if c >= 1e9: break
            elif d < -.04:
                i += 1; f = rd(n); continue
            pkt = draw(f)
            if pkt:
                o.write(pkt); o.flush()
            i += 1; f = rd(n)
        while ends:
            t = clock(); time.sleep(.05)
            if clock() == t: break
    finally:
        ff.kill()
        if mode == 'kitty': o.write(b'\x1b_Ga=d,q=2\x1b\\')
        o.write(b'\x1b[0m\x1b[?7h\x1b[?1049l\x1b[?25h'); o.flush()
        stop(); ff.wait(); shutil.rmtree(tmp, ignore_errors=True)


def _test_pattern(w, h):
    """Small monochrome silhouette + gradient test image for --check."""
    buf = bytearray(w * h)
    cx, cy, r2 = w / 2, h / 2, (min(w, h) * .36) ** 2
    for y in range(h):
        row = y * w
        dy2 = (y - cy) ** 2
        for x in range(w):
            d2 = (x - cx) ** 2 + dy2
            if d2 < r2:
                buf[row + x] = 255
            elif d2 < r2 * 1.18:
                buf[row + x] = int(255 * (1 - (d2 - r2) / (r2 * .18)))
            else:
                buf[row + x] = int(x * 96 / max(1, w - 1))
    return bytes(buf)


def check(info):
    """Print terminal pixel geometry, graphics protocol detection, and visual sanity checks."""
    cols, rows, win_w, win_h, cell_w, cell_h, has_kitty, has_sixel = info
    mode = pick_mode(has_kitty, has_sixel)
    bw = block_width()
    o = sys.stdout.buffer
    o.write(('%d x %d cells, window %d x %d px (cell %.1f x %.1f px)\r\n' % (cols, rows, win_w, win_h, cell_w, cell_h)).encode())
    o.write(('protocols: kitty=%s, sixel=%s | block width=%s | selected mode=%s\r\n' % (
        'yes' if has_kitty else 'no', 'yes' if has_sixel else 'no', bw or '?', mode)).encode())
    ramp = ''.join('\x1b[48;2;%d;%d;%dm ' % (g, g, g) for g in range(0, 256, 8)) + '\x1b[0m'
    o.write(b'gray ramp: ' + ramp.encode() + b'\r\n')
    o.write(b'quadrants: \x1b[38;2;255;255;255m\x1b[48;2;0;0;0m' + ' '.join(G[1:]).encode() + b'\x1b[0m\r\n')
    o.write(b'sextants : \x1b[38;2;255;255;255m\x1b[48;2;0;0;0m' + ' '.join(SX[1:17]).encode() + b'\x1b[0m\r\n')
    if mode in ('kitty', 'sixel', 'iterm'):
        tw, th = 120, 72
        img = _test_pattern(tw, th)
        o.write(('pixel test (%s %dx%d):\r\n' % (mode, tw, th)).encode())
        if mode == 'kitty':
            b64 = base64.b64encode(make_png_encoder(tw, th)(img))
            o.write(b'\x1b_Ga=T,f=100,q=2;' + b64 + b'\x1b\\\r\n')
        elif mode == 'sixel':
            s = make_sixel(tw, th, 1, 1, _arg_int('--levels', 6, 2, 16))(img)
            o.write(s[s.index(b'\x1bP'):s.rindex(b'\x1b\\') + 2] + b'\r\n')
        else:
            b64 = base64.b64encode(make_png_encoder(tw, th)(img))
            o.write(b'\x1b]1337;File=inline=1;width=120px;height=72px:' + b64 + b'\x07\r\n')
    o.flush()


def selftest():
    if 'NV' in globals():
        assert len(V) == NV and len(U) == NU and V[4:8] == b'ftyp' and (U[:4] == b'OggS' or U[4:8] == b'ftyp'), 'hidden streams did not decode'
    assert [hex(ord(c)) for c in G] == ['0x20', '0x2598', '0x259d', '0x2580', '0x2596', '0x258c', '0x259e', '0x259b', '0x2597', '0x259a', '0x2590', '0x259c', '0x2584', '0x2599', '0x259f', '0x2588'], 'quadrant glyph table'
    assert len(SX) == 64 and SX[0] == ' ' and SX[1] == '\U0001fb00' and SX[21] == '\u258c' and SX[42] == '\u2590' and SX[62] == '\U0001fb3b' and SX[63] == '\u2588', 'sextant glyph table'
    assert dec(chr(A[0]) * 54 + chr(A[1]), 54) == (235 ** 54).to_bytes(54, 'big'), 'base-235 (least significant digit first)'

    # 1. PNG encoder round-trip
    pat = _test_pattern(24, 18)
    png = make_png_encoder(24, 18)(pat)
    assert png.startswith(b'\x89PNG\r\n\x1a\n') and png.endswith(b'IEND\xaeB`\x82')
    pw, ph, bd, ct = struct.unpack('>IIBB', png[16:26])
    assert (pw, ph, bd, ct) == (24, 18, 8, 0)
    idat_len = struct.unpack('>I', png[33:37])[0]
    raw_dec = zlib.decompress(png[41:41 + idat_len])
    assert len(raw_dec) == (24 + 1) * 18 and raw_dec[1:25] == pat[:24]

    # 2. Kitty protocol packet and frame skip
    kdraw = make_kitty(24, 18, 2, 3)
    kpkt = kdraw(pat)
    assert kpkt.startswith(b'\x1b[?2026h\x1b[2;3H\x1b_Ga=T,f=100,i=1,q=2,C=1,m=0;') and kpkt.endswith(b'\x1b\\\x1b[?2026l')
    assert kdraw(pat) == b''

    # 3. Sixel encoder: solid black, solid white, mixed levels, no trailing '-' on final band
    sdraw = make_sixel(12, 12, 1, 1, 6)
    s0 = sdraw(bytes(144))
    assert b'"1;1;12;12' in s0 and s0.count(b'#0!12~') == 2 and s0.count(b'-') == 1 and s0.endswith(b'\x1b\\\x1b[?2026l')
    assert sdraw(bytes(144)) == b''
    s1 = sdraw(bytes([255] * 72 + [0, 128, 255] * 24))
    assert b'#5!12~-' in s1 and b'$#3' in s1 and b'$#5' in s1 and not s1.endswith(b'-\x1b\\\x1b[?2026l')

    # 4. Pixel layout respects bounds and 6-row Sixel alignment
    lw, lh, lt, ll = pixel_layout(120, 35, 960, 560, 8.0, 16.0, 960, 720, 4 / 3, align6=True)
    assert lh % 6 == 0 and lw <= 960 and lh <= 560 and lt >= 1 and ll >= 1 and lt - 1 + math.ceil(lh / 16.0) <= 35

    # 5. Grayscale character modes (quad, sextant, half, plain) + replay check
    cell = lambda g, fg, bg: fg << 14 | bg << 6 | g
    draw, cells = make_char(2, 2, 0, 0, 'quad')
    out = draw(bytes([9] * 16)).decode()
    assert cells == [cell(15, 9, 9)] * 4
    out += draw(bytes([0, 255, 0, 255] * 4)).decode()
    assert cells == [cell(10, 255, 0)] * 4
    out += draw(bytes([255, 0, 0, 0, 0, 0, 100, 110, 0, 0, 120, 130, 0, 0, 0, 0])).decode()
    assert cells == [cell(1, 255, 0), cell(12, 105, 0), cell(15, 0, 0), cell(3, 125, 0)], cells
    assert draw(bytes([255, 0, 0, 0, 0, 0, 100, 110, 0, 0, 120, 130, 0, 0, 0, 0])) == b''
    r = c = fg = bg = 0; scr = [None] * 4
    for m in re.finditer(r'\x1b\[\?2026[hl]|\x1b\[(\d+);(\d+)H|\x1b\[(\d+);2;(\d+);(\d+);(\d+)m|[^\x1b]', out):
        if m[1]: r, c = int(m[1]) - 1, int(m[2]) - 1
        elif m[3]:
            if m[3] == '38': fg = int(m[4])
            else: bg = int(m[4])
        elif not m[0].startswith('\x1b'):
            scr[r * 2 + c] = cell(G.index(m[0]), fg, bg); c += 1
    seen = lambda v: (v & 63, v >> 14) if (v & 63) == 15 else (v & 63, v >> 14, v >> 6 & 255)
    assert list(map(seen, scr)) == list(map(seen, cells)), (scr, cells)

    # Sextant 2x3 cell test: top-left + middle-right + bottom-left = 1|8|16 = 25
    sxd, sxc = make_char(1, 1, 0, 0, 'sextant')
    sxd(bytes([255, 0, 0, 255, 255, 0]))
    assert sxc == [cell(25, 255, 0)], sxc

    hd, hc = make_char(2, 1, 0, 0, 'half')
    hd(bytes([200, 50, 10, 50]))
    assert hc == [cell(3, 200, 10), cell(15, 50, 50)], hc

    pd, pc = make_char(2, 1, 0, 0, 'plain')
    pd(bytes([12, 240]))
    assert pc == [cell(0, 0, 12), cell(0, 0, 240)], pc
    print('selftest ok')


if __name__ == '__main__':
    if 'V' in globals(): sys.excepthook = lambda t, v, tb: print(f'{t.__name__}: {v}', file=sys.stderr)
    try: main()
    except KeyboardInterrupt: pass
