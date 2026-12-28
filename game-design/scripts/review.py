"""Compose existing design checks into a review folder. No game or network calls."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from coverage_map import matrix
from playtest import summarize
from regression import compare
from tables import check, load, write


def join(values):
    return '、'.join(map(str, values)) or '—'


def review(current, old=None, schema=None, reuse=False):
    issues = []
    data = load(current)
    coverage = matrix(data)
    if schema and not old:
        errors, _ = check(load(schema), data)
        if errors:
            raise ValueError(join(errors))
    if coverage['missing']:
        issues.append('没有关联用例的规则 ' + join(coverage['missing']))
    for gap in coverage['invalid']:
        issues.append(f"用例 {gap['case']} 引用无效规则 {gap['rule']}")
    delta = None
    reasons = {}
    if old:
        baseline = load(old)
        if reuse:
            if '验收' in baseline:
                raise ValueError('旧版已有验收，请去掉 --reuse-cases 保留原用例')
            baseline['验收'] = data['验收']
        delta = compare(baseline, data, schema=load(schema) if schema else None)
        reasons = {k: [] for k in delta['rerun']}
        for item in delta['changes']:
            for k in item['current_cases']:
                reasons[k].append('规则 ' + item['rule'])
        for item in delta['config_changes']:
            title = f"{item['table']} / {item['key']}"
            for k in item['cases']:
                reasons[k].append(title)
            if item['missing_links']:
                issues.append(title + ' 缺少规则关联 ' + join(item['missing_links']))
        for k in reasons:
            if k not in delta['unchanged_cases_to_review']:
                reasons[k].append('用例新增或修改')
        for field, label in [('removed_or_unlinked','删除或解绑的用例'),
                             ('uncompared_tables','未比较的表')]:
            if delta[field]:
                issues.append(label + ' ' + join(delta[field]))
        for name, cols in delta['unchecked_fields'].items():
            issues.append(name + ' 未比较的列 ' + join(cols))
    work = []
    for row in data['验收']:
        k = str(row['用例']).strip()
        empty = [f for f in ('前置条件','动作','预期') if row.get(f) is None
                 or str(row[f]).strip() in ('','待确认','待定')]
        if empty:
            issues.append(k + ' 需补齐 ' + join(empty))
        work.append(dict(用例=k,规则=row.get('规则'),复核原因=join(reasons.get(k,[])),
                         前置条件=row.get('前置条件'),动作=row.get('动作'),预期=row.get('预期'),
                         原状态=row.get('状态') or '未提供',原依据=row.get('依据') or '—'))
    work.sort(key=lambda row:row['用例'] not in reasons)
    rule_columns = list(dict.fromkeys(f for r in data['规则清单'] for f in r))
    rules = [{f:r.get(f) for f in rule_columns} for r in data['规则清单']]
    return dict(coverage=coverage, delta=delta, reuse=reuse, issues=issues,
                reasons=reasons), {'验收清单':work,'规则清单':rules}


def build(a):
    if a.out.exists():
        raise ValueError('输出目录已存在，另选新目录以保留原结果')
    result, book = review(a.current, a.old, a.schema, a.reuse_cases)
    coverage, reasons, issues = result['coverage'], result['reasons'], result['issues']
    lines = ['# 策划复核', '', '当前文件　' + a.current.name,
             f"\n{coverage['linked']} / {coverage['total']} 条规则关联了用例。关联只说明有检查入口。"]
    if a.old:
        lines += ['', '## 需要重测的用例','', '对照文件　'+a.old.name,
                  '','本次沿用新版用例，仅对照规则与配置。' if a.reuse_cases else '对照两版规则和验收用例。']
        lines.extend(f'- {k}　{join(v)}' for k,v in reasons.items())
        if not reasons:
            lines.append('已比较范围内未找到关联用例变动。')
        diffs=[]
        for item in result['delta']['changes']:
            for field,(x,y) in item['fields'].items():
                diffs.append(dict(对象=item['rule'],字段=field,旧值=x,新值=y,关联用例=join(item['current_cases'])))
        for item in result['delta']['config_changes']:
            x,y=item['before'] or {},item['after'] or {}
            for f in sorted(x.keys()|y.keys()):
                if x.get(f)!=y.get(f):
                    diffs.append(dict(对象=f"{item['table']} / {item['key']}",字段=f,旧值=x.get(f),
                                      新值=y.get(f),关联用例=join(item['cases'])))
        if diffs:
            book['版本差异']=diffs
            lines += ['', '### 变更依据', '']
            for row in diffs[:12]:
                lines.append(f"- {row['对象']} · {row['字段']}　{row['旧值']} → {row['新值']}")
            if len(diffs)>12:
                lines.append('完整差异见工作簿。')
    pending=[row['用例'] for row in book['验收清单'] if str(row['原状态']).startswith('待')]
    if pending:
        lines += ['', '原表标记待处理的用例　'+join(pending)]
    if a.events:
        tables = load(a.events)
        if len(tables)!=1:
            raise ValueError('请提供单表事件文件')
        stats = summarize(next(iter(tables.values())),load(a.mapping))
        result['playtest']=stats
        book['事件定位'] = [
            dict(版本=r['version'],来源=r['mode'],局号=r['session'],阶段=seg['stage'],
                 尝试=seg['attempt'],起始行=seg['first'],结束行=seg['last'],事件=event,次数=count)
            for r in stats['runs'] for seg in r['segments']
            for event,count in seg['counts'].items()
        ]
        book['试玩分组']=stats['groups']
        book['局次索引']=[{k:r[k] for k in ('version','mode','session','first','last','status','seconds')} for r in stats['runs']]
        lines += ['', '## 试玩分组','', a.events.name+'，仅以结算局为分母。']
        for g in stats['groups']:
            lines.append(f"- {g['version']} / {g['mode']}　胜 {g['wins']}，负 {g['losses']}，未结算 {g['incomplete']}")
        if stats['unmapped']:
            issues.append('日志未区分 ' + join(stats['unmapped']))
    lines += ['','## 待核对','']
    lines.extend('- '+i for i in issues)
    if not issues:
        lines.append('所检范围未发现结构缺口。')
    lines += ['','原状态和原依据沿用输入。回归范围依赖显式关联，日志不能自动判定验收通过。']
    result['inputs']={k:p.name for k,p in vars(a).items() if isinstance(p,Path) and k!='out'}
    if issues:
        book['待核对']=[dict(问题=i) for i in issues]
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'review'
        stage.mkdir()
        target=stage/'复核.xlsx'
        for rows in book.values():
            for row in rows:
                for key,val in row.items():
                    if val=='':
                        row[key]=None
        write(book,target)
        if load(target)!=book:
            raise ValueError('工作簿回读不一致，请检查空字符串和数值精度')
        (stage/'结论.md').write_text('\n'.join(lines)+'\n','utf8')
        (stage/'结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
        stage.rename(a.out)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('current',type=Path)
    p.add_argument('--out',required=True,type=Path)
    for opt in ('old','schema','events','mapping'):
        p.add_argument('--'+opt,type=Path)
    p.add_argument('--reuse-cases',action='store_true')
    a=p.parse_args(argv)
    if bool(a.events)!=bool(a.mapping):
        p.error('通用日志需同时给 --events 与 --mapping')
    if a.reuse_cases and not a.old:
        p.error('--reuse-cases 需要旧版规则')
    try:
        r=build(a)
        print(json.dumps(dict(out=str(a.out),rerun=list(r['reasons']),issues=r['issues']),ensure_ascii=False))
        return int(bool(r['issues']))
    except Exception as exc:
        print(json.dumps(dict(error=str(exc)),ensure_ascii=False))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
