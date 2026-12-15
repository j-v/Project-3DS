#!/usr/bin/env python3
"""Generates the Project-3DS synthetic test song fixture.

Creates, under the emulated SD card:

    project-ds/ogg/pv_999.ogg   quadraphonic OGG: 440/554.37/660/880 Hz
    project-ds/dsc/pv_999_easy.dsc
    project-ds/db/pv_999.txt
    3ds/dspfirm.cdc             32 KiB of zeros (libctru only needs the file)

Existing files are never overwritten without --force, because the frozen
baseline in .research/baseline was captured with the current fixture.

    uv run python tools/azahar/make_fixture.py [--sdmc DIR] [--force]
"""

import argparse
import hashlib
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

W = Path(__file__).resolve().parents[3]
DEFAULT_SDMC = W / "emudata/sdmc"

TONES = ((440.0, "a"), (554.37, "b"), (660.0, "c"), (880.0, "d"))
DURATION_S = 32
AMPLITUDE = 0.25

# 32 kHz-ish stereo is fine for the DSP, but the fixture stays at 44.1 kHz to
# match the game's real files.
RATE = 44100

CHART = (
    b"".join(  # little-endian u32 words; the first one is a header
        struct.pack("<I", value)
        for value in (
            0,          # header word, skipped by the parser
            0x01, 0,    # TIME 0
            0x19,       # MUSIC_PLAY: music + chart clock start at t=0
            0x01, 100_000,  # TIME 1.000 s
            0x18, 0, 0,     # LYRIC index 0
            0x01, 3_000_000,  # TIME 30.000 s
            0x00,       # END: chart end time 30 s
        )
    )
)

DATABASE = (
    "pv_999.song_name_en=Azahar Smoke Test\n"
    "pv_999.difficulty.easy.0.level=PV_LV_01_0\n"
    "pv_999.lyric_en.000=smoke test lyric\n"
)


def run(command) -> None:
    subprocess.run(command, check=True)


def make_ogg(target: Path) -> None:
    """Encodes four mono tones into one quadraphonic OGG.

    SoX is preferred: Homebrew's ffmpeg on macOS often lacks a Vorbis encoder.
    """
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if shutil.which("sox"):
            mono = []
            for frequency, name in TONES:
                path = tmp / f"{name}.wav"
                run([
                    "sox", "-n", "-r", str(RATE), "-c", "1", str(path),
                    "synth", str(DURATION_S), "sine", str(frequency),
                    "vol", str(AMPLITUDE),
                ])
                mono.append(str(path))
            merged = tmp / "quad.wav"
            run(["sox", "-M", *mono, str(merged)])
            run(["sox", str(merged), "-C", "3", str(target)])
            return

        # ffmpeg fallback, if it has libvorbis
        encoders = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True, text=True,
        ).stdout
        if "libvorbis" not in encoders:
            raise SystemExit(
                "neither sox nor an ffmpeg with libvorbis is available"
            )
        inputs = []
        for frequency, name in TONES:
            inputs += [
                "-f", "lavfi", "-i",
                f"sine=frequency={frequency}:duration={DURATION_S}:sample_rate={RATE}",
            ]
        run([
            "ffmpeg", "-v", "error", "-y", *inputs,
            "-filter_complex",
            "[0:a][1:a][2:a][3:a]amerge=inputs=4,"
            f"volume={AMPLITUDE}[a]",
            "-map", "[a]", "-c:a", "libvorbis", "-q:a", "4", str(target),
        ])


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdmc", type=Path, default=DEFAULT_SDMC)
    parser.add_argument("--force", action="store_true",
                        help="overwrite an existing fixture")
    args = parser.parse_args(argv)

    root = args.sdmc.resolve() / "project-ds"
    targets = {
        "ogg": root / "ogg/pv_999.ogg",
        "dsc": root / "dsc/pv_999_easy.dsc",
        "db": root / "db/pv_999.txt",
        "dsp": args.sdmc.resolve() / "3ds/dspfirm.cdc",
    }

    existing = [str(path) for path in targets.values() if path.exists()]
    if existing and not args.force:
        raise SystemExit(
            "refusing to overwrite existing fixture files (use --force):\n  "
            + "\n  ".join(existing)
        )

    for path in targets.values():
        path.parent.mkdir(parents=True, exist_ok=True)

    make_ogg(targets["ogg"])
    targets["dsc"].write_bytes(CHART)
    targets["db"].write_text(DATABASE)
    targets["dsp"].write_bytes(b"\0" * (32 * 1024))

    for name, path in targets.items():
        print(f"{name:4s} {sha256(path)}  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
