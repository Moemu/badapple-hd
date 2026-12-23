# badapple-hd

## 简介

[![asciicast](https://asciinema.org/a/1276793.svg)](https://asciinema.org/a/1276793)

`badapple-hd` 把完整的 H.264 视频、AAC（Advanced Audio Coding，高级音频编码）音轨和终端播放器编码进单个 `🍎` 后的不可见 Unicode 变体选择符中。生成的 `badapple.py` 在抑制变体选择符的渲染器里只显示一行 `exec("🍎…".encode('u32')[8::4])`，运行后按当前窗口尺寸以 24 位真彩色播放画面与声音。

- **单文件**：约 8.5 MB，一个 `🍎`，一个 `python badapple.py` 命令。
- **自适应画面**：四分块、半块、纯色三档渲染，按窗口自动居中与缩放。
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

- Linux 与 WSL 优先通过 `libpulse-simple` 按 40 ms 缓冲消费进度同步音频时钟（缺省时回退 `ffplay -stats` 主时钟）；SSH 或无声卡环境加 `--mute`。
- macOS 音频路径通过 `ctypes` 调用系统 `AVAudioPlayer`，尚未实机验证。
- WSL 默认未安装 `ffmpeg`，需要先执行 `sudo apt install ffmpeg`。

## 快速开始

### 前置条件

- Python 3.8 及以上版本（仅标准库，无需安装第三方包）。
- `ffmpeg` 在系统 `PATH` 中；Linux 或 WSL 播放声音还需要 `ffplay` 或 `mpv`。
- 终端支持 24 位真彩色与块字符。可先运行 `--check` 查看终端自报的能力。

### 播放单文件

从 [Release v1.0](https://github.com/Moemu/badapple-hd/releases/tag/v1.0) 下载 [`badapple.py`](https://github.com/Moemu/badapple-hd/releases/download/v1.0/badapple.py)，随后执行：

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
| `--quad` | 启用四分块模式（每格 2×2 像素、24 位真彩色） | 强制覆盖自动检测；Windows Terminal、mintty、Linux、macOS 下默认启用 | 字体缺少 `U+2596`～`U+259F` 且终端无字体回退时，缺字会显示为方框 |
| `--half` | 启用半块模式（每格上下 2 像素，仅用 `▀` 与 `█`） | 强制覆盖自动检测；Windows 传统控制台 `conhost` 下默认启用 | 终端把块字符按双倍宽度绘制时，自动降级为 `--plain` |
| `--plain` | 启用纯色块模式（每格 1 色，仅输出带背景色的空格） | 强制覆盖自动检测；检测到块字符双倍宽度时自动回退 | 不依赖块字符字形，画面横向与纵向精度减半 |
| `--mute` | 静音播放，改用系统墙钟控制帧率 | 随时可用，适用于无声卡或 SSH 会话 | 仅依赖 `ffmpeg` 解码视频，不调用音频后端 |
| `--check` | 打印终端尺寸、块字符列宽、默认模式与测试色块后退出 | 随时可用 | 非交互终端下无法读取列宽，显示为 `?` |
| `--selftest` | 校验内嵌音视频流、base-235 编解码与渲染增量回放 | 随时可用 | 任一断言失败时抛出 `AssertionError`，以非零状态退出 |

### 构建脚本参数（`build.py`）

| 参数 | 默认值 | 说明 | 失败时的行为 |
|---|---|---|---|
| `src` | 必填 | 源视频文件路径 | 文件不存在或 `ffmpeg` 无法解码时报错退出 |
| `--crf` | `38` | `libx264` 恒定质量因子，数值越大体积越小、画质越低 | 传非整数时由 `argparse` 报错退出 |
| `--height` | `270` | 嵌入视频的编码高度（宽度按原比例取偶数） | 传非整数或过小值时由 `ffmpeg` 报错退出 |

## 构建与开发

### 重新构建

前置条件：`ffmpeg` 带 `libx264`、`aac` 编码器，`ffprobe` 可执行；否则转码或读取尺寸会失败。

使用以下命令重新构建 `badapple.py`, 其中 `<PATH_TO_BAD_APPLE>` 替换为你电脑里面的 Bad Apple 视频路径。

```bash
python build.py <PATH_TO_BAD_APPLE>
```

构建脚本会用 `libx264` 和 `aac` 转码，把 `player.py` 与音视频流打包进 `badapple.py`，并自动执行内嵌自检。输出 `selftest ok` 表示打包完整。默认产物约 8.5 MB，其中视频约 1.18 MB、音频约 924 KB。

源片只有 480×360。同一套编码参数下实测的视频流体积如下（成品按 4.07 倍估算）：

| 配置 | 视频流 | 成品（约） |
|---|---|---|
| `--height 270 --crf 38`（默认） | 1.18 MB | 8.5 MB |
| `--height 360 --crf 38` | 1.60 MB | 10.3 MB |
| `--height 360 --crf 34` | 2.03 MB | 12.0 MB |
| `--height 360 --crf 28` | 3.12 MB | 16.5 MB |

成品体积按变体选择符编码约 4.07 倍的膨胀率估算。`--height` 高于源片 360 行只会插值放大，不增加细节。

### 直接播放任意视频

`player.py` 可以独立运行，不需要先构建 `badapple.py`：

```bash
python player.py your_video.mp4
```

### 开发约定

- `player.py` 必须保持纯 ASCII。`build.py` 以 Latin-1 读取它再嵌入；任何非 ASCII 字符都会被当成载荷字节。
- 播放器只用标准库，新增依赖会破坏“单文件零依赖”的前提。
- `build.py` 用 `utf-8-sig` 写出 UTF-8 BOM，必须保留：Windows PowerShell 5.1 的 `Get-Content` 只认带 BOM 的 UTF-8 文件，否则会按 CP936 解码并显示乱码。
- 播放器在 Windows 上用 `ctypes` 直接调用 WinMM，在 Linux 上优先通过 `libpulse-simple` 播放并同步消费时钟，在 macOS 上调用 `AVAudioPlayer`，其余环境依次降级到 `ffplay -stats` 主时钟或 `mpv`/`afplay`。
- 默认的 1.5 倍对比度由 `player.py` 中的 `CONTRAST` 控制，用来压掉低分辨率下的运动灰边；改成 `1` 可还原原始对比度。

### 验证

- `python badapple.py --selftest`：校验内嵌流、base-235 往返与渲染增量。
- `python player.py --selftest`：同一套断言，不需要 `badapple.py`。
- `python badapple.py --check`：人工检查终端尺寸、块字符宽度和测试色块。
- 人工实际走查各终端兼容性

## 工作原理

1. **变体选择符隐藏**：Unicode 定义了 256 个不可见变体选择符（`U+FE00`～`U+FE0F`、`U+E0100`～`U+E01EF`）。`build.py` 把 `latin-1` 编码的 base-235 音视频流和播放器源码逐字节映射到其中 240 个码点（`0`～`15` 对应 `U+FE00`～`U+FE0F`，`16`～`239` 对应 `U+E0110`～`U+E01EF`），追加在 `🍎` 后。54 字节编码成 55 个字符。
2. **单行启动**：`badapple.py` 只包含 `exec("🍎⋯⋯".encode('u32')[8::4])`。UTF-32 按每字符 4 字节排列，切片 `[8::4]` 跳过 BOM 与 `🍎`，取出每个变体选择符的低字节还原源码并执行。
3. **增量渲染**：播放器按 `cw = round(ch * AR * 2)` 计算保持宽高比的字符网格，每帧只输出相对上一帧变化的字符区间。200×50 终端下 30 fps，平均约 13 KB/帧，单帧渲染约 2.5 ms。

当前产物：8,544,749 字节、2,167,941 个字符，其中 2,167,911 个变体选择符；内嵌视频 360×270 H.264（30 fps），音频 44.1 kHz 单声道 AAC。

可见内容是否显示成“一行一苹果”，取决于终端是否把变体选择符当作零宽、且能否吞下百万字符的单行。Windows 实测均不满足，因此 `cat` 不在支持范围内。

## 致谢与版权说明

- 灵感与单行外壳形式参考自 [kevinlinxc/badapple-in-an-emoji](https://github.com/kevinlinxc/badapple-in-an-emoji) 及 Paul Butler 的 [Sneaky Bits（emoji.paulbutler.org）](https://emoji.paulbutler.org/)，原始推文[链接](https://x.com/linguinelabs/status/2133963001506267398)
- **代码许可**：本仓库中的 `build.py`、`player.py` 及文档采用 [MIT License](LICENSE) 开源。
- **媒体素材**：`bad_apple.mp4`、内嵌音视频与 `badapple.py` 中的《Bad Apple!!》影绘动画和音轨版权归原作者所有，仅用于技术演示，不包含在 MIT 许可范围内。
