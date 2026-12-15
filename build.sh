#!/bin/sh
#
# Builds the project, runs the tests, or packages the installable CIA.
#
# The build runs inside the devkitPro container via `3dst dkp`, so that the
# toolchain only has to be set up once. The workspace is mounted into the
# container, which means that every object file, every converted texture and
# the finished binary end up on the disk of the host, and that the writable
# layer of the container is thrown away when it exits. Image, mounts and
# environment forwarding come from the [container] section of 3dst.toml
# (this script and tools/ are remounted read-only inside the container).
#
# The container has no tool that can write a CIA, so makerom runs on the host
# (`3dst dkp makerom`: pinned, checksum-verified, cached outside the
# checkout): it only needs the ELF and the metadata the container just built.

set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
TARGET="${TARGET:-project-3ds}"

# `3dst` comes from this project's uv environment first (pyproject.toml
# declares threeds-tools, so `uv run` syncs the editable sibling checkout
# and provides the entry point — the version the project locks, not
# whatever happens to be installed globally). A `3dst` on PATH is the
# fallback when uv is unavailable or the project env is not synced.
# Places with neither (CI, until threeds-tools is published) use the
# deprecated manual docker fallback instead — see the check below.
run_3dst() {
    if command -v uv > /dev/null 2>&1 \
        && { [ -x "$ROOT/.venv/bin/3dst" ] || ! command -v 3dst > /dev/null 2>&1; }; then
        uv run --project "$ROOT" 3dst "$@"
    else
        3dst "$@"
    fi
}

# `3dst dkp` runs make in the devkitPro container. DKP_IMAGE, if set, still
# overrides the image configured in 3dst.toml [container]. The explicit
# --config keeps the project root (mounts, read-only remounts, forwarded
# env) correct no matter where this script is invoked from: 3dst otherwise
# resolves 3dst.toml from the caller's working directory.
dkp_make() {
    if [ -n "${DKP_IMAGE:-}" ]; then
        run_3dst dkp make --config "$ROOT/3dst.toml" --image "$DKP_IMAGE" -- "$@"
    else
        run_3dst dkp make --config "$ROOT/3dst.toml" -- "$@"
    fi
}

# The version comes from the git tags. It is resolved on the host because the
# devkitPro image does not necessarily have git, and then passed to make as
# APP_VERSION. An explicitly set APP_VERSION wins, which is useful for a
# build from a source archive that has no tags.
APP_VERSION="${APP_VERSION:-}"
if [ -z "$APP_VERSION" ]; then
    APP_VERSION="$("$ROOT/tools/version.sh")"
fi

# The Makefile interpolates APP_VERSION into a shell command, so it is
# validated here instead of being trusted because it normally comes from a tag
SEMVER='^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$'
if ! printf '%s\n' "$APP_VERSION" | grep -Eq "$SEMVER"; then
    echo "APP_VERSION is not a semantic version: $APP_VERSION" >&2
    exit 1
fi

export APP_VERSION

if [ "${1:-}" = "version" ]; then
    echo "$APP_VERSION"
    exit 0
fi

if ! command -v 3dst > /dev/null 2>&1 && ! command -v uv > /dev/null 2>&1; then
    # Deprecated fallback — see header of tools/docker-build.sh.
    exec "$ROOT/tools/docker-build.sh" "$@"
fi

# Pull (or confirm) the configured image up front, with a clear error.
if [ -n "${DKP_IMAGE:-}" ]; then
    run_3dst dkp pull --config "$ROOT/3dst.toml" --image "$DKP_IMAGE" >/dev/null || exit 1
else
    run_3dst dkp pull --config "$ROOT/3dst.toml" >/dev/null || exit 1
fi

build_cia() {
    if [ ! -f "$ROOT/$TARGET.elf" ] || [ ! -f "$ROOT/$TARGET.smdh" ]; then
        echo "$TARGET.elf and $TARGET.smdh are needed to build the CIA" >&2
        exit 1
    fi

    # Pinned host-native makerom from the 3dst tool cache (fetched once,
    # checksum-verified; progress goes to stderr, stdout is the path).
    makerom="$(run_3dst dkp makerom --print-path)" || exit 1

    # The Home Menu draws the top screen from a banner, but the package is
    # valid without one. assets/banner.bnr is used unless BANNER points at
    # another one
    banner="${BANNER-$ROOT/assets/banner.bnr}"
    if [ ! -f "$banner" ] && [ -n "$BANNER" ]; then
        echo "BANNER is set to $banner, which does not exist" >&2
        exit 1
    fi
    if [ -f "$banner" ]; then
        set -- -banner "$banner"
    else
        set --
    fi

    echo "Packaging $TARGET.cia"
    "$makerom" -f cia -target t -exefslogo \
        -o "$ROOT/$TARGET.cia" \
        -elf "$ROOT/$TARGET.elf" \
        -rsf "$ROOT/$TARGET.rsf" \
        -icon "$ROOT/$TARGET.smdh" "$@"
}

# The tests are built as native binaries for the machine running this build,
# and they only need this project: the differential outcomes are frozen in
# tests/fixtures
if [ "$1" = "test" ]; then
    shift
    echo "Running the tests in the devkitPro container"
    dkp_make -f Makefile.tests BUILD=build-tests-container test "$@"
    exit 0
fi

# The CIA is built from the same ELF as the 3dsx, so this builds the project
# first and then packs the result
if [ "$1" = "cia" ]; then
    shift
    echo "Building in the devkitPro container"
    dkp_make "$@"
    build_cia
    exit 0
fi

echo "Building in the devkitPro container"

dkp_make "$@"
