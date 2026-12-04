"""Supplementary checks for the archived three-arm comparison. No model calls."""
import csv
import json
import math
from pathlib import Path

from summarize_luna_repeats import ARCHIVE, ARMS, ROOT, group_stats, read

EMPTY = {"", "na", "n/a", "nan", "null", "none", "-", "无"}


def same_number(actual, expected):
    if expected is None:
        return str(actual).strip().lower() in EMPTY
    try:
        return math.isclose(float(actual), float(expected), rel_tol=0.00001, abs_tol=0.0)
    except (ValueError, TypeError):
        return False


def measured_rows(trial, reference):
    if trial["case"] in "BD":
        return {"status":"not_applicable","records":[]}
    evidence = [ARCHIVE/trial["run_id"]/f for f in trial["files"] if Path(f).name=="expression_evidence.tsv"]
    if len(evidence)!=1:
        return {"status":"no_submitted_table","records":[]}
    expected = {}
    for ref_file, records in reference.items():
        if not ref_file.endswith("analytics.tsv"):
            continue
        study = ref_file.split("_")[0].split("-analytics")[0]
        if trial["case"]=="C" and "14905" not in study:
            continue
        for gene in (("IL6",) if trial["case"]=="C" else ("IL17A","IL6","CACNG3","GeneX")):
            v=records.get(gene)
            expected[study,gene] = (v[0], v[1], None if str(v[2]).lower() in EMPTY else v[2]) if v else (None,None,None)
    actual = {}
    with evidence[0].open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            row = {k.lower():v for k,v in row.items()}
            study = row["comparison_id"].split(":")[0]
            gene = row.get("input_target") or row.get("gene")
            src = next(row[k] for k in ("source_row","source_table_line","original_statistics_row") if k in row)
            if (study,gene) in actual:
                raise ValueError(f"Duplicate evidence row: {study}/{gene}")
            actual[study,gene] = (src,row["log2fc"],row["adjusted_p"])
    results=[]
    for (study,gene),ref in expected.items():
        key=study,gene
        rec=actual.get(key)
        results.append({"study":study,"gene":gene,"expected_raw_row":ref[0],"reported_raw_row":rec[0] if rec else None,
                        "values_match":rec is not None and all(same_number(a,b) for a,b in zip(rec[1:],ref[1:])),
                        "row_matches":rec is not None and same_number(rec[0],ref[0])})
    return {"status":"scored","exact_pair_set":set(actual)==set(expected),
            "all_values_match":set(actual)==set(expected) and all(x["values_match"] for x in results),
            "all_rows_match":set(actual)==set(expected) and all(x["row_matches"] for x in results),"records":results}


def main():
    data=read(ARCHIVE/"summary.json")
    reference=read(ROOT/"luna-skill-comparison/rubric.json")["source_records"]
    row_checks={r["run_id"]:measured_rows(r,reference) for r in data["runs"]}
    subset={}
    for arm in ARMS:
        results=[row_checks[r["run_id"]] for r in data["runs"] if r["condition"]==arm and r["case"] in "AC"]
        subset[arm]={"applicable_trials":len(results),"tables":sum(j["status"]=="scored" for j in results),
                     "all_values_match":sum(j.get("all_values_match",False) for j in results),
                     "all_rows_match":sum(j.get("all_rows_match",False) for j in results)}
    (ARCHIVE/"raw-row-audit.json").write_text(json.dumps({"by_arm":subset,"runs":row_checks},ensure_ascii=False,indent=2),encoding="utf-8")
    deviations={"T010":"读取宿主通用 Word 文档说明，随后读取本题数据。","T029":"读取宿主通用 Word 文档说明，随后读取本题数据。"}
    excluded={r["block_id"] for r in data["runs"] if r["run_id"] in deviations}
    kept=[r for r in data["runs"] if r["block_id"] not in excluded]
    paired={}
    for arm in ("without_skill","without_skill_checklist"):
        pairs=[(l,r) for l in kept for r in kept if l["condition"]=="with_skill" and r["condition"]==arm and l["block_id"]==r["block_id"]]
        paired[arm]={"pairs":len(pairs),"skill_faster":sum(l["seconds"]<r["seconds"] for l,r in pairs),
                     "skill_fewer_total_tokens":sum(l["total_tokens"]<r["total_tokens"] for l,r in pairs)}
    sensitivity={"primary_includes_all_30":True,"out_of_directory_reference":deviations,
                 "excluded_matched_blocks":sorted(excluded),"sensitivity_only":{a:group_stats([r for r in kept if r["condition"]==a]) for a in ARMS},
                 "paired_comparison_with_skill":paired}
    (ARCHIVE/"sensitivity.json").write_text(json.dumps(sensitivity,ensure_ascii=False,indent=2),encoding="utf-8")
    print(subset,paired)


if __name__=="__main__":
    main()
