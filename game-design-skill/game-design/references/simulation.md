# 无引擎数值推演

先说要比较的决策、指标和单位，再根据材料生成 JSON。可从 assets/推演示例.json 复制到独立目录。用户不需要写文件。运行 python -X utf8 <技能目录>/scripts/simulate.py <输入.json> [--out <新结果.json>]。省略输出路径则打印。只比较结果可加 --brief，每个方案保留关键指标，完整假设及步骤用默认输出复核。错误返回 2，已有文件不覆盖。

每项含唯一 name、model 与 params。固定其他条件，至少对照一个基线。输出保留输入、假设和结果。区分配置、用户估计、演示参数与实测。不可把参数扫表当玩家分布。

|模型|参数|含义与边界|
|---|---|---|
|collection|capacity, bonus_rate，选填 start=0, normal=1, bonus=2|按剩余需求递推达到目标所需的期望次数。奖励概率 0 至 1，已达标返回 0，bonus 为触发时的总产量|
|combat|hp, damage, interval，选填 windup=0|生命与单击伤害为正整数。单位秒。理论持续 DPS 与首击前摇加后续间隔的击杀时间分开|
|pity|rate, guarantee, attempts，选填 misses=0|固定概率加硬保底，misses 为已连续未中数。返回预算内至少获得一次的概率和无预算限制的首次获得期望抽数|
|economy|start, cap, steps 数组，每步 income 和 cost|同一资源先产出再扣费。available 为扣费前余额，paid 为是否支付成功。扩仓无法追回历史溢出。溢出丢弃，缺口导致整笔跳过。用逐期余额检查成长与升级节奏|
|route|hp, maximum, rooms 数组，每房 loss, heal, reward|整数。先承伤，再结算。比较固定情境，不输出通关率|

报告至少手算一个边界，并指出可能改变选择的变量。若收益依赖玩家决策、动态概率、攻击取消或其他未建模变量，说明限制并换用分情境输入，不偷偷代入独立性。模拟不替代试玩。
