# 变更记录

本项目采用[语义化版本](https://semver.org/lang/zh-CN/)：`MAJOR.MINOR.PATCH`。

## [未发布]

### 新增

- 建立版本管理约定（[docs/VERSIONING.md](docs/VERSIONING.md)）与变更记录（本文件）。
- 接入 GitHub 远端 `origin`，`main` 跟踪 `origin/main`。
- 新增开发规范 [AGENTS.md](AGENTS.md)、[docs/architecture.md](docs/architecture.md) 与 [docs/data_schema.md](docs/data_schema.md)。
- 新增 `.dsh/skills/` 项目技能：`add-paper-source`、`maintain-knowledge-base`、`regression-test`。

### 变更

- 将日报定位调整为科研学习和材料科学前沿跟踪，隐藏知识节点星级和旧版学习辅助栏目，保留原知识库字段与知识树。
- 完善 `.gitignore`：覆盖 `.env.*`（保留 `.env.example`），补充常见 Python 缓存与覆盖率文件。

### 修复

- 修复 README 中被转义破坏的代码围栏，以及 `JOURNAL_SOURCES_ENABLED` 默认值的显示错误。
- README 克隆地址改为本仓库真实地址，测试命令改为 `python -m unittest discover -s tests -v`。

## [0.1.0] - 2026-08-12

### 初始版本

- Material Paper Radar v0.1：arXiv 与 13 本期刊 RSS 抓取、去重、DeepSeek 两阶段分析、教材知识库与术语增强、Markdown 日报 / JSON / CSV 输出。
- 项目概览 `docs/project_overview.md`、MIT License 与三份最新报告示例。
