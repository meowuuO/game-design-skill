"""Check links between game rules and acceptance cases, without claiming test passes."""
import argparse
import json
import sys
from pathlib import Path

from tables import load


def matrix(data, rules='规则清单', cases='验收', key='规则', case_id='用例', link='规则'):
    def indexed(table, field):
        rows = data.get(table)
        if not isinstance(rows, list) or not rows:
            raise ValueError(f'{table} 缺失或为空')
        result = {}
        for i, row in enumerate(rows, 2):
            value = row.get(field)
            if type(value) not in (str, int) or not str(value).strip():
                raise ValueError(f'{table} 第{i}行缺少有效的 {field}')
            ident = str(value).strip()
            if ident in result:
                raise ValueError(f'{table} 第{i}行重复 {field} {ident}')
            result[ident] = row
        return result

    links = {k: [] for k in indexed(rules, key)}
    invalid = []
    for ident, case in indexed(cases, case_id).items():
        value = case.get(link)
        if type(value) not in (str, int) or not str(value).strip():
            invalid.append(dict(case=ident, rule=None))
            continue
        for ref in dict.fromkeys(x.strip() for x in str(value).split('|')):
            if ref in links:
                links[ref].append(ident)
            else:
                invalid.append(dict(case=ident, rule=ref))
    gaps = [k for k, ids in links.items() if not ids]
    return dict(ok=not gaps and not invalid, linked=len(links)-len(gaps),
                total=len(links), missing=gaps, invalid=invalid, cases_by_rule=links)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    for opt in ['rules', 'cases', 'key', 'case-id', 'link']:
        parser.add_argument('--'+opt, default=argparse.SUPPRESS)
    args = vars(parser.parse_args())
    tables = {}
    for f in args.pop('files'):
        doc = load(f)
        if tables.keys() & doc.keys():
            raise ValueError('重复表名')
        tables.update(doc)
    result = matrix(tables, **args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(not result['ok'])


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False))
        sys.exit(2)
