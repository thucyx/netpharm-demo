"""Read-only, validated evidence shared by the paper and the offline showcase.

The original archives are never rewritten. Paths in display copies are portable;
the original files and their SHA-256 values remain available for verification.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

TARGETS = ["IL17A", "IL6", "CACNG3", "GENEX"]
TASKS = [
    ("ra", "类风湿关节炎", "滑膜", "GSE24742", "followup", "利妥昔单抗", "12"),
    ("cd_colon", "克罗恩病", "结肠", "GSE16879", "followup", "英夫利昔单抗", "4–6"),
    ("cd_ileum", "克罗恩病", "回肠", "GSE16879", "followup", "英夫利昔单抗", "4–6"),
    ("uc", "溃疡性结肠炎", "结肠", "GSE16879", "followup", "英夫利昔单抗", "4–6"),
    ("ps_severity", "银屑病", "皮肤", "GSE78097", "severity", "治疗前轻重分组", "治疗前"),
    ("ps_followup", "银屑病", "皮肤", "GSE11903", "followup", "依那西普", "1、2、4、12"),
]


def normalize_display(value):
    """Normalize machine paths in a display copy, retaining scientific values.

This includes JSON rendered inside replay text. HTTP(S) URLs are unaffected.
"""
    if isinstance(value, dict):
        return {k: normalize_display(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize_display(v) for v in value]
    if not isinstance(value, str):
        return value
    value = re.sub(r"(?i)(?<![\w])(?:[a-z]:[\\/]+|/(?:home|Users)/)[^\r\n\"`<>]*?[\\/]+netpharm-demo(?=[\\/\s\"'`]|$)", ".", value)
    value = re.sub(r"(?i)(?<![\w])[a-z]:[\\/]+[^\r\n\"'`<>]*?python(?:\d+(?:\.\d+)*)?(?:\.exe)?(?=[\s\"'`<>]|$)", "python", value)
    def external(match):
        path = re.sub(r"[\\/]+", "/", match[0]).rstrip("/")
        return "<external>/" + path.rsplit("/", 1)[-1]
    value = re.sub(r"(?i)(?<![\w])[a-z]:[\\/]+[^\s\"'`<>]+", external, value)
    # Normalize only path-like segments, leaving regexes and escaped newlines intact.
    value = re.sub(r"\.[\\/]+[\w.\\/-]+", lambda match: re.sub(r"[\\/]+", "/", match[0]), value)
    return value


def load_extension(root):
    root = Path(root)
    base = root / "outputs/original_baseline"
    hashes = {}

    def read(path):
        raw = path.read_bytes()
        hashes[path.relative_to(root).as_posix()] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw.decode("utf-8-sig"))

    audit = read(base / "audit.json")
    catalog = read(base / "B_catalog.json")
    indexed = {(r["task"], r["arm"]): r for r in audit["results"]}
    if len(indexed) != 12 or len(audit["results"]) != 12:
        raise ValueError("Expected exactly twelve original-program A/B calls")
    comparisons = {c["id"]: c for c in catalog["comparisons"]}
    tasks = []
    for key, disease, tissue, study, mode, treatment, window in TASKS:
        path = base / "new" / (key + ".json")
        raw = read(path)
        if "cohorts" in raw:
            matches = [c for c in raw["cohorts"] if c["tissue"] == tissue]
            if len(matches) != 1:
                raise ValueError(f"{key}: expected one matching tissue cohort")
            result = matches[0]
        else:
            result = raw
        if result["study"] != study or comparisons[key]["dataset_id"] != study:
            raise ValueError(f"{key}: study does not match the registered comparison")
        if set(result["results"]) != set(TARGETS):
            raise ValueError(f"{key}: unexpected query targets")
        for symbol, probes in result["results"].items():
            if bool(probes) == (symbol in result["missing"]):
                raise ValueError(f"{key}/{symbol}: inconsistent missing state")
            if mode == "followup":
                for probe in probes:
                    for point in probe["values"].values():
                        if point["pairs"] <= 0 or point["mean_change"] is None:
                            raise ValueError(f"{key}: missing paired estimate")
                        if result.get("paired_samples") and point["pairs"] != len(result["paired_samples"]):
                            raise ValueError(f"{key}: pair count mismatch")
        arms = {}
        for arm in ("A", "B"):
            folder = base / arm / key
            actual = read(folder / "result.json")
            recorded = indexed[key, arm]
            rows = actual["data"]["validation"]
            if actual["status"] != recorded["status"] or len(rows) != recorded["rows"]:
                raise ValueError(f"{key}/{arm}: audit and actual result disagree")
            files = {}
            for name in ("comparisons.tsv", "expression_evidence.tsv", "result.json", "report.md"):
                artifact = folder / name
                content = artifact.read_bytes()
                relative = artifact.relative_to(root).as_posix()
                hashes[relative] = hashlib.sha256(content).hexdigest()
                files[name] = relative
            il6 = next((r for r in rows if r["input_target"] == "IL6"), {})
            arms[arm] = dict(status=actual["status"], rows=len(rows), summary=actual["summary"],
                             files=files, il6_log2fc=il6.get("log2fc"))
        tasks.append(dict(id=key, disease=disease, tissue=tissue, study=study, mode=mode,
                          treatment=treatment, window=window, targets=list(TARGETS),
                          results=deepcopy(result["results"]), missing=list(result["missing"]),
                          paired_samples=result.get("paired_samples", []), source=result["source"],
                          raw_path=path.relative_to(root).as_posix(), measure=result["measure"], arms=arms))
    return dict(schema_version="treatment-evidence.v1", tasks=tasks, targets=list(TARGETS),
                audit_path="outputs/original_baseline/audit.json",
                catalog_path="outputs/original_baseline/B_catalog.json",
                original_sha256={k.replace("\\", "/"): v for k, v in audit["original_sha256"].items()},
                source_hashes=hashes)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional derived JSON destination; defaults to stdout")
    args = parser.parse_args()
    summary = load_extension(Path(__file__).resolve().parents[1])
    body = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(body, encoding="utf-8")
    else:
        print(body, end="")
