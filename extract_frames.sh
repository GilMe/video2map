#!/usr/bin/env bash
# Pull still frames out of a walkthrough video so Claude can read them.
# Usage: ./extract_frames.sh path/to/video.mp4 [frames_per_second]
set -euo pipefail
video="${1:?usage: $0 video.mp4 [frames_per_second]}"
fps="${2:-1}"
mkdir -p frames
ffmpeg -hide_banner -loglevel error -y -i "$video" -vf "fps=${fps},scale=1280:-2" -q:v 3 frames/frame_%04d.jpg
echo "Wrote $(ls frames | wc -l) frames to frames/"
