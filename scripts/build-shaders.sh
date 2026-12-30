#!/bin/sh
# Builds the shell's shaders (*.frag) into the .qsb files Quickshell loads. Needs qt6-shadertools; the results are committed,
# so only a change to a shader needs it.
set -eu
cd "$(dirname "$0")/../dotfiles/quickshell/.config/quickshell"
find . -name '*.frag' | while read -r f; do
    /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" --hlsl 50 --msl 12 -o "$f.qsb" "$f"
    echo "built $f.qsb"
done
