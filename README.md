# ReelRinse

**A self-hosted video watermark remover you can use from your phone.** Pick a clip, draw a box around the watermark, and save the finished MP4.

[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+ for the CLI](https://img.shields.io/badge/CLI-Python%203.10%2B-3776AB?logo=python&logoColor=white)](clean.py)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=white)](studio/package.json)
[![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?logo=opencv&logoColor=white)](requirements.txt)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?logo=ffmpeg&logoColor=white)](backend/video.py)

**[Live demo · reelrinse.whaleproduction.com](https://reelrinse.whaleproduction.com/)** · [简体中文](README.zh-CN.md)

[Watch the 8-second comparison](https://michaelxu-dev.github.io/ReelRinse/) or tap the screenshot to try the editor. Anyone can preview a clip and draw a box. Uploads require a family code.

<p align="center">
  <a href="https://reelrinse.whaleproduction.com/"><img src="docs/screenshots/phone-en.jpg" width="390" alt="ReelRinse on a phone with an orange selection around SAMPLE in the sky above a lighthouse and the Upload &amp; process button below"></a>
</p>

## Try it on your phone

1. **Open the [studio](https://reelrinse.whaleproduction.com/).** Tap **EN** if the page opens in Chinese. Drag the slider across **SAMPLE** above the sun to see what changes.
2. Tap **Try a sample clip** to open the lighthouse video with **SAMPLE** already selected. Drag a corner to resize it, or tap **Select video** on the home screen to try your own clip. Your video stays on your device until you upload it.
3. Tap **Upload & process** and enter your family code when prompted. Review the result and tap **Download MP4**. On supported iPhones, use **Prepare to share or save** to save the clip to Photos.

<p align="center">
  <a href="https://reelrinse.whaleproduction.com/"><img src="docs/screenshots/desktop-en.jpg" width="820" alt="ReelRinse on desktop with a video drop area beside the lighthouse comparison slider"></a>
</p>

## Which mode should I use?

- **Manual** works for a logo, date stamp, or text that stays put. Draw one tight rectangle with a little room around the edges. The same area is repaired in every frame.
- **Auto** checks for a specific TikTok layout on 9:16 clips. It looks for the mark at mid-left and lower right. Other positions or logo styles may need manual selection. The ending is kept unless you choose to trim a detected outro.

The studio accepts MP4, MOV, and M4V clips up to **50 MB** and **60 seconds**. It exports H.264 MP4 at up to 1080p and 30 fps. Download your result within 30 minutes.

OpenCV fills the selected area using nearby pixels. A clear sky usually looks smoother than a face or moving text. Use only footage you own or have permission to edit.

## Run ReelRinse yourself

**[Download the source](https://github.com/michaelxu-dev/ReelRinse/archive/refs/heads/main.zip)** · [Self-host the studio](STUDIO.md) · [Deploy the public comparison](DEPLOY.md)

The studio runs on your own computer with Python 3.12, FFmpeg, and Node.js 22.12+. The [setup guide in Chinese](STUDIO.md) covers local testing, Docker, and Cloudflare Tunnel. The hosted studio records page views with IP and country or region for 30 days. The command-line tool below works offline after installation and needs no access code or AI model.

### Process the lighthouse clip offline

Install Python 3.10+ and FFmpeg with ffprobe and the libx264 encoder. On macOS, Homebrew users can run `brew install python@3.12 ffmpeg`. Download and unzip the source, then open a terminal in the project directory.

#### macOS and Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python clean.py docs/assets/lighthouse.mp4 result.mp4 --region 272 116 214 44
```

#### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe clean.py docs/assets/lighthouse.mp4 result.mp4 --region 272 116 214 44
```

Open `result.mp4` and look at the sky above the sun. You should see the sky where SAMPLE used to be. Choose a new output name for each run. The program refuses to replace an existing file.

## Command-line options

Examples below assume you have activated your environment with `source .venv/bin/activate` or the equivalent on Windows.

Use `--region X Y WIDTH HEIGHT` for an overlay that stays in one place for the entire clip. Values are in source pixels measured from the top left. The rectangle must fit inside the frame. Leave a few pixels around the lettering. Try a short clip first.

```sh
python clean.py input.mp4 output.mp4 --region 50 40 120 35
```

The included [portrait profile](profiles/portrait.json) is tuned to a 576 × 1024 layout with a red and cyan note, wordmark and account name. It samples colour near the expected locations, rejects brief matches and checks for a continuous end card. Use `--scan` to inspect the detected ranges before exporting.

```sh
python clean.py portrait.mp4 --scan
python clean.py portrait.mp4 cleaned.mp4 --outro keep
```

| Option | What it does |
| --- | --- |
| `--profile custom.json` | Use a copy of the portrait profile with adjusted positions and thresholds. |
| `--fixed 5 48.733` | Override detection. Switch from the first to the second position at 5 seconds and mark the end card from 48.733 seconds. These are examples. |
| `--outro keep` | Keep the original end card and sound. This is the default. |
| `--outro trim` | Cut the matched end card and its audio. |
| `--outro hold` | Replace the matched end card with the last repaired frame and end the audio there. |

Positions are profile-specific. `note` locates the round part of the symbol. `brand` and `handle` are left, top, right and bottom mask bounds. `protect_top` excludes rows above a chosen line from the repair. Different logos, sizes and paths may need code changes. This release does not follow arbitrary motion.

## Command-line limits

- The input must have even dimensions, a constant frame rate starting at zero, 8-bit YUV420P pixels and no rotation tag.
- Smooth areas work best. Details hidden behind an opaque mark cannot be recovered exactly. Fast motion and strong edges can look soft or flicker.
- Video is encoded as H.264. The first audio track is copied if present and needs to be MP4-compatible. Trimming may omit a partial audio packet at the cut. Separate subtitles, additional tracks and source metadata are not copied.
- The default profile and `--region` are separate modes. Only profile mode handles an end card.

## Development

```sh
python -m unittest -v test_clean
python -m http.server 8000 --directory docs
```

Visit [localhost:8000](http://localhost:8000/). With an activated environment, run `bash tools/demo.sh` to regenerate the original silent animation, process it through the CLI and combine the frames for the slider. The demo uses a single video so both sides stay aligned during playback and seeking. All artwork is generated by [tools/scene.py](tools/scene.py).

Publish the static `docs` folder on GitHub Pages or follow the [Cloudflare Pages instructions](DEPLOY.md). The comparison page runs without a backend or API keys. Contributions with a reproducible example and tests are welcome. Please keep personal footage out of issues and pull requests.

## License

[MIT](LICENSE) © 2026 Michael Xu. The bundled Manrope font is distributed under the [SIL Open Font License](docs/assets/manrope-LICENSE.txt).
