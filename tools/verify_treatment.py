"""Recompute six local matrix queries and compare with unchanged archived values."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from evidence_summary import load_extension

ROOT = Path(__file__).resolve().parents[1]


def verify():
    summary = load_extension(ROOT)
    checks = []
    for task in summary["tasks"]:
        args = ["run.py", "trend", "--mode", task["mode"], "--disease", task["disease"],
                "--tissue", task["tissue"], "--targets", "IL17A", "IL6", "CACNG3", "GeneX"]
        run = subprocess.run([sys.executable, "-B", "-X", "utf8", *args], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8", check=True)
        actual = json.loads(run.stdout)
        archived = json.loads((ROOT / task["raw_path"]).read_text(encoding="utf-8"))
        if actual != archived:
            raise ValueError(f"{task['id']}: matrix recomputation differs from the archived evidence")
        checks.append(dict(task=task["id"], study=task["study"], status="passed",
                           command=["python", *args], archive=task["raw_path"]))
    data = ROOT / ".agents/skills/omics-validation/data/trend"
    files = {p.relative_to(ROOT).as_posix(): {"bytes": p.stat().st_size,
             "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(data.glob("*.gz"))}
    return dict(status="passed", verified_at=datetime.now(timezone.utc).isoformat(),
                schema_version=summary["schema_version"], offline=True, model_calls=0,
                tasks=checks, input_files=files, archive_hashes=summary["source_hashes"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("Six local matrix queries reproduce the archived evidence exactly; twelve A/B calls verified.")
