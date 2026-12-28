# Game Design Skill · v1.1.0-rc.4

把一个游戏想法写成能讨论、能配表、能验证的方案。可单独做竞品分析、功能设计、数值推演或试玩复盘。

| 想解决的问题 | 看一份完整示例 |
|---|---|
| 从零开始，哪些玩法值得参考？ | [潮汐邮路 · 竞品、单局与首版范围](examples/立项/潮汐邮路.md) |
| 漏签后如何提示、扣券和发奖？ | [签到 · 功能评审稿](examples/签到/策划案.md) |
| 玩家重置就代表太难吗？ | [解谜 · 从事件到复测](examples/解谜试玩/复盘.md) |

[立项模板](game-design/assets/立项模板.md) · [功能策划模板](game-design/assets/策划案模板.md) · [参考检索方法](game-design/references/discovery.md)

无需游戏引擎或单独申请 API。找相似游戏用 Codex 的联网搜索，需要当前环境支持。离线时可提供资料，未核实项会单列。

## 安装到 Codex

选择一种方式即可。已安装同名技能时，先检查原目录，避免重复安装。

**在 Codex 中发送**

```text
$skill-installer install https://github.com/meowuuO/game-design-skill/tree/main/game-design
```

**或在终端运行**（需要 Node.js 22.20+）

```sh
npx skills add meowuuO/game-design-skill --skill game-design -a codex -g
```

去掉 `-g` 仅安装到当前项目。离线安装可下载仓库 ZIP，解压后把含 `SKILL.md` 的 `game-design` 文件夹复制到 `~/.agents/skills/`。安装后新开 Codex 会话，输入 `$game-design` 检查是否可用。

分析和设计可直接使用。数值脚本需要 Python 3.10+，Excel 和完整复核另需 `python -m pip install "openpyxl>=3.1.5,<4"`。下方复现示例和测试仅随完整仓库提供。

## 快速使用

在 Codex 中输入 `$game-design` 加上需求。可附文件、项目路径或指定输出格式。

- **立项**　`$game-design 从零设计一款受潮汐影响的短局送货游戏。联网找相似游戏，给出处、区别和一局示例，再定最小试玩范围。`
- **分析**　`$game-design 根据附件中的试玩日志，分析玩家反复重置谜题的可能原因。`
- **设计**　`$game-design 比较固定奖励和自选奖励，推荐一种并画出判定流程。`
- **验证**　`$game-design 对比附件中的新旧配置，列出需要重测的用例和原因。`

## 本地复现

在仓库根目录运行。示例使用合成数据。简报只列关键结果，去掉 `--brief` 可查看参数、逐步结果和假设。

```sh
python -B -X utf8 game-design/scripts/simulate.py game-design/assets/推演示例.json --brief
python -B -X utf8 game-design/scripts/review.py examples/解谜试玩/验收.json --events examples/解谜试玩/事件.csv --mapping examples/解谜试玩/映射.json --out 试玩复核
python -B -m unittest discover -s tests
```

[设计推演](examples/设计推演/方案比较.md)覆盖材料收集、经营和路线选择。[试玩复核](game-design/references/review.md)需要新的输出目录，生成结论、Excel 和 JSON。A 版手动组一胜一负一局未结算，B 版未结算，脚本组单列。

[签到策划案](examples/签到/策划案.md) · [配置与验收](examples/签到/配置与验收.xlsx) · [补签变更](examples/补签变更) · [商店促销](examples/商店促销) · [技能入口](game-design/SKILL.md)

作者设计工作流程，Codex 辅助实现与测试。
