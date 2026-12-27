# ReelRinse 帧干净

[打开对比演示](https://michaelxu-dev.github.io/ReelRinse/?lang=zh) · [下载 v1.0.0 源码](https://github.com/michaelxu-dev/ReelRinse/archive/refs/tags/v1.0.0.zip) · [English](README.md)

帧干净是一个在电脑上运行的 Python 视频工具，用 OpenCV 估算水印遮挡的区域，用 FFmpeg 输出 MP4。安装完成后可离线使用，无需 AI 模型。公开演示页只播放预先处理好的示例。另有可自行部署的[家庭工作台](STUDIO.md)，支持上传、触摸框选、自动识别、进度显示和下载。请只处理自己拥有或获准编辑的素材。

## 用自带示例试一次

准备 Python 3.10 或更新版本，以及带 ffprobe 和 libx264 的 FFmpeg。Mac 安装了 Homebrew 的话可以运行 `brew install python@3.12 ffmpeg`。解压源码，进入项目文件夹。

macOS 或 Linux 终端运行以下命令。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python clean.py docs/assets/lighthouse.mp4 result.mp4 --region 272 116 214 44
```

Windows PowerShell 运行以下命令。

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe clean.py docs/assets/lighthouse.mp4 result.mp4 --region 272 116 214 44
```

打开 result.mp4，查看太阳上方 SAMPLE 字样的变化。每次运行都要给新的输出文件名，程序不会覆盖旧文件。

## 处理自己的视频

**水印位置固定时**，将示例路径换成自己的文件，调整 `--region X Y WIDTH HEIGHT`。四个整数依次表示距左侧像素数、距顶部像素数、宽度、高度。选择能包住水印并稍留边缘的矩形。这个模式对全片同一位置生效，不处理片尾。

**水印在两个位置间跳转时**，可以使用内置的 [竖屏配置](profiles/portrait.json)。它针对 576 × 1024 视频中两个已知位置的红青色标志、平台文字和账号，无法跟踪任意移动轨迹。先运行下面的命令检查识别时间，再导出。

```sh
.venv/bin/python clean.py input.mp4 --scan
.venv/bin/python clean.py input.mp4 cleaned.mp4 --outro keep
```

| 参数 | 效果 |
| --- | --- |
| --profile custom.json | 使用自定义配置文件。可复制 portrait.json 调整坐标和颜色阈值。 |
| --fixed 5 48.733 | 跳过检测，指定第 5 秒换位置、48.733 秒进入片尾。两个时间都只是举例。 |
| --outro keep | 默认保留原片尾画面和声音。 |
| --outro trim | 剪掉识别到的片尾和相应声音。 |
| --outro hold | 最后一帧定格至原画面结束，片尾静音。 |

配置中的 note 对应音符下部圆心，brand 和 handle 的四个数是左、上、右、下边界。protect_top 用于保护上方字幕。不同尺寸或图案可能需要修改 clean.py 里的 note_matches 和 mask_for。自动检测可能误判，先查看 --scan 结果。

## 适用范围

- 仅支持宽高均为偶数、无旋转标记、时间戳从零开始、恒定帧率的 8 位 YUV420P 视频。
- 修补根据周围像素估算，不能精确还原被盖住的细节。平滑背景更自然，人物、纹理和快速运动可能出现模糊或闪动。
- 视频重新编码为 H.264，文件大小可能变化。仅复制第一条可封装到 MP4 的音轨。剪片尾时可能丢弃跨越切点的音频包。独立字幕轨、其他音轨和源文件元数据不保留。

运行 `.venv/bin/python -m unittest -v` 检查测试。用 `python3 -m http.server 8000 --directory docs` 预览网站。代码采用 [MIT 许可](LICENSE)，字体许可见 [Manrope](docs/assets/manrope-LICENSE.txt)。
