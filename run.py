"""Convenient project entry point; the Skill remains independently runnable."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / ".agents/skills/omics-validation/scripts/run.py"), run_name="__main__")
