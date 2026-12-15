#!/usr/bin/env python3
"""Compares a candidate gameplay core against a golden core.

    uv run python tools/azahar/audio_ab.py GOLDEN.wav CANDIDATE.wav

Exit status is 0 on PASS, 1 on FAIL. Thresholds (null depth, LSB fraction,
segmental SNR) live in threeds_tools.emu.compare.DEFAULT_THRESHOLDS.
"""

import json
import sys

from threeds_tools.emu import compare


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    result = compare.compare(argv[0], argv[1])
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
