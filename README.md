# Bad Apple, 但只有一行 Python 命令

简体中文 | [English](README.en.md)

## 简介

<div align=center>
    <img src="docs/demo.gif" alt="终端操作演示">
</div>

`badapple-python` 把完整的 720p 黑白灰度 H.264 视频、Opus 音轨和终端播放器编码进单个 `🍎` 后的不可见 Unicode 变体选择符中。生成的 `badapple.py` 在抑制变体选择符的渲染器里只显示一行 `exec("🍎…".encode('u32')[8::4])`，运行后自动探测终端像素图形协议与窗口像素尺寸，以原生像素（Kitty / Sixel / iTerm2）或高阶字符模式同步播放画面与声音。

- **单文件**：约 16.9 MB（< 20 MB），一个 `🍎`，一个 `python badapple.py` 命令。
- **真像素 HD + 多级降级**：自动探测 Kitty 图形协议（256 级灰度 PNG）、黑白特化 Sixel（Windows Terminal 1.22+ / Konsole）、iTerm2 内联图像，以及六分块 / 四分块 / 半块 / 纯色块四档字符回退。
- **零第三方依赖**：播放器只用 Python 标准库；系统需要 `ffmpeg`。

## 终端兼容性

| OS | Shell / 终端 | `cat badapple.py` | `python badapple.py` |
|---|---|---|---|
| Windows 11 | Windows Terminal（`cmd`、Windows PowerShell 5.1、`pwsh` 7、WSL 标签页） | ❌ 崩溃或缺字方框 | ✅ 实测可播放 |
| Windows 11 | 传统控制台 `conhost`（`cmd`、Windows PowerShell 5.1、`pwsh` 7） | ❌ 缺字方框；`type` 另需 `chcp 65001` | ✅ 实测可播放 |
| Windows 11 | Git Bash（`mintty` 3.7.6） | ❌ 缺字方框；单行无响应 | ✅ 实测可播放 |
| Windows 11 + WSL2 | Ubuntu 24.04（Windows Terminal 中） | ❌ 随宿主，崩溃或方框 | ✅ 实测可播放（需安装 `ffmpeg`） |
| Linux(Manjaro) | zsh 5.92 | ✅ 无额外字符 | ✅ 实测可播放 |
| Other Linux | VTE、Kitty、WezTerm 等 | ⚠️ 未验证 | ⚠️ 未实机验证 |
| macOS | Terminal.app、iTerm2 | ⚠️ 未验证 | ⚠️ 未实机验证 |

其他注意点：

- Linux 与 WSL 优先通过 `libpulse-simple`（48 kHz）结合 `pa_simple_get_latency` 实时扣除服务端与虚拟机声卡延迟同步音频时钟（缺省时回退 `ffplay -stats` 主时钟）；SSH 或无声卡环境加 `--mute`。
- macOS 音频路径通过 `ctypes` 调用系统 `AVAudioPlayer`，尚未实机验证。
- WSL 默认未安装 `ffmpeg`，需要先执行 `sudo apt install ffmpeg`。

## 快速开始

### 前置条件

- Python 3.8 及以上版本（仅标准库，无需安装第三方包）。
- `ffmpeg` 在系统 `PATH` 中；Linux 或 WSL 播放声音还需要 `ffplay` 或 `mpv`。
- 终端支持 24 位真彩色与块字符。可先运行 `--check` 查看终端自报的能力。

### 播放单文件

从 [Release v1.0](https://github.com/Moemu/badapple-python/releases/tag/v1.0) 下载 [`badapple.py`](https://github.com/Moemu/badapple-python/releases/download/v1.0/badapple.py)，随后执行：

```bash
python badapple.py --check      # 可选：检查终端尺寸、块字符宽度与测试色块
python badapple.py              # 播放
```

预期结果：终端切入备用屏幕并隐藏光标，按当前窗口大小居中播放 30 fps 画面与同步音频；按 `Ctrl+C` 退出并恢复原界面。

没有音频设备（如 SSH 远程连接）时静音播放：

```bash
python badapple.py --mute
```

## 参数和选项

### 播放器参数（`badapple.py` 与 `player.py` 共用）

| 参数 | 默认行为 | 生效条件 | 失败或异常时的行为 |
|---|---|---|---|
| `--kitty` | 启用 Kitty 图形协议（8-bit 256 级灰度 PNG 原位替换） | 自动探测 `KGP` 响应为 `OK` 时优先启用（如新版 Konsole、Kitty、WezTerm、Ghostty）；或强制覆盖 | 若特定终端版本 KGP 表现异常，改用 `--sixel` |
| `--sixel` | 启用黑白特化 Sixel 图形协议（位运算打包 + RLE） | 自动探测 `DA1` 含 `;4;` 且无 KGP 时启用（Windows Terminal 1.22+、Konsole、mintty、foot、xterm） | 终端不支持 Sixel 时请改用 `--sextant` 或 `--quad` |
| `--iterm` | 启用 iTerm2 `OSC 1337` 内联图像协议（8-bit 灰度 PNG） | 无 KGP/Sixel 且 `TERM_PROGRAM` 为 iTerm2 / WezTerm / Tabby 时启用 | 不支持该序列的终端无画面输出 |
| `--sextant` | 启用 Unicode 13.0 六分块模式（每格 `2×3` 灰度像素） | 手动启用，适合无图形协议终端或 `asciinema` 录屏，纵向分辨率较四分块 +50% | 字体缺少 `U+1FB00`～`U+1FB3B` 时会显示缺字方框，改用 `--quad` |
| `--quad` | 启用四分块模式（每格 `2×2` 灰度像素） | 无图形协议时的现代终端默认回退 | 字体缺少 `U+2596`～`U+259F` 且无回退时改用 `--half` 或 `--plain` |
| `--half` | 启用半块模式（每格上下 2 像素，仅用 `▀` 与 `█`） | Windows 传统控制台 `conhost` 下默认回退 | 检测到块字符双倍宽度时自动降级为 `--plain` |
| `--plain` | 启用纯色块模式（每格 1 色，仅输出带背景色的空格） | 检测到块字符双倍宽度时自动回退 | 不依赖块字符字形，精度最低 |
| `--levels N` | 设置 Sixel 灰度级数（默认 `6`，范围 `2`～`16`） | 仅在 `--sixel` 下生效 | 超出范围自动钳位到 `2`～`16` |
| `--max-height N` | 限制像素协议渲染的最大像素高度（默认按窗口与内嵌高度 `720` 自动适配） | 仅在 `kitty` / `sixel` / `iterm` 下生效 | 超出范围自动钳位 |
| `--sync MS` | 音画偏移微调（毫秒，默认 `0`，负值延后画面/提前音频，正值提前画面） | 随时可用，适用于虚拟机录屏桥接存在额外宿主机音频延迟时手动对齐 | 超出 `-5000`～`5000` 自动钳位 |
| `--mute` | 静音播放，改用系统墙钟控制帧率 | 随时可用，适用于无声卡或 SSH 会话 | 仅依赖 `ffmpeg` 解码视频，不调用音频后端 |
| `--check` | 打印终端像素尺寸、Kitty/Sixel 探测结果、字符集与像素测试图后退出 | 随时可用 | 非交互终端下跳过交互查询，显示默认尺寸与 `?` |
| `--selftest` | 校验内嵌音视频流、base-235 编解码、灰度 PNG、Sixel 与字符渲染器 | 随时可用 | 任一断言失败时抛出 `AssertionError`，以非零状态退出 |

### 构建脚本参数（`build.py`）

| 参数 | 默认值 | 说明 | 失败时的行为 |
|---|---|---|---|
| `src` | 必填 | 源视频文件路径（推荐使用 1080p 源 `bad_apple_1080p.mp4`） | 文件不存在或 `ffmpeg` 无法解码时报错退出 |
| `--height` | `720` | 嵌入视频的编码高度（宽度按比例取偶数，4:3 下为 `960×720`） | 传非整数或过小值时由 `ffmpeg` 报错退出 |
| `--crf` | `39` | `libx264` 恒定质量因子（配合 `veryslow` + 长 GOP + 纯灰度清洗） | 传非整数时由 `argparse` 报错退出 |
| `--crop` | `auto` | `auto`（16:9 带黑边源自动裁居中 4:3）、`none` 或 `W:H:X:Y` | 参数非法时由 `ffmpeg` 报错退出 |
| `--audio-bitrate` | `20k` | 单声道 `libopus` 音频码率 | 参数非法时由 `ffmpeg` 报错退出 |

## 构建与开发

### 重新构建

前置条件：`ffmpeg` 带 `libx264`、`libopus` 编码器，`ffprobe` 可执行；否则转码或读取尺寸会失败。

使用以下命令从 1080p 源片重新构建 `badapple.py`：

```bash
python build.py bad_apple_1080p.mp4
```

构建脚本会自动裁剪 16:9 源片左右黑边（`1440:1080:240:0`），以 `libx264 veryslow`（纯灰度 `960×720`）和 `libopus 20k` 转码，把 `player.py` 与音视频流打包进 `badapple.py`，并自动执行内嵌自检。输出 `selftest ok` 表示打包完整。默认产物约 **16.9 MB**（`< 20 MB`），其中 `960×720` 视频约 3.65 MB、Opus 音频约 513 KB、播放器约 35 KB。

### 直接播放任意视频

`player.py` 可以独立运行（黑白灰度 HD 管线），不需要先构建 `badapple.py`：

```bash
python player.py your_video.mp4
```

### 开发约定

- `player.py` 必须保持纯 ASCII。`build.py` 以 Latin-1 读取它再嵌入；任何非 ASCII 字符都会被当成载荷字节。
- 播放器只用标准库，新增依赖会破坏“单文件零依赖”的前提。
- `build.py` 用 `utf-8-sig` 写出 UTF-8 BOM，必须保留：Windows PowerShell 5.1 的 `Get-Content` 只认带 BOM 的 UTF-8 文件，否则会按 CP936 解码并显示乱码。
- 播放器在 Windows 上通过 `ctypes` 调用 WinMM，在 Linux 上优先通过 `libpulse-simple` 播放并同步消费时钟，在 macOS 上经 `ffmpeg` 转 WAV 喂给 `AVAudioPlayer`，其余环境降级到 `ffplay -stats` 主时钟或 `mpv`/`afplay`。
- `CONTRAST`（默认 `1.35`）仅用于字符降级模式压低灰边；Kitty / Sixel / iTerm2 像素协议默认关闭对比度拉伸以保留原始平滑灰阶。

### 验证

- `python badapple.py --selftest`：校验内嵌流、base-235 往返与渲染增量。
- `python player.py --selftest`：同一套断言，不需要 `badapple.py`。
- `python badapple.py --check`：人工检查终端尺寸、块字符宽度和测试色块。
- 人工实际走查各终端兼容性

## 工作原理

1. **变体选择符隐藏**：Unicode 定义了 256 个不可见变体选择符（`U+FE00`～`U+FE0F`、`U+E0100`～`U+E01EF`）。`build.py` 把 `latin-1` 编码的 base-235 音视频流和播放器源码逐字节映射到其中 240 个码点（`0`～`15` 对应 `U+FE00`～`U+FE0F`，`16`～`239` 对应 `U+E0110`～`U+E01EF`），追加在 `🍎` 后。54 字节编码成 55 个字符。
2. **单行启动**：`badapple.py` 只包含 `exec("🍎⋯⋯".encode('u32')[8::4])`。UTF-32 按每字符 4 字节排列，切片 `[8::4]` 跳过 BOM 与 `🍎`，取出每个变体选择符的低字节还原源码并执行。
3. **多协议像素 / 灰度增量渲染**：启动时向终端发送 `CSI 14 t`、`CSI 16 t`、Kitty 图形查询与 `DA1`（`\x1b[c`）一次握手探测真实像素尺寸与图形协议支持。支持 Kitty 时以纯标准库 `zlib` 打包 8-bit 灰度 PNG 原位覆盖；支持 Sixel 时以整行大整数位运算打包 6 行带 + 空灰阶剪枝 + RLE 压缩；无图形协议时降级为基于 `DEC 2026` 同步刷新的六分块 / 四分块 / 半块增量字符渲染。

当前产物：约 16.9 MB；内嵌视频 960×720 纯灰度 H.264（30 fps，完整 232 秒含片尾），音频 48 kHz 单声道 20k Opus。

可见内容是否显示成“一行一苹果”，取决于终端是否把变体选择符当作零宽、且能否吞下百万字符的单行。Windows 实测均不满足，因此 `cat` 不在支持范围内。

## 致谢与版权说明

- 灵感与单行外壳形式参考自 [kevinlinxc/badapple-in-an-emoji](https://github.com/kevinlinxc/badapple-in-an-emoji) 及 Paul Butler 的 [Sneaky Bits（emoji.paulbutler.org）](https://emoji.paulbutler.org/)，原始推文[链接](https://x.com/linguinelabs/status/2133963001506267398)
- **代码许可**：本仓库中的 `build.py`、`player.py` 及文档采用 [MIT License](LICENSE) 开源。
- **媒体素材**：`bad_apple.mp4`、内嵌音视频与 `badapple.py` 中的《Bad Apple!!》影绘动画和音轨版权归原作者所有，仅用于技术演示，不包含在 MIT 许可范围内。
