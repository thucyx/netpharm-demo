"""Check AI-authored numeric evidence statements against frozen source result files."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True);parser.add_argument('--claims',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();text=args.report.read_text(encoding='utf-8');claims=json.loads(args.claims.read_text(encoding='utf-8'))['claims'];checks=[]
    if not claims:raise ValueError('需要实际数值声明，不接受空清单冒充核验')
    if len({c['id'] for c in claims})!=len(claims):raise ValueError('声明ID重复')
    for claim in claims:
        if claim['text'] not in text or '['+claim['id']+']' not in claim['text']:raise ValueError('声明未绑定报告原句')
        if not claim['facts']:raise ValueError('数值声明缺少来源事实')
        for fact in claim['facts']:
            path=Path(fact['source']);content=path.read_bytes()
            if hashlib.sha256(content).hexdigest()!=fact['source_sha256']:raise ValueError('来源结果文件变化')
            source=json.loads(content);rows=[r for r in source['data']['validation'] if r['input_target']==fact['input_target'] and r['comparison_id']==fact['comparison_id']]
            if not rows or fact['field'] not in {'log2fc','adjusted_p','status','direction'}:raise ValueError('没有对应的原始字段')
            values=[r[fact['field']] for r in rows]
            if any(v!=fact['value'] for v in values):raise ValueError('声明值与证据不一致')
            if fact['display'] not in claim['text']:raise ValueError('原句没有显示声明值')
            if fact['field'] in {'log2fc','adjusted_p'}:
                if fact['value'] is None or Decimal(fact['display'].lstrip('+'))!=Decimal(str(fact['value'])):raise ValueError('显示数值改写了证据值')
            checks.append({'claim':claim['id'],'input_target':fact['input_target'],'comparison_id':fact['comparison_id'],'field':fact['field'],'passed':True})
    result=dict(status='passed',claims=len(claims),facts=len(checks),checks=checks,report_sha256=hashlib.sha256(args.report.read_bytes()).hexdigest(),scope='自动核对已登记声明的来源值和报告原句；不代替未登记事实与科学推理审核')
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'status':'passed','claims':len(claims),'facts':len(checks)}));return 0
if __name__=='__main__':raise SystemExit(main())
