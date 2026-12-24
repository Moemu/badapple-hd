# Bad Apple, but in One Line of Python

[简体中文](README.md) | English

## Overview

<div align=center>
    <img src="docs/demo.gif" alt="Terminal demo">
</div>

`badapple-python` packs a full 720p grayscale H.264 video, an Opus audio track, and a terminal video player into invisible Unicode Variation Selectors appended after a single `🍎`. In renderers that suppress variation selectors, the generated `badapple.py` appears as a single line: `exec("🍎…".encode('u32')[8::4])`. Running it automatically probes terminal pixel graphics protocols and window pixel dimensions, playing synchronized video and audio via native pixel protocols (Kitty / Sixel / iTerm2) or high-density character fallbacks.

- **Single file**: ~16.9 MB (< 20 MB), one `🍎`, one `python badapple.py` command.
- **True-pixel HD + tiered fallback**: Auto-detects the Kitty Graphics Protocol (256-level grayscale PNG), monochrome-specialized Sixel (Windows Terminal 1.22+ / Konsole), iTerm2 inline images, and four character fallback tiers (sextant / quadrant / half-block / plain).
- **Zero third-party Python dependencies**: Uses only the Python standard library; requires `ffmpeg` on the system.

## Terminal Compatibility

| OS | Shell / Terminal | `cat badapple.py` | `python badapple.py` |
|---|---|---|---|
| Windows 11 | Windows Terminal (`cmd`, Windows PowerShell 5.1, `pwsh` 7, WSL tab) | ❌ Crashes or shows missing-glyph boxes | ✅ Verified working |
| Windows 11 | Legacy Console `conhost` (`cmd`, Windows PowerShell 5.1, `pwsh` 7) | ❌ Missing-glyph boxes; `type` also needs `chcp 65001` | ✅ Verified working |
| Windows 11 | Git Bash (`mintty` 3.7.6) | ❌ Missing-glyph boxes; single line hangs | ✅ Verified working |
| Windows 11 + WSL2 | Ubuntu 24.04 (in Windows Terminal) | ❌ Follows host; crashes or shows boxes | ✅ Verified working (requires `ffmpeg`) |
| Linux (Manjaro) | Konsole / zsh 5.92 | ✅ No extra glyphs | ✅ Verified working |
| Other Linux | VTE, Kitty, WezTerm, etc. | ⚠️ Unverified | ⚠️ Not hardware-verified |
| macOS | Terminal.app, iTerm2 | ⚠️ Unverified | ⚠️ Not hardware-verified |

Additional notes:

- On Linux and WSL, audio playback prefers `libpulse-simple` (48 kHz) with `pa_simple_get_latency` to compensate in real time for server and VM soundcard buffering latency (falling back to `ffplay -stats` as master clock); use `--mute` over SSH or on headless hosts.
- macOS audio converts via `ffmpeg` to WAV and plays through `AVAudioPlayer` via `ctypes` (not yet hardware-verified).
- WSL does not ship `ffmpeg` by default; install it first with `sudo apt install ffmpeg`.

## Quick Start

### Prerequisites

- Python 3.8+ (standard library only, no third-party packages required).
- `ffmpeg` in your system `PATH` (for Linux/WSL without `libpulse-simple`, `ffplay` or `mpv` is also used as fallback).
- A terminal supporting Kitty / Sixel graphics or 24-bit truecolor with block characters. Run `--check` first to inspect your terminal's reported capabilities.

### Play the Single File

Download [`badapple.py`](https://github.com/Moemu/badapple-python/releases/latest/download/badapple.py) from the [latest release](https://github.com/Moemu/badapple-python/releases/latest), then run:

```bash
python badapple.py --check      # Optional: inspect pixel dimensions, protocol support, and test pattern
python badapple.py              # Play
```

Expected behavior: the terminal switches to the alternate screen, hides the cursor, and plays centered 30 fps video with synchronized audio sized to your window; press `Ctrl+C` to exit and restore the terminal.

For environments without audio output (such as SSH sessions), run muted:

```bash
python badapple.py --mute
```

## Options & Flags

### Player Options (shared by `badapple.py` and `player.py`)

| Flag | Default / Behavior | Activation Condition | Fallback / Edge-Case Behavior |
|---|---|---|---|
| `--kitty` | Kitty Graphics Protocol (in-place 8-bit 256-level grayscale PNG replacement) | Auto-selected first when `KGP` probe replies `OK` (modern Konsole, Kitty, WezTerm, Ghostty); or forced manually | If a specific terminal version has KGP quirks, switch to `--sixel` |
| `--sixel` | Monochrome-specialized Sixel (big-int bit-packing + RLE) | Auto-selected when `DA1` advertises `;4;` and KGP is unavailable (Windows Terminal 1.22+, Konsole, mintty, foot, xterm) | If unsupported by the terminal, use `--sextant` or `--quad` |
| `--iterm` | iTerm2 `OSC 1337` inline image protocol (8-bit grayscale PNG) | Auto-selected when KGP/Sixel are absent and `TERM_PROGRAM` is iTerm2 / WezTerm / Tabby | Terminals without OSC 1337 support render nothing |
| `--sextant` | Unicode 13.0 sextant blocks (`2×3` grayscale pixels per cell) | Manual flag; ideal for text-only terminals or `asciinema` (+50% vertical resolution over quadrants) | Shows missing-glyph boxes if the font lacks `U+1FB00`–`U+1FB3B`; fall back to `--quad` |
| `--quad` | Quadrant blocks (`2×2` grayscale pixels per cell) | Default modern terminal fallback when no pixel protocol is available | Fall back to `--half` or `--plain` if `U+2596`–`U+259F` are missing |
| `--half` | Half blocks (2 vertical pixels per cell using `▀` and `█`) | Default fallback on legacy Windows `conhost` | Automatically degrades to `--plain` if block glyphs are double-width |
| `--plain` | Solid color cells (1 grayscale level per cell via colored spaces) | Automatic fallback when CJK double-width block characters are detected | Does not depend on block glyphs; lowest resolution |
| `--levels N` | Sixel grayscale level count (default `6`, range `2`–`16`) | Applies to `--sixel` only | Clamped to `2`–`16` |
| `--max-height N` | Caps pixel-protocol render height (defaults to window fit capped at embedded `720`) | Applies to `kitty` / `sixel` / `iterm` | Clamped to valid bounds |
| `--sync MS` | Manual A/V offset in milliseconds (default `0`; negative delays video / advances audio, positive advances video) | Always available; useful for compensating external host-side VM screen-recorder audio offsets | Clamped to `-5000`..`5000` |
| `--mute` | Plays silently using the wall clock for frame pacing | Always available; for headless hosts or SSH | Only invokes `ffmpeg` for video decoding; skips audio backends |
| `--check` | Prints terminal cell/pixel geometry, Kitty/Sixel probe results, glyph strips, and a pixel test pattern | Always available | Skips interactive queries on non-TTY stdin and prints defaults / `?` |
| `--selftest` | Validates embedded streams, base-235 codec, grayscale PNG, Sixel, layout, and character renderers | Always available | Raises `AssertionError` and exits non-zero on failure |

### Build Script Options (`build.py`)

| Argument | Default | Description | Error Behavior |
|---|---|---|---|
| `src` | Required | Source video path (a clean 1080p source such as `bad_apple_1080p.mp4` is recommended) | Exits with error if missing or undecodable by `ffmpeg` |
| `--height` | `720` | Encoded video height (width scaled to even pixel count; `960×720` for 4:3) | Exits via `ffmpeg` on invalid values |
| `--crf` | `39` | `libx264` CRF value (paired with `veryslow`, long GOP, and grayscale chroma stripping) | Rejected by `argparse` if non-integer |
| `--crop` | `auto` | `auto` (auto-crops black pillarboxes on 16:9 sources to centered 4:3), `none`, or `W:H:X:Y` | Rejected by `ffmpeg` if invalid |
| `--audio-bitrate` | `20k` | Mono `libopus` audio bitrate | Rejected by `ffmpeg` if invalid |

## Build & Development

### Rebuilding

Prerequisites: `ffmpeg` with `libx264` and `libopus` encoders, plus `ffprobe` on `PATH`.

Rebuild `badapple.py` from a 1080p source video:

```bash
python build.py bad_apple_1080p.mp4
```

The build script automatically crops black pillarbox bars on 16:9 sources (`1440:1080:240:0`), transcodes to pure-grayscale `960×720` H.264 (`veryslow`) and mono `20k` Opus, packs `player.py` and both streams into `badapple.py`, and runs the embedded self-test (`selftest ok`). The default build is ~**16.9 MB** (`< 20 MB`): ~3.65 MB video, ~513 KB audio, and ~35 KB player.

### Playing Any Video Directly

`player.py` works standalone (monochrome HD pipeline) without building `badapple.py`:

```bash
python player.py your_video.mp4
```

### Development Conventions

- `player.py` **must stay pure ASCII**. `build.py` embeds it as Latin-1; any non-ASCII byte would collide with variation-selector payload encoding.
- Keep `player.py` strictly stdlib-only to preserve the single-file zero-dependency design.
- `build.py` writes UTF-8 with BOM (`utf-8-sig`) intentionally: Windows PowerShell 5.1's `Get-Content` requires a BOM to decode UTF-8 instead of falling back to CP936.
- Audio backends: WinMM via `ctypes` on Windows, `libpulse-simple` with real latency compensation on Linux, `ffmpeg` → WAV → `AVAudioPlayer` on macOS, and `ffplay -stats` / `mpv` / `afplay` as fallbacks.
- `CONTRAST` (default `1.35`) is applied only in character fallback modes; Kitty / Sixel / iTerm2 preserve native grayscale gradients.

### Verification

- `python badapple.py --selftest`: validates embedded streams, base-235 round-trip, and all renderers.
- `python player.py --selftest`: runs the same assertions standalone.
- `python badapple.py --check`: manually inspect pixel geometry, protocol detection, and test graphics.
- Manual visual checks across target terminals (Windows Terminal, Konsole, etc.).

## How It Works

1. **Variation Selector Steganography**: Unicode defines 256 invisible Variation Selectors (`U+FE00`–`U+FE0F`, `U+E0100`–`U+E01EF`). `build.py` encodes the `latin-1` base-235 media streams and ASCII player source byte-for-byte into 240 of those code points (`0`–`15` → `U+FE00`–`U+FE0F`, `16`–`239` → `U+E0110`–`U+E01EF`) right after `🍎` (54 bytes → 55 characters).
2. **One-Line Bootstrap**: `badapple.py` consists solely of `exec("🍎⋯⋯".encode('u32')[8::4])`. UTF-32 lays out 4 bytes per code point; slicing `[8::4]` skips the BOM and `🍎`, extracting the low byte of every variation selector to reconstruct and execute the embedded script.
3. **Multi-Protocol Pixel & Differential Grayscale Rendering**: On startup, a single VT probe (`CSI 14 t`, `CSI 16 t`, Kitty graphics query, and `DA1` `\x1b[c`) detects pixel dimensions and graphics protocols. Kitty mode streams stdlib `zlib`-compressed 8-bit grayscale PNGs in place; Sixel mode packs 6-row bands using whole-scanline big-int bitwise operations with empty-plane pruning and RLE; text fallbacks use `DEC 2026` synchronized differential updates with sextant / quadrant / half-block glyphs.

Current artifact: ~16.9 MB; embedded `960×720` grayscale H.264 (30 fps, full 232 s including credits) + 48 kHz mono 20k Opus audio.

Whether `cat badapple.py` displays strictly as a single apple depends on whether the terminal renders variation selectors as zero-width and tolerates multi-million-character single lines (Windows terminals currently do not, so `cat` is unsupported on Windows).

## Acknowledgements & License

- Inspired by [kevinlinxc/badapple-in-an-emoji](https://github.com/kevinlinxc/badapple-in-an-emoji) and Paul Butler's [Sneaky Bits (emoji.paulbutler.org)](https://emoji.paulbutler.org/) ([original post](https://x.com/linguinelabs/status/2133963001506267398)).
- **Code license**: `build.py`, `player.py`, and the documentation in this repository are licensed under the [MIT License](LICENSE).
- **Media assets**: The *Bad Apple!!* shadow-art animation and soundtrack in `bad_apple.mp4`, `bad_apple_1080p.mp4`, and `badapple.py` remain the copyright of their original creators, included solely for technical demonstration and excluded from the MIT License.
