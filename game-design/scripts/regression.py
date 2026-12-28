"""Compare rule and acceptance snapshots. Only explicit links imply dependencies."""
import argparse
import json
import sys
from pathlib import Path
from coverage_map import matrix
from tables import load, check, diff


def compare(old,new,rules='规则清单',cases='验收',key='规则',case_id='用例',link='规则',schema=None):
    before,after=[matrix(d,rules,cases,key,case_id,link) for d in (old,new)]
    def index(d,table,column):
        return {str(row[column]).strip():row for row in d[table]}
    left,right=[index(d,rules,key) for d in (old,new)]
    past,current=[index(d,cases,case_id) for d in (old,new)]
    changes=[]
    unlinked=set()
    rerun=set()
    for ident in sorted(left.keys()|right.keys()):
        a,b=left.get(ident,{}),right.get(ident,{})
        previous=before['cases_by_rule'].get(ident,[])
        linked=after['cases_by_rule'].get(ident,[])
        unlinked.update(set(previous)-set(linked))
        if a==b:
            continue
        rerun.update(linked)
        changes.append(dict(rule=ident,kind='added' if not a else 'removed' if not b else 'changed',
                            fields={k:[a.get(k),b.get(k)] for k in sorted(a.keys()|b.keys())
                                    if k not in a or k not in b or a[k]!=b[k]},
                            previous_cases=previous,current_cases=linked))
    # Reuse the table validator and key-based diff. Configuration links are explicit.
    config_changes=[]
    unchecked={}
    compared={rules,cases}
    if schema is not None:
        if not schema:
            raise ValueError('配置规则为空')
        normalized=[]
        for label,doc in [('旧版',old),('新版',new)]:
            errors,values=check(schema,doc)
            if errors:
                raise ValueError(label+' '+' / '.join(errors))
            normalized.append(values)
        config={t:s for t,s in schema.items() if t not in compared}
        compared.update(config)
        for table,spec in config.items():
            extra={f for doc in (old,new) for row in doc[table] for f in row if f not in spec['fields']}
            if extra:
                unchecked[table]=sorted(extra)
        for change in diff(config,*normalized):
            refs=set()
            missing=[]
            for side,known in [('before',left),('after',right)]:
                row=change[side]
                if row is None:
                    continue
                ids={x.strip() for x in str(row.get(link) if row.get(link) is not None else '').split('|')}
                if '' in ids:
                    missing.append(side)
                invalid=ids-known.keys()-{''}
                if invalid:
                    raise ValueError(f"{change['table']} {change['key']} {side} 未知规则 {sorted(invalid)}")
                refs.update(ids-{''})
            targets=sorted({c for r in refs for c in after['cases_by_rule'].get(r,[])})
            rerun.update(targets)
            config_changes.append(dict(**change,rules=sorted(refs),cases=targets,missing_links=missing))
    edited=sorted(k for k in current if current[k]!=past.get(k))
    rerun.update(edited)
    unchanged=sorted(k for k in rerun if k not in edited)
    return dict(changes=changes,rerun=sorted(rerun),unchanged_cases_to_review=unchanged,
                removed_or_unlinked=sorted(unlinked),removed_cases=sorted(past.keys()-current.keys()),
                coverage=after,config_changes=config_changes,unchecked_fields=unchecked,
                uncompared_tables=sorted((set(old)|set(new))-compared))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    for key in ['rules','cases','key','case-id','link']:
        p.add_argument('--'+key,default=argparse.SUPPRESS)
    p.add_argument('--schema',type=Path)
    args=vars(p.parse_args())
    if args['schema'] is not None:
        args['schema']=load(args['schema'])
    result=compare(load(args.pop('old')),load(args.pop('new')),**args)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(not result['coverage']['ok'] or any(c['missing_links'] for c in result['config_changes']))


if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps(dict(error=str(exc)),ensure_ascii=False))
        sys.exit(2)
