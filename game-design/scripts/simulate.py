"""Deterministic design scenarios. All probabilities are fractions."""
import argparse
import json
import math
from decimal import Decimal
from pathlib import Path
import sys


def number(v, low=0, high=10**12, integer=False):
    if type(v) not in ((int,) if integer else (float, int)) or not low <= v <= high:
        raise ValueError(f"参数须在 {low} 到 {high} 之间" + ("且为整数" if integer else ""))
    return v


def collection(capacity, bonus_rate, start=0, normal=1, bonus=2):
    """Expected actions to reach a target with two possible yields."""
    cap = number(capacity, 1, 10000, True)
    number(start, 0, cap, True)
    p = number(bonus_rate, 0, 1)
    number(normal, 1, 10000, True)
    number(bonus, normal, 10000, True)
    e = [0.0] * (cap + 1)
    for left in range(1, cap - start + 1):
        e[left] = 1 + (1-p)*e[max(0, left-normal)] + p*e[max(0, left-bonus)]
    return dict(expected_successes=round(e[cap-start], 8),
                assumption="每次产出独立同分布，达到目标即停止，不计等待时间")


def pity(rate, guarantee, attempts, misses=0):
    p = number(rate, 0, 1)
    n = number(guarantee, 1, 1000000, True) - number(misses, 0, guarantee-1, True)
    number(attempts, 0, 1000000, True)
    def win(k):
        return 1.0 if p == 1 and k else (0.0 if p == 1 else -math.expm1(k*math.log1p(-p)))
    return dict(chance=1.0 if attempts >= n else win(attempts),
                expected_draws=win(n)/p if p else n,
                assumption="首次获得即停止，固定单抽概率，第 guarantee 抽必得。期望不受尝试预算截断")


def combat(hp, damage, interval, windup=0):
    number(hp, 1, integer=True)
    number(damage, 1, integer=True)
    number(interval, 1e-6)
    number(windup)
    hits = (hp+damage-1)//damage
    return dict(hits=hits, dps=damage/interval, seconds=windup+(hits-1)*interval,
                assumption="固定有效伤害，首击在前摇结束时命中，后续间隔固定，无落空或阶段切换")


def economy(start, cap, steps):
    number(cap)
    balance = Decimal(str(number(start, 0, cap)))
    cap = Decimal(str(cap))
    if type(steps) != list or not 1 <= len(steps) <= 1000:
        raise ValueError("steps 需要 1 至 1000 个步骤")
    rows = []
    for step in steps:
        if type(step) != dict or set(step) != {"income", "cost"}:
            raise ValueError("每步仅含 income 和 cost")
        total = balance + Decimal(str(number(step["income"])))
        available = min(total, cap)
        cost = Decimal(str(number(step["cost"])))
        balance = available-cost if available >= cost else available
        rows.append(dict(available=float(available), paid=available >= cost, balance=float(balance),
                         overflow=float(max(0, total-cap)), shortage=float(max(0, cost-available))))
    return dict(end=float(balance), rows=rows, assumption="先入账并截断，再扣费。余额不足时整笔跳过，继续下一步")


def route(hp, maximum, rooms):
    number(maximum, 1, integer=True)
    number(hp, 1, maximum, True)
    if type(rooms) != list or not 1 <= len(rooms) <= 1000:
        raise ValueError("rooms 需要 1 至 1000 个房间")
    for r in rooms:
        if type(r) != dict or set(r) != {"loss","heal","reward"}:
            raise ValueError("房间仅含 loss、heal、reward")
        for v in r.values():
            number(v, integer=True)
    path, reward = [], 0
    for r in rooms:
        hp = max(0, hp-r["loss"])
        if hp:
            hp = min(maximum, hp+r["heal"])
            reward += r["reward"]
        path.append(hp)
        if not hp:
            break
    return dict(survived=hp>0, health=path, reward=reward,
                assumption="每房固定损血，存活才回血并获奖励，死亡即停止。单条路径不代表胜率")


MODELS = {fn.__name__: fn for fn in (collection, pity, combat, economy, route)}


def run(cases):
    if type(cases) != list or not 1 <= len(cases) <= 100:
        raise ValueError("输入为 1 至 100 个方案组成的数组")
    results = []
    seen = set()
    for i, case in enumerate(cases, 1):
        try:
            if type(case) != dict or set(case) != {"name","model","params"}:
                raise ValueError("需要 name、model、params")
            name = case["name"]
            if type(name) != str or not name.strip() or name.strip() in seen:
                raise ValueError("方案名为空或重复")
            seen.add(name.strip())
            result = MODELS[case["model"]](**case["params"])
            results.append(dict(**case, result=result))
        except (TypeError, ValueError, KeyError) as err:
            raise ValueError(f"第 {i} 项参数或模型错误 {err}") from err
    return results


def brief(case):
    r = case["result"]
    metrics = {k:v for k,v in r.items() if k not in ("rows", "health", "assumption")}
    if "rows" in r:
        metrics["unpaid_steps"] = [i for i,row in enumerate(r["rows"],1) if not row["paid"]]
        metrics["overflow"] = math.fsum(row["overflow"] for row in r["rows"])
    if "health" in r:
        metrics["end_hp"] = r["health"][-1]
        metrics["rooms_entered"] = len(r["health"])
    return dict(name=case["name"], model=case["model"], **metrics)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--brief", action="store_true", help="只输出各方案关键指标")
    args = ap.parse_args()
    try:
        results = run(json.loads(args.input.read_text(encoding="utf-8-sig")))
        if args.brief:
            results = [brief(c) for c in results]
        data = json.dumps(results, ensure_ascii=False, allow_nan=False, indent=2)
        if args.out:
            with args.out.open("x", encoding="utf-8") as out:
                out.write(data+"\n")
        else:
            print(data)
    except (ValueError, OSError) as err:
        print(err, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
