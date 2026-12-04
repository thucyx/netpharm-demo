"""命令行入口；业务函数也可直接供未来 Skill 调用。"""
import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import platform
import sys
import time

from .atlas import build_catalog, fetch
from .query import analyze, empty_result
from .request_tissue import verify_tissue
from .report import write_outputs
from .storage import ROOT, read_json
from .provenance import portable_path, portable_argv, path_convention


def main(argv=None, *, conversation=False, script_entry=False):
    started_at = datetime.now(timezone.utc).isoformat()
    started_clock = time.perf_counter()
    parser = argparse.ArgumentParser(description="第四组疾病表达证据与跨研究方向复核（Python 3.9+，零第三方依赖）")
    commands = parser.add_subparsers(dest="command", required=True)
    download = commands.add_parser("fetch", help="下载/复用官方缓存并构建目录")
    download.add_argument("--data-dir", type=Path, default=ROOT / "data")
    download.add_argument("--refresh", action="store_true", help="显式重新下载；会更新本地数据版本")
    download.add_argument("--study-set", choices=["baseline", "replication"], default="baseline")
    build = commands.add_parser("build", help="只用已有缓存重建目录，不联网")
    build.add_argument("--data-dir", type=Path, default=ROOT / "data")
    build.add_argument("--study-set", choices=["baseline", "replication"], default="baseline")
    query_parser = commands.add_parser("query", help="查询本地目录，不联网")
    query_parser.add_argument("--question", required=conversation, help="本次请求的用户原话")
    query_parser.add_argument("--input", type=Path)
    for field in ("disease", "tissue", "species", "comparison-id", "contrast"):
        query_parser.add_argument("--" + field)
    query_parser.add_argument("--alpha", type=float)
    query_parser.add_argument("--mode", choices=["baseline", "consistency"])
    query_parser.add_argument("--comparison-ids", nargs="+")
    targets = query_parser.add_mutually_exclusive_group()
    targets.add_argument("--targets", nargs="+")
    targets.add_argument("--targets-file", type=Path, help="UTF-8 文本，每行一个符号或 Ensembl ID")
    query_parser.add_argument("--catalog", type=Path)
    query_parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    query = {}
    request = None
    try:
        if args.command != "query":
            if args.study_set == "replication":
                from .replication_atlas import build_replication_catalog, fetch_replication
                catalog = fetch_replication(args.data_dir, args.refresh) if args.command == "fetch" else build_replication_catalog(args.data_dir)
            else:
                catalog = fetch(args.data_dir, args.refresh) if args.command == "fetch" else build_catalog(args.data_dir)
            print(f"目录就绪：{len(catalog['comparisons'])} 个真实比较")
            return 0
        query = read_json(args.input) if args.input else {}
        if not isinstance(query, dict):
            raise ValueError("输入 JSON 必须是对象")
        for key in ("disease", "tissue", "species", "comparison_id", "comparison_ids", "contrast", "alpha", "targets", "mode"):
            value = getattr(args, key)
            if value is not None:
                query[key] = value
        if args.targets_file:
            query["targets"] = [s.strip() for s in args.targets_file.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
        if args.question is not None:
            request = verify_tissue(args.question, query)
        mode = query.get("mode", "baseline")
        if mode not in {"baseline", "consistency"}:
            raise ValueError("mode 必须为 baseline 或 consistency")
        explicit_study = bool(query.get("comparison_id"))
        catalog_path = args.catalog or ROOT / "data/catalog.json"
        expanded_catalog = ROOT / "data/catalog_replication.json"
        if not args.catalog and (mode == "consistency" or (explicit_study and expanded_catalog.is_file())):
            catalog_path = expanded_catalog
        if mode == "consistency":
            from .consistency import analyze as analyze_consistency
            result = analyze_consistency(query, catalog_path)
        else:
            normalized_query = dict(query)
            normalized_query.pop("mode", None)
            if "comparison_ids" in normalized_query:
                raise ValueError("baseline 模式使用 comparison_id，不使用 comparison_ids")
            assays = {"bulk_rna_seq", "bulk_microarray"} if explicit_study else None
            result = analyze(normalized_query, catalog_path, allowed_assays=assays)
            result["query"] = dict(query, mode="baseline")
            result["data"]["mode"] = "baseline"
    except (OSError, ValueError, TypeError, KeyError) as exc:
        if args.command != "query":
            print(f"数据准备失败：{exc}", file=sys.stderr)
            return 1
        result = empty_result(query if isinstance(query, dict) else {})
        result.update(status="error", summary=f"查询失败：{exc}")
    if getattr(args, "question", None) is not None:
        result["request_context"] = request if request is not None else {"question": args.question}
    entrypoint = ROOT / "scripts/run.py"
    definition = ROOT / "SKILL.md"
    result["execution"] = {
        "skill": "omics-validation", "invocation_kind": "skill_script" if script_entry or argv is None else "python_api",
        "started_at": started_at, "finished_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.perf_counter() - started_clock, 4),
        "entrypoint": portable_path(entrypoint), "entrypoint_sha256": hashlib.sha256(entrypoint.read_bytes()).hexdigest(),
        "skill_definition_sha256": hashlib.sha256(definition.read_bytes()).hexdigest(),
        "argv": portable_argv([sys.executable, *sys.argv] if script_entry or argv is None else [sys.executable, str(entrypoint), *argv]),
        "working_directory": portable_path(Path.cwd(), "working-directory", directory=True), **path_convention(), "python_version": platform.python_version(),
    }
    write_outputs(result, args.output_dir)
    print(result["summary"])
    return 1 if result["status"] == "error" else 0
