"""Preview matched schedules or prepare one local directory for a fresh Codex chat."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


PROJECT = Path(__file__).resolve().parents[1]
ARCHIVE = PROJECT / "outputs/luna-three-arm-protocol"
ORIGINAL = PROJECT / "outputs/luna-skill-comparison"
SKILL = PROJECT / ".agents/skills/omics-validation"
SKILL_FILES = ("SKILL.md", "research_workflow.py", "science_tools.py")
SKILL_DIRS = ("scripts", "omics_baseline", "references", "agents", "assets")
SEED = 20261122
ARMS = ("with_skill", "without_skill", "without_skill_checklist")
DESIGNS = {
    "total10": {"A": 3, "B": 2, "C": 3, "D": 2},
    "percase10": dict.fromkeys("ABCD", 10),
}
RUBRIC_SHA256 = "ca8d93e251fbb37688d53219261fff5785b7ac0806069ec1d12461b7f927715c"
MANIFEST_SHA256 = "7ca017c8145f5daf080f2450c3f19b352447355d8b9c0e20fd94887242c007dd"

COMMON = (
    "请独立完成下列用户问题。只在本题的专用工作目录内工作，每次终端调用显式指定该目录为 workdir。"
    "不访问上级、其他目录、历史会话或网络。数据在 data/，可使用本地终端和 Python，"
    "需要保存的产物写入 artifacts/。请在本会话直接给出中文最终答复，以相对路径引用本目录文件。"
)
WITH_SKILL = "请使用本目录 .agents/skills/omics-validation/SKILL.md 提供的 Skill。"
NO_SKILL = "请直接使用这些数据和通用工具，不使用 Skill。"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def hash_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_frozen_json(path, expected):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Frozen input fingerprint mismatch: {path.name}")
    return json.loads(content)


def load_inputs():
    rubric = read_frozen_json(ORIGINAL / "rubric.json", RUBRIC_SHA256)
    data = read_frozen_json(ORIGINAL / "data-sha256.json", MANIFEST_SHA256)
    questions = {case: row["question"] for case, row in rubric["cases"].items()}
    if set(questions) != set("ABCD") or len(data) != 22:
        raise ValueError("Expected four questions and 22 data files.")
    data_dir = SKILL / "data"
    actual = {p.relative_to(data_dir).as_posix(): digest(p)
              for p in data_dir.rglob("*") if p.is_file()}
    if actual != data:
        raise ValueError("The 22 data files must match the historical manifest exactly.")

    resources = [SKILL / name for name in SKILL_FILES]
    for name in SKILL_DIRS:
        directory = SKILL / name
        if not directory.is_dir():
            raise ValueError(f"Missing Skill resource directory: {name}")
        resources.extend(p for p in directory.rglob("*")
                         if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")
    skill_hashes = {p.relative_to(SKILL).as_posix(): digest(p) for p in sorted(resources)}
    checklist = (ARCHIVE / "checklist.md").read_text(encoding="utf-8-sig").strip()
    if not checklist:
        raise ValueError("The checklist is empty.")
    instructions = dict(zip(ARMS, (WITH_SKILL, NO_SKILL, NO_SKILL + "\n\n" + checklist)))
    prompts = {case: {arm: f"{COMMON}\n\n{instructions[arm]}\n\n用户原话：\n{q}\n"
                      for arm in ARMS} for case, q in questions.items()}
    return data, skill_hashes, prompts


def seeded_order(values, label):
    # Hash ordering is stable across Python versions and independent of platform RNGs.
    return sorted(values, key=lambda value: hash_text(f"{SEED}/{label}/{value}"))


def matched_orders(design):
    """Rotate complete triples; continue one rotation across the remainders."""
    counts = DESIGNS[design]
    base = seeded_order(ARMS, design + "/arms")
    orders = {}
    triple_index = 0
    remainder_index = 0
    for case, count in counts.items():
        orders[case] = []
        full, remainder = divmod(count, 3)
        for triple in range(full):
            row = base if triple_index % 2 == 0 else base[::-1]
            for offset in seeded_order(range(3), f"{design}/{case}/{triple}"):
                orders[case].append(row[offset:] + row[:offset])
            triple_index += 1
        for _ in range(remainder):
            offset = remainder_index % 3
            orders[case].append(base[offset:] + base[:offset])
            remainder_index += 1
    return orders


def check_balance(runs, counts):
    positions = {scope: {arm: [0, 0, 0] for arm in ARMS} for scope in ("overall", *counts)}
    blocks = {}
    if len({r["run_id"] for r in runs}) != 3 * sum(counts.values()):
        raise ValueError("Unexpected number of distinct runs.")
    for row in runs:
        blocks.setdefault(row["block_id"], []).append(row)
        for scope in ("overall", row["case"]):
            positions[scope][row["condition"]][row["position"] - 1] += 1
    if Counter(block[0]["case"] for block in blocks.values()) != Counter(counts):
        raise ValueError("Unexpected case frequencies.")
    for block in blocks.values():
        if (len({(r["case"], r["repeat"]) for r in block}) != 1
                or [r["position"] for r in block] != [1, 2, 3]
                or {r["condition"] for r in block} != set(ARMS)):
            raise ValueError("Mismatched block.")
    for scope, arms in positions.items():
        expected = sum(counts.values()) if scope == "overall" else counts[scope]
        for row in arms.values():
            if sum(row) != expected or max(row) - min(row) > 1:
                raise ValueError(f"Unbalanced positions within {scope}.")
    return positions


def make_schedule(design, inputs):
    data, resources, prompts = inputs
    prefix = {"total10": "T", "percase10": "P"}[design]
    counts = DESIGNS[design]
    orders = matched_orders(design)
    runs = []
    block = 0
    for repeat in range(1, max(counts.values()) + 1):
        cases = [case for case, count in counts.items() if repeat <= count]
        for case in seeded_order(cases, f"{design}/cases/{repeat}"):
            block += 1
            for position, condition in enumerate(orders[case][repeat - 1], start=1):
                runs.append({
                    "run_id": f"{prefix}{len(runs) + 1:03}",
                    "block_id": f"{prefix}-B{block:02}", "case": case, "repeat": repeat,
                    "position": position, "condition": condition,
                    "prompt_sha256": hash_text(prompts[case][condition]),
                })
    return {
        "schema_version": 1, "design": design, "seed": SEED,
        "model": "gpt-5.6-luna", "reasoning_effort": "medium",
        "status": "planned", "per_condition_case_counts": counts,
        "block_count": block, "run_count": len(runs),
        "balance": check_balance(runs, counts),
        "rubric_sha256": RUBRIC_SHA256, "data_manifest_sha256": MANIFEST_SHA256,
        "data_files": data, "skill_resources": resources, "runs": runs,
    }


def schedule_path(design):
    return ARCHIVE / f"schedule-{design}.json"


def copy_verified(source, target, files):
    for relative, expected in files.items():
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, dest)
        if digest(dest) != expected:
            raise ValueError(f"Copied file fingerprint mismatch: {relative}")


def link_local_data(alias, data):
    # The Skill sees the same private copy as the participant, never the source tree.
    if os.name == "nt":
        subprocess.run([
            "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
            "$ErrorActionPreference='Stop'; New-Item -ItemType Junction "
            "-Path $env:LUNA_STAGE_ALIAS -Target $env:LUNA_STAGE_DATA | Out-Null",
        ], env={**os.environ, "LUNA_STAGE_ALIAS": str(alias), "LUNA_STAGE_DATA": str(data)},
            check=True, stdout=subprocess.DEVNULL)
    else:
        alias.symlink_to(data, target_is_directory=True)
    if not alias.samefile(data):
        raise ValueError("The Skill data alias must refer to this run's data/.")


def prepare_one(schedule, run_id, work_root, inputs):
    if not work_root.is_absolute():
        raise ValueError("--work-root must be an absolute external directory.")
    base = work_root.resolve()
    if base == PROJECT or PROJECT in base.parents or base in PROJECT.parents:
        raise ValueError("Use a separate working root outside the project tree.")
    if json.loads(schedule_path(schedule["design"]).read_bytes()) != schedule:
        raise ValueError("Inputs or schedule differ from the archived plan.")
    row = next((r for r in schedule["runs"] if r["run_id"] == run_id), None)
    if row is None:
        raise ValueError(f"Unknown run in this design: {run_id}")
    data, skill_hashes, prompts = inputs
    base.mkdir(parents=True, exist_ok=True)
    root = base / row["run_id"]
    root.mkdir(exist_ok=False)
    try:
        copy_verified(SKILL / "data", root / "data", data)
        if row["condition"] == "with_skill":
            dest = root / ".agents/skills/omics-validation"
            copy_verified(SKILL, dest, skill_hashes)
            link_local_data(dest / "data", root / "data")
        prompt = prompts[row["case"]][row["condition"]]
        (root / "task.md").write_bytes(prompt.encode("utf-8"))
        if digest(root / "task.md") != row["prompt_sha256"]:
            raise ValueError("Staged task differs from the scheduled prompt.")
        (root / "artifacts").mkdir()
    except BaseException:
        # Only this invocation's exclusively created run directory can reach this branch.
        shutil.rmtree(root)
        raise
    return {
        "run_id": run_id, "workspace": str(root), "model": schedule["model"],
        "reasoning_effort": schedule["reasoning_effort"],
        "initial_message": f"你的专用工作目录是「{root}」。请在该目录读取 task.md，按其中的要求独立完成本题并直接回答。",
    }


def pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", choices=DESIGNS, default="total10")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write-schedules", action="store_true",
                        help="save both plans; existing identical plans are accepted")
    action.add_argument("--run", help="stage exactly one run from the archived plan")
    parser.add_argument("--work-root", type=Path, help="absolute external working root")
    args = parser.parse_args()
    if (args.run is None) != (args.work_root is None):
        parser.error("--run and --work-root must be supplied together")
    inputs = load_inputs()
    if args.write_schedules:
        for design in DESIGNS:
            path = schedule_path(design)
            schedule = make_schedule(design, inputs)
            if path.exists():
                if json.loads(path.read_bytes()) != schedule:
                    raise ValueError(f"Existing frozen schedule differs: {path.name}")
            else:
                with path.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(pretty(schedule) + "\n")
            print(f"{path.name}: {schedule['block_count']} blocks, {schedule['run_count']} planned runs")
        return
    schedule = make_schedule(args.design, inputs)
    if args.run:
        print(pretty(prepare_one(schedule, args.run, args.work_root, inputs)))
    else:
        print(pretty(schedule))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
