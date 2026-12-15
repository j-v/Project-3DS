# Azahar flow tools (Project-3DS)

Thin, project-specific wrappers around the harness in `threeds_tools.emu`
(the `3dst` package, declared as a dev dependency in the repo-root
`pyproject.toml`). Run them via uv, which provisions the interpreter:

    uv sync
    uv run python tools/azahar/run_smoke.py

| Script | Purpose |
|---|---|
| `run_smoke.py` | Boot the diag build, drive the menus by RPC, capture, assert |
| `make_fixture.py` | Generate the `pv_999` synthetic song fixture and DSP stub |
| `audio_ab.py` | Compare a candidate gameplay core against the frozen golden |

## Artifact convention

Every generated run artifact goes under **`Project-3DS/test-artifacts/<run>/`**,
which is **gitignored** (see `.gitignore`). The flow writes:

```
test-artifacts/<run>/
  shots/          named screenshots (01_song_list.png … 06_*.png)
  dump.mkv        audio dump (when --dump is used)
  frames/         sampled screenshots + timestamps.json (when --capture-frames)
  video.mp4       assembled video (when --video-out)
  diag.log        the app's diagnostic log from this run
  scores.txt      the saved score file from this run
  run.json        commit, artifact paths, frame count, verdict (+ reason on FAIL)
```

Use `--run-name` to label a run (default: a timestamp). Path-less options
resolve inside that directory; explicit paths still work:

```sh
uv run python tools/azahar/run_smoke.py --run-name audio-ab --dump --capture-frames --video-out
uv run python tools/azahar/run_smoke.py --dump /tmp/somewhere.mkv      # explicit path
```

The frozen pre-refactor reference is **not** a run artifact: it lives at
`.research/baseline/golden/` in the workspace and must not be regenerated.
