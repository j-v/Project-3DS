#!/bin/sh
#
# Turns an address of a crash dump into a place in the source.
#
# The crash dumps of the homebrew launchers hold the address of the
# instruction that crashed, and the address the module of the game was
# loaded at. The difference is the offset into the program, which is what
# this script looks up (via `3dst dkp addr2line` in the devkitPro container).
#
#     ./tools/resolve-crash.sh 0x123456
#     ./tools/resolve-crash.sh 0x123456 0x08000000
#
# The address has to be looked up in the executable of the build that
# crashed, which can be given as a third argument.

set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ELF="${3:-$ROOT/project-3ds.elf}"

if [ ! -f "$ELF" ]; then
    echo "$ELF is missing, build the project first" >&2
    exit 1
fi

if [ $# -lt 1 ]; then
    echo "usage: $0 <address> [module base]" >&2
    exit 1
fi

ADDRESS="$1"
BASE="${2:-0}"

echo "address $ADDRESS, base $BASE"

# 3dst comes from this project's uv environment first (pyproject.toml
# declares threeds-tools; `uv sync` there once provisions it), with a
# `3dst` on PATH as fallback when uv is unavailable or the project env is
# not synced. --config pins the project root regardless of cwd.
if ! command -v 3dst > /dev/null 2>&1 && ! command -v uv > /dev/null 2>&1; then
    echo "3dst is needed to resolve crash addresses: install 3dst, or run 'uv sync' in $ROOT to use the project environment" >&2
    exit 1
fi

if [ -n "${DKP_IMAGE:-}" ]; then
    set -- addr2line --config "$ROOT/3dst.toml" --image "$DKP_IMAGE" --elf "$ELF" "$ADDRESS" "$BASE"
else
    set -- addr2line --config "$ROOT/3dst.toml" --elf "$ELF" "$ADDRESS" "$BASE"
fi

if command -v uv > /dev/null 2>&1 \
    && { [ -x "$ROOT/.venv/bin/3dst" ] || ! command -v 3dst > /dev/null 2>&1; }; then
    exec uv run --project "$ROOT" 3dst dkp "$@"
else
    exec 3dst dkp "$@"
fi
