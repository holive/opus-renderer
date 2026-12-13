#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

case "${1:-v1}" in
  v1)
    shift || true
    exec bash v1/build.sh "$@"
    ;;
  v2)
    if (( $# != 1 )); then echo 'Usage: bash start.sh v2' >&2; exit 2; fi
    ;;
  v7)
    shift
    # Read the optional renderer without switching branches or overwriting V1/V2.
    ref=refs/remotes/origin/photo-v7
    if ! git rev-parse --verify --quiet "$ref^{commit}" >/dev/null; then
      ref=refs/heads/photo-v7
      if ! git rev-parse --verify --quiet "$ref^{commit}" >/dev/null; then
        echo 'Fetch V7 with git fetch origin photo-v7:refs/remotes/origin/photo-v7' >&2
        exit 1
      fi
    fi
    mkdir -p .opus-v7
    git archive "$ref" v7 render.cpp optics.hpp 'photo/*.hpp' photo/story_v1.py photo/dome_convert.py |
      tar -xf - -C .opus-v7
    exec bash .opus-v7/v7/run "$@"
    ;;
  *)
    echo 'Usage: bash start.sh [v1 [--frame 0..359] | v2 | v7 [oak-photo]]' >&2
    exit 2
    ;;
esac

# Original V2 rendering path. Run python3 encode.py after this step.
mkdir -p frames prints
bash compile
g++ shutter.cpp -o shutter -std=c++17 -march=native -O3 -ffast-math -fopenmp -l:libembree4.so.4
OMP_NUM_THREADS=9 ./render 1080 14 108-191 0-107 2>render.log
OMP_NUM_THREADS=8 ./shutter 0 191 2>shutter.log
mkdir -p large/frames
ln -sf ../k.bin large/k.bin
(cd large && OMP_NUM_THREADS=9 ../render 2160 14 191 2>log)
