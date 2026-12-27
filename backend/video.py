"""Single job subprocess. No web secrets, network input or paths from clients."""

import json
import math
import subprocess as sp
import sys
from fractions import Fraction
from pathlib import Path

import cv2 as cv

import clean

FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-filter_threads", "2"]
READ = [
    "-protocol_whitelist",
    "file,pipe",
    "-f",
    "mov",
    "-threads",
    "2",
    "-i",
    "input.mov",
]
LIMIT = 60


class Reject(Exception):
    pass


def status(stage, progress, **data):
    print(json.dumps(dict(stage=stage, progress=progress, **data)), flush=True)


def check():
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-f",
        "mov",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,color_transfer,duration:stream_side_data=rotation",
        "-of",
        "json",
        "input.mov",
    ]
    meta = json.loads(sp.check_output(cmd, timeout=15))
    stream = next((s for s in meta["streams"] if s["codec_type"] == "video"), None)
    if not stream or stream["codec_name"] not in (
        "h264",
        "hevc",
        "av1",
        "mpeg4",
        "vp9",
    ):
        raise Reject("format")
    if stream.get("color_transfer") in ("smpte2084", "arib-std-b67"):
        raise Reject("hdr")
    w, h = stream["width"], stream["height"]
    duration = float(meta["format"].get("duration", 0))
    vd = float(stream.get("duration", duration))
    if not 0 < duration <= LIMIT + 0.05 or not 0 < vd <= LIMIT + 0.05:
        raise Reject("duration")
    if max(w, h) > 4096 or min(w, h) < 64 or w * h > 4096 * 2160:
        raise Reject("dimensions")
    try:
        rate = Fraction(stream["avg_frame_rate"])
    except (ValueError, ZeroDivisionError):
        rate = Fraction(30)
    if rate > 125:
        raise Reject("rate")
    # Container duration often includes a partial frame. Preserve a matching
    # nominal rate so the last frame is not dropped by rounding the average.
    try:
        nominal = Fraction(stream.get("r_frame_rate", "0/1"))
        if 0 < nominal <= 30 and abs(nominal - rate) < 0.06:
            rate = nominal
    except (ValueError, ZeroDivisionError):
        pass
    fps = next(
        (
            x
            for x in (
                Fraction(24000, 1001),
                Fraction(24),
                Fraction(25),
                Fraction(30000, 1001),
                Fraction(30),
            )
            if abs(rate - x) < 0.01
        ),
        Fraction(30),
    )
    return vd, fps, any(s["codec_type"] == "audio" for s in meta["streams"])


def normalize(duration, fps):
    # Duration and output frame caps also protect against false container metadata.
    vf = (
        "scale=w='if(gte(iw,ih),min(iw,1920),min(iw,1080))':"
        "h='if(gte(iw,ih),min(ih,1080),min(ih,1920))':force_original_aspect_ratio=decrease:"
        f"force_divisible_by=2,setsar=1,fps={fps},format=yuv420p"
    )
    cmd = (
        FF
        + READ
        + [
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-t",
            "60.1",
            "-frames:v",
            str(math.ceil(float(fps) * 60.1)),
            "-vf",
            vf,
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-sn",
            "-dn",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-maxrate",
            "18M",
            "-bufsize",
            "24M",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            "work.mp4",
        ]
    )
    sp.run(cmd, check=True, timeout=155)
    # Metadata-only probe after the bounded decode.
    out = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,nb_frames,color_space,color_primaries,color_range,color_transfer",
                "-of",
                "json",
                "work.mp4",
            ],
            timeout=10,
        )
    )["streams"][0]
    count = int(out["nb_frames"])
    w, h = out["width"], out["height"]
    if (
        not count
        or count > math.ceil(60.1 * float(fps))
        or min(w, h) < 48
        or max(w, h) > 1920
    ):
        raise Reject("format")
    if abs(count / float(fps) - duration) > 1.0:
        raise Reject("format")
    return out, count


def inspect_profile(frame, size, cfg):
    if size == cfg["size"]:
        return clean.classify(frame, cfg)
    y, u, v = clean.planes(frame, size)
    # Sampling in the original reference grid makes the colour tests scale with the video.
    packed = b"".join(
        cv.resize(p, d, interpolation=cv.INTER_AREA).tobytes()
        for p, d in ((y, (576, 1024)), (u, (288, 512)), (v, (288, 512)))
    )
    return clean.classify(packed, cfg)


def main():
    cv.setNumThreads(1)
    options = json.loads(sys.argv[1])
    status("checking", 1)
    duration, fps, audio = check()
    status("preparing", 5)
    stream, count = normalize(duration, fps)
    Path("input.mov").unlink()
    w, h = size = [stream["width"], stream["height"]]
    cfg = json.loads(clean.DEFAULT.read_text())
    auto = options["mode"] == "auto"
    if (auto or options["trim"]) and abs(w / h - 9 / 16) > 0.025:
        raise Reject("manual")
    if auto or options["trim"]:
        labels = []
        for i, b in enumerate(clean.raw_frames(Path("work.mp4"), size)):
            labels.append(inspect_profile(b, size, cfg))
            if i % 18 == 0:
                status("detecting", 18 + int(20 * i / count))
        if len(labels) != count:
            raise Reject("format")
        labels, end = clean.plan(labels, cfg, fps)
    else:
        end = count
    if auto:
        if not any(t >= 0 for t in labels):
            raise Reject("manual")
        patches = []
        for m in cfg["marks"]:
            mask = clean.mask_for(m, cfg["size"])
            if size != cfg["size"]:
                mask = cv.resize(mask, (w, h), interpolation=cv.INTER_NEAREST)
            patches.append(
                clean.prepare(mask, round(m.get("protect_top", 0) * h / 1024))
            )
    else:
        x, y, bw, bh = options["box"]
        x1, y1, x2, y2 = (
            round(x * w),
            round(y * h),
            min(round((x + bw) * w), w),
            min(round((y + bh) * h), h),
        )
        if x2 - x1 < 4 or y2 - y1 < 4 or bw * bh > 0.20:
            raise Reject("box")
        mask = clean.region_mask((x1, y1, x2 - x1, y2 - y1), size)
        patches = [clean.prepare(mask)]
        labels = [0] * count
    stop = end if options["trim"] else count
    if stop < 1:
        raise Reject("format")
    cmd = FF + [
        "-f",
        "rawvideo",
        "-pix_fmt",
        "yuv420p",
        "-s",
        f"{w}x{h}",
        "-framerate",
        str(fps),
        "-i",
        "-",
    ]
    if audio and stop < count:
        cmd += ["-t", str(clean.audio_cut("work.mp4", stop / float(fps)))]
    cmd += [
        "-i",
        "work.mp4",
        "-map",
        "0:v:0",
        "-map",
        "1:a:0?",
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-crf",
        "18",
        "-maxrate",
        "12M",
        "-bufsize",
        "16M",
        "-preset",
        "veryfast",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
    ]
    for k, flag in [
        ("color_space", "-colorspace"),
        ("color_primaries", "-color_primaries"),
        ("color_range", "-color_range"),
        ("color_transfer", "-color_trc"),
    ]:
        if stream.get(k) not in (None, "unknown", "unspecified"):
            cmd += [flag, stream[k]]
    cmd += ["result.mp4"]
    with sp.Popen(cmd, stdin=sp.PIPE) as enc:
        with enc.stdin:
            for i, b in enumerate(clean.raw_frames(Path("work.mp4"), size)):
                if i >= stop:
                    continue
                tag = labels[i]
                if i % 9 == 0:
                    status("repairing", 38 + int(58 * i / stop))
                enc.stdin.write(clean.repair(b, size, patches[tag]) if tag >= 0 else b)
        if enc.wait():
            raise Reject("process")
    status("verifying", 97)
    info = json.loads(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=nb_frames",
                "-of",
                "json",
                "result.mp4",
            ],
            timeout=10,
        )
    )
    if int(info["streams"][0]["nb_frames"]) != stop:
        raise Reject("process")
    status(
        "verified",
        99,
        duration=round(stop / float(fps), 2),
        trimmed=round((count - stop) / float(fps), 2),
        width=w,
        height=h,
        frames=stop,
        changed=sum(t >= 0 for t in labels[:stop]),
        size=Path("result.mp4").stat().st_size,
    )


if __name__ == "__main__":
    try:
        main()
    except Reject as exc:
        status("failed", 0, error=str(exc))
        sys.exit(2)
    except (
        sp.SubprocessError,
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        cv.error,
    ):
        status("failed", 0, error="format")
        sys.exit(2)
