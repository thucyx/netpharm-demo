"""Five independently callable scientific stages, sharing a verified offline engine."""
import argparse
from collections import defaultdict
import copy
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
import platform
import subprocess
import sys
import time

from omics_baseline.storage import ROOT, read_json, read_tsv, write_json, write_tsv, digest, local_file
from omics_baseline.query import normalize_id, validate_comparison, analyze, number
from omics_baseline.consistency import summarize_target
from omics_baseline.report import write_outputs
from omics_baseline.provenance import portable_path, portable_argv, path_convention

STAGES = ('omics-study-selection', 'omics-gene-normalization', 'omics-expression-query',
          'omics-replication-check', 'omics-evidence-audit')


def stage_entry(skill):
    """Script path for the main entry or one internal pipeline step."""
    if skill == 'omics-validation':
        return ROOT / 'scripts/run.py'
    return ROOT / 'scripts/stages' / (skill[len('omics-'):].replace('-', '_') + '.py')


def envelope(skill, query):
    return dict(skill=skill, status='success', summary='', query=query, data={}, evidence=[], warnings=[], artifacts={})


def require_result(path, skills):
    if path is None:
        raise ValueError('需要提供上游结果路径')
    path = Path(path)
    if path.is_dir():
        path = path / 'result.json'
    result = read_json(path)
    if result.get('skill') not in skills or not isinstance(result.get('data'), dict):
        raise ValueError('上游 Skill 类型不符合要求：' + str(result.get('skill')))
    if result.get('status') == 'error':
        raise ValueError('上游结果处于 error 状态')
    return result, {'type': 'upstream_result', 'skill': result['skill'], 'file': portable_path(path, 'input'), 'sha256': digest(path)}


def study_selection(query, catalog_path):
    result = envelope(STAGES[0], query)
    catalog = read_json(catalog_path)
    key = str(query.get('disease', '')).strip().casefold()
    if not key:
        raise ValueError('需要疾病名称或 ID')
    diseases = [d for d in catalog['diseases'] if key in {str(v).casefold() for v in [d['id'], d['name'], *d.get('aliases', [])]}]
    result['data'].update(disease_candidates=diseases, candidates=[], selected_comparisons=[],
                          catalog_version=catalog['version'], scope=catalog.get('scope', ''))
    result['evidence'] = [{'type': 'study_catalog', 'file': portable_path(catalog_path, 'catalog'), 'sha256': digest(catalog_path)}]
    if len(diseases) != 1:
        result.update(status='partial' if diseases else 'skipped', summary='疾病存在歧义，需指定 ID。' if diseases else '目录未覆盖此疾病。')
        return result
    species = str(query.get('species', 'human')).casefold()
    species = {'human': 'homo sapiens', '人类': 'homo sapiens', '人': 'homo sapiens', '9606': 'homo sapiens', 'ncbitaxon:9606': 'homo sapiens'}.get(species, species)
    tissue = str(query.get('tissue', '')).casefold()
    tissue = {'皮肤': 'skin', 'uberon:0000014': 'skin'}.get(tissue, tissue)
    assays = {'bulk_rna_seq', 'bulk_microarray'} if query.get('include_cross_platform') else {'bulk_rna_seq'}
    candidates = [c for c in catalog['comparisons'] if c['disease_id'] == diseases[0]['id'] and c['species'].casefold() == species == 'homo sapiens'
                  and c['assay'] in assays and c['contrast'] == query.get('contrast', 'disease_vs_control') and (not tissue or c['tissue'].casefold() == tissue)]
    for comparison in candidates:
        validate_comparison(comparison)
    result['data'].update(disease=diseases[0], candidates=candidates, query_conditions={'tissue': tissue, 'species': species, 'assays': sorted(assays)})
    requested = query.get('comparison_ids') or ([query['comparison_id']] if query.get('comparison_id') else None)
    if requested:
        if len(set(requested)) != len(requested) or any(cid not in {c['id'] for c in candidates} for cid in requested):
            raise ValueError('指定比较重复或不满足筛选条件')
        result['data']['selected_comparisons'] = [c for cid in requested for c in candidates if c['id'] == cid]
    elif len(candidates) == 1:
        result['data']['selected_comparisons'] = candidates
    elif candidates and query.get('select_all_comparable'):
        if any(not c.get('replication_eligible') or not c.get('independent_study_id') for c in candidates) or len({c.get('comparability_group') for c in candidates}) != 1:
            raise ValueError('全部候选不能确认可比与研究独立性')
        result['data']['selected_comparisons'] = candidates
    if not candidates:
        result.update(status='skipped', summary='没有满足疾病、组织、物种和对照条件的比较；未自动放宽条件。')
    elif not result['data']['selected_comparisons']:
        result.update(status='partial', summary=f'{len(candidates)} 个候选比较；请明确选择，不按显著性挑选研究。')
    else:
        result['summary'] = f"筛选到 {len(candidates)} 个候选，明确选定 {len(result['data']['selected_comparisons'])} 个疾病/健康对照比较。"
    return result


def load_mapping_index(comparisons):
    ids, symbols = {}, defaultdict(set)
    for comparison in comparisons:
        path = local_file(ROOT / 'data', comparison['results_file'])
        if digest(path) != comparison['results_sha256']:
            raise ValueError('标准化缓存哈希不匹配')
        rows = read_tsv(path)
        if len(rows) != comparison['gene_count']:
            raise ValueError('标准化缓存记录数不匹配')
        if comparison.get('excluded_file'):
            excluded = local_file(ROOT / 'data', comparison['excluded_file'])
            if digest(excluded) != comparison['excluded_sha256']:
                raise ValueError('排除记录哈希不匹配')
            rows += read_json(excluded)
        for row in rows:
            gene_id, symbol = normalize_id(row['gene_id']), normalize_id(row.get('gene_symbol', ''))
            ids.setdefault(gene_id, symbol)
            if symbol:
                symbols[symbol].add(gene_id)
    return ids, symbols


def gene_normalization(query, selection):
    result = envelope(STAGES[1], query)
    comparisons = selection['data'].get('selected_comparisons', [])
    targets = query.get('targets')
    if not isinstance(targets, list) or not targets or any(not isinstance(t, str) or not t.strip() for t in targets):
        raise ValueError('targets 必须是非空基因字符串列表')
    if not comparisons:
        result.update(status='skipped', summary='尚无明确选定研究；未猜测映射参考。')
        result['data'] = {'mapping': [], 'targets': targets}
        return result
    ids, symbols = load_mapping_index(comparisons)
    mappings, seen = [], {}
    for i, target in enumerate(targets):
        key = normalize_id(target)
        candidates = {key} if key in ids else symbols.get(key, set())
        gene_id = next(iter(candidates)) if len(candidates) == 1 else None
        mappings.append({'input_index': i, 'input_target': target, 'normalized_target': key, 'gene_id': gene_id,
                         'gene_symbol': ids.get(gene_id), 'mapping_status': 'ambiguous' if len(candidates) > 1 else 'unmapped' if not candidates else 'ensembl' if key == gene_id else 'symbol',
                         'candidate_gene_ids': ';'.join(sorted(candidates)), 'duplicate_of': seen.get(gene_id) if gene_id else None})
        if gene_id:
            seen.setdefault(gene_id, i)
    result['data'] = {'mapping': mappings, 'targets': targets, 'reference_comparisons': [c['id'] for c in comparisons],
                      'reference_scope': '来源研究缓存中的 Ensembl ID / gene symbol；不是全物种基因同义词服务', 'unique_mapped_genes': len(seen)}
    result['warnings'] = ['映射到唯一 ID 不代表具有唯一芯片测量；多探针歧义在证据提取阶段保留。']
    result.update(status='partial' if any(r['gene_id'] is None for r in mappings) else 'success', summary=f'{len(targets)} 个输入，映射到 {len(seen)} 个不同基因；输入顺序和重复保留。')
    return result


def expression_query(selection, mapping):
    query = dict(selection['query'])
    comparisons = selection['data'].get('selected_comparisons', [])
    query['targets'] = mapping['data']['targets']
    result = envelope(STAGES[2], query)
    result['data'] = {'candidates': comparisons, 'selected': comparisons[0] if len(comparisons) == 1 else None,
                      'disease': selection['data'].get('disease'), 'validation': [], 'alpha': float(query.get('alpha', .05)), 'mode': 'per_study'}
    if not comparisons:
        result.update(status='skipped', summary='没有明确选定比较，不生成候选统计值。')
        return result
    alpha = float(query.get('alpha', .05))
    if not 0 < alpha < 1:
        raise ValueError('alpha 必须在 0 和 1 之间')
    for comparison in comparisons:
        extracted = analyze({'disease': comparison['disease_id'], 'tissue': comparison['tissue'], 'species': comparison['species'],
                             'comparison_id': comparison['id'], 'targets': query['targets'], 'alpha': alpha},
                            ROOT / 'data/catalog_replication.json', allowed_assays={'bulk_rna_seq', 'bulk_microarray'})
        result['evidence'].extend(extracted['evidence'])
        result['warnings'].extend(extracted['warnings'])
        for index, row in enumerate(extracted['data']['validation']):
            expected = mapping['data']['mapping'][index]
            if expected['gene_id'] and row.get('gene_id') and expected['gene_id'] != row['gene_id']:
                raise ValueError('映射交接中的基因 ID 与统计结果不一致')
            row.update(input_index=index, independent_study_id=comparison.get('independent_study_id', comparison['dataset_id']), assay=comparison['assay'], producer_skill=STAGES[2])
            result['data']['validation'].append(row)
    result['warnings'] = list(dict.fromkeys(result['warnings']))
    result['data']['counts'] = {'input_targets': len(query['targets']), 'unique_mapped_genes': len({r['gene_id'] for r in result['data']['validation'] if r['gene_id']}),
                               'significant_unique_genes': len({r['gene_id'] for r in result['data']['validation'] if r['status'] == 'significant'})}
    result.update(status='partial' if any(r['status'] not in {'significant', 'not_significant'} for r in result['data']['validation']) else 'success',
                  summary=f"从 {len(comparisons)} 项选定比较提取 {len(result['data']['validation'])} 条候选证据；沿用来源校正 P，不重新分析原始计数。")
    return result


def replication_check(expression):
    result = copy.deepcopy(expression)
    result['skill'] = STAGES[3]
    result.pop('execution', None)
    result['artifacts'] = {}
    comparisons = result['data']['candidates']
    studies = [c.get('independent_study_id', c['dataset_id']) for c in comparisons]
    if len(set(studies)) != len(studies):
        raise ValueError('同一研究的多个比较不能计为独立重复')
    for field in ('disease_id', 'tissue', 'species', 'contrast'):
        if len({c.get(field) for c in comparisons}) > 1 or any(not c.get(field) for c in comparisons):
            raise ValueError('比较条件缺失或不一致：' + field)
    if len(comparisons) > 1 and (len({c.get('comparability_group') for c in comparisons}) != 1 or any(not c.get('replication_eligible') or not c.get('comparability_group') for c in comparisons)):
        raise ValueError('缺少登记的跨研究可比性依据')
    rows = result['data']['validation']
    summaries = []
    alpha = result['data']['alpha']
    for row in rows:
        fc, p = number(row.get('log2fc')), number(row.get('adjusted_p'), p_value=True)
        if row['status'] in {'significant', 'not_significant', 'missing_statistics'}:
            expected = 'missing_statistics' if fc is None or p is None else 'significant' if p < alpha else 'not_significant'
            if row['status'] != expected:
                raise ValueError('显著性状态与来源数值不一致')
        elif row['status'] in {'not_in_result', 'ambiguous_id', 'ambiguous_measurement'} and (fc is not None or p is not None):
            raise ValueError('缺失或歧义记录不能携带可投票的统计值')
    for i, target in enumerate(result['query']['targets']):
        current = [r for r in rows if r.get('input_index') == i]
        if comparisons and (len(current) != len(comparisons) or len({r['comparison_id'] for r in current}) != len(comparisons)):
            raise ValueError('输入基因缺少显式缺失记录或比较记录重复')
        summary = summarize_target(target, current)
        summary['input_index'] = i
        summaries.append(summary)
    result['data'].update(mode='consistency', consistency=summaries)
    unique = {r['gene_id']: r for r in summaries if r['gene_id']}
    result['summary'] = f"{len(studies)} 项研究；{sum(r['replicated_significance'] for r in unique.values())} 个不同基因同向重复显著，{sum(r['classification']=='discordant' for r in unique.values())} 个不同基因方向冲突。"
    if not comparisons:
        result['status'] = 'skipped'
    return result


def evidence_audit(expression):
    result = envelope(STAGES[4], expression['query'])
    targets = expression['query'].get('targets', [])
    comparisons = {c['id']: c for c in expression['data']['candidates']}
    indexes, records = {}, []
    for cid, comparison in comparisons.items():
        raw = local_file(ROOT / 'data', comparison['raw_file'])
        if digest(raw) != comparison['raw_sha256']:
            raise ValueError('官方原始统计表哈希不匹配')
        rows = read_tsv(raw)
        ids, symbols = defaultdict(list), defaultdict(set)
        for n, row in enumerate(rows, 2):
            ids[row['Gene ID'].upper()].append((n, row))
            if row.get('Gene Name'):
                symbols[row['Gene Name'].upper()].add(row['Gene ID'].upper())
        indexes[cid] = (rows, ids, symbols)
    for row in expression['data']['validation']:
        cid = row['comparison_id']; comparison = comparisons[cid]
        raw, ids, symbols = indexes[cid]
        contrast = cid.split(':', 1)[1]
        key = normalize_id(row['input_target'])
        target_ids = {key} if key in ids else symbols.get(key, set())
        i = row.get('input_index')
        matches_query = type(i) is int and 0 <= i < len(targets) and targets[i] == row['input_target']
        if row['status'] == 'not_in_result':
            passed = not target_ids and row['log2fc'] is None and row['adjusted_p'] is None
        elif row['status'] == 'ambiguous_id':
            passed = len(target_ids) > 1
        elif row['status'] == 'ambiguous_measurement':
            passed = target_ids == {row['gene_id']} and set(row['source_rows']) == {n for n, _ in ids[row['gene_id']]} and row['log2fc'] is None and row['adjusted_p'] is None
        else:
            n = int(row['source_row']); source = raw[n - 2]
            decimal = lambda v: None if number(v) is None else Decimal(str(v))
            passed = target_ids == {row['gene_id']} and source['Gene ID'] == row['gene_id'] and source['Gene Name'] == row['gene_symbol'] and decimal(source[contrast+'.log2foldchange']) == decimal(row['log2fc']) and decimal(source[contrast+'.p-value']) == decimal(row['adjusted_p'])
            value = number(source[contrast+'.log2foldchange'])
            passed = passed and row.get('direction') == (None if value is None else 'up' if value > 0 else 'down' if value < 0 else 'zero_reported')
            if row.get('design_element'):
                passed = passed and source['Design Element'] == row['design_element']
        passed = passed and matches_query and row['tissue'] == comparison['tissue'] and row['test_group'] == comparison['test_group'] and row['reference_group'] == comparison['reference_group']
        records.append({'input_target': row['input_target'], 'comparison_id': cid, 'status': row['status'], 'source_row': row.get('source_row'), 'passed': passed, 'producer_skill': STAGES[4]})
    result['data'] = {'audit': records, 'checked_rows': len(records), 'all_passed': all(r['passed'] for r in records)}
    result.update(status='success' if all(r['passed'] for r in records) and records else 'error' if records else 'skipped', summary=f"直接对照官方原始统计表核对 {len(records)} 行，{sum(r['passed'] for r in records)} 行通过。")
    result['warnings'] = ['这是程序来源一致性审计，不是独立专家审核或生物学验证。']
    return result


def pipeline(args, query):
    mode = args.mode or query.pop('mode', 'baseline')
    if mode not in {'baseline', 'consistency'}:
        raise ValueError('mode 必须为 baseline 或 consistency')
    if mode == 'consistency' and 'comparison_id' in query:
        raise ValueError('一致性模式使用 comparison_ids；单个比较请使用 baseline 模式')
    if mode == 'baseline' and 'comparison_ids' in query:
        raise ValueError('baseline 模式使用 comparison_id，不使用 comparison_ids')
    out = args.output_dir.resolve()
    steps = []
    def call(skill, arguments):
        destination = out / 'stages' / skill
        command = [sys.executable, '-X', 'utf8', str(stage_entry(skill)), *map(str, arguments), '--output-dir', str(destination)]
        process = subprocess.run(command, capture_output=True, encoding='utf-8')
        if process.returncode:
            raise ValueError(process.stderr or process.stdout)
        value = read_json(destination / 'result.json')
        steps.append({'skill': skill, 'status': value['status'], 'summary': value['summary'], 'execution': value['execution'],
                      'result': (destination/'result.json').relative_to(out).as_posix(), 'result_sha256': digest(destination/'result.json')})
        return value, destination / 'result.json'
    selection_query = {k: v for k, v in query.items() if k not in {'targets', 'mode'}}
    if mode == 'consistency':
        selection_query.update(include_cross_platform=True, select_all_comparable=True)
    elif query.get('comparison_id'):
        selection_query['include_cross_platform'] = True
    selection_input = out / 'selection-input.json'; write_json(selection_input, selection_query)
    selection, selected_path = call(STAGES[0], ['--input', selection_input])
    mapping_input = out / 'mapping-input.json'; write_json(mapping_input, {'targets': query['targets']})
    mapped, mapped_path = call(STAGES[1], ['--selection', selected_path, '--input', mapping_input])
    extracted, extracted_path = call(STAGES[2], ['--selection', selected_path, '--mapping', mapped_path])
    replicated, replicated_path = call(STAGES[3], ['--input', extracted_path])
    audited, audited_path = call(STAGES[4], ['--input', extracted_path])
    result = copy.deepcopy(replicated if mode == 'consistency' else extracted)
    result['skill'] = 'omics-validation'; result['query'] = dict(query, mode=mode)
    result['data'].update(mode=mode, skill_pipeline=steps, audit=audited['data'])
    result['data']['selected'] = selection['data'].get('selected_comparisons', [None])[0] if mode == 'baseline' and selection['data'].get('selected_comparisons') else None
    if not selection['data']['selected_comparisons']:
        result['status'] = selection['status']
        result['summary'] = selection['summary']
        result['data']['candidates'] = selection['data']['candidates']
    elif mode == 'consistency' and len(selection['data']['selected_comparisons']) == 1:
        result['status'] = 'partial'
        result['warnings'].append('只选定了一项研究，尚不能评价跨研究方向一致性。')
    if audited['status'] == 'error':
        result.update(status='error', summary='原始来源审计未通过，请查看 audit Skill 输出。')
    result['evidence'].append({'type': 'pipeline_stages', 'skills': list(STAGES)})
    return result


def main(skill, argv=None, *, conversation=False):
    start = time.perf_counter(); started = datetime.now(timezone.utc).isoformat()
    parser = argparse.ArgumentParser(description=skill)
    parser.add_argument('--input', type=Path); parser.add_argument('--selection', type=Path); parser.add_argument('--mapping', type=Path)
    parser.add_argument('--disease'); parser.add_argument('--tissue'); parser.add_argument('--species'); parser.add_argument('--targets', nargs='+')
    parser.add_argument('--comparison-id'); parser.add_argument('--comparison-ids', nargs='+'); parser.add_argument('--include-cross-platform', action='store_true'); parser.add_argument('--select-all-comparable', action='store_true')
    parser.add_argument('--mode', choices=['baseline', 'consistency']); parser.add_argument('--output-dir', type=Path, required=True)
    from omics_baseline.request_tissue import verify_tissue
    parser.add_argument('--question', required=conversation)
    args = parser.parse_args(argv); out = args.output_dir.resolve()
    request = None
    protected = [p.resolve() if p.is_file() else (p/'result.json').resolve() for p in (args.input, args.selection, args.mapping) if p]
    if out/'result.json' in protected or ROOT.parent == out or ROOT.parent in out.parents:
        print('输出目录不能覆盖输入或 Skill 代码。', file=sys.stderr); return 1
    try:
        query = read_json(args.input) if args.input and skill not in {STAGES[3], STAGES[4]} else {}
        if not isinstance(query, dict):
            raise ValueError('输入必须是 JSON 对象')
        for key in ('disease', 'tissue', 'species', 'targets', 'comparison_id', 'comparison_ids'):
            if getattr(args, key) is not None: query[key] = getattr(args, key)
        for key in ('include_cross_platform', 'select_all_comparable'):
            if getattr(args, key): query[key] = True
        if args.question is not None:
            request = verify_tissue(args.question, query)
        upstream = []
        if skill == STAGES[0]: result = study_selection(query, ROOT/'data/catalog_replication.json')
        elif skill == STAGES[1]:
            selection, evidence = require_result(args.selection, {STAGES[0]}); upstream.append(evidence)
            result = gene_normalization(query, selection)
        elif skill == STAGES[2]:
            selection, evidence = require_result(args.selection, {STAGES[0]}); upstream.append(evidence)
            mapping, evidence = require_result(args.mapping, {STAGES[1]}); upstream.append(evidence)
            if mapping['data'].get('reference_comparisons') and mapping['data']['reference_comparisons'] != [c['id'] for c in selection['data'].get('selected_comparisons', [])]:
                raise ValueError('映射参考研究与选定研究不一致')
            result = expression_query(selection, mapping)
        elif skill in {STAGES[3], STAGES[4]}:
            expression, evidence = require_result(args.input, {STAGES[2]}); upstream.append(evidence)
            result = replication_check(expression) if skill == STAGES[3] else evidence_audit(expression)
        elif skill == 'omics-validation': result = pipeline(args, query)
        else: raise ValueError('未知科研步骤')
        result['evidence'].extend(upstream)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        result = envelope(skill, {}); result.update(status='error', summary=str(exc))
    if args.question is not None:
        result["request_context"] = request if request is not None else {"question": args.question}
    entrypoint = stage_entry(skill)
    result['execution'] = {'skill': skill, 'invocation_kind': 'skill_script', 'started_at': started, 'finished_at': datetime.now(timezone.utc).isoformat(),
                           'elapsed_seconds': round(time.perf_counter()-start, 4), 'entrypoint': portable_path(entrypoint), 'entrypoint_sha256': digest(entrypoint),
                           'skill_definition_sha256': digest(ROOT/'SKILL.md'), 'argv': portable_argv([sys.executable, *sys.argv]),
                           'working_directory': portable_path(Path.cwd(), 'working-directory', directory=True), **path_convention(), 'python_version': platform.python_version()}
    out.mkdir(parents=True, exist_ok=True)
    if skill in {STAGES[2], STAGES[3], 'omics-validation'} and result['status'] != 'error':
        write_outputs(result, out)
    else:
        key = {STAGES[0]: 'selected_comparisons', STAGES[1]: 'mapping', STAGES[4]: 'audit'}.get(skill)
        if key:
            rows = result['data'].get('candidates' if skill == STAGES[0] else key, [])
            name = {STAGES[0]: 'comparisons.tsv', STAGES[1]: 'gene_mapping.tsv', STAGES[4]: 'audit.tsv'}[skill]
            fields = list(rows[0]) if rows else ['producer_skill', 'status']
            write_tsv(out/name, rows, fields); result['artifacts'][key] = name
        result['artifacts']['result'] = 'result.json'
        write_json(out/'result.json', result)
    print(result['summary'])
    return 1 if result['status'] == 'error' else 0
