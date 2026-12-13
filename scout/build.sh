#!/usr/bin/env bash
set -euo pipefail
dir=$(cd "$(dirname "$0")" && pwd)
blender=${BLENDER:-blender}
export OPENBLAS_NUM_THREADS=1
if [[ ${1:-} = --kitchen ]]; then
    title='Cozinha 01'
    mkdir -p "$dir/dist/kitchen"
    (cd "$dir/dist/kitchen"; "$blender" -b --python-exit-code 1 -P "$dir/../v1/scene.py")
    src="$dir/dist/kitchen/Opus-Kitchen.blend"
    frame=(360)
    flags=(--kitchen)
else
    if (( $# < 1 || $# > 3 )); then
        echo 'Usage: bash scout/build.sh --kitchen | /path/file.blend [title] [frame]' >&2
        exit 2
    fi
    src=$(realpath "$1")
    title=${2:-Ambiente}
    flags=()
    frame=()
    if (( $# == 3 )); then frame=("$3"); fi
fi
cd "$dir"
if [[ ! -f node_modules/esbuild/package.json ]]; then npm ci --no-fund --no-audit; fi
"$blender" -b --disable-autoexec "$src" --python-exit-code 1 -P export.py -- "$dir/dist" "${frame[@]}"
node pack.mjs "$title" "${flags[@]}"
