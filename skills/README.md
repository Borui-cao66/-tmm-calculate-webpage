# skills 目录说明

本目录存放从 GitHub 下载的两个 agent skill 仓库（2026-08-15 下载，main 分支）。

## 1. impeccable（前端设计 skill）

- 来源：https://github.com/pbakaus/impeccable
- 本地路径：`skills\impeccable\`
- 许可证：见 `skills\impeccable\LICENSE`
- 说明：为 AI 编码 agent 提供前端设计指南。1 个 skill + 23 条命令（polish / audit / critique / animate 等）+ 59 条确定性检测规则。
- 核心文件：`skills\impeccable\.claude\skills\impeccable\SKILL.md`（其 `reference\*.md` 为各命令的详细指南）
- 已含各平台发行版：`.claude\`、`.cursor\`、`.codex\`、`.grok\`、`.gemini\`、`.opencode\` 等

## 2. nature-skills（Nature 期刊科研写作 skill 集）

- 来源：https://github.com/xiaolai/nature-skills
- 本地路径：`skills\nature-skills\`
- 许可证：见 `skills\nature-skills\LICENSE`
- 说明：按 Nature 期刊标准完成科研全流程的 skill 集合，共 9 个：
  - `nature-academic-search` 学术检索
  - `nature-citation` 引文格式与验证
  - `nature-data` 数据管理
  - `nature-figure` 论文配图（含示例图 assets）
  - `nature-paper2ppt` 论文转 PPT
  - `nature-polishing` 英文润色/中译英
  - `nature-reader` 文献阅读
  - `nature-response` 审稿意见回复
  - `nature-writing` 论文写作
- 每个 skill 位于 `skills\nature-skills\skills\nature-*\`，入口文件为其中的 `SKILL.md`
- 安装说明：`skills\nature-skills\install.md`（Codex / Claude Code / 通用三种方式）

## 备注

- ZIP 直接解压，不含 `.git` 元数据，不会与外层 Git 仓库产生嵌套冲突。
- 若不想把这两个仓库提交进本项目的版本库，可在根 `.gitignore` 中添加 `skills/`。
