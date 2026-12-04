"""Internal pipeline step 'gene-normalization' of omics-validation (not a separate Skill)."""
from pathlib import Path
import sys

SKILL_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILL_ROOT))
from science_tools import main

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main("omics-gene-normalization"))
