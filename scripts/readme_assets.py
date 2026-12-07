#!/usr/bin/env python3
"""Rebuild the README images. Thin wrapper around assets/src/build.py.

    python scripts/readme_assets.py            # stills + GIF
    python scripts/readme_assets.py --only png # stills only
"""

import runpy
import sys
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "assets" / "src" / "build.py"

if __name__ == "__main__":
    sys.argv[0] = str(BUILD)
    runpy.run_path(str(BUILD), run_name="__main__")
