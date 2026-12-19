# badapple-hd

`badapple-hd` 将完整的 H.264 视频、AAC（Advanced Audio Coding，高级音频编码）音轨和终端播放器编码到单个 `🍎` 后的不可见 Unicode 变体选择符中。生成的 `badapple.py` 在终端里只显示一行代码，运行后按当前窗口尺寸以 24 位真彩色播放画面与声音。

本项目保留可读的播放器源码 [player.py](player.py) 与构建脚本 [build.py](build.py)，你可以直接审阅逻辑，也可以把任意视频打包成同款单行脚本。

> 注意：不要用图形文本编辑器或 IDE（Integrated Development Environment，集成开发环境）打开 `badapple.py`，也不要在 Windows Terminal 中直接 `cat badapple.py`。该文件单行包含约 216 万个变体选择符，编辑器排版时会卡死，Windows Terminal 1.25 的字素簇缓冲区则会发生访问冲突崩溃；请直接用 `python badapple.py` 运行，或仅查看去除变体选择符后的可见行。

## 快速开始

### 前置条件

- Python 3.8 及以上版本（仅用标准库，无需安装第三方包）。
- `ffmpeg`（必须在系统 `PATH` 中；Linux 或 WSL 上播放声音还需要 `ffplay` 或 `mpv`）。

### 播放单文件

运行前可以先检查当前终端的真彩色与块字符支持：

```bash
python badapple.py --check
```

确认输出正常后，执行播放：

```bash
python badapple.py
```

预期结果：终端切入备用屏幕并隐藏光标，按当前窗口大小居中播放 30 fps 画面与同步音频。按 `Ctrl+C` 可随时退出并恢复原终端界面。

如果当前环境没有音频设备（例如通过 SSH（Secure Shell，安全外壳协议）远程连接），加上 `--mute` 静音播放：

```bash
python badapple.py --mute
```

### 不打包直接播放任意视频

`player.py` 可以独立运行，不需要先构建 `badapple.py`：

```bash
python player.py your_video.mp4
```

### 从视频重新构建 `badapple.py`

准备源视频后，运行 `build.py` 重新编码并打包：

```bash
python build.py bad_apple.mp4
```

构建脚本会用 `libx264` 和 `aac` 转码，把 [player.py](player.py) 与音视频流打包进 `badapple.py`，并自动执行内嵌自检。输出 `selftest ok` 表示打包完整。

如需减小单文件体积，可以调高 CRF（Constant Rate Factor，恒定质量因子）或降低编码高度：

```bash
python build.py bad_apple.mp4 --crf 42 --height 240
```

## 参数与选项

### 播放器参数（`badapple.py` 与 `player.py` 共用）

| 参数 | 默认行为 | 生效条件 | 失败或异常时的行为 |
|---|---|---|---|
| `--quad` | 启用四分块模式（每格 2×2 像素、24 位真彩色） | 强制覆盖自动检测；在 Windows Terminal、mintty、Linux、macOS 下默认启用 | 字体缺少 `U+2596`～`U+259F` 且终端无字体回退时，缺字会显示为方框 |
| `--half` | 启用半块模式（每格上下 2 像素，仅用 `▀` 与 `█`） | 强制覆盖自动检测；在 Windows 传统控制台（`conhost`）下默认启用 | 终端将块字符按双倍宽度绘制时，自动降级为 `--plain` |
| `--plain` | 启用纯色块模式（每格 1 色，仅输出带背景色的空格） | 强制覆盖自动检测；检测到块字符双倍宽度时自动回退 | 不依赖任何块字符字形，画面横向与纵向精度减半 |
| `--mute` | 静音播放，改用系统墙钟控制帧率 | 随时可用，适用于无声卡或 SSH 远程会话 | 仅依赖 `ffmpeg` 解码视频，不调用音频后端 |
| `--check` | 打印终端尺寸、块字符列宽、默认模式与测试色块后退出 | 随时可用 | 非交互终端下无法读取列宽，显示为 `?` |
| `--selftest` | 校验内嵌音视频流、base-235 编解码与渲染增量回放 | 随时可用 | 任一断言失败时抛出 `AssertionError` 并以非零状态退出 |

### 构建脚本参数（`build.py`）

| 参数 | 默认值 | 说明 | 失败时的行为 |
|---|---|---|---|
| `src` | 必填 | 源视频文件路径 | 文件不存在或 `ffmpeg` 无法解码时直接报错退出 |
| `--crf` | `38` | `libx264` 恒定质量因子，数值越大体积越小、画质越低 | 传非整数时由 `argparse` 报错退出 |
| `--height` | `270` | 嵌入视频的编码高度（宽度按原比例取偶数） | 传非整数或过小值时由 `ffmpeg` 报错退出 |

## 终端兼容性

下表区分“本机实测”与“基于机制推断”，方便按环境选择参数。

| 终端与 Shell | 自动模式 | 兼容状态 | 验证方式 | 说明与建议 |
|---|---|---|---|---|
| Windows Terminal（`cmd`、`Windows PowerShell 5.1`、`pwsh 7`、`WSL` 标签页） | `--quad` | 可直接播放（勿直接 `cat`） | 本机实测配置与渲染 | 默认 `Cascadia Mono` 覆盖全部 16 个四分块字形，原生支持真彩色与字体回退。直接 `cat badapple.py` 会将 216 万个变体选择符压入同一字素簇，导致 Windows Terminal 1.25 崩溃 |
| Windows 传统控制台 `conhost`（`cmd.exe`、`Windows PowerShell 5.1`、`pwsh 7`） | `--half` | 可直接播放 | 本机实测（CP936 与 CP65001） | 启动时自动开启 VT（Virtual Terminal，虚拟终端）模式；默认 `新宋体` 缺少四分块字形，自动切换半块模式；在中文系统 CP936 下块字符宽度实测为 1 列 |
| Git Bash（`mintty 3.7.6`） | `--quad` | 视宽度设置而定 | 本机实测 | 默认与 `zh_CN.UTF-8` 下块字符宽 1 列；若开启 `Charwidth=ambig-wide`（`LANG` 含 `@cjkwide`），`█` 和 `▀` 占 2 列，播放器已自动识别并回退 `--plain`。若字体缺四分块字形，手动加 `--half` |
| WSL（Ubuntu 24.04 Bash） | `--quad` | 装完 `ffmpeg` 后可用 | 本机实测 | 需执行 `sudo apt install ffmpeg`。WSLg 环境通过 `ffplay` 走 PulseAudio 出声；无音频环境加 `--mute` |
| Termius（本地终端 / SSH） | `--quad` | 本地可用，SSH 需 `--mute` | 查验客户端内核推断（未实机播放） | 客户端基于 `xterm.js` 并内置 JetBrains Mono、Fira Code 等 Nerd Font，支持真彩色与块字符。通过 SSH 连远端主机时，音频会在远端播放或报错，须加 `--mute`；带宽紧张时可缩小窗口或加 `--plain` |
| macOS 终端（Terminal.app、iTerm2 等） | `--quad` | 理论可用 | 未实机验证 | 通过 `ctypes` 调用系统 `AVAudioPlayer` 播放并同步时钟；`Terminal.app` 仅支持 256 色，建议用 iTerm2、Ghostty 或 Kitty 获得 24 位真彩色 |

## 限制与故障排查

- **运行时依赖 `ffmpeg`**：找不到 `ffmpeg` 时程序会退出并提示 `needs ffmpeg`。请安装 `ffmpeg` 并将其目录加入 `PATH`。
- **Linux 与 WSL 音画同步**：Windows 使用 `winmm` 的 `waveOut` 硬件位置作为音频时钟，Linux 路径通过 `ffplay` 或 `mpv` 子进程播放并用墙钟计时，画面会比声音起步略早约几百毫秒。
- **文件体积**：默认参数下 `badapple.py` 约 8.5 MB（其中 H.264 视频约 1.18 MB、AAC 音频约 924 KB，经 UTF-8 变体选择符编码后约为原字节数的 4 倍）。
- **画面出现方框或错位**：先运行 `python badapple.py --check`。若 15 个块字符中有方框，改用 `--half`；若两行半块无法对齐，改用 `--plain`。
- **对比度调整**：播放器默认应用 `1.5` 倍对比度（`player.py` 中的 `CONTRAST`），用来减少源片运动模糊在低分辨率下产生的灰边。如需原始灰度，将 `CONTRAST` 改为 `1` 后重新构建。

## 工作原理简述

1. **变体选择符隐藏**：Unicode 共定义了 256 个不可见变体选择符（`U+FE00`～`U+FE0F` 与 `U+E0100`～`U+E01EF`）。`build.py` 把播放器脚本和 `latin-1` 编码的 base-235 音视频流逐字节映射到其中 240 个码点（`0`～`15` 对应 `U+FE00`～`U+FE0F`，`16`～`239` 对应 `U+E0110`～`U+E01EF`），追加在 `🍎` 后。
2. **单行启动**：`badapple.py` 仅包含 `exec("🍎⋯⋯".encode('u32')[8::4])`。UTF-32 编码按每字符 4 字节排列，切片 `[8::4]` 跳过 BOM（Byte Order Mark，字节序标记）与 `🍎`，直接取出每个变体选择符的低字节还原源码并执行。
3. **增量渲染与画面比例**：终端单个字符格的宽高比约 1:2，播放器按 `cw = round(ch * AR * 2)` 计算网格保证圆形不变形。每帧仅输出相对上一帧发生变化的字符格区间，200×50 终端下平均每帧输出约 13 KB、单帧渲染耗时约 2.5 ms。

## 致谢与版权说明

- 灵感与单行外壳形式参考自 [kevinlinxc/badapple-in-an-emoji](https://github.com/kevinlinxc/badapple-in-an-emoji) 及 Paul Butler 的 [Sneaky Bits（emoji.paulbutler.org）](https://emoji.paulbutler.org/)。本项目全部构建与播放代码均为独立重写，未复制原仓库代码。
- **代码许可**：本仓库中的 `build.py`、`player.py` 及文档采用 [MIT License](LICENSE) 开源。
- **媒体素材说明**：如仓库或发行包附带预生成的 `badapple.py`，其中内嵌的《Bad Apple!!》影绘动画与音轨版权归原作者所有，仅用于技术演示，不包含在 MIT 许可范围内。
