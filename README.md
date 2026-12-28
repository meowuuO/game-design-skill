# Game Design Skill v1

## 安装

在 Codex 中发送

```text
$skill-installer install https://github.com/meowuuO/game-design-skill/tree/main/game-design
```

或在终端运行（Node.js 22.20+）

```sh
npx skills add meowuuO/game-design-skill --skill game-design -a codex -g
```

去掉 `-g` 只安装到当前项目。离线时可将含 `SKILL.md` 的 `game-design` 文件夹复制到 `~/.agents/skills/`。安装后新开 Codex 会话。

## 使用

输入 `$game-design` 加需求，可附策划案、配置表或试玩日志。

- `$game-design 根据附件创意联网找相似游戏，说明可借鉴的机制，写一份立项案。`
- `$game-design 把这份规则整理成功能策划案，补充异常处理和验收条件。`
- `$game-design 根据附件画操作流程图和状态图，导出 SVG 与 Mermaid 源码。`
- `$game-design 对比两版配置与试玩日志，列出需要复测的规则。`

查找参考游戏需要联网。绘图与数值脚本需要 Python 3.10+。Excel 和完整复核另需运行 `python -m pip install "openpyxl>=3.1.5,<4"`。
