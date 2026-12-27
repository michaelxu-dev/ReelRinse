# ReelRinse · 帧干净

**用手机浏览器就能给视频去水印，处理服务可以搭在自己的电脑上。** 选一段视频，用手指框住水印，处理好后把 MP4 存回手机。

[![MIT 许可](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![命令行工具需要 Python 3.10+](https://img.shields.io/badge/CLI-Python%203.10%2B-3776AB?logo=python&logoColor=white)](clean.py)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white)](studio/package.json)
[![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)](requirements.txt)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?logo=ffmpeg&logoColor=white)](backend/video.py)

**[在线体验 · reelrinse.whaleproduction.com](https://reelrinse.whaleproduction.com/)** · [English](README.md)

[看 8 秒钟的处理前后对比](https://michaelxu-dev.github.io/ReelRinse/?lang=zh)，也可以点下图打开工作台。预览和框选无需登录，上传处理时需要家庭访问码。

<p align="center">
  <a href="https://reelrinse.whaleproduction.com/"><img src="docs/screenshots/phone-zh.jpg" width="390" alt="手机上的帧干净编辑页面，橙色选框已框住灯塔上方的 SAMPLE 水印，下方是上传并处理按钮"></a>
</p>

## 用手机试一遍

1. **打开[工作台](https://reelrinse.whaleproduction.com/)**，在灯塔画面上左右拖动滑杆，看看太阳上方的 **SAMPLE** 字样有什么变化。
2. **点「先用示例试试」**，水印已经框好了。拖动四角就能调整范围。也可以在首页点「选择视频」，用自己的片段试试。预览和框选都在手机上完成。
3. **点「上传并处理」**，按提示输入家庭访问码。看过成片后点「下载视频」。支持系统分享的 iPhone 还可以点「准备分享或存到相册」，再从分享菜单保存视频。

<p align="center">
  <a href="https://reelrinse.whaleproduction.com/"><img src="docs/screenshots/desktop-zh.jpg" width="820" alt="电脑版帧干净，左侧可选择或拖入视频，右侧可拖动滑杆对比灯塔示例的处理效果"></a>
</p>

## 选手动还是自动？

- **手动框选**适合位置固定的标志、日期或文字。框住水印，边缘稍留一点空隙。整段视频都会修补这个位置。
- **自动识别**适合水印在左侧中部和右下角交替出现的 9∶16 TikTok 竖屏视频。其他位置或图案可能识别不到。默认保留片尾，也可以勾选剪掉识别到的片尾。

工作台支持 MP4、MOV 和 M4V，单个视频最大 **50 MB**，最长 **60 秒**。成片为 H.264 编码的 MP4，最高 1080p、30 fps。请在处理完成后 30 分钟内下载。

帧干净用 OpenCV 根据周围像素修补画面。像示例中的天空，背景简单时效果更自然。水印盖住人脸或移动文字时，修补处可能有些模糊。请只处理自己拥有或获准编辑的视频。

## 在自己的电脑上运行

**[下载最新源码](https://github.com/michaelxu-dev/ReelRinse/archive/refs/heads/main.zip)** · [搭建家庭工作台](STUDIO.md) · [发布对比演示页](DEPLOY.md)

家庭工作台使用 Python 3.12、FFmpeg 和 Node.js 22.12 以上版本。[部署指南](STUDIO.md)介绍了本地测试、Docker 和 Cloudflare Tunnel。在线工作台会记录访问时间、IP 和大致国家或地区，明细保留 30 天。下面的命令行工具安装后可离线运行，无需访问码或 AI 模型。

### 用命令行处理灯塔示例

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

## 命令行参数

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

## 命令行工具的适用范围

- 仅支持宽高均为偶数、无旋转标记、时间戳从零开始、恒定帧率的 8 位 YUV420P 视频。
- 修补根据周围像素估算，不能精确还原被盖住的细节。平滑背景更自然，人物、纹理和快速运动可能出现模糊或闪动。
- 视频重新编码为 H.264，文件大小可能变化。仅复制第一条可封装到 MP4 的音轨。剪片尾时可能丢弃跨越切点的音频包。独立字幕轨、其他音轨和源文件元数据不保留。

## 开发与许可

运行 `.venv/bin/python -m unittest -v test_clean` 测试命令行工具。用 `python3 -m http.server 8000 --directory docs` 启动本地服务，在 [localhost:8000](http://localhost:8000/) 预览对比演示。

代码采用 [MIT 许可](LICENSE)，字体许可见 [Manrope](docs/assets/manrope-LICENSE.txt)。
