#!/usr/bin/env python3
"""Source checkout entry point. The distributable skill is self-contained."""
from pathlib import Path
import runpy
import sys

scripts = Path(__file__).resolve().parent / "plugins/second-brain/skills/second-brain-kit/scripts"
sys.path.insert(0, str(scripts))
runpy.run_path(str(scripts / "brain.py"), run_name="__main__")
