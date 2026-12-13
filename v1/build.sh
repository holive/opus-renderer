#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if (( $# )); then
  if [[ $# != 2 || $1 != --frame || ! ${2:-} =~ ^[0-9]{1,3}$ ]] || (( 10#$2 > 359 )); then
    echo 'Usage: bash start.sh v1 [--frame 0..359]' >&2
    exit 2
  fi
fi
mkdir -p frames prints
blender -b --python-exit-code 1 -P scene.py
test -s k.bin
for program in render shutter
do
  g++ "$program.cpp" -o "$program" -std=c++17 -march=native -O3 -ffast-math -fopenmp -l:libembree4.so.4
done
if (( $# )); then
  OMP_NUM_THREADS=9 ./render 1080 14 "$2"
  printf -v file 'frames/%03d' "$((10#$2))"
  ffmpeg -v error -y -i "$file.ppm" -frames:v 1 -update 1 "$file.png"
  exit 0
fi
python3 sound.py
OMP_NUM_THREADS=9 ./render 1080 14 0-359
OMP_NUM_THREADS=3 ./shutter 0 359
bash finish.sh
