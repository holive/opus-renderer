#!/bin/bash
set -eu
mkdir -p frames prints
bash compile
g++ shutter.cpp -o shutter -std=c++17 -march=native -O3 -ffast-math -fopenmp -l:libembree4.so.4
OMP_NUM_THREADS=9 ./render 1080 14 108-191 0-107 2>render.log
OMP_NUM_THREADS=8 ./shutter 0 191 2>shutter.log
mkdir -p large/frames
ln -sf ../k.bin large/k.bin
(cd large && OMP_NUM_THREADS=9 ../render 2160 14 191 2>log)
