#!/usr/bin/env python3
"""Local, rule-based repair for a known watermark layout. No model or network."""

import argparse
import json
import os
import subprocess as sp
import sys
import tempfile
from fractions import Fraction
from itertools import groupby
from pathlib import Path

import cv2 as cv
import numpy as np

DEFAULT = Path(__file__).resolve().parent / "profiles" / "portrait.json"
FF = ["ffmpeg", "-nostdin", "-v", "error", "-xerror"]


def probe(path):
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_streams",
        "-show_entries",
        "frame=best_effort_timestamp_time",
        "-of",
        "json",
        str(path),
    ]
    info = json.loads(sp.check_output(cmd))
    if not info.get("streams"):
        raise ValueError("No video track found.")
    s = info["streams"][0]
    fps = Fraction(s["r_frame_rate"])
    times = [float(f["best_effort_timestamp_time"]) for f in info["frames"]]
    if not times or any(abs(t * float(fps) - i) > 0.1 for i, t in enumerate(times)):
        raise ValueError(
            "Use constant frame rate video with timestamps starting at zero."
        )
    if s["pix_fmt"] != "yuv420p" or any(
        d.get("rotation") for d in s.get("side_data_list", [])
    ):
        raise ValueError("Use 8-bit YUV420P video without a rotation tag.")
    return s, fps, len(times)


def raw_frames(src, size):
    w, h = size
    cmd = FF + [
        "-i",
        str(src),
        "-map",
        "0:v:0",
        "-fps_mode",
        "passthrough",
        "-pix_fmt",
        "yuv420p",
        "-f",
        "rawvideo",
        "-",
    ]
    length = w * h * 3 // 2
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        while True:
            block = proc.stdout.read(length)
            if not block:
                break
            if len(block) != length:
                raise ValueError("Incomplete frame.")
            yield block
        if proc.wait():
            raise ValueError("FFmpeg could not decode this video.")


def planes(data, size):
    w, h = size
    raw = np.frombuffer(data, np.uint8)
    y = raw[: w * h].reshape(h, w)
    u, v = raw[w * h :].reshape(2, h // 2, w // 2)
    return y, u, v


def color_score(u, v, box, threshold):
    # Red and cyan fringes have opposite signs in the two chroma planes.
    x1, y1, x2, y2 = (a // 2 for a in box)
    diff = u[y1:y2, x1:x2].astype(np.int16) - v[y1:y2, x1:x2]
    return min(np.count_nonzero(diff > threshold), np.count_nonzero(diff < -threshold))


def note_matches(u, v, x, y):
    # Verify the spatial pattern as well as the total red/cyan pixel counts.
    x, y = x // 2, y // 2
    patch = (slice(y - 19, y + 9), slice(x - 10, x + 15))
    p = u[patch].astype(np.int16) - v[patch]
    return (
        np.count_nonzero(p[2:11, 12:15] > 35) >= 3
        and np.count_nonzero(p[12:23, 2:8] > 35) >= 4
        and np.count_nonzero(p[5:15, 16:24] < -35) >= 2
        and np.count_nonzero(p[19:28, 8:19] < -35) >= 5
        # The two narrow fringes are local. A colourful background can hit
        # all four small windows without showing the glyph.
        and np.count_nonzero(np.abs(p) > 35) <= 240
        and np.count_nonzero(p[:5] > 35) <= 25
    )


def mark_matches(y, u, v, mark):
    """Require the white glyph and label as well as the two coloured edges."""
    x, z = mark["note"]
    if not note_matches(u, v, x, z):
        return False
    x1, y1, x2, y2 = mark["brand"]
    glyph = y[z - 38 : z + 18, x - 20 : x + 30]
    label = y[y1:y2, x1:x2]
    return (
        np.count_nonzero(glyph > 180) >= 140
        and np.count_nonzero(label > 180) >= 170
        and np.count_nonzero(glyph[20:40, 29:34] > 160) >= 18
    )


def classify(data, cfg):
    y, u, v = planes(data, cfg["size"])
    limit = cfg["color_threshold"]
    scores = []
    for mark in cfg["marks"]:
        x, z = mark["note"]
        scores.append(
            color_score(u, v, (x - 24, z - 42, x + 36, z + 24), limit)
            if mark_matches(y, u, v, mark)
            else 0
        )
    peak = max(scores)
    if peak >= cfg["min_color_pixels"] and scores.count(peak) == 1:
        return scores.index(peak)
    outro = cfg["outro"]
    # This template's final card has a coloured centre logo and a flat dark top bar.
    if (
        peak < cfg["min_color_pixels"]
        and color_score(u, v, outro["center_box"], limit) >= outro["min_color_pixels"]
        and y[:64].std() < 4
        and 22 < y[:64].mean() < 50
    ):
        return -2
    return -1


def runs(labels):
    start = 0
    for label, group in groupby(labels):
        end = start + sum(1 for _ in group)
        yield start, end, label
        start = end


def plan(labels, cfg, fps):
    # Reject isolated colour hits. Only a continuous suffix can be a title card.
    result = list(labels)
    end = len(labels)
    for a, b, tag in runs(labels):
        if tag == -2:
            seconds = (b - a) / float(fps)
            if (
                b == len(labels)
                and a > 0
                and cfg["outro"]["min_seconds"]
                <= seconds
                <= cfg["outro"]["max_seconds"]
            ):
                end = a
            else:
                result[a:b] = [-1] * (b - a)
        elif tag >= 0 and b - a < cfg["min_segment_frames"]:
            result[a:b] = [-1] * (b - a)
    return result, end


def region_mask(box, size):
    """Use a fixed pixel rectangle for a logo that stays put throughout the clip."""
    x, y, rw, rh = box
    w, h = size
    if not (0 <= x < x + rw <= w and 0 <= y < y + rh <= h):
        raise ValueError("Region must fit the frame. Use X Y WIDTH HEIGHT in pixels.")
    if rw == w and rh == h:
        raise ValueError("The repair needs some visible background.")
    mask = np.zeros((h, w), np.uint8)
    mask[y : y + rh, x : x + rw] = 255
    return mask


def mask_for(mark, size):
    w, h = size
    if "region" in mark:
        return region_mask(mark["region"], size)
    x, y = mark["note"]
    mask = np.zeros((h, w), np.uint8)
    # Approximate the three components separately, with a margin for colour bleed.
    cv.circle(mask, (x, y), 19, 255, -1)
    cv.rectangle(mask, (x + 1, y - 33), (x + 19, y + 2), 255, -1)
    cv.ellipse(mask, (x + 16, y - 17), (13, 11), 20, 0, 360, 255, -1)
    for label in ("brand", "handle"):
        l, t, r, b = mark[label]
        if not (0 <= l < r < w and 0 <= t < b < h):
            raise ValueError("Mask coordinates are outside the frame.")
        cv.rectangle(mask, (l, t), (r, b), 255, -1)
    return cv.dilate(mask, cv.getStructuringElement(cv.MORPH_ELLIPSE, (5, 5)))


def prepare(mask, protect_top=0):
    # Repair only the small window containing the mask, at half luma resolution.
    x, y, w, h = cv.boundingRect(mask)
    rows = slice(max(0, y // 2 - 12), min(mask.shape[0] // 2, (y + h + 1) // 2 + 12))
    cols = slice(max(0, x // 2 - 12), min(mask.shape[1] // 2, (x + w + 1) // 2 + 12))
    window = (
        slice(rows.start * 2, rows.stop * 2),
        slice(cols.start * 2, cols.stop * 2),
    )
    m = mask[window]
    half = (m.shape[1] // 2, m.shape[0] // 2)
    sm = cv.resize(m, half, interpolation=cv.INTER_AREA)
    chroma = cv.dilate(sm, cv.getStructuringElement(cv.MORPH_ELLIPSE, (5, 5)))
    details = []
    for box, mask_small, alpha in ((window, sm, m), ((rows, cols), chroma, chroma)):
        fill = (mask_small > 0).astype(np.uint8) * 255
        edge = cv.GaussianBlur(cv.dilate(alpha, np.ones((5, 5), np.uint8)), (9, 9), 1.5)
        # Keep the subtitle band out of the feathering margin, including chroma.
        scale = 1 if box == window else 2
        edge[: max(0, (protect_top + scale - 1) // scale - box[0].start)] = 0
        details.append((box, fill, edge.astype(np.float32) / 255))
    return details


def repair(data, size, details):
    # Navier-Stokes inpainting propagates neighbouring intensities without learned weights.
    result = bytearray(data)
    for i, plane in enumerate(planes(result, size)):
        box, mask, alpha = details[min(i, 1)]
        tile = plane[box]
        small = (
            cv.resize(tile, mask.shape[::-1], interpolation=cv.INTER_AREA)
            if not i
            else tile
        )
        filled = cv.inpaint(small, mask, 4, cv.INPAINT_NS)
        filled = cv.GaussianBlur(filled, (7, 7), 1.5)
        if not i:
            filled = cv.resize(filled, tile.shape[::-1], interpolation=cv.INTER_CUBIC)
        tile[:] = np.rint(filled * alpha + tile * (1.0 - alpha)).astype(np.uint8)
    return result


def fixed_segments(times, count, fps):
    # The two supplied timestamps refer to the first frame of the new segment.
    switch, end = [round(t * float(fps)) for t in times]
    if not 0 <= switch <= end <= count or end == 0:
        raise ValueError("Check the switch and end times against the clip duration.")
    return [0] * switch + [1] * (end - switch) + [-2] * (count - end), end


def audio_cut(src, boundary):
    # Stream copy uses complete packets. Exclude any packet crossing the title card.
    params = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "packet=pts_time,duration_time",
        "-of",
        "json",
        str(src),
    ]
    packets = json.loads(sp.check_output(params)).get("packets", [])
    for pkt in packets:
        start = float(pkt["pts_time"])
        if start + float(pkt.get("duration_time", 0)) > boundary + 0.000002:
            return max(0.0, start - 0.0001)
    return boundary


def encode(src, dest, stream, fps, cfg, labels, end, mode):
    w, h = cfg["size"]
    patches = [
        prepare(mask_for(m, (w, h)), m.get("protect_top", 0)) for m in cfg["marks"]
    ]
    stop = end if mode == "trim" else len(labels)
    alter_tail = end < len(labels) and mode != "keep"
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
    if alter_tail:
        cmd += ["-t", str(audio_cut(src, end / float(fps)))]
    cmd += [
        "-i",
        str(src),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0?",
        "-map_metadata",
        "-1",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-preset",
        "medium",
        "-c:a",
        "copy",
    ]
    for key, flag in [
        ("color_space", "-colorspace"),
        ("color_primaries", "-color_primaries"),
        ("color_transfer", "-color_trc"),
        ("color_range", "-color_range"),
    ]:
        if stream.get(key) not in (None, "unknown", "unspecified"):
            cmd += [flag, stream[key]]
    cmd += ["-movflags", "+faststart", str(dest)]
    last = None
    with sp.Popen(cmd, stdin=sp.PIPE) as proc:
        with proc.stdin:
            for i, frame in enumerate(raw_frames(src, (w, h))):
                if i >= stop:
                    continue
                tag = labels[i]
                if tag >= 0:
                    last = repair(frame, (w, h), patches[tag])
                elif i < end or mode == "keep":
                    last = frame
                proc.stdin.write(last)
        if proc.wait():
            raise ValueError("FFmpeg could not encode the output.")
    if probe(dest)[2] != stop:
        raise ValueError("Unexpected output frame count. Export cancelled.")


def main():
    parser = argparse.ArgumentParser(
        description="ReelRinse repairs video overlays locally with OpenCV and FFmpeg."
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument(
        "--region",
        nargs=4,
        type=int,
        metavar=("X", "Y", "W", "H"),
        help="Repair a fixed rectangle throughout the video (pixels from top left)",
    )
    parser.add_argument(
        "--profile",
        type=Path,
        default=DEFAULT,
        help="JSON file with positions and colour thresholds",
    )
    parser.add_argument(
        "--outro",
        choices=("keep", "trim", "hold"),
        default="keep",
        help="Keep the end card (default), trim it or hold the final picture without audio",
    )
    parser.add_argument(
        "--fixed",
        nargs=2,
        type=float,
        metavar=("SWITCH_SEC", "OUTRO_SEC"),
        help="Set the switch time and end card start in seconds for two-position profiles",
    )
    parser.add_argument(
        "--scan",
        action="store_true",
        help="Print the frame plan without writing a video",
    )
    args = parser.parse_args()
    src = args.input.expanduser().resolve(strict=True)
    if not args.scan and not args.output:
        parser.error("Provide a new output file or use --scan.")
    if not args.scan:
        dest = args.output.expanduser().absolute()
        if dest.suffix.lower() != ".mp4" or os.path.lexists(dest):
            parser.error(
                "Use an unused .mp4 file name. Existing files are never replaced."
            )
    if args.region and (args.fixed or args.outro != "keep" or args.profile != DEFAULT):
        parser.error(
            "--region works on the whole video. Omit --profile, --fixed and --outro."
        )
    s, fps, count = probe(src)
    size = [s["width"], s["height"]]
    if any(d % 2 for d in size):
        raise ValueError("Use even video dimensions for YUV420P.")
    if args.region:
        region_mask(args.region, size)
        cfg = {"size": size, "marks": [{"name": "region", "region": args.region}]}
    else:
        cfg = json.loads(args.profile.read_text(encoding="utf-8"))
    if cfg["size"] != size:
        raise ValueError(
            "Profile size mismatch. Choose a matching --profile or use --region."
        )
    cv.setNumThreads(1)
    if args.region:
        labels, end = [0] * count, count
    elif args.fixed:
        if len(cfg["marks"]) != 2:
            raise ValueError("--fixed needs a profile with two positions.")
        labels, end = fixed_segments(args.fixed, count, fps)
    else:
        tags = [classify(f, cfg) for f in raw_frames(src, cfg["size"])]
        if count != len(tags):
            raise ValueError("Decoded frame count differs from the probe.")
        labels, end = plan(tags, cfg, fps)
    for a, b, tag in runs(labels):
        name = (
            {-2: "end card", -1: "unchanged"}.get(tag)
            if tag < 0
            else cfg["marks"][tag]["name"]
        )
        print(f"[{a}, {b})   {a / float(fps):.3f}–{b / float(fps):.3f} s   {name}")
    if args.scan:
        return
    if not any(t >= 0 for t in labels):
        raise ValueError("No matching overlay found. No output written.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        temp = Path(td) / "output.mp4"
        encode(src, temp, s, fps, cfg, labels, end, args.outro)
        os.link(temp, dest)
    print(f"Saved {dest}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, sp.CalledProcessError, cv.error) as exc:
        sys.exit(f"Error — {exc}")
