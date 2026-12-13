#!/bin/bash
set -eu
mkdir -p frames prints large/frames
bash compile
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-9}
./render 1080 14 0-191 2>render.log
./shutter 0 191 2>shutter.log
ln -sf ../k.bin large/k.bin
(cd large && ../render 2160 14 191 2>log)
python3 encode.py
