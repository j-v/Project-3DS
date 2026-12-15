#!/bin/sh
#
# Extracts the headers of the 3DS SDK from the build container, so that the
# editor can resolve <3ds.h>, <citro2d.h> and <tremor/ivorbisfile.h> without a
# local devkitPro installation.
#
# The compiler itself is not copied: it is built for the container, and the
# editor only needs the headers. The script is safe to run more than once.

set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/.devkitpro"

if ! command -v 3dst > /dev/null 2>&1 && ! command -v uv > /dev/null 2>&1; then
    echo "3dst is needed to extract the headers: install 3dst, or run 'uv sync' in $ROOT to use the project environment" >&2
    exit 1
fi

# 3dst from this project's uv environment first (pyproject.toml declares
# threeds-tools), with PATH as fallback when uv is unavailable or the
# project env is not synced.
run_3dst() {
    if command -v uv > /dev/null 2>&1 \
        && { [ -x "$ROOT/.venv/bin/3dst" ] || ! command -v 3dst > /dev/null 2>&1; }; then
        uv run --project "$ROOT" 3dst "$@"
    else
        3dst "$@"
    fi
}

if [ -d "$DEST/libctru/include" ]; then
    echo "$DEST is already populated"
else
    mkdir -p "$DEST"

    # newlib, libstdc++ and the GCC headers, plus libctru and the portlibs,
    # which is where vorbisidec lives. The tar keeps the ownership of the host
    # user, so the extracted tree can be removed without root. The image
    # comes from 3dst.toml [container] (DKP_IMAGE overrides), and --config
    # pins the project root regardless of the caller's working directory.
    echo "Extracting the headers with 3dst dkp run"

    if [ -n "${DKP_IMAGE:-}" ]; then
        run_3dst dkp run --config "$ROOT/3dst.toml" --image "$DKP_IMAGE" -- sh -c 'cd /opt/devkitpro && tar -cf - \
            devkitARM/arm-none-eabi/include \
            devkitARM/lib/gcc/arm-none-eabi/*/include \
            libctru/include \
            portlibs/3ds/include' | tar -C "$DEST" -xf -
    else
        run_3dst dkp run --config "$ROOT/3dst.toml" -- sh -c 'cd /opt/devkitpro && tar -cf - \
            devkitARM/arm-none-eabi/include \
            devkitARM/lib/gcc/arm-none-eabi/*/include \
            libctru/include \
            portlibs/3ds/include' | tar -C "$DEST" -xf -
    fi
fi

# The version of the toolchain is part of the paths of the C++ and GCC
# headers. A "current" link keeps the editor configuration stable when the
# image is updated.
CXX_DIR="$(find "$DEST/devkitARM/arm-none-eabi/include/c++" -mindepth 1 -maxdepth 1 -type d | head -1)"
GCC_DIR="$(find "$DEST/devkitARM/lib/gcc/arm-none-eabi" -mindepth 1 -maxdepth 1 -type d | head -1)"

ln -sfn "$(basename "$CXX_DIR")" "$DEST/devkitARM/arm-none-eabi/include/c++/current"
ln -sfn "$(basename "$GCC_DIR")" "$DEST/devkitARM/lib/gcc/arm-none-eabi/current"

echo "The headers are in $DEST"
