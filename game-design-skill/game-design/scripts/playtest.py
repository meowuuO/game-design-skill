"""Read event records using explicit column names. No inference of player intent."""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from tables import load


def summarize(rows, spec):
    required = {'session', 'event', 'time'}
    fields = spec['fields']
    optional = {'version', 'mode', 'stage', 'attempt'}
    if not required <= fields.keys() or set(fields) - required - optional:
        raise ValueError('字段映射不完整或含未知键')
    if any(not isinstance(v,str) or not v.strip() for v in fields.values()) or len(set(fields.values())) != len(fields):
        raise ValueError('映射列名必须非空且不可重复')
    if spec['unit'] not in ('s','ms'):
        raise ValueError('时间单位应为 s 或 ms')
    scale = {'s': 1, 'ms': 1000}[spec['unit']]
    start = spec['start']
    end = spec['end']
    if not end or start in end or not set(end.values()) <= {'win','loss'}:
        raise ValueError('请分别定义开始和最终胜负事件')
    if not rows:
        raise ValueError('没有事件')
    runs = {}
    for i, row in enumerate(rows, 2):
        mapped = {}
        for field, name in fields.items():
            v = row.get(name)
            if type(v) not in (int,float,str) or not str(v).strip():
                raise ValueError(f'记录 {i} 缺少有效的 {name}')
            mapped[field] = str(v).strip()
        def get(k):
            return mapped.get(k, 'unknown')
        key = get('version'), get('mode'), get('session')
        t = float(get('time')) / scale
        if not math.isfinite(t) or t < 0:
            raise ValueError(f'记录 {i} 时间异常')
        event = get('event')
        if key not in runs:
            if event != start:
                raise ValueError(f'记录 {i} 缺少开局，检查字段或版本')
            runs[key] = dict(version=key[0], mode=key[1], session=key[2],
                             status='incomplete', first=i, begin=t, last_time=t,
                             counts=Counter(), segments={})
        r = runs[key]
        if t < r['last_time'] or (event == start and i != r['first']):
            raise ValueError(f'记录 {i} 时间倒序或开局编号重复')
        if r['status'] != 'incomplete':
            raise ValueError(f'记录 {i} 在最终结算之后，请检查会话编号或预先排除无关事件')
        r.update(last=i, last_time=t, status=end.get(event, 'incomplete'))
        r['counts'][event] += 1
        stage, attempt = get('stage'), get('attempt')
        seg = r['segments'].setdefault((stage,attempt),dict(stage=stage,attempt=attempt,
                                                           first=i,counts=Counter()))
        seg['counts'][event] += 1
        seg['last'] = i
    groups = defaultdict(list)
    for r in runs.values():
        r['segments'] = list(r['segments'].values())
        r['seconds'] = round(r.pop('last_time')-r.pop('begin'), 6)
        groups[r['version'], r['mode']].append(r)
    summaries = []
    for (version,mode), batch in groups.items():
        c = Counter(r['status'] for r in batch)
        done = c['win'] + c['loss']
        completed = [r['seconds'] for r in batch if r['status']!='incomplete']
        summaries.append(dict(version=version, mode=mode, sessions=len(batch), wins=c['win'],
                              losses=c['loss'], incomplete=c['incomplete'], settled=done,
                              win_rate=round(c['win']/done,4) if done else None,
                              median_completed_seconds=median(completed) if done else None))
    return dict(groups=summaries, runs=list(runs.values()),
                unmapped=sorted(optional-set(fields)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('--mapping',type=Path,required=True)
    p.add_argument('--sheet')
    a=p.parse_args()
    tables=load(a.input)
    if not a.sheet and len(tables)!=1:
        raise ValueError('多表输入需要 --sheet')
    rows=tables[a.sheet or next(iter(tables))]
    result=summarize(rows,json.loads(a.mapping.read_text(encoding='utf-8-sig')))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps(dict(error=str(exc)),ensure_ascii=False))
        sys.exit(2)
