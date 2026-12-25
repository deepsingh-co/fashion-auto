#!/usr/bin/env bash
# One-time setup for the meanwhile-mayank video engine.
set -e
command -v ffmpeg >/dev/null || { (apt-get update -qq && apt-get install -y -qq ffmpeg) || echo "Please install ffmpeg"; }
python3 -m pip install -q numpy scipy pillow opencv-python-headless 2>&1 | grep -v -i warning || true
python3 -m pip install -q faster-whisper 2>&1 | grep -v -i warning || echo "faster-whisper not installed: align.py will use its fallback"
python3 -c "import numpy, scipy, cv2, PIL; print('engine ready')"
