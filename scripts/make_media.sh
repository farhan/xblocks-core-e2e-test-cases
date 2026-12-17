#!/usr/bin/env bash
# Build the local test clips used by the Video tests (served through a Playwright route).
# One 6-second clip (test pattern + 440 Hz tone) in every format the Video player supports.
# Needs ffmpeg. Output: assets/media/clip.mp4, clip.webm, hls/clip.m3u8 + segments.
set -euo pipefail

OUT="$(cd "$(dirname "$0")/.." && pwd)/assets/media"
SECONDS_LONG=6
rm -rf "$OUT"
mkdir -p "$OUT/hls"

INPUT=(-f lavfi -i "testsrc2=size=640x360:rate=25:duration=${SECONDS_LONG}"
       -f lavfi -i "sine=frequency=440:duration=${SECONDS_LONG}")
FF=(ffmpeg -hide_banner -loglevel error -y)

"${FF[@]}" "${INPUT[@]}" -c:v libx264 -profile:v baseline -pix_fmt yuv420p -b:v 300k -g 50 -keyint_min 50 -sc_threshold 0 \
  -c:a aac -b:a 64k -movflags +faststart -shortest "$OUT/clip.mp4"

"${FF[@]}" "${INPUT[@]}" -c:v libvpx-vp9 -b:v 300k -deadline realtime -cpu-used 8 \
  -c:a libopus -b:a 64k -shortest "$OUT/clip.webm"

"${FF[@]}" -i "$OUT/clip.mp4" -c copy -f hls -hls_time 2 -hls_playlist_type vod \
  -hls_segment_filename "$OUT/hls/clip%d.ts" "$OUT/hls/clip.m3u8"

ls -l "$OUT" "$OUT/hls"
