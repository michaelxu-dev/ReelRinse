#!/usr/bin/env bash
# Run from the root of the repository with the project's venv active.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -r -- "$tmp"' EXIT
python tools/scene.py "$tmp/lighthouse.mp4"
python clean.py "$tmp/lighthouse.mp4" "$tmp/result.mp4" --region 272 116 214 44
# Two halves in one stream guarantee the exact same frame on both sides while seeking.
ffmpeg -v error -i "$tmp/lighthouse.mp4" -i "$tmp/result.mp4" \
  -filter_complex '[0:v][1:v]hstack=inputs=2,scale=1920:600' -an \
  -c:v libx264 -crf 16 -preset medium -movflags +faststart "$tmp/compare.mp4"
ffmpeg -v error -i "$tmp/compare.mp4" -frames:v 1 -q:v 2 "$tmp/compare.jpg"
cp "$tmp/lighthouse.mp4" "$tmp/compare.mp4" "$tmp/compare.jpg" docs/assets/
