"""User task helpers: retrieving data and analyzing published candidate evidence."""
import argparse
from collections import Counter
import copy
from datetime import datetime, timezone
from pathlib import Path
import platform
import sys
import time
from science_tools import study_selection, gene_normalization, expression_query, replication_check, evidence_audit, require_result, envelope
from omics_baseline.storage import ROOT, write_json, read_json, write_tsv, digest
from omics_baseline.report import write_outputs
from omics_baseline.provenance import portable_path, portable_argv, path_convention
from omics_baseline.request_tissue import verify_tissue


def retrieve(query):
    selection = study_selection(query, ROOT / 'data/catalog_replication.json')
    if 'targets' not in query:
        result = envelope('omics-data-retrieval', query)
        result.update(status=selection['status'], summary=selection['summary']+' 本次只检索研究元数据，未执行基因取数。', evidence=selection['evidence'])
        selected=selection['data']['selected_comparisons']
        result['data'] = dict(candidates=selection['data']['candidates'], selected=selected[0] if len(selected)==1 else None,
            selected_comparisons=selected, disease=selection['data'].get('disease'), validation=[],
            retrieval_scope='仅研究元数据，无候选基因统计', alpha=.05, mode='metadata_only')
        return result
    mapping = gene_normalization(query, selection)
    result = expression_query(selection, mapping)
    audit = evidence_audit(result)
    result['skill'] = 'omics-data-retrieval'
    for row in result['data']['validation']:
        row['producer_skill'] = result['skill']
    result['data'].update(retrieval_scope='公开研究的已发布差异表达统计快照', gene_mapping=mapping['data'].get('mapping', []), audit=audit['data'])
    result['evidence'].extend(selection['evidence'])
    result['warnings'].extend(mapping['warnings'])
    if not selection['data']['selected_comparisons']:
        result['status'] = selection['status']
        result['summary'] = selection['summary']
        result['data']['candidates'] = selection['data']['candidates']
    if audit['status'] == 'error':
        result.update(status='error', summary='原始来源审计失败，不能交付为可信检索数据。')
    return result


def analyze(source):
    # Selection candidates alone are not selected evidence.
    if not source['data'].get('validation'):
        result = envelope('omics-data-analysis', source.get('query', {}))
        result.update(status='skipped', summary='没有可分析的已选研究证据；先完成检索选择。')
        result['data'] = source['data']
        return result
    audit = evidence_audit(source)
    if audit['status'] != 'success':
        raise ValueError('原始证据审计未通过')
    result = replication_check(source)
    result['skill'] = 'omics-data-analysis'
    unique = {}
    for row in result['data']['consistency']:
        if row['gene_id']:
            unique.setdefault(row['gene_id'], row)
    classes = Counter(row['classification'] for row in unique.values())
    comparable = sum(row['studies_with_direction'] >= 2 for row in unique.values())
    concordant = classes.get('concordant_up', 0) + classes.get('concordant_down', 0)
    result['data'].update(audit=audit['data'], analysis_metrics={
        'input_targets': len(result['query']['targets']), 'unique_mapped_genes': len(unique),
        'genes_with_two_nonzero_directions': comparable, 'concordant_genes': concordant,
        'direction_concordance_fraction': f'{concordant}/{comparable}' if comparable else None,
        'replicated_significant_genes': sum(row['replicated_significance'] for row in unique.values()),
        'significant_direction_conflict_genes': sum(row['significant_direction_conflict'] for row in unique.values()),
        'classification_counts': dict(classes),
        'unit': '选定候选中的不同标准基因ID；来源零/缺失不提供方向票；不是全基因组比例'},
        candidate_review=[dict(row, producer_skill=result['skill']) for row in unique.values()])
    result['warnings'].extend(['不同平台逐项保留来源效应量与已有校正P；不平均效应量、不合并P、不推出临床因果。',
                               'candidate_review是证据分类，不是药物或疗效排名。'])
    return result


def main(skill, task=None, argv=None, *, conversation=False):
    """task: 'retrieve' (study search / evidence retrieval) or 'analyze'. The main Skill uses 'retrieve' for `studies`."""
    task = task or ('retrieve' if skill == 'omics-data-retrieval' else 'analyze')
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'): stream.reconfigure(encoding='utf-8')
    start = time.perf_counter(); started = datetime.now(timezone.utc).isoformat()
    parser = argparse.ArgumentParser(description=skill)
    parser.add_argument('--input', type=Path); parser.add_argument('--output-dir', type=Path, required=True)
    for key in ('disease', 'tissue', 'species'): parser.add_argument('--'+key)
    parser.add_argument('--targets', nargs='+'); parser.add_argument('--comparison-ids', nargs='+')
    parser.add_argument('--include-cross-platform', action='store_true'); parser.add_argument('--select-all-comparable', action='store_true')
    parser.add_argument('--question', required=conversation)
    args = parser.parse_args(argv); out = args.output_dir.resolve()
    request = None
    input_path = (args.input/'result.json' if args.input and args.input.is_dir() else args.input)
    if ROOT.parent == out or ROOT.parent in out.parents or input_path and input_path.resolve() == out/'result.json':
        parser.error('输出不能覆盖输入或Skill代码')
    try:
        if task == 'retrieve':
            query = read_json(input_path) if input_path else {}
            if not isinstance(query, dict): raise ValueError('查询输入须为JSON对象')
            for key in ('disease', 'tissue', 'species', 'targets', 'comparison_ids'):
                if getattr(args, key) is not None: query[key] = getattr(args, key)
            for key in ('include_cross_platform', 'select_all_comparable'):
                if getattr(args, key): query[key] = True
            if args.question is not None:
                request = verify_tissue(args.question, query)
            if skill == 'omics-validation' and 'targets' in query:
                raise ValueError('studies 只列候选研究；查询基因请使用 query。')
            result = retrieve(query)
        else:
            source, evidence = require_result(input_path, {'omics-data-retrieval'})
            result = analyze(source); result['evidence'].append(evidence)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        result = envelope(skill, {}); result.update(status='error', summary=str(exc))
    if args.question is not None:
        result["request_context"] = request if request is not None else {"question": args.question}
    entry = ROOT/'scripts/run.py' if skill == 'omics-validation' else ROOT.parent/skill/'scripts/run.py'
    if skill == 'omics-validation':
        result['skill'] = skill
    result['execution'] = dict(skill=skill, invocation_kind='python_helper', started_at=started,
        finished_at=datetime.now(timezone.utc).isoformat(), elapsed_seconds=round(time.perf_counter()-start,4),
        entrypoint=portable_path(entry), entrypoint_sha256=digest(entry), skill_definition_sha256=digest(entry.parents[1]/'SKILL.md'),
        argv=portable_argv([sys.executable,*sys.argv]), working_directory=portable_path(Path.cwd(), 'working-directory', directory=True), python_version=platform.python_version(), **path_convention())
    out.mkdir(parents=True, exist_ok=True)
    if skill == 'omics-validation' and result['status'] == 'error':
        result['data'].update(candidates=[], selected=None, validation=[], mode='metadata_only')
        write_outputs(result, out)
    if result['status'] != 'error' and 'validation' in result['data']:
        write_outputs(result, out)
        if result['data'].get('audit', {}).get('audit'):
            rows = result['data']['audit']['audit']; write_tsv(out/'audit.tsv', rows, list(rows[0])); result['artifacts']['audit']='audit.tsv'
        if result['data'].get('candidate_review'):
            rows=result['data']['candidate_review']; write_tsv(out/'candidate_review.tsv', rows, list(rows[0])); result['artifacts']['candidate_review']='candidate_review.tsv'
    result['artifacts']['result']='result.json'
    write_json(out/'result.json', result)
    print(result['summary'])
    return int(result['status']=='error')
