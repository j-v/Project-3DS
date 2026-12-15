#!/usr/bin/env python3
"""Project-3DS smoke flow on threeds_tools.emu (via 3dst).

Boots the diagnostic build, waits for its clock screen and the preview audio,
plays the synthetic fixture song through the menus, captures six screenshots
and (optionally) an audio dump, exits cleanly, then asserts on the diag log,
the saved score and the dump.

Artifacts always land in ``Project-3DS/test-artifacts/<run>/`` (gitignored):
the six named screenshots, plus dump/frames/video when requested (the
path-less forms of those options resolve inside the run directory), the
diag log and scores file, and a ``run.json`` verdict (PASS or FAIL):

    uv run python tools/azahar/run_smoke.py --run-name my-run --dump --video-out
"""

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from threeds_tools.emu import Session, find_emulator, shots_to_video

W = Path(__file__).resolve().parents[3]
APP = W / "Project-3DS/project-3ds-diag.3dsx"
SDMC = W / "emudata/sdmc"
DIAG = SDMC / "project-3ds-diag.log"
SCORES = SDMC / "project-ds/scores.txt"


def _emulator():
    # The workspace bundle keeps its portable user/ dir (config + logs) next
    # to the app; prefer it so existing Azahar state carries over. Otherwise
    # fall back to the harness's own discovery (AZAHAR_BUNDLE, /Applications,
    # <root>/emulator/Azahar.app, PATH, flatpak).
    legacy = W / "azahar-harness/emulator/Azahar.app"
    if legacy.is_dir():
        return legacy
    return find_emulator(root=W)


BUNDLE = _emulator()

# Generated run artifacts live with the project and are gitignored
ARTIFACTS = Path(__file__).resolve().parents[2] / "test-artifacts"


class SmokeFail(Exception):
    """A smoke assertion failed; recorded in run.json before exit 1."""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-name",
        help="artifact subdirectory name (default: a timestamp)",
    )
    parser.add_argument(
        "--dump", nargs="?", const="", default=None,
        help="capture an audio dump (default test-artifacts/<run>/dump.mkv)",
    )
    parser.add_argument(
        "--capture-frames", nargs="?", const="", default=None,
        help="sample screenshots (default test-artifacts/<run>/frames/)",
    )
    parser.add_argument(
        "--frames-fps", type=float, default=2.0,
        help="screenshot sampling rate for --capture-frames (default 2)",
    )
    parser.add_argument(
        "--video-out", nargs="?", const="", default=None,
        help="assemble an H.264 video (default test-artifacts/<run>/video.mp4)",
    )
    args = parser.parse_args(argv)

    # Every run gets an artifact directory, pass or fail: named screenshots,
    # any dump/frames/video, copied diag log + scores, and run.json.
    run_dir = ARTIFACTS / (args.run_name or time.strftime("%Y%m%d-%H%M%S"))
    run_dir.mkdir(parents=True, exist_ok=True)
    shots_dir = run_dir / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    def artifact(value, name):
        """A path-less option (`--dump`) resolves inside the run directory."""
        if value is None:
            return None
        return Path(value) if value else run_dir / name

    dump = artifact(args.dump, "dump.mkv")
    frames_dir = artifact(args.capture_frames, "frames")
    video_out = artifact(args.video_out, "video.mp4")

    for path in (DIAG, SCORES):
        path.unlink(missing_ok=True)

    Session.kill_leftovers()
    session = Session(BUNDLE, APP, SDMC, diag_log=DIAG)
    session.write_config()
    frames = None
    frames_stopped = False
    video_made = False

    def stop_frames() -> None:
        nonlocal frames_stopped
        if frames is None or frames_stopped:
            return
        count = frames.stop()
        frames_stopped = True
        print(
            f"captured {count} frames at {frames.effective_fps:.2f} fps",
            flush=True,
        )
        (frames_dir / "timestamps.json").write_text(
            json.dumps(
                {
                    "timestamps": frames.timestamps,
                    "effective_fps": frames.effective_fps,
                },
                indent=2,
            )
        )

    def write_artifacts(verdict: str, reason: str | None) -> None:
        if DIAG.exists():
            shutil.copy2(DIAG, run_dir / "diag.log")
        if SCORES.exists():
            shutil.copy2(SCORES, run_dir / "scores.txt")
        commit = subprocess.run(
            ["git", "-C", str(W / "Project-3DS"), "rev-parse", "HEAD"],
            capture_output=True, text=True,
        ).stdout.strip()
        (run_dir / "run.json").write_text(
            json.dumps(
                {
                    "commit": commit,
                    "dump": str(dump) if dump else None,
                    "video": str(video_out) if video_made else None,
                    "frames": frames.frames if frames else 0,
                    "effective_fps": (
                        round(frames.effective_fps, 3) if frames else None
                    ),
                    "verdict": verdict,
                    "reason": reason,
                },
                indent=2,
            )
        )
        print("artifacts:", run_dir, flush=True)

    failure: str | None = None

    try:
        try:
            print("launching", APP, flush=True)
            session.launch(dump=dump)
            if not session.wait_rpc():
                raise SmokeFail("RPC never answered on 45987")

            if frames_dir:
                frames = session.start_frames(frames_dir, fps=args.frames_fps)
                print(f"sampling frames into {frames_dir}", flush=True)

            # The diag build shows its clock report for 180 frames first. The app
            # boots on the Normal difficulty tab while the fixture is Easy-only.
            if session.wait_diag("the clock is measured", timeout=90) < 0:
                raise SmokeFail("diag clock screen never reported")
            time.sleep(7.0)
            session.tap("LEFT")

            # The preview line proves the song list is up with the chart selected.
            if session.wait_diag("audio: sdmc:/project-ds/ogg/pv_999.ogg", timeout=90) < 0:
                raise SmokeFail("preview audio line missing from diag log")
            print("preview audio confirmed", flush=True)
            time.sleep(1.0)
            session.shot(shots_dir / "01_song_list.png")

            session.tap("A")  # start the selected song
            time.sleep(2.0)
            session.shot(shots_dir / "02_gameplay_start.png")
            time.sleep(8.0)
            session.shot(shots_dir / "03_gameplay_mid.png")

            time.sleep(26.0)  # the chart ends at 30 s; results then wait for input
            session.shot(shots_dir / "04_results.png")

            session.tap("A")  # results -> pause menu (Retry preselected)
            time.sleep(1.0)
            session.shot(shots_dir / "05_pause_menu.png")

            session.tap("DOWN")  # Retry -> Lag Config
            session.tap("DOWN")  # Lag Config -> Return to Song List
            session.tap("A")
            time.sleep(2.0)
            session.shot(shots_dir / "06_back_to_song_list.png")

            stop_frames()

            session.tap("START", tolerate_exit=True)  # clean exit from the list
            if not session.wait_emulation_stopped():
                print("warning: RPC did not go silent", flush=True)
            time.sleep(6.0)  # let the dumper finalize
        finally:
            stop_frames()
            session.stop()
    except SmokeFail as exc:
        failure = str(exc)
    except Exception as exc:  # unexpected: record the run, then propagate
        write_artifacts("FAIL", f"{type(exc).__name__}: {exc}")
        raise

    if failure is None:
        try:
            if video_out and frames is not None and frames.frames > 1:
                fps = round(frames.effective_fps, 3)
                shots_to_video(
                    str(frames_dir / "frame_%05d.png"), video_out, fps=fps
                )
                video_made = True
                print(f"video: {video_out} ({frames.frames} frames, {fps} fps)",
                      flush=True)

            lines = session.diag_lines()
            text = "\n".join(lines)
            prepare = [l for l in lines if l.startswith("audio: sdmc:")]
            ch0 = [l for l in lines if l.startswith("audio: ch0:")]
            ch1 = [l for l in lines if l.startswith("audio: ch1:")]
            stats = [l for l in lines if "fills, average" in l]

            checks = [
                ("platform ready", "platform never became ready"),
                ("audio prepare lines", "no audio prepare lines"),
                ("audio stats lines", "no audio stats lines"),
                ("both channel stats", "stats must name both channels"),
                ("two prepare lines", "expected >=2 prepare lines"),
                ("ch0/ch1 line pairs", "expected ch1 stats to match ch0 stats"),
            ]
            conditions = [
                "platform ready" in text,
                bool(prepare),
                bool(stats),
                bool(ch0) and bool(ch1),
                len(prepare) >= 2,
                len(ch1) == len(ch0) and len(ch0) >= 2,
            ]
            for (name, message), ok in zip(checks, conditions):
                if not ok:
                    raise SmokeFail(f"{name}: {message}")

            print(f"diag log OK: {len(prepare)} prepare lines, {len(ch0)} ch0/ch1 pairs")
            for line in prepare + stats:
                print("  |", line)

            if not SCORES.is_file():
                raise SmokeFail("scores.txt missing")
            scores = SCORES.read_text()
            print("scores.txt:", scores.strip().replace("\n", " | "))
            if "pv_999.easy.0.rank=4" not in scores:
                raise SmokeFail("expected the PERFECT rank entry")

            if dump:
                if not dump.exists():
                    raise SmokeFail("dump file missing")
                print("dump:", dump, dump.stat().st_size, "bytes")
        except SmokeFail as exc:
            failure = str(exc)

    write_artifacts("FAIL" if failure else "PASS", failure)

    if failure:
        print(f"FAIL: {failure}", file=sys.stderr)
        return 1

    print("SMOKE RUN COMPLETE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
